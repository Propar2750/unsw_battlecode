# Pearl Search Rework Design

Date: 2026-09-27
Status: design approved in chat, not implemented. One change, "pearl search
rework" (changestodo.md): one branch, merged once.

## Files (all in `bots/ourbot/botv1/`)

| File | Change |
|---|---|
| `hyperparameters.py` | **new**: every tunable number for the planner, in one place |
| `decisions.py` | `find_nearest_pearl` rewritten; `goal_is_safe` replaced by `safe_check` (three results); `fallback_dir` uses `safe_check`; the loop proof, the optimistic search and the per-turn safety budget are removed |
| `tests/test_decisions.py`, `tests/test_safety.py` | updated to the new behaviour; budget, loop-proof and optimistic tests removed |

`pathfinding.py`, `main.py`, `mapping.py`, `movement.py`, `selfbody.py`,
`actions.py` and `helper.py` are not changed. `main.py` already calls
`find_nearest_pearl` then `fallback_dir`, and both keep their signatures and
return values.

Comments starting with `Human:` (the one above `find_nearest_pearl`) must not
be edited or moved.

## Problem

The current pearl search is hard to follow and expensive. It checks up to 4
pearls twice (seen edges only, then unseen edges open), adds a first-step
check, proves safety with a 100-tile room search or a loop proof, and needs a
per-turn tile budget (`SAFETY_BUDGET`, `FALLBACK_RESERVE`) to stay under the
judge's CPU limit. The cost also forced a temporary workaround where a newly
split dragon takes any legal step on its first turn.

## Goal

A pearl search that is easy to read and cheap:

1. Look for pearls near the head only.
2. A pearl is a target if it is reachable and passes the safe check.
3. Take the closest target.

The safe check says whether, after eating, the snake has room to keep moving,
and if not, whether that is certain or only because of unseen tiles.

## Decisions taken

- **Near vicinity = walking distance**, `PEARL_RADIUS` steps (default 5), not
  a square grid. A grid would count a pearl behind kelp as near and a pearl
  through a portal as far.
- **Small room threshold** (`ROOM_TILES`, default 15). A snake that eats into
  a pocket and gets trapped can still get out by splitting, so the check
  doesn't need to prove room for the whole body. Note: this relies on
  split-when-trapped working.
- **No loop proof.** The room threshold and the trail proof are enough.
- **No `MAX_CANDIDATES`.** The radius already bounds the search, and we stop
  at the first pearl that passes.
- **No per-turn safety budget.** Checks are small (at most `ROOM_TILES`
  tiles each), so the budget machinery is removed rather than tuned.
- **Fallback uses the same check** and the same `ROOM_TILES`. This is a
  deliberate change in how fallback behaves (it used 100 tiles). The numbers
  stay in `hyperparameters.py` so a stricter check can come back later.

## `hyperparameters.py`

```python
PEARL_RADIUS = 5   # walking steps (no sprint) we look for pearls within
ROOM_TILES = 15    # tiles a safe check must reach to call it room to keep moving
TRAIL_GAP = 1      # spare steps when following our own trail; absorbs one surprise pearl
```

Modules use `import hyperparameters` and read `hyperparameters.X` at call
time, never `from hyperparameters import X`, so tests (and tuning) can
monkeypatch one place.

Removed constants: `CYCLE_SLACK`, `MAX_CANDIDATES`, `SAFETY_BUDGET`,
`FALLBACK_RESERVE`.

## `safe_check(m, body_tiles, path_tiles, now, eat=True) -> int`

Result codes (module constants in `decisions.py`):

| Code | Meaning |
|---|---|
| `ROOM` | room to keep moving: `ROOM_TILES` tiles reached, or a way back along our own trail |
| `UNKNOWN_NO_PATH` | no room found through seen edges, but the search left out at least one unseen edge |
| `NO_WAY_BACK` | no room found, and every edge the search met was seen: a certain trap |

How it works:

1. `final_body(body_tiles, path_tiles, eat)` gives the body after walking the
   path (unchanged).
2. A `pathfinding.Search` from the final head, with a `VirtualBody` of the
   final body and `known_only=True`. The virtual body is what makes the tail
   free its tiles as the head advances.
3. It stops with `ROOM` at the first of:
   - **trail**: a tile holding final segment k >= 1, reached at step t with
     `(t - 1) - (L' - k) >= TRAIL_GAP`, and segments 0..k-1 all known. This
     is "found the way back to the tail" (unchanged from today);
   - **room**: `ROOM_TILES` tiles reached (start tile not counted).
