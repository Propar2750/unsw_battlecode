# C++ port: where everything moved at the cutover

> "switch-over and kill leftover shells and agents" (user, 2026-10-04, verbatim)

On 2026-10-04 (plan Task 29, branch `feat/cpp-cutover`) the C++ port became the bot. This page maps the old paths to the new ones. The spec, plan, module specs, `DECISIONS.md`, `FOUND.md` and `REPORT.md` were written during the port and still use the old paths. Read them through this table.

## Moves

| During the port | Since the cutover |
|---|---|
| `bots/ourbot/*.py`, Python `bot.toml`, `tests/*.py` (pytest suite) | deleted from HEAD. They live on in tag `v22` (and older tags): `tools/getbot.sh v22 lab/opp/v22` |
| `bots/ourbot/cpp/*.cpp`, `*.hpp`, `helper.hpp` (byte-identical), `bot.toml`, `.gitignore` | `bots/ourbot/` |
| `bots/ourbot/cpptests/*.cpp` (tests, adapters, case runner, world codec) | `bots/ourbot/tests/*.cp` |
| `bots/ourbot/cpptests/{cases,check,pyval,world,world_codec}.hpp` | `bots/ourbot/tests/*.hh` |
| `bots/ourbot/cpptests/*.inc`, `no_cases.txt`, `build.sh`, `run.sh`, `fixtures/` | `bots/ourbot/tests/` (same names) |
| `bots/ourbot/run_tests.sh` ran pytest | builds and runs the C++ tests: `tests/build.sh`, then `tests/run.sh [filter]` |
| Python tools in `tools/cppport/` imported the bot from `bots/ourbot` | they read v22 from `lab/cppport/pyref`, set in one place (`tools/cppport/pyref.py`). Unpack it with `tools/getbot.sh v22 lab/cppport/pyref` |
| `replay.py --bot-src` default `bots/ourbot/cpp` | `bots/ourbot` |

## The naming rule for tests (DECISIONS 26)
Test sources are `.cp` and test headers are `.hh`. Never `.cpp`/`.hpp`/`.cc`/`.cxx`/`.c++`/`.c` anywhere under `bots/ourbot/`. Two reasons:
- `bot.toml`'s include (`*.cpp`, `*.hpp`) matches the file name anywhere under the folder. That decides what is built and uploaded.
- `unswbc run --sandbox` builds every `.c`/`.cc`/`.cpp`/`.cxx`/`.c++` under the folder.

## Behaviour and edge cases
- **Same bot, same moves.** Nothing in a `.cpp`/`.hpp` changed except two comments (`bot.toml`'s header and `config.cpp`'s note on where `debug.flag` is found).
- **debug.flag.** The native build runs from `bots/ourbot/.unswbc-build`, so `config::DEBUG` looks for `debug.flag` in that folder, `bots/ourbot/`, `bots/` and the repo root. During the port it looked in `cpp/.unswbc-build`, `cpp/`, `bots/ourbot/` and `bots/`. So a flag in `bots/ourbot/` still turns LOG lines on, as before. A flag at the repo root now does too, which matches what the Python v22 did from the same build folder. Sandboxed and ladder runs never see a flag.
- **Upload.** `tools/submit.sh` unpacks HEAD's `bots/ourbot` with `getbot.sh` and zips only the include matches plus `bot.toml`. That is 53 files, exactly the former `cpp/` sources: no tests and no docs. Tags made before the cutover (v22 and older) still unpack the Python bot through their `path:` line.
- **Golden-case harness.** 2026-10-04: the golden-case harness was deleted; tests are bots/ourbot/tests/pt_*.cp + test_*.cp (the case runner, world codec, adapters, `fixtures/`, `no_cases.txt`, `retired.txt` and the tracer, recorder and `replay.py` tools in `tools/cppport/`). The rows above that name them are history. What follows is how it stood at the cutover: it was kept working as a frozen "v22 parity" suite. You have not yet decided whether to keep it (REPORT.md, "Things to know" item 3). Its Python side needs `lab/cppport/pyref`. Without it, the tools raise `FileNotFoundError` naming the getbot command, and their pytest files skip.
