# Spec: A* guesses through known portals (#13)

Date: 2026-10-04
Status: **shelved, not to be implemented** (user decision, 2026-10-04; see "Outcome" at the end). No code was merged. The portal guess is parked on branch `shelved/astar-portals-13`.
Issue: #13 (botv4: A* does not properly use portals (heuristic ignores them))

## What the user said (verbatim)

> check issue #13

> 1. fix it as written

> Shelve #13

> merge the spec and note that this is to not be implemented

(Option 1 was: "Fix it as written: a branch with the portal-aware h in `astar_toward`, pt_* tests for the edge cases, and the dead `astar()` deleted.")

## Problem

`pathfinding::astar_toward` (only caller: the endgame merge walk, `merge::walk_dir`, last `MERGE_ROUNDS = 75` rounds)
walks along `m.nbr`, so it can go through a known portal. But its distance guess `h` is the plain wrapped grid distance
to the target, which ignores portals. Near a shortcut portal the guess is far too high, so A* expands the straight
route first. With the 200-node cap (`MERGE_WALK_MAX_NODES`) a kelp detour can use up the whole budget before the portal
is tried. The fallback "best partial step" is ranked by the same `h`, so it ignores the portal too.

`pathfinding::astar` has the same limit, but nothing in the bot calls it.

## Behaviour

### New helper: `pathfinding::portal_costs(m, target)`

It runs once per `astar_toward` call. It returns the useful known portal shortcuts toward `target`, as
`std::vector<std::pair<int, int>>` of `(entry tile, cost)`, where `cost` is a lower bound on the steps from the
entry tile to `target` that start by going through that portal.

1. **Collect.** Take every directed slot `s` (0 <= s < 4n) with `m.edge[s] == 3` and `m.nbr[s] >= 0`. That is a known,
   linked portal side. Its entry is `e = s >> 2`, its exit is `x = m.nbr[s]`, and going through it costs 1 step.
   Slots with `nbr == -2` (the other end is unknown) and `nbr == -1` are skipped. A portal pair has 4 such slots,
   one per side of each endpoint.
2. **Chain (fixed point).** Start with `c_s = 1 + torus_dist(x_s, target)`. Then relax
   `c_s = min(c_s, 1 + torus_dist(x_s, e_q) + c_q)` over all pairs until nothing changes (Bellman-Ford: at most k
   rounds, k = number of slots). This handles a route through two or more portals. The issue's single-portal formula
   would overestimate there.
3. **Prune.** Drop every slot with `c_s >= torus_dist(e_s, target)`. Such a portal can never beat walking, for any
   start tile (triangle inequality), and it can't help another portal's chain either. This is the issue's "only portals
   whose exit is nearer the target" filter, made exact.
4. If several kept slots share an entry tile, keep only the smallest cost.

### New helper: `pathfinding::portal_h(m, idx, target, costs)`

`h(idx) = min(torus_dist(idx, target), min over (e, c) in costs of torus_dist(idx, e) + c)`.
With `costs` empty this is exactly `torus_dist`.

### `astar_toward`

- It calls `portal_costs` once, after the existing `start < 0 || target < 0` return and the `w == 0` throw.
- Every heap push uses `portal_h` in place of the inlined torus distance, including the start node's push.
  You may keep the inlined torus distance as the fast path when `costs` is empty.
- The partial-step key is `(f - g, -g)`, already computed from `f`. So it ranks by the new `h` with no further change.
  Check that this is true; don't add a second h computation.
- Nothing else changes: the goal callable, `avoid_first`, can_enter inlining, the node cap, tie order `(f, -g, idx)`, and
  the return values.

### Why A* stays correct

- **Admissible.** Any real path is grid moves (each changes `torus_dist` by at most 1) plus portal hops, each costing 1.
  Its length is at least the `h` of its start.
- **Consistent.** Grid moves change every term of the min by at most 1. A portal hop `e -> x` through slot `s` gives
  `h(e) <= c_s = 1 + h(x)`. This holds whether `s` was kept or pruned, because pruned slots never lower any `h`.
  So the closed set never has to reopen a tile, and the existing "skip closed" logic stays right.

### Delete the dead `astar()`

- Remove `pathfinding::astar` (`pathfinding.cpp`, `pathfinding.hpp`).
- Remove `FOUND` / `UNREACHABLE` / `TOO_COSTLY` too, unless something else uses them (grep first).
- Remove its tests: `pt_pathfinding.cp` `pathfinding__test_astar_*` (not `astar_toward_*`), the `astar(` lines in
  `test_pathfinding.cp`, and the one `astar(` CHECK line in `pt_queen_survival.cp`
  `queen_survival__test_searches_go_round_the_ring`. Keep that test's other checks.

