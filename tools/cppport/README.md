# tools/cppport

> "delete the golden harness" (user, 2026-10-04, verbatim)
>
> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++"
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

What is left of the tools from the C++ port of `bots/ourbot` (spec `bots/ourbot/docs/specs/2026-10-03-cpp-port.md`). Since the cutover (2026-10-04) `bots/ourbot` is the C++ bot; its tests are `bots/ourbot/tests/pt_*.cp` (the v22 pytest suite, ported) and `test_*.cp` (hand tests), built and run by `bots/ourbot/run_tests.sh`.

On 2026-10-04 the golden-case harness was deleted: the tracer and recorders (`trace.py`, `pytest_trace.py`, `game_trace_main.py`, `record_games.py`, `merge_game_cases.py`), the world/value codec (`world.py`, `pyval.py`), `inventory.py`, `gen_cases_fixture.py`, the open-loop corpus and replay (`record_io.py`, `io_tee_main.py`, `replay.py`), their tests, and on the C++ side the case runner, codec and adapters. They live on in git history (any commit before the deletion, e.g. `dc61292`). The specs, plan and REPORT still describe them as history.

## The Python reference (`pyref.py`)

The Python bot is tag `v22`. The table generators below import it from `lab/cppport/pyref` (git-ignored), set in one place, `pyref.py`. Unpack it first: `tools/getbot.sh v22 lab/cppport/pyref`. Without it they raise `FileNotFoundError` naming that command. `lockstep.py` takes its bots as options and needs nothing from it.

## Reference tables for the hand tests

- `gen_setorder.py` writes `lab/cppport/setorder.txt` (git-ignored, 2,595,840 lines; `tests/build.sh` runs it when the file is missing), the CPython 3.13 iteration order of `{n0,n1,n2,n3} - {-1,-2}` (the oracle for `PySmallIntSet`, spec §6.1).
- `gen_astar_toward_table.py` writes `bots/ourbot/tests/astar_toward_table.inc` (committed): `astar_toward` with the merge-walk goal on seeded random boards, with v22's answers. `test_pathfinding.cp` includes it.
- `gen_search_run_table.py` writes `bots/ourbot/tests/search_run_table.inc` (committed): a hash of every goal/cross call and the final Search state for 3 queries in a row on seeded random boards, from v22. `test_pathfinding.cp` includes it.

Both `.inc` tables are deterministic. Regenerate them only to check against v22 again: `env -u PYTHONPATH .venv/bin/python tools/cppport/gen_astar_toward_table.py > bots/ourbot/tests/astar_toward_table.inc` (same for `gen_search_run_table.py` / `search_run_table.inc`).

## lockstep (spec §7.3, Task 11)

Same seeded game, two bots in the same seat, engine logs diffed. Used later to check that the C++ bot plays exactly like the Python reference in closed loop, and that the native and wasm32 (`--sandbox`) builds agree.

```
.venv/bin/python -m tools.cppport.lockstep --a lab/cppport/pyref --b bots/ourbot --vs lab/cppport/pyref \
    --maps maps/default_small.map --seeds 1 2 [--sandbox-b] [--jobs 1]
```

- **Games.** Per map, seed and colour (bot X as team A, then as team B): `env -u FORCE_COLOR unswbc run -v --no-replay --seed N <map> <X> <VS>` (arguments swapped for team B), once with X = `--a` and once with X = `--b`. `--sandbox-b` adds `--sandbox` to the B runs only. `--vs` is the same opponent folder in both runs.
- **Output.** One line per game: `identical (n lines)`, or `DIFFERENT` with the first differing normalised line, the 5 shared lines before it, and 5 lines from A and from B starting at it (`<end of log>` if one log ends early). A run that exits non-zero or prints no result line is `ERROR` (never "identical"). Last line `identical games: n/N`. Exit code 0 only if all are identical.
- **RAM.** `--jobs` defaults to 1 and is clamped to 2; it is the number of runs of one game played side by side. Each launch waits while `MemAvailable` is below `--min-free-gb` (6).
- **Normalisation** (`lockstep.normalise`; each rule was found by running pyref vs pyref twice with seed 1, then pyref sandboxed once; nothing else differed):
  1. Bot identifiers: the given path, the resolved path and the folder name of the bot under test become `<US>`, of the opponent `<VS>`, whole-word only. Today's engine prints neither (it prints `loaded python vs python`), so this is defensive and changes nothing in current logs.
  2. Progress lines `running round N/500 --  last: 49ms  eta: 24.9s  dragons: 2 vs 2`: `last` and `eta` become `<T>`; the dragon counts stay (they are game state).
  3. Result line `team A wins after 265 rounds (by elimination) (4.9s)`: the wall time becomes `(<T>)`; winner, rounds and reason stay.
  4. `--sandbox` only: `points 62429933 memory 21954560` becomes `points <N> memory <N>` (CPU points and memory are runtime-specific: native vs wasm differ by design), and `team A points per turn: p50 .. (5305 turns)` keeps only the turn count.
  5. `loaded <kind> vs <kind>`: the line becomes `loaded <kinds>` (a C++ bot is not "python"; whether a run was sandboxed is the harness's choice).
  6. `--sandbox-b` only (native vs wasm32), after rules 1-5: lines that only one runtime prints are dropped from both logs: native's `without --sandbox the seed repeats the pearls but not the bots' own random numbers`, and the sandbox's per-turn `round N: bot I (team X) points <N> memory <N>` and `team X points per turn: <N> (n turns)`. Found on the C++ bot (then `bots/ourbot/cpp`) native vs sandboxed (Task 28); with them dropped, the logs matched line for line.
  Bot stdout (MOVE, SONAR, SPLIT, PROTOCOL, LOG lines), deaths, and all round numbers are compared as printed.
- **Edge cases.** Trailing blank lines are ignored. Logs of different length differ at the first line past the shorter one. If the opponent folder shares a folder name with a word in the log (a folder called `main`), that word is rewritten in both logs alike, so it cannot hide a difference but can look odd in a report. Without `--sandbox` the engine says the seed does not fix the bots' own random numbers; pyref does not use them (two runs matched), a bot that does would show up as `DIFFERENT`.
- Tests: `test_lockstep.py` (normaliser snippets, diff report, fake-runner errors, and two real one-seed games on `maps/default_small.map`: pyref vs pyref all identical, pyref vs botv7 differing with a readable first difference). Needs `lab/cppport/pyref` and `lab/opp/botv7` (`tools/getbot.sh`); the real tests skip without them.
