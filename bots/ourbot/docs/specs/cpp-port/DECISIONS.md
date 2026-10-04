# C++ port: decisions log

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++" (user, 2026-10-03, verbatim)
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)" (user, 2026-10-03, verbatim)
>
> "ok go ahead, parallelize modules where you can , and go ahead with autoconfirm and just write them down somewhere and ill read them all in the end. whatever behavior decisions u took," (user, 2026-10-03, verbatim)

Every decision Claude took on your behalf during the port, in order. **B** = it touches bot behaviour or what "identical" means. **P** = process or tooling only. Each entry gives what was decided, why, and what it costs if it's wrong.

## Your decisions (2026-10-03)
- Reference = tag `v22`; the Python is frozen during the port.
- Folder `bots/ourbot/cpp/`, moving to `bots/ourbot/` at the end.
- Subagents do the implementing.
- Reviews once per level, not per task, plus a full check at the end.
- No stops at checkpoints; every decision is written here.

## Decisions so far

### Behaviour (B)
1. **B: Identical means byte-identical stdout per turn**, LOG lines included (DEBUG on and off), and crashes too (a Python crash path must also end the C++ process). Why: the strongest definition the engine can see. Cost: porting the debug-print formats exactly (done via `pyfmt.hpp`).
2. **B: The first-turn lazy map rows are kept** (`FIRST_TURN_ROWS`): on a process's first turn, rows far from the head read as kelp. Why: this changes first-turn decisions, so dropping it would break move-for-move identity. Cost: a Python CPU hack lives on in C++ until a later change removes it.
3. **B: CPU caps are kept** at their values, with the same counting order (ROUTE_CHECKS, DEFENSE_ROOM_CHECKS, SPRINT_MAX_CHECKS, …). Why: identity. Raising them is a later change.
4. **B: Python oddities are copied, not fixed** (the shadowed loop variable in `selfbody`, stale per-turn cache hits, unused functions). Anything found goes in `FOUND.md`.
5. **B: `attacking.chase_path`'s tie-break reproduces CPython's set iteration order** (`PySmallIntSet`). It was checked exhaustively against CPython 3.13 on 2.6M inputs with 0 mismatches. Why: distance ties there are resolved by hash-table order, and no ordinary C++ container reproduces it.
6. **B: The DEBUG switch is read from `debug.flag`** in the process's working directory or up to 3 parents. That is the same rule as Python, measured: natively the cwd is `bots/ourbot/cpp/.unswbc-build`, so `bots/ourbot/cpp/debug.flag` turns it on; in the sandbox the cwd is `/`, so the judge never finds it.
7. **B: Our own head's facing comes from the protocol's DIR line**, as in Python's real path (`mapping.py:603`). The C++ engine helper stores the body line's facing instead, so the C++ mapping port reads the head's direction the way Python does. In real games the two are always equal.
8. **B: `Policy.__hash__`** in C++ only has to agree with equality. Python's value is randomised per process (it hashes a string), and the bot never iterates a set or dict keyed by Policy, so behaviour can't depend on it.

### Tooling / process (P)
9. **P:** The plan was missing a C++ golden-case runner, so it was added as Task 12, and the plan's later tasks were renumbered.
10. **P:** Work happens in the main checkout on branch `feat/cpp-port`. Tasks that are independent run in parallel git worktrees and get merged back.
11. **P:** C++ tests live in `bots/ourbot/cpptests/`, not in `cpp/`. bot.toml includes match file names anywhere under the bot folder, so a test's `main()` would otherwise be built into the bot.
12. **P: World state encoding (pyval).**
    - Every Python dict that is part of state is an insertion-ordered dict in C++, even lookup-only ones.
    - `safety._safety_cache` stays one ordered dict with a tagged key (the spec text said "two maps"; that can't reproduce Python's order).
    - Sets are written sorted.
    - Big ints are kept as text.
    - `deque` and `range` are written as lists.
13. **P: Golden cases.**
    - They record the world before and after the call, the arguments before and after, the result, and every printed line in order.
    - Map references inside caches are recorded as "the i-th argument", or as nothing when they are stale.
    - Arguments that are a module singleton (`intel.board`, …) are recorded as references to it.
    - Calls are skipped when they come from tests that monkeypatch a bot function, from calls with callable arguments, from test-only stand-in objects, and for `Policy.__hash__`. Every skip is counted, never silent.
14. **P: Golden-case runner.** A missing or corrupt case blob is a hard error. A function with cases and zero matches fails. The port gates run in strict mode, where any dropped case or missing adapter also fails.
15. **P: Game-case sampling.** Each dragon's first two turns and every 10th round are recorded, mirror and vs botv7, on every official and ladder map. If the full matrix would take over 3 h, only seed 1 is used.
16. **P: Review cadence** (your instruction): one review per level and a full check at the end; no per-task reviews from Task 9 on.

