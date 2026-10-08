# Heuristic explore (normal dragons)

User (verbatim, 2026-10-09):
- "How often is explore used in a turn and how often is fallback used in a turn ?"
- "can i make explore heruistic based? We will consider every tile in our vision and calculate bfs uptill there (if it
  is not occupied) . (the bfs is required for body state that will be later used by me ) . then we assign each of these
  endstates a heuristic value ?"
- "a mix you should propose a starting set"
- "alright i like discovery and frontier progress. we wont ever take paid steps. and i like spawn blocking as well. no
  other factors are required. and we wont have the hard filters ill subtract enoptl ask about the details from the
  enoptl chat right now."
- "suggest some weights based on what kind of behavior i want"
- "lets go with Balanced .. also the enoptl change has been merged."
- Queen: "a)" (normal dragons only). End state: "a)" (multi-turn target, re-scored every turn). This turn's step: "a)"
  (free steps along the path, no checks). Keep: "Unknown-portal crossings, Portal probe vetoes" (sticky target and
  dead-end blacklist removed). Probable: "b) leave the order."
- "yeah go ahead and write the spec and then implement"

## Why

v53 ladder re-run (lab/ladder_review/v53/turnshare.py, 97 verified games): normal dragons explore on 30.1% of turns
and the fallback runs on 8.25% (target ~1%, memory fallback-target). Today's explore takes the nearest never-seen
tile within 20 steps and gives up when the first step or the sprint fails a hard check. The new explore scores every
reachable tile of the 7x7 view as an end state, in pearls, and always moves unless nothing is reachable.

## Scope

- NORMAL dragons only. The queen keeps `explorer::explore_dir` unchanged (queen_turn.cpp untouched).
- New module `heurexplore.cpp/.hpp` (namespace `heurexplore`). `normal_turn` calls it where it calls
  `explorer::explore_dir` today; the explorer module stays for the queen.
- Chain order unchanged: ... pearl -> task -> explore -> probable -> fallback. Probable will rarely run (user choice).

## 1. Candidates (once per turn)

1. **Search.** One `pathfinding::Search` from the head with our turn-start body as a `VirtualBody` (our body tiles
   open as they vacate), linked portals followed, other dragons (seen this round) and kelp walls: the same search
   settings `explorer::explore_dir` uses today, with `max_dist = HEXPLORE_MAX_PATH` (20).
2. **Tile candidates.** Every tile of `m.window` (each idx once; the head excluded) that the search reaches. Path =
   the search's path to it (tiles, not including the head). End body = `safety::body_after(m, body, path, now)`.
   `crossed_portal` = some step of the path uses a portal edge (`m.edge` 3).