## Edge cases

| Case | Behaviour |
|---|---|
| No portal seen, or only one end of each seen (`nbr == -2`) | `costs` is empty: same answers, bit for bit, as before |
| Known portal that doesn't shorten the trip | Pruned: same answers as before |
| Portal exit is the target | cost 1 from its entry |
| Two portals in a row are the short route | the fixed point gives the chained cost |
| Portal exit tile currently blocked (body, reserved) | `h` ignores occupancy; still a lower bound, A* just doesn't step there |
| A third endpoint seen for one portal id (mapping links only [0] and [1]) | its slots stay `-2`: skipped |
| `start == target`, `start < 0`, `target < 0`, `w == 0` | unchanged (`portal_costs` is not reached before those) |
| The goal is a region (`cheb <= reach`), not the target tile | unchanged: `h` still aims at the target tile, as before |

## Tests (all in this branch)

`pt_pathfinding.cp`, new tests for `portal_costs` / `portal_h`:
- no portals → empty; one end known only → empty
- a useful portal → one entry with the expected cost; a useless one → pruned
- two chained portals → chained cost below either single-portal cost
- `portal_h` equals `torus_dist` with empty costs, and equals the portal term when that is smaller
- consistency check on seeded random boards with portals: for every tile and every `nbr` move,
  `h(a) <= 1 + h(b)`; and `h(a) <= true BFS distance to target` (BFS over `nbr`, no blocking)

New `astar_toward` tests:
- **the #13 case:** a kelp detour that uses up a small `max_nodes` with the old h, while a portal next to the start
  leads 1-2 steps from the target. The first step must head into the portal (and the partial step too, when the cap
  ends the search first).
- port `pathfinding__test_astar_uses_portal_shortcut` to `astar_toward` before deleting it.

`astar_toward_table.inc` (Python v22's answers on random boards, some with linked portals): rows whose answer
changes must be listed in the report, with why the new first step is no worse (on a shortest path, or a better partial
step). Update their expected value and add a header comment line saying which rows changed for #13. Don't regenerate
the table from Python.

## Delivery

One branch `feat/astar-portals`, atomic commits, then one merge into main:
1. spec (this file)
2. `pathfinding: portal_costs and portal_h` + their tests
3. `pathfinding: astar_toward guesses through known portals (#13)` + astar_toward tests + table row updates
4. `pathfinding: delete the unused astar()` + its tests

Gate: `bots/ourbot/run_tests.sh` passes.

## Out of scope

- BFS, routes, explore (they don't use A*).
- The merge walk's goal or node cap.
- Portals we've seen only one end of (probing them is `portalprobe`).

## Outcome (2026-10-04): shelved

`portal_costs` / `portal_h` were built and tested: admissible and consistent on 60 seeded boards. `astar_toward` was
switched to use them. Then it was measured against the old guess, as the first step's true distance to the goal over
(tile, time), using `astar_toward`'s own blocking rules, on ~3,250 random boards with legal portal pairs at cap 200:

| Goal | Better | Worse |
|---|---|---|
| single tile (reach 0) | 50 | 0 |
| `cheb <= 1` | 36 | 4 |
| `cheb <= 2` | 26 | 18 |
| `cheb <= 3` | 14 | 33 |

The merge walk always uses a region goal (reach 3, or 1 when close). The guess aims at the target tile, but A* stops
at the first region tile it pops, so a portal that lands near the target can lose to walking to the region's edge.
The old guess has the same mismatch; the portal term makes it worse. In `astar_toward_table.inc`, 10 of 400 rows
changed answer; 3 of them were worse by 1. All 3 are on mixed-orientation portal pairs, which the table generator
makes but map files don't allow.

The user chose to shelve #13 rather than accept the worse region results or re-spec the guess to aim at the region.
**This spec is not to be implemented.** It is kept as a record of what was tried and measured.

`astar()` was **not** deleted. While this branch was open, feat/probable-pearl (merged 1e43ea2) started calling it
from `probable.cpp`, with a node cap and a single target tile (plus a new `ignore_dragons` flag).

Notes for a future attempt (from `shelved/astar-portals-13`):
- With a single-tile goal the portal guess was never worse (50 better, 0 worse). That is the goal probable.cpp's
  capped `astar()` calls use.
- A guess that aims at the region is the clean fix: `max(0, dx - reach) + max(0, dy - reach)` for walking, and the
  same distance in the portal costs. It changes answers on maps without portals too.
- A third endpoint of one portal id keeps the plain neighbour tile with edge 3 (not `-2` as this spec said). It is
  harmless: that step never beats walking.
- On mixed-orientation pairs, mapping writes a jump onto a slot that isn't marked `edge == 3`, so `portal_costs`
  can't see it.
