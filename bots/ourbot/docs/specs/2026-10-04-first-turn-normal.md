# First turn thinks like a normal turn (issue #9)

> "Alright now i want to make a change to fix #9 the first turn should have the same thought as a normal turn . not any special first turn thought" (user, 2026-10-04, verbatim)

Status: draft, awaiting your go-ahead. Branch: `feat/first-turn-normal`. Baseline: `main` 3c3c238 (the C++ v22, move-for-move identical to tag `v22`).

## 1. Problem
Every new process (a split child, and every dragon on round 0, the queen included) plays its first turn with a special cheap routine instead of the planner. In Python this saved CPU on the turn that also paid for the imports. In C++ that reason is gone: the worst turn costs 16.5M of 100M points.

The routine does three special things:
1. **The map is built partly** (`main.cpp`, `FIRST_TURN_ROWS = 5`): only rows within 5 of the head are linked. Every other tile reads as a wall for that turn.
2. **Normal dragons** (`normal_turn::first_turn`) take the first legal step in the order heading, right, left, back, as long as it is not next to an enemy head and doesn't box in an ally. A step onto a pearl wins. If every legal step is next to an enemy head, the dragon splits off `length-2`. It runs no safety search, no attack, no pearl or route search, and no explore.
3. **The queen** (`queen_turn::first_turn`) takes the same blind step, with no defense, routes or split.

## 2. Change
The first turn runs exactly the code of every later turn.
- `main.cpp`: build the map eagerly (`mapping::Map m(w, h)`), with no lazy band on the first turn.
- `normal_turn` / `queen_turn`: delete `first_turn`, the `_first`/`_rest` flags and `_load_rest` (a no-op in C++).
- Delete code that is now dead: `fallback::first_turn_dir` (already unused), and `hp::FIRST_TURN_ROWS` plus `mapping`'s lazy-row code if nothing else uses them.

No other logic changes. Thresholds, caps and every planner stay as they are.

## 3. Behaviour, including edge cases
On a first turn the bot now goes through the full chain:
- **Normal dragon:** distress, then merge-suicide, portal-yield, attack queen, attack, chase, defend queen, pocket, merge-walk, split, route, pearl, explore, fallback.
- **Queen:** defense, then split (rounds < 75), route, pearl, explore, patrol, idle, fallback.

Things that differ from the old first turn:
- **Memory is still empty.** A new process knows only this turn's 7×7 view plus this turn's sonar. Routes and pearls see only pearls in view; explore picks from a map that is mostly unknown. That is the same information the old blind step had, just used properly.
- **The body is partly unknown.** `selfbody` starts with `[-1] * (length-1) + [head]` and fills in the parts it can see. Tiles out of view stay `-1`. The planners already handle `-1` tiles (the same happens after a `BODY head` mismatch).
- **Splitting on the first turn becomes possible.**
  - The queen can split on round 0 (before, her first split came on round 1 at the earliest).
  - A child can split again on its first turn if `splitting::decide` allows it at its length.
  - **Highlight:** this changes the opening.
- **Attacks and chases on the first turn become possible.** The enemy-length table starts empty, so only enemies whose length is known from this turn's view qualify.
- **The old "every step is next to an enemy head, so split off length-2" rule is gone.** That case now goes to the normal `_fallback` (fallback_dir, then trapped), as on any other turn.
- **The full map is linked from the first turn.** Before, rows outside ±5 read as walls on that turn, which could make a tile look boxed in that wasn't. Now first-turn safety checks see the real board.
- **CPU:** the first turn now costs about what a normal turn costs, plus building the full map once. That is expected to stay far under 100M; it is checked in §4.

## 4. Verification
1. **Tests:** `run_tests.sh` passes. Hand tests for the removed functions are deleted. A new hand test checks that a fresh process's first turn takes the planner path (for example, a pearl two steps away is taken with a real path, where the old first turn stepped blindly).
2. **Golden cases (v22 parity):** cases whose world says `_first = true`, plus those of the deleted functions, are retired (they record the behaviour this change removes). All other cases must still match, so the rest of the bot stays v22-identical.
3. **Same-seed check against the baseline (`lockstep.py`):** the first difference in every game is on some process's first turn.
4. **CPU:** `lab/cpucheck`, sandboxed, on the large maps (help, 64×64): 0 timeouts and 0 hidden restarts, with the first-turn maximum reported.
5. **Effect (the issue's test):**
   - an arena A/B of new against baseline: both colours, at least 3 repeats per map, plain runs;
   - reported: child deaths within 3 rounds of spawning (from `replayview deaths`), win rate, and first-turn `TURN` reason counts.
   - Per your rule, ladder replays are the real judge, and you upload after these changes.

## 5. Open questions (my recommendation first)
1. **The queen too?** Yes: "not any special first turn thought".
2. **Golden cases:** retire only the cases this change affects (§4.2), and keep the rest as a v22 parity suite until more modules change.