## Decisions taken from here on
(Appended as the port proceeds.)
17. **B: Boards narrower or shorter than 7 tiles crash the C++ bot but not the Python one.** On such a board the 7×7 window contains the same tile twice. The unchanged C++ engine helper (`helper.hpp`, kept byte-identical by rule) throws "duplicate tile position" there; Python's helper doesn't. No official or ladder map is smaller than 11×11, so this can't happen in practice. The `enemy_length.update` golden case recorded on a narrow test board uses a stand-in controller in its adapter. Cost if wrong: only if the organisers add a map under 7 wide or tall.
18. **B: Some C++ indexing is unchecked where Python would raise IndexError** (in `mapping`), because no bot caller can pass a bad index. Spec §5 prefers `py_at`, which keeps a Python crash a crash. Cost if wrong: a C++ crash or garbage value where Python would have crashed. Both kill the turn, but differently. The final replay and lockstep checks would show it.
19. **P: `FOUND.md`** (same folder) lists Python oddities found while porting, all copied unchanged into C++:
    - `_link_portal_pair` uses the first endpoint's side for both ends;
    - a third endpoint for one portal id leaves its own edge open;
    - eager `Map(0, h)` raises.
    
    Fixing them is a later, separate change.
20. **B: `Map.occ` holds `int`.** `pack_occ` is computed in `int64` and narrowed on store. That differs from Python only for dragon ids >= 2^26, which never occur because ids are sequential.
21. **P: A Search case with a cached twin runs both ways** (`cached_twin`, `cpptests/adapters_pathfinding.cpp`). When a fresh Search encodes identically to the cached Search on the same key, the recorded case can't say which object Python ran (a fresh one from `bfs` with `avoid_first` leaves the cache untouched). The runner therefore runs `Search.run` / `Search.dist_to` cases of that kind twice, as the cached object and as a separate fresh copy, each from a clean reload of BEFORE, and the case passes if either interpretation fully matches. Cost: a case could pass on the wrong interpretation. The replay corpus would still catch a real divergence.
22. **P: Game-case recording was cut short.** Traced games took 8-20 minutes each, and the full matrix would have needed about 10 more hours. So:
    - 26 seed-1 games were recorded: mirror plus both botv7 colours on 5 maps, mirror only on 9 more, including portals and dilemma.
    - The remaining big maps (queen_of_spades, maze, stronghold, trauma, islands, slithery_fight, schooltime, help, unsw) have no game cases.
    - On big maps the sampling was thinned by map area: on 64×64, only queens and every 16th dragon are recorded.
    
    This gives 420,045 game cases across 151 functions. Why: the replay corpus (Task 10) checks every turn of every process on every map, so game cases only need to sample realistic inputs. Cost: a bug that only shows on the unrecorded maps is caught later, at replay, instead of at the function gate.
23. **P: Port order and parallelism.** Modules were ported in parallel worktrees whenever their callees were already merged: 7 waves.
    - The per-function golden-case gate ran on the test-suite cases first. The game cases were replayed in one sweep after all modules were in.
    - Level reviews (perception; decision engines; planners) ran once, read-only. The engines review also fuzzed pathfinding/safety/movement on 1,820 random boards (439,730/439,738 cases matched; the 8 misses were a case-runner ambiguity, since fixed).
    - Their findings went out in one fix wave: 7 fixes, none reachable in real games, made for exactness.
24. **B, important for ladder comparisons: on the judge, the C++ bot does NOT behave like v22 did on heavy maps.**
    - Identity holds against unsandboxed Python, which is what "identical" means (spec §2.4).
    - On the judge, Python v22 was silently restarted whenever a turn went over 100M points. Locally, sandboxed on help.map, that was 208 restarts in one game, and a restarted dragon loses all its memory. The C++ never gets restarted: worst turn 16.5M points, median 4.4-5.5M (Python's median was 17-27.5M).
    - So on CPU-heavy maps (help, 64×64 maps), the C++ plays the way the Python *meant* to play, and results can differ from v22's ladder games there. One sandboxed help.map game ended with a different winner depending on colour order.
    - This is expected, and it is the point of the port. Compare ladder results with that in mind.
25. **P: Map name in the plan.** The plan's `maps/around_unsw.map` doesn't exist, so the checks used `maps/unsw.map` and australia instead.
26. **P: After the cutover the C++ tests are named `.cp` (sources) and `.hh` (headers), in `bots/ourbot/tests/`.** (2026-10-04, on "switch-over and kill leftover shells and agents", user, verbatim.)
    - Why: unswbc picks the bot's files in two ways, and neither may see the tests.
      - `bot.toml`'s `include = [ "*.cpp", "*.hpp" ]` matches the file **name** anywhere under `bots/ourbot/`, with no exclude. It decides what is built natively and what `unswbc submit` zips. A test named `*.cpp`/`*.hpp` would be built into the bot and uploaded.
      - `unswbc run --sandbox` on a folder ignores `include`. Like the judge's own `ListFiles`, it builds every `.c`, `.cc`, `.cpp`, `.cxx`, `.c++` under the folder, dot-folders apart. `.cc` was the first choice and it broke `--sandbox`: the build stopped at `tests/cases.cc: 'zlib.h' file not found`.
      - `.cp` is matched by neither, and g++ reads it as C++ by its extension, so `tests/build.sh` needs no `-x c++`. `.hh` headers are never compiled, and `include` does not match them.
    - The `.inc` tables and `fixtures/` keep their names: neither rule matches them.
    - The ladder upload is the zip of `include` matches plus `bot.toml`, so it holds only the bot (checked: 53 files, exactly the former `cpp/` sources).
    - Cost if wrong: a new test file named `*.cpp`/`*.hpp` gets built into the bot and shipped. A new `*.cc` breaks local `--sandbox` runs. Some editors may not highlight `.cp` as C++ without a file association.