3. **Crossing candidates.** For the head and every reached tile candidate t, and each d with `m.nbr[t*4+d] == -2`
   (an unlinked portal): path = path(t) then that step. End body = `body_after(m, body, path(t), now)` minus its
   tail, plus -2 at the head (enoptl's unknown-exit convention). `crossed_portal` = true.
4. **Vetoes.** A candidate whose first direction d0 is in `portalprobe::probe.wall_dirs`, or for which
   `safety::portal_check(d0)` is true (the probe's avoid_dirs), is dropped.
5. No other filter: no enemy / friendly / room check, no blacklist, no sticky target.

## 2. Score (pearls)

```
score = HEXPLORE_W_NEW      * new      (0.1)
      + HEXPLORE_W_STALE    * stale    (0.03)
      + HEXPLORE_W_FRONTIER * progress (0.25)
      - HEXPLORE_W_SPAWN    * spawn    (1.0)
      - enoptl::value(m, end_body, crossed_portal, now, policy::NORMAL)
```

- **new / stale.** Over the distinct tiles of the 7x7 square (Chebyshev <= 3, torus wrap, no portals) round the
  END head: new = tiles with `last_seen == -1`; stale = tiles with `last_seen >= 0` and
  `now - last_seen > HEXPLORE_STALE_ROUNDS` (50). Crossing candidates (head -2): both 0.
- **progress** = `frontier[head] - frontier[end head]`; negative when moving away. Crossing candidates:
  `frontier[head] - 0`. Either side unreachable (INF), or no source exists: 0.
- **frontier[t]** = steps from t to the nearest never-seen tile (`last_seen == -1`), computed ONCE per turn by a
  multi-source BFS over the same edges the search above follows (unknown-edge rules as today's explorer), with no
  dragon or body walls (they move) and kelp as walls. A tile with an unlinked-portal edge is at most 1 (the crossing
  is unexplored). No radius cap. The implementer verifies on test boards that frontier[t] equals a single-source
  search's distance from t (edges are symmetric; if a case is not, document it and use the reverse edges).
- **spawn** = sum over path steps s = 1..len (tile steps only; a -2 crossing step adds 0) of
  `pathfinding::spawn_penalty(m, tile_s, s, now)` (already models free_steps(L) per turn and the body staying on the
  tile).
- **ENOPTL** = `enoptl::value` (clamped >= 0, user: "keep the clamping"), NORMAL policy.

## 3. Choice

- Highest score wins. Ties: shorter path, then first direction == heading, then lower end tile idx (crossing
  candidates: their from-tile idx, then d).
- **Bound (CPU, exact).** UB = score without the ENOPTL term (ENOPTL >= 0, so score <= UB). Sort candidates by UB
  descending (ties as above), compute ENOPTL in that order, and stop before a candidate whose UB < the best score so
  far. Equal UB is still evaluated. Must give the same choice as scoring every candidate (tested).
- No threshold: a best score below 0 is still taken.

## 4. Move

- dirs = `pathfinding::tiles_to_dirs` of the winner's path (plus the crossing d). Plan =
  `movement::plan_turn(m, body, head, dirs, now, {}, checks::none(), POL)`: stage A legality only (tile seen this
  round, not kelp, not our body, not a dragon, not reserved, inside the bubble, the unlinked portal's blind first
  step), at most `free_steps(L)` steps (no paid steps). Sent with `movement::sprint`.
- An empty plan: that candidate is dropped and the next best is chosen (bounded evaluation continues); none left:
  explore returns false.
- Re-scored from scratch next turn. No per-dragon state.

## 5. Edge cases

- head < 0 or empty body: false, nothing sent.
- No candidate (boxed in, every first step vetoed): false -> probable -> fallback, as today.
- A map under 7 wide/high: `m.window` repeats idxs; each tile counted once (candidates and the discovery square).
- A pearl on the path: `body_after` keeps the tail, so ENOPTL sees the longer body.
- `hp::EXPLORE` false: no explore (as today). `hp::HEXPLORE` false: normal dragons use `explorer::explore_dir`
  exactly as before (A/B switch).

## 6. Logging (DEBUG only)

`HEXPLORE <now> <end tile or -2> <new> <stale> <progress> <spawn> <enoptl> <score> <n candidates> <n enoptl scored>`
once per explore turn (normal_turn prints it). TURN stays `explore`.

## 7. Hyperparameters (hyperparameters.hpp)

`HEXPLORE = true`, `HEXPLORE_W_NEW = 0.1`, `HEXPLORE_W_STALE = 0.03`, `HEXPLORE_STALE_ROUNDS = 50`,
`HEXPLORE_W_FRONTIER = 0.25`, `HEXPLORE_W_SPAWN = 1.0`, `HEXPLORE_MAX_PATH = 20`.

## 8. Tests (tests/pt_heurexplore.cp; run_tests.sh is the gate)

- Each term alone: new/stale counts (incl. wrap and small maps), frontier field (equals single-source distances;
  unlinked portal = 1; no source -> progress 0), spawn sum along a path, ENOPTL subtracted (a trap end loses to an
  open end with equal UB).
- Candidates: occupied tiles excluded, own tail tile enterable once vacated, crossing candidates, wall_dirs and
  avoid_dirs vetoes.
- Tiebreaks (path length, heading, idx).
- Bound: same winner as the full scoring on randomised boards; fewer ENOPTL calls when a high-UB candidate is safe.
- Move: length 4 sends 1 step, length 8 sends 2; an empty plan falls to the next candidate; nothing reachable ->
  false, nothing sent.
- normal_turn: explore reason with HEXPLORE on; old explore with HEXPLORE off. Existing tests that pinned the old
  normal-dragon explore are updated in the same branch.

## 9. Evaluation

- Self-play A/B main vs branch, same seeds, >= 3 repeats per map and colour. Target metrics: fallback-ran share,
  explore share, coverage, deaths within 2 rounds of an explore turn, loops (lab/explore_only/loops.py).
- `lab/cpucheck` sandboxed (64-dragon maps): zero timeouts and hidden restarts.
- Then its own ladder version.

## Delivery

One branch `feat/heuristic-explore` (worktree ../unsw_battlecode-heur-explore). Commits: spec; hyperparameters;
heurexplore module + pt_heurexplore; normal_turn wiring + updated tests; merge into main.

## Out of scope

The queen's explore; moving probable; routes or fallback changes; weight tuning beyond Balanced.
