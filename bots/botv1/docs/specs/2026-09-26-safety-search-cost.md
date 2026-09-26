# Safety search cost

## Problem

Profiled 2026-09-26 (5 games with over-limit turns, 2,477 turns, per-phase
timers): in the slowest 2% of turns, `decisions._safety` searches take ~82%
of the turn. A bad turn runs up to ~20 of them (`find_nearest_pearl`: up to
4 known + 4 optimistic + 4 first-step; `fallback_dir`: up to 4 known + 4
optimistic), most of them fail, and a failing search explores everything it
can reach (up to ~2,000 tiles in one turn). Some of those are the same
search run twice: the tier-2 first-step check (`decisions.py:76`) and
`fallback_dir`'s known one-step check (`decisions.py:105`) test the same
state whenever the pearl path is longer than one step.

## Change

### 1. Inline `can_enter` in `Search.run` (no behaviour change)

The per-neighbour `can_enter(...)` call in `Search.run` becomes inline
checks with the same logic, hoisted per search: with `body is None`, read
`self_seq`, `head_seq`, `my_length` once; with a `VirtualBody`, read
`body.seg` and `body.length` once. `occ`/`last_seen` bound as locals.
`can_enter` stays as the public rule (used by `astar`, `movement`) and its
docstring stays the source of truth; `Search.run` gets a comment saying it
inlines it and must be kept in step.

### 2. Cache `_safety` results for the turn (no behaviour change)

The result of `_safety` depends only on the Map, `now`, `known_only` and the
final body. Module-level cache in `decisions.py`, keyed by
`(known_only, tuple(final_body))`, cleared whenever the Map object or `now`
changes (the same pattern as `pathfinding.bfs`). It stores `(safe, count)`.

## Tile budget (pending approval)

A third proof, "reached ROOM_TILES tiles", with an exact rule for unseen
tiles. Added to this spec once approved.

## Zero regression

Parts 1 and 2 must not change a single move: `unswbc run -v --seed N`
(points and timing lines stripped) identical to `main` on every map × seeds
1–2, and sandbox p50/max per game no higher.

## Delivery

One branch `perf/safety-search`, atomic commits (code, then its tests, per
part), merged into `main` once when all approved parts are done.
