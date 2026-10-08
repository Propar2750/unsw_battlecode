# Spec: spawn-blocking tiebreak in the real-body BFS

Date: 2026-10-08
Branch: `feat/spawn-tiebreak`
Related: `ladder_replays/19257-v34/analysis/pearl-blocking/report.md` (we block 10.5% of spawn attempts; "avoid slow
tiles with countdown < length on equal steps" was offered there, not implemented)

## What the user said (verbatim)

> I want to do a change ; i want the bfs to rate weigh the moves differently ; what i want is that we will firstly
> consider one step as the snake using its entire free sprint ; and if in a path it reaches a tile and it will
> consequently block its spawn given its length. that tile would be weight 1.01 instead of 1.
>
> Being clear about what we are simulating we are taking the snake to take free sprint length turns; if it lands on a
> tile which is about to spawn from turn + 1 uptil the turn it will take for the snake to get off given its length that
> tile is taken a bit higher
> A simple example is a lets say u r trying to go to a tile which forward and then left ; there is a pearl spawning in
> the next round or the next round +1 ; you are a 2 length snake ; then if u go forward you would block that pearl from
> spawning so that tile would be weight with 1.01 and the cheapest path would be left and forward.

On scope ("Which searches should use the spawn-blocking tiebreak?") the user chose: "Shared BFS for our own moves
(Recommended)": the real-body bfs() used by explorer, pearls, routes and childtask; attacking's VirtualBody /
known_only searches unchanged. On the design: "go ahead".

## Why a tiebreak and not weights

One extra step costs 1; a blocking tile costs 0.01 extra. A longer path wins only with 100+ more blocking tiles, which
never happens. So weight 1.01 = lexicographic (steps, blocking tiles): BFS layers are unchanged and only the choice
among equal-length paths changes. No Dijkstra, no change to `dist`.

## Behaviour

Applies to a `Search` with `body == nullptr` and `known_only == false` (call it *weighted*). Every other Search behaves
exactly as before.

Penalty `p(tile, s)` for a tile first entered at step `s` (s >= 1), with `L = m.my_length`, `k = free_steps(L)`,
`ns = m.next_spawn[tile]`:

```
p = 1  if  now < ns  and  now + ceil(s/k) <= ns <= now + floor((s+L-1)/k)
p = 0  otherwise
```

Reason: step s is reached in turn ceil(s/k) (turn j ends round now+j-1); the tile is under the body at the end of turns
j with s <= k*j <= s+L-1; a pearl spawns before the round's first turn, so a spawn at round now+j is blocked by the
body at the end of turn j.

Examples: L=2 (k=1), s=1 → spawns now+1..now+2 blocked; s=2 → now+2..now+3. L=9 (k=3), s=2 → now+1..now+3; s=4 →
now+2..now+4.

`pen[tile]` = blocking tiles on the chosen path to tile (start tile 0). Rules:

1. A newly reached tile at step t from `cur`: `pen = pen[cur] + p(tile, t)`.
2. An already reached tile with `dist == t` (same layer, not yet expanded) reached again from `cur`: switch `parent`,
   `first`, `pen` to the new route iff `pen[cur] + p(tile, t)` is strictly lower. Ties keep the earlier (N/E/S/W BFS
   order) route. `cross` is still called as before.
3. When a goal is found mid-layer, `run()` finishes expanding the rest of that layer (the queue entries with
   `dist == t-1`) before returning, so the found tile's parent is the cheapest. Goal checks for tiles discovered in
   that remainder are skipped (`found >= 0` already), and they enter `order` / `queue` in the order the old code would
   have used on resume, so later queries see the same `order`.
4. `_expand_start`: step-1 tiles get `pen = p(tile, 1)`; one parent each, no choice. `avoid_first` searches (pearls,
   routes:54) are weighted (real body, not known_only).

## Edge cases

- `ns <= 0` (unknown / 0), `ns == -1` (never), `ns <= now` (spawned or stale): p = 0.
- Symmetry-copied timers are used as is.
- A tile with a lying pearl is still penalised if its timer is in the window (we eat it, then sit on the re-fire).
- `L` is the turn-start length; growth from pearls eaten along the path is ignored.
- The goal tile: every shortest path reaches it at the same s, so its own penalty never decides between paths.
- `dist`, the reached set, `order`, `found` (which tile), `unseen_skipped` are unchanged versus the old code; only
  `parent`, `first` (and so `path()` / `path_tiles()`) can differ.
- Cached Searches resume at a layer boundary (max_dist break or a finished layer after found), so relaxation is never
  cut mid-layer.
- Not weighted: VirtualBody searches (attacking.cpp:33, attacking.cpp:209, routes.cpp:151), known_only searches,
  `astar`, `astar_toward`. Weighted although in attacking: `chase_path` (attacking.cpp:286) uses the real-body cached
  bfs(), so the chase path gets the tiebreak too.
- Cross gap: on a cached weighted Search, a later run's `cross` is never asked about edges out of a layer remainder
  finished after a find (an unweighted run would ask on resume). No bot caller passes a cross to a weighted Search.
- `order` / `queue` right after a mid-layer find already hold the rest of that layer (the sequence later queries see is
  unchanged). This re-baselined 53 of 300 rows of tests/search_run_table.inc; tools/cppport/gen_search_run_table.py
  (the Python port's reference) no longer reproduces those rows.

## Result (2026-10-08, ladder re-run bench, v45 vs v46)

On ladder re-plays (52 v45 vs 54 v46 games against the same top-12 opponents, verified rounds only), the share of
spawn attempts we block didn't measurably change: slow-tile blocks per 1000 of our segment-rounds 3.08 → 2.98
(95% CI −1.84..+1.78), slow-tile blocks per attempt 12.1% → 11.7%, all tiles 9.7% → 10.3%. Confounded with the
enemy-boxes and friendly-shared-exit reverts. The tiebreak can't act on the target tile, on fallback moves (20% of our
blocks), on dragons born on the tile by a split (~20% of slow-tile blocks), or on tiles we have no timer for, and how
often it fired is unknown (no BFS logging). Report: `lab/ladder_review/spawntie/report.md` (copy in
`ladder_replays/20570-v46/analysis/spawn-tiebreak/`).
