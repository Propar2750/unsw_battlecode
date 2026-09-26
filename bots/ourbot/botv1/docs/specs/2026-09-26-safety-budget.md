# Safety check budget

## Problem

Measured 2026-09-26: judge points ≈ 4.1M fixed + ~400 per Python bytecode
(fit over 11.5k turns, R² 0.998). One dragon in 28 games still goes over
the 100M limit: `stronghold` seed 1, round 282, dragon 2. It is 86 long and
trapped in a ~64-tile pocket, so all 12 of its safety checks fail, and each
failing check explores the whole pocket:

| Round 282 | Points |
|---|---|
| Safety search loop (`Search.run`), 12 searches | 73.4M |
| Building the imagined body (`VirtualBody`), ×12 | 11.2M |
| Loop proof callback | 10.2M |
| Trail/room callback | 6.1M |
| Everything else | 13.4M |
| **Total** | **~114M** |

In the worst 1% of turns overall, safety checks are 29M of a ~44M turn.
A safety-search tile costs ~240 bytecodes, about 0.1M points.

## Changes

Three changes on one branch. The first two change no decision; the third
can, only in turns that would otherwise run very long.

### 1. Reuse a failed known-only check for the optimistic check

The two modes differ only on unseen edges: known-only skips them,
optimistic crosses them. If a known-only search **fails** (runs out of
tiles) without ever skipping an unseen edge, the optimistic search from the
same state would reach exactly the same tiles in the same order, meet the
same loop edges and fail the same way. So its answer is already known.

- `Search` records whether a `known_only` run skipped an unseen edge
  (new slot, e.g. `unseen_skipped`, set only on the skip branch so the hot
  path is unchanged).
- `_safety`: when a known-only search fails with `unseen_skipped` False,
  also store its `(False, count)` under the optimistic key for the same
  final body. The later optimistic check is then a cache hit.
- Only for a failed, complete search (not one cut short by the budget
  below). A passed known-only check isn't copied: the optimistic check is
  only asked when known-only failed.

### 2. Build `VirtualBody` without Python loops

`VirtualBody.__init__` walks the whole body twice in Python (~2,300
bytecodes at length 86, per check). Build the same values with C-level
builtins, which cost a handful of bytecodes whatever the length:

- `seg = dict(zip(tiles, range(L - 1, -1, -1)))`, then `seg.pop(-1, None)`.
  Later entries overwrite earlier ones, and tiles run tail to head, so the
  head-side index wins, as now.
- `known_prefix`: `L` if `-1` isn't in `tiles`, else the number of tiles
  after the last `-1` (found with `index` on the reversed list).

Same `seg`, same `known_prefix`, for every input.

### 3. A per-turn tile budget for safety checks

A turn's safety checks may together visit at most `SAFETY_BUDGET = 600`
tiles (~60–70M points). Everything else in a turn costs ~16M, so a turn
stays under ~90M.

- `decisions` keeps the tiles spent this turn, reset whenever the Map or
  round changes (like the cache).
- `_safety` takes a `limit` (tiles this caller may spend this turn). Its
  search stops once the turn's spending reaches `limit`: the `trail`
  callback returns True and marks the check **cut short**. A cut-short
  check counts as *not safe*, and is **not cached** (a later caller with
  more budget may run it in full). The 100-tile room rule is checked before
  the budget, so a check that reaches 100 tiles still passes.
- If nothing is left when a check starts, it returns `(False, 0)` at once.
- **Reserve for moving on.** `find_nearest_pearl` passes
  `limit = SAFETY_BUDGET - FALLBACK_RESERVE` (`FALLBACK_RESERVE = 200`), and
  `fallback_dir` passes `limit = SAFETY_BUDGET`. So even after the pearl
  checks have used their share, `fallback_dir` still has ~200 tiles to pick
  a direction with room. That matters most in exactly the turns that hit
  the budget: trapped snakes, where picking the roomiest direction keeps
  them alive.
- `fallback_dir` treats a cut-short check like a failed one. Its tile
  count still feeds the "most room" comparison.
- `goal_is_safe` gets the same optional `limit` (default `SAFETY_BUDGET`).

Why this shouldn't lower quality: in the measured games the worst 1% of
turns average ~290 safety tiles. With change 1, a trapped turn like round
282 needs ~380 (4 known-only pearl checks + 2 fallback checks, ~64 tiles
each). The budget should only bind in rare turns, and then it drops the
last pearl checks (treating them as unsafe) before it ever touches
`fallback_dir`'s reserve.

## Verification

- Changes 1 and 2: all 28 games (14 maps × seeds 1–2) identical to `main`
  move for move, with no CPU limit.
- Change 3: count how many turns hit the budget in those 28 games; games
  with no such turn must be identical to `main`. Compare wins, deaths and
  deaths by cause with `main`. With the CPU limit (`--sandbox`): zero
  dragons over the limit, and the worst turn reported.
- Tests:
  - 1: a failed known-only check in a fully seen pocket makes the optimistic
    check a cache hit with the same result. A pocket whose search skipped
    an unseen edge still runs the optimistic search.
  - 2: `VirtualBody` matches the old loops (kept in the test as a
    reference) on random bodies with repeats and `-1`s.
  - 3: a check is cut short at the limit, returns not safe and isn't
    cached; a check at 100 tiles within budget still passes; the spend
    resets on a new round/Map; `fallback_dir` still gets its reserve after
    `find_nearest_pearl` used its share.

## Delivery

One branch `perf/safety-budget`, atomic commits (spec; each change then its
tests), merged into `main` once verified.

## Results (2026-09-26, 14 maps × seeds 1–2 vs starterbot)

- Changes 1 + 2 alone: 28/28 games identical to `main`, move for move.
- All three changes: still 28/28 identical with no CPU limit. The budget
  was hit 13 times in ~11,600 turns (10 checks cut short, 3 checks with
  nothing left); every one was a pearl check that would have failed anyway,
  so no move changed.
- With the CPU limit (`--sandbox`):

| | `main` | This branch |
|---|---|---|
| Dragons over the limit | 1 | **0** |
| Worst turn | 83.3M | 73.1M |
| Games with a turn over 80M | 1 | 0 |
| Average median turn | 19.8M | 19.6M |
| Wins | 26/28 | 26/28 |

- `stronghold` seed 1, dragon 2, round 282: ~114M → 61.7M. It now lives
  to round 337 (hits itself), the same as with no CPU limit.
