# Pearl search cost: known pearls only, within 7 steps

## Problem

Under `unswbc run --sandbox` (judge pricing, 100M points per dragon per turn),
`find_nearest_pearl` floods the whole reachable map whenever no pearl is
near: every tile is tested with `probable_pearl`, most of which can never
hold one. That is ~19M points on 32×32 and ~76M on 64×64, on most turns.
A pearl more than a few steps away is almost never ours anyway: other
dragons get there first, and we re-plan every turn.

## Change

### 1. Map keeps the set of tiles that can hold a pearl

`Map.pearl_tiles: set[int]` (add to `__slots__`), maintained only in
`Map.update`, for every visible tile:

- has a pearl, or `get_pearl_time() >= 0` (a spawn tile) → add;
- otherwise (no pearl and `pearl_time == -1`) → discard.

That is exactly the set of tiles where `probable_pearl` can ever be true
(`pearl[idx]` or `next_spawn[idx] > 0`), so nothing reachable is lost.
Spawn tiles stay in the set while out of view; a pearl dropped on a
non-spawn tile (a dragon died) leaves the set once seen gone.

### 2. `find_nearest_pearl` looks only at those tiles, within `PEARL_RADIUS`

- `PEARL_RADIUS = 7` (steps, not sprinting), constant next to `MAX_CANDIDATES`.
- If `m.pearl_tiles` is empty, return None before any search.
- Otherwise `s.run(goal=is_candidate, max_dist=PEARL_RADIUS)` on the cached
  BFS, with `is_candidate` checking `idx in pearl_tiles` first and only then
  `m.probable_pearl(idx, now + t - 1)`. Walking distance, so a pearl through
  a portal counts by its real step count, not its board distance.
- The search is bounded by at most 113 tiles (a radius-7 diamond) whatever
  the map size. Everything else (candidates, tiers, safety) is unchanged.

No pearl within 7 steps means None, and `main` falls back to `fallback_dir`
as it does today.

## Tests

- `Map.update`: pearl seen → in set; spawn tile (pt ≥ 0) stays while out of
  view; pearl on a pt = −1 tile leaves the set once seen gone.
- A pearl exactly 7 steps away is found; 8 steps away returns None.
- Distance is walking distance: a pearl 3 board tiles away but 9 steps
  round kelp → None.
- Empty `pearl_tiles` → None without reaching any tile (the cached search
  has only the start tile).
- Tests that set `m.pearl[...]` directly must also add the tile to
  `m.pearl_tiles` (a helper in `trapboard.py`); tests with pearls further than
  7 steps get moved in or updated for the new rule.

## Delivery

One branch `perf/pearl-search`, atomic commits (Map set + tests; decisions
change + tests; spec), merged into `main`. Check with `--sandbox -v` that
the median turn drops on `devil`, `Colosseum` and `autarky`.

## Out of scope

Round-0 `Map()` setup (~29M on 32×32, over the whole budget on 64×64), the
per-turn `Map.update` cost (~13M), and safety-search budgets. Measured on
2026-09-26 and to be handled as separate changes.