4. If the search runs out of tiles first: `UNKNOWN_NO_PATH` if
   `search.unseen_skipped`, else `NO_WAY_BACK`.

Internally `_safety` returns `(code, tiles reached)`. `fallback_dir` uses the
count; `safe_check` returns just the code.

Cache: keep the per-turn cache (reset when the Map or round changes), keyed
by the final body only, since there is no longer a known_only flag. The first
step of an unknown pearl and fallback's one-step checks often test the same
body. `clear_cache()` stays, minus the budget counter.

Edge cases: empty `body_tiles` or an unknown final head (< 0) returns
`NO_WAY_BACK`. An empty path checks the current state. A 1-wide dead end
longer than `ROOM_TILES` counts as `ROOM`. That was already a known risk at
100 tiles and is more common at 15; splitting is the way out.

## `find_nearest_pearl(m, head, now, body_tiles)`

Returns `(idx, dist, first_dir)` or `None`, as today.

1. `head < 0`, no `body_tiles`, or empty `m.pearl_tiles`: `None`.
2. BFS from the head (`pathfinding.bfs`), `max_dist=PEARL_RADIUS`. It
   collects every tile in `m.pearl_tiles` with
   `m.probable_pearl(idx, now + t - 1)` at distance t, meaning there's a
   pearl now or one will have spawned by the time we step on it (unchanged
   timing). This gives candidates in closest-first order.
3. For each candidate in order, `safe_check` along its BFS path:
   - `ROOM`: return it immediately (closest safe pearl);
   - `UNKNOWN_NO_PATH`: remember the first one seen, keep going;
   - `NO_WAY_BACK`: skip.
4. No `ROOM` pearl: if an `UNKNOWN_NO_PATH` pearl was remembered, return it
   only if its **first step** gives `ROOM`
   (`safe_check(..., path[:1], eat=len(path) == 1)`). We re-plan every turn,
   so the snake approaches one step at a time and backs off once the next
   step would leave no known room. Only the closest unknown pearl is tried.
5. Otherwise `None` (main uses `fallback_dir`).

A 1-step unknown pearl never passes step 4: its first step is the eat, which
gives the same `UNKNOWN_NO_PATH`. The same holds today.

## `fallback_dir(m, body_tiles, head, now, heading=0) -> int`

Same signature and return value. Direction order is unchanged: heading,
right, left, back, filtered by `movement.can_move`. Steps through a portal
with an unknown exit (`nbr < 0`) are left out of the checks, as today.

1. The first direction whose one step (no eating) gives `ROOM`.
2. Otherwise the first that gives `UNKNOWN_NO_PATH` (the fog may open up).
3. Otherwise (all `NO_WAY_BACK`) the one whose search reached the most tiles.
4. `-1` only if no direction is legal. With no `body_tiles`, the first
   legal direction.

Change from today: no optimistic search (unseen edges treated as open). It is
replaced by the `UNKNOWN_NO_PATH` tier.

## Testing

- `tests/test_safety.py`: one test per result code (open room gives `ROOM`,
  trail back gives `ROOM`, kelp pocket fully seen gives `NO_WAY_BACK`, pocket
  with an unseen edge gives `UNKNOWN_NO_PATH`, other dragons' pocket gives
  `NO_WAY_BACK`). Also: `ROOM` exactly at `ROOM_TILES` via a monkeypatch, the
  cache returns the same answer, and edge cases. Remove the budget, loop-proof
  and optimistic tests.
- `tests/test_decisions.py`: the closest `ROOM` pearl wins over a closer
  `NO_WAY_BACK` pearl; an unknown pearl is taken only when its first step is
  `ROOM`; a pearl at `PEARL_RADIUS` is found and one at +1 is not; the spawn
  timing tests are kept. Fallback: the `ROOM`, then `UNKNOWN`, then most-tiles
  order. Remove the `MAX_CANDIDATES` and budget tests.
- `run_tests.sh` passes.
- Arena: the usual regression run against the previous botv1. Check win rate
  and over-limit turns, since the budget is gone, and confirm there are no
  over-limit turns.

## Out of scope

- Removing the first-turn quick-move workaround for split children
  (changestodo.md). Measure after this lands, then do it as its own change.
- Any change to `pathfinding.py` (its optimistic mode stays, just unused by
  decisions).
- Attack and defense.
