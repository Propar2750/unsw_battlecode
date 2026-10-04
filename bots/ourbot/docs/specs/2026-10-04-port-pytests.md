# Port the v22 pytest suite to C++ unit tests

> "1. we should stop doing the full golden-case_check but have tests similar to pytests dont u think ? like golden case isnt the aim" (user, 2026-10-04, verbatim)
>
> "Yeah port the 805 pytest tests , to c++ unit tests but im doing a lot of changes right now in 6-7 more claude agents so communicate that the changes are appropriatelly communicated. use a swarm of subagents to get it ported really fast." (user, 2026-10-04, verbatim)

Branch: `feat/port-pytests`, based on `feat/first-turn-normal` (issue #9). Python source: tag `v22`, unpacked at `lab/cppport/pyref/` (bot) and `lab/cppport/pyref/tests/` (the 40 test files, `conftest.py`, `trapboard.py`).

## 1. Goal
The C++ bot gets a real behavioural unit-test suite: every v22 pytest test becomes a C++ test that asserts the same behaviour on the same board. Then the v22 golden-case harness can be retired (a separate step, which you confirm).

## 2. Rules
1. **One C++ test per Python test.**
   - The name is `<pyfile stem>__<python test name>`, e.g. `TEST(safety__test_enemy_check_flags_longer)`.
   - The same board, the same calls and the same assertions. Every `assert` becomes a `CHECK`/`CHECK_EQ`.
   - A parametrized test becomes one C++ test that loops over the parameter list.
2. **Files.**
   - Python `tests/test_<x>.py` becomes `bots/ourbot/tests/pt_<x>.cp`.
   - Shared scaffolding is `tests/pt_fake.hh` (conftest: FakeCt, board helpers, the autouse resets) and `tests/pt_trapboard.hh` (trapboard.py).
   - Only `.cp`/`.hh`: never `.cpp`/`.cc`/`.hpp` under tests/ (unswbc would build them into the bot).
   - Existing `test_*.cp` files and bot sources are not edited.
3. **Assertions are about behaviour, not Python.** Python-only mechanics have no C++ counterpart and are listed as not ported, with the reason:
   - imports, gc, monkeypatching module objects, `sys.modules`;
   - `test_lazy_imports.py`;
   - the lazy map (`test_mapping_lazy.py`), which is being deleted on `chore/remove-lazy-map`.
   
   A monkeypatched *bot function* (as opposed to a module object) is ported by setting up the board so the real function returns what the patch returned. If that's impossible, the test is listed as not ported, with the reason.
4. **Behaviour changed since v22 is not pinned to v22.**
   - Issue #9: tests of `first_turn`, `_first`, `_load_rest`, `FIRST_TURN_ROWS` or `first_turn_dir` are rewritten to the new rule (the first turn runs the normal chain) or dropped, with the reason.
   - Issue #26 (another session, `fix/enemy-check-current-length`) changes `safety::enemy_check`/`enemy_check_pre` to compare `m.my_length` with the enemy length and deletes `_seen_length`. Tests that pin the old "segments seen in the enemy's window" rule are still ported against the current code, and each gets the comment `// #26: changes when fix/enemy-check-current-length merges`.
5. **A test that fails in C++ is a finding, not something to fix by editing the test.** Check the Python on the same input (run pytest on `lab/cppport/pyref/tests` with the v22 bot). If Python passes and C++ fails, it's a port bug: report it, leave the test in, and mark it `// PORT-BUG: <one line>` so the suite shows it. Don't edit bot code.
6. **Not ported** tests are listed in `bots/ourbot/docs/specs/port-pytests/NOT_PORTED.md` with file, test and reason.

## 3. Done when
- Each Python test is either a C++ test or a line in NOT_PORTED.md. The total accounts for all 805.
- `bots/ourbot/run_tests.sh` passes, apart from the tests marked PORT-BUG, which are listed.
- One review of the whole port: the scaffolding against conftest, plus a sample of tests per file checked against their Python.
