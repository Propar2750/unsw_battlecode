# Spec: pearl veto, so the two pearl finders agree (issue #21)

Date: 2026-10-02
Status: implemented, merged into main 377834a (branch `feat/botv7-pearl-veto`)

## What the user said (verbatim)

> work only in lab rn we are trying to work on the issue 21 and match number 870468

> we are gonna implement option 2. implement it in botv7 and communicate with the other agent that i told u to implement it and commit it .

Issue #21 (verbatim): "https://game.battlecode.au/visualiser?match=870468 Game 5 bot id 2 in starting is just roaming around not exploring anything"

Option 2, as offered: "remember which pearls `find_nearest_pearl` ruled 'no way back' and have the remembered-pearl finder skip them for some number of rounds."

## Problem

Analysis: `lab/issue21/README.md`. On Stripes a pocket of 4 pearls sits behind kelp. `find_nearest_pearl` (pearls within
`PEARL_RADIUS` = 5 steps, safe_check on the whole path) rates them all `NO_WAY_BACK` and never picks one.
`find_remembered_pearl` (seen pearls 6..`MEMORY_PEARL_RADIUS` steps, safe_check on the first step only) skips everything
within 5 steps but takes the same pocket pearls once they're 6 steps away. A len-2 dragon then circles a 2x2 square:
each step moves the pocket across the 5/6 boundary, so the target keeps changing. Seen for ~100 rounds on the ladder
(submission 14780) and still in botv7 locally.

## Behaviour

New per-process state in `pearls.py`: `veto: dict[int, int]`, tile index -> last round the veto holds.

1. **`find_nearest_pearl` records.** Every candidate it runs the full-path safe_check on and gets `NO_WAY_BACK` is
   written as `veto[idx] = now + PEARL_VETO_ROUNDS`. If it's already there, the expiry is overwritten (so it's refreshed
   while the dragon keeps seeing it as `NO_WAY_BACK`). `ROOM` and `UNKNOWN_NO_PATH` verdicts write nothing and remove
   nothing.
2. **`find_remembered_pearl` skips.** A candidate tile with `veto.get(idx, -1) >= now` is not a candidate. The BFS goes on
   to the next pearl as before.
3. **New hyperparameter** `PEARL_VETO_ROUNDS = 20` in `hyperparameters.py`, next to `MEMORY_PEARL_*`. Why 20: walking out
   from distance 5 to `MEMORY_PEARL_RADIUS` (12) takes 7+ turns at 1 step a turn. 20 covers that with room to spare, and
   it's below `MEMORY_PEARL_BUDGET` (25), so a vetoed sighting is close to expiring from memory anyway.

On the issue's square: at (19,7) the pocket pearls are vetoed (rated `NO_WAY_BACK` by the turn before, or by this turn's
own near search, which runs first). So the remembered finder picks the next pearl outside the pocket, e.g. (20,11), and
keeps that target on the following turns instead of flipping back.

## Edge cases

- **Order within a turn:** callers run `find_nearest_pearl` first, then `find_remembered_pearl` only if it returned None
  (`normal_turn`, `queen_turn`). So the veto from this turn's near search already applies to this turn's remembered search.
- **Only candidates actually checked get vetoed.** `find_nearest_pearl` returns at the first `ROOM` candidate, so later
  candidates aren't judged that turn and aren't vetoed. The `UNKNOWN_NO_PATH` fallback's first-step safe_check is not a
  full-path verdict, so it never vetoes.
- **`find_nearest_pearl` itself ignores the veto.** It re-judges every candidate within 5 steps each turn, so if the pocket
  opens up (e.g. a dragon body that blocked the way back leaves), it takes the pearl as soon as it's `ROOM`.
- **Expiry:** a veto only stops `find_remembered_pearl` while `now <= expiry`. Stale entries stay in the dict and are
  never cleaned up. The dict is bounded by the number of pearl tiles on the map, so it doesn't need pruning.
- **Per process:** each dragon is its own process, so each has its own veto (no sharing between allies). A split child
  starts with an empty dict.
- **Queen:** `queen_turn` calls both finders too, so the queen gets the same veto. That's intended: she can hit the same
  oscillation.
- **Pearl gone:** a tile with no pearl is never a remembered candidate (`m.pearl[idx]` is False), so the veto doesn't
  matter there.
- **`routes.plan` and the pocket routes** don't read or write the veto (out of scope).

## Out of scope

- Making `find_remembered_pearl` run the full-path check (option 1, not chosen).
- The queen's own explore/patrol/idle circling seen on Stripes (a different code path).
- Issue #21's second comment (match 876987, first move).

## Tests (new file `tests/test_pearl_veto.py`)

- `find_nearest_pearl` records a `NO_WAY_BACK` candidate in `pearls.veto` with expiry `now + PEARL_VETO_ROUNDS`; a `ROOM`
  pick or an `UNKNOWN_NO_PATH` candidate is not recorded.
- `find_remembered_pearl` skips a vetoed tile at `now == expiry` and takes it at `now == expiry + 1`; with the vetoed
  nearer pearl skipped, it returns the next-nearest remembered pearl.
- The issue's case: a board where the near search rates a pocket `NO_WAY_BACK` and a remembered pearl outside it exists.
  From a tile where the pocket pearl is 6 steps away, the remembered finder returns the outside pearl, not the pocket one.
- `pearls.veto` is cleared between tests (an autouse fixture), since it's module state.

## Delivery

One branch `feat/botv7-pearl-veto` (worktree `../unsw_battlecode-i21`), atomic commits:
1. this spec;
2. `hyperparameters.PEARL_VETO_ROUNDS`;
3. `pearls.py`: `veto`, recording in `find_nearest_pearl`, skipping in `find_remembered_pearl`, docstrings updated (edge
   cases above);
4. tests.

Regression before merging: A/B vs botv7 main on Stripes + the usual map set, and a loop count with
`lab/issue21/loopfind.py`. Merge into main afterwards. `feat/botv7-friendly-check` also edits `pearls.py`; whichever
branch merges second resolves the conflict, keeping both changes.

## Regression results (2026-10-02)

- A/B vs botv7 main **26abe60** (before friendly_check), 17 maps (Stripes + the usual 16) x 2 repeats x both colours:
  veto 33-35 (48.5%, CI 37-60%). Neutral. No errors or timeouts. `lab/issue21/ab/`, `arena/results/20261002-223603-i21-ab.md`.
- Circling (`lab/issue21/loopfind.py`: a non-queen head back on the same tile every 4 rounds for >= 12 rounds), same 68
  games: veto 68 runs / 1290 rounds, main 128 / 2180. The issue's Stripes square (18..19, 7..8) no longer shows up
  for the veto bot.
- The circles that are left on Stripes are `route` + `chase` turns, with no remembered-pearl turns: a different cause,
  not covered here.
- After the merge with friendly_check (691f4e6): 746 tests pass.
