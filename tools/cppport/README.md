# tools/cppport

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++"
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

Tools for the move-for-move C++ port of `bots/ourbot` (spec `bots/ourbot/docs/specs/2026-10-03-cpp-port.md`).

- `gen_setorder.py` writes `lab/cppport/setorder.txt`, the CPython 3.13 iteration order of `{n0,n1,n2,n3} - {-1,-2}` (the oracle for `PySmallIntSet`, spec §6.1).
- `inventory.py` statically (via `ast`) lists the 185 module-level functions and class methods of `bots/ourbot/*.py` (not `helper.py`) and writes `lab/cppport/inventory.tsv` with columns `qualname module line callers callees stage`. `stage` is the port order of spec §8 (0 = policy/config/hyperparameters, 1 = mapping ... 13 = main; `merge.merging` is stage 5, the rest of `merge` is 11). Calls are resolved through `import x`, `from x import Y`, lazy imports, `self.method`, the singletons (`intel.board`, `enemy_length.enemies`, `portalprobe.probe`, `communication.merge_target`) and, best effort, `m.<method>` (Map) and `s.`/`search.<method>` (Search). Unresolved calls are left out. Running it prints module cycles and stage back-edges (callee in a later stage than the caller).
- `test_inventory.py` checks the row count, a few known rows, and that no back-edge exists beyond the allowed cycles.

Resolution limits (best effort): `m`/`mp` parameters resolve to `mapping.Map` and `s`/`search` to `pathfinding.Search` when the method exists on that class; any other parameter name is left unresolved. An `import X as Y` alias that is bound to several modules (main's `planner` = `normal_turn` or `queen_turn`) resolves `Y.f` to every bound module that defines `f`. Calls through other objects, callbacks and `getattr` are not resolved.

## pyval (spec §7.1)

`pyval.py` and `bots/ourbot/cpptests/pyval.hpp` (test-only) are the shared text encoding of Python values used by the golden cases: Python writes it, C++ reads and writes it, and the two must be byte-equal. One value per line, no whitespace outside strings.

- Scalars: `N`, `T`, `F` (bool is checked before int), integers as decimal text (unbounded; `-0` and leading zeros are rejected), floats `f<repr>` (`f0.5`, `finf`, `fnan`), strings `"..."` (only `\\`, `\"`, `\n` are escaped; UTF-8 is literal).
- Containers: `[a,b]`, `(a,b)`, 1-tuple `(a,)`, `{k:v}` in insertion order, `s{a,b}` sorted ascending (by Python value; if elements are not comparable, by encoded text). Empty: `[]`, `()`, `{}`, `s{}`.
- Objects `@Type{f=v,...}`: any `__slots__` (MRO base-first) or `__dict__` object; Enum members encode as `@Direction{value="N"}`. References `&name`. Decoding gives `PyObj(type, fields)` / `Ref(name)`.
- Python: `encode(obj, hook=None)` (if `hook(obj)` returns a str it is used for that node, at any depth), `decode(str)` (raises `ValueError` with the offset).
- C++: `Val::parse` / `Val::str()`; parse then str reproduces the input exactly (sets keep parsed order). Integers are kept as text; `as_int()`, `as_int64()`, `as_u64()` throw `std::runtime_error` on overflow or sign mismatch. Builders: `Val::none/boolean/integer/integer_u64/flt/str_/list/tuple/dict/set/obj/ref` (the caller gives sets in canonical order).
- Edge cases: malformed input (unbalanced brackets, trailing junk, trailing commas other than the 1-tuple, bad escapes, bad numbers) throws in both languages.
- Fixture `fixtures/pyval_samples.txt` has one value per line; both test suites round-trip every line.
- Sets: all-int or all-str sets sort by value; all-tuple sets sort by value only if every pair is comparable; anything else sorts the whole set by encoded text (never hash-order dependent). `decode` raises `ValueError` for sets and dict keys that are unhashable (objects, lists, sets, dicts); state sets hold only ints or int tuples. `encode` raises `TypeError` for types with neither `__slots__` nor `__dict__` (bytes, deque, range, ...). `\r` is escaped like `\n`.
- Hooks the world adds (`world.py`, not pyval itself): bytearray → list of ints (`Map._built`); deque → list (world hook; `Search.queue`, a `std::deque` in C++); range → list (world hook; `Map._build_row(y, range(n))`, a `std::vector<int>` argument in C++).

## world (spec §7.1, Task 7)

`world.py` and `bots/ourbot/cpptests/world.{hpp,cpp}` (test-only) encode the bot's complete mutable cross-call state, the **world**, in pyval, byte-equal in both languages. Golden cases record it before and after each call.

- `encode_world(modules=None)`: `@World{hp={...},config=..,actions=..,communication=..,enemy_length=..,intel=..,pearls=..,portalprobe=..,explorer=..}` then `pathfinding=..,routes=..,safety=..,normal_turn=..,queen_turn=..` (Task 7b). `safety._safety_cache` holds two key shapes in one dict (`(tuple(final),room_tiles,cross_portals)` → `(code,count)`, `("escape",tuple,room_tiles,unseen_counts_as_room,cross_portals)` → bool), interleaved in insertion order; C++ keeps one `PyDict` with a tagged key (`safety::SafetyKey`) and its decoder throws if a value's shape doesn't match its key's tag. `hp` holds every name of `hyperparameters.py` in definition order (`world.HP`, checked against the source by the test). Modules missing from `modules` (default `sys.modules`) are written with their import-time values; nothing is imported.
- `encode_value(obj)`: an argument object (`Map`, `SelfBody`, `Policy`, `VirtualBody`, `Search`, `Route`). `Map._built` (a bytearray) is written as a list of ints; a Policy that `is` `policy.QUEEN`/`NORMAL` is `&QUEEN`/`&NORMAL` (only while it still holds its import-time values, `POLICY_AT_IMPORT`; else `ValueError`), any other inline with its 16 fields. A Map held inside the value (`Search.m`, the caches' `*_m`) is a reference: `&arg<i>` for the first i with `args[i] is` it (`encode_world(args=...)` / `encode_value(obj, args=...)`, args = the recorded call's positional arguments), else `N`; only the encoded value itself is ever a Map written inline. C++ `world::Args` holds the Map pointer at each argument position (nullptr elsewhere): `load_world(v, args)` resolves `&arg<i>` to `args[i]` (throws if missing or nullptr) and `N` to nullptr, so `_cache_m == &m` behaves like `_cache_m is m`. `Route.score` is a float: C++ `world::py_float_repr` reproduces Python's `repr` (checked on `floats.txt`).
- `pearls.claimed` is `&intel.claimed` while it is the same dict, inline otherwise; C++ always aliases it, so its `load_world` throws on an inline one.
- Strictness: a world singleton with attributes other than its declared list, or a hyperparameter missing from `world.HP`, raises `ValueError` in Python; the C++ decoders throw on any wrong type name, field name or order, container kind (list / tuple / set) or scalar kind, and `load_world` assigns nothing unless everything decoded.
- Excluded compile-time constants are listed in `world.py`'s docstring and `world.cpp`'s header.
- `test_world.py` plays one FakeCt turn in main.py's order and writes the fixtures `lab/cppport/fixtures/{world1,world_default,map1,body1,policy1}.txt`; then fills the planning state (bfs, routes.plan) for `{world2,map2,route1,vb1,search1,floats}.txt`. These are what `cpptests/test_world.cpp` loads (run the Python test first).
- `encode_controller(ct)`: `@Controller{id,team,length,unit_count,position,dir,tiles,sonar,echoes,unit_limit}` through the controller's public API only, so a real `helper.Controller` and the tests' `FakeCt` give the same text (the test checks both on one board). Each of the 49 tiles is `(x,y,has_pearl,pearl_time,part,edges)`, part `N` or `(dragon_id,team,dir,is_head)`, edges N, E, S, W `(edge_type,portal_id)`. C++ `decode_controller` builds a real `unswbc::Controller` and throws if `unit_limit` is `N`; outputs (logs, moves, sonar sent) are not part of it. Fixture: `ct1.txt`.

## tracer (spec §7.1, Task 8)

`trace.py` records **golden cases**: one wrapped call of one inventory function = the world before, the arguments, the result, the world and arguments after, and the protocol lines printed. The C++ runner (Task 12) loads BEFORE + ARGS, calls the port, and must reproduce RESULT, AFTER and STDOUT byte for byte.

- **Sources.** `pytest_trace.py` (pytest plugin, the suite's hand-made cases) and `game_trace_main.py` (the `main.py` of the traced copy `lab/cppport/pyref_trace`, Task 9).
  ```
  rm -rf lab/cppport/cases lab/cppport/blobs
  bots/ourbot/run_tests.sh -p tools.cppport.pytest_trace     # same pass count as without the plugin
  ```
  Output goes to `$CPPPORT_OUT` (default `lab/cppport`, git-ignored): `cases/<qualname>.cases`, `cases/SUMMARY.tsv`, `blobs/<sha[:2]>/<sha>.gz`. Case files are appended to, so start from an empty output.
- **Case format** (6 lines):
  ```
  CASE <qualname> <source>            pytest:<nodeid> | game:<map>:<seed>:<pid>:<round> (the rest of the line)
  BEFORE <world-sha1>
  ARGS <args-sha1>
  RESULT <pyval> | !raise <ExceptionClassName>
  AFTER <world-sha1> <args-sha1>
  STDOUT <pyval list of str>
  ```
  A blob is the pyval text, gzipped with mtime 0, named by the sha1 of the text. The world blobs are `world.encode_world(args=ids)`. The args blobs are the 3-tuple `((positional...),{kw:v},[implicit maps...])`, before and after the call; for a method, `self` is positional 0.
- **Identity.** `ids` = the positional args, then the **implicit maps**: the `.m` of each positional, then keyword, `pathfinding.Search` (self included), in order, when that Map is not already in the list. Every Map held in the world or inside an argument is `&arg<i>` (index into `ids`) or `N`. Each top-level positional, keyword and implicit value is inline: a Map is a full `@Map{..}`, a Policy `&QUEEN`/`&NORMAL`/`@Policy{..}`, a Controller (real `helper.Controller` or FakeCt) the canonical `@Controller{..}`, a `range` a list. A constructor's `self` (qualname `*.__init__`) is `@<Type>{}` before the call.
- **World singleton arguments.** A top-level positional or keyword argument that `is` a mutable world entry is the ref `&<module>.<name>`, in the ARGS blob before and after the call (the C++ runner binds it to the loaded global). Candidates come from `world.MODULES` at each call: every entry that is not a scalar, a tuple or a Map, i.e. `intel.board`, `intel.claimed`, `pearls.veto`, `enemy_length.enemies`, `portalprobe.probe`, `communication.merge_target`, `explorer.ally_log`, `safety.friendly_log`, `pathfinding._cache`, the safety caches and `safety._friendly_heads`. The first name in `world.MODULES` order wins, so `pearls.claimed` (the same dict) is `&intel.claimed`. So `self` of every `intel.board.<method>` is `&intel.board`; a test-made `EnemyLengths()` stays inline. Only top-level arguments: a world object nested inside an argument or in RESULT is written inline.
- **What is recorded.** Every wrapped call, nested ones included, while a unit is set, except (first match wins, counted in `SUMMARY.tsv`):
  - `skipped_nondeterministic`: `policy.Policy.__hash__` (its result depends on `PYTHONHASHSEED`; C++'s hash only has to agree with `__eq__`);
  - `skipped_cap`: 20 cases of the function in this unit (`UNIT_CAP`) or 5000 in all (`TOTAL_CAP`), checked before any encoding;
  - `skipped_callable_arg`: a positional or keyword argument is callable (lambda, function, bound method, class);
  - `skipped_patched`: some wrapped location (module function, class method, a re-bound `from X import Y` alias) is no longer our wrapper, or a module's class binding (`pathfinding.Search`) is no longer the class we wrapped: a monkeypatch. The check runs per call, so a whole patched test records nothing;
  - `skipped_test_double`: an argument holds, at any depth, an object of a type C++ can't decode. Allowed: builtin scalars and containers, classes defined in a bot module, helper's enums and `Position`, `helper.Controller` and FakeCt. Anything else (test_communication's `SonarCt`, test_portalprobe's `Body` / `TilesBody`, ...) skips the call, also when it shows up only in the AFTER args;
  - `skipped_encode_error` (+ `first_error`): the world or the args failed to encode (a test rebound `policy.QUEEN`, added an attribute to `intel.board`, ...). An AFTER that fails to encode drops the case and counts here too;
  - `skipped_dedup`: same function, same BEFORE and ARGS shas (per process).
  
  A call raising an `Exception` is recorded as `!raise <name>` and re-raised unchanged. A `BaseException` that is not an `Exception` (pytest.fail, SystemExit) is not recorded. The tracer's own encoding never records (e.g. `Policy._values` called by the world hook), and an error in the tracer never reaches the test.
- **STDOUT.** Each recording redirects `sys.stdout` to a tee that passes everything on to the previous stdout (the engine, or pytest's capture) and keeps the complete lines; tees nest, so an outer recording gets its callees' lines. FakeCt doesn't print: the plugin wraps its `output_log`, `make_move`, `make_moves`, `do_split`, `send_sonar` to hand `trace.capture_line` the line `helper.Controller` would print (`LOG a b`, `MOVE N`, `MOVE NE`, `SPLIT k`, `SONAR N <word>`, the last only for a Direction and a uint64 word, as the helper checks), then call the original.
- **Installation.** `trace.install(bot_root=None, skip_modules=())` imports every bot module by its flat name (gc state restored: `main.py` disables gc on import), wraps the 185 qualnames with `functools.wraps` (`setattr` on the module or class), and re-binds every other bot-module attribute that is an original function to its wrapper. That catches the two `from X import Y` function bindings, `movement.can_enter` (`from pathfinding import can_enter`) and `selfbody.pack_occ` (`from mapping import pack_occ`). The other `from <botmodule> import` lines bind a class (`main`'s `Map`, `SelfBody`: their methods are wrapped on the class) or a constant (`attacking`'s `DIRS`). Test modules are imported after install, so their `from X import f` get wrappers. `uninstall()` puts everything back; `set_unit(str | None)`; `write_summary(path)`.
- **Units.** pytest: `pytest:<nodeid>` from the test's setup (fixtures included) to its teardown; nothing is recorded between tests. Games: `game:<map>:<seed>:<os pid>:<round>` for every `CPPPORT_EVERY`-th turn of the process, set after `helper.update` reads the round. `main.main` is wrapped in pytest but never called there; in games the original `ref_main.main` runs unwrapped, so `main.main` has no cases.
- **Concurrency.** Games append whole cases under `flock` and write blobs through a rename. Caps and dedup are per process, so `TOTAL_CAP` and dedup across processes need a later pass.
- `test_trace.py`: `test_pathfinding.py` traced twice (cases exist, every blob decodes, byte-identical runs), `test_policy.py` + `test_pathfinding.py` under `PYTHONHASHSEED` 1 and 2 (byte-identical), a monkeypatching test records nothing, in-process rule checks, and one game turn through `game_trace_main.py`.

## game cases (spec §7.1, Task 9)

Real engine games played by a traced copy of the reference bot give every function cases from realistic inputs.

```
.venv/bin/python -m tools.cppport.record_games --seeds 1 [--maps FILE...] [--modes mirror v7-a v7-b] [--every 10] [--jobs 2]
.venv/bin/python -m tools.cppport.merge_game_cases          # gameraw -> lab/cppport/cases_game/
```

- **`lab/cppport/pyref_trace`** = `tools/getbot.sh v22` + `game_trace_main.py` as `main.py` (the original is `ref_main.py`) + `debug.flag`. The plain `lab/cppport/pyref` is never touched.
- **Engine.** `unswbc run` unsandboxed, the 10 s turn wall limit lifted inside the runner process (as `lab/cpucheck/instrument.py`), and `bot.KEEP_ENV` extended so the dragons see the `CPPPORT_*` variables (the engine otherwise gives a dragon only a fixed environment). The dragons run with `PYTHONHASHSEED=0`.
- **Matrix.** Maps: every `maps/*.map` plus the `arena/ladder/*.map` whose bytes differ from every `maps/` file (today none: all ten are byte-identical to a `maps/` file, and the same map with the same seed is the same game). Per map and seed: `mirror` (traced vs traced, one game: swapping colours is the same game), `v7-a`, `v7-b` (traced vs botv7 on either colour; botv7 is untraced). At most 2 games at once (`--jobs` is clamped), and a launch waits while less than 6 GB of RAM is available.
- **Sampling** (`trace.sample_turn`): a process records its first two turns (lazy map rows; a split child's first turns, at any round) and every round divisible by `--every` (10). On the other turns the unit is None and the tracer is passive.
- **Unit:** `game:<map stem>:<seed>:<A|B>:<mirror: ourbot, else botv7>:<dragon id>:<round>`. The id is `ct.get_id()`, never the OS pid.
- **Layout.** `gameraw/<map>.s<seed>.<mode>/<dragon id>-<pid>/<qualname>.cases` (one folder per dragon process: no two processes append to one file), blobs in the shared `blobs/` (temp file + `os.replace`), logs in `gamelogs/`. A game that ends normally (a result line, no dragon exit with an error code, no timeout) gets `COMPLETE`; re-running skips complete games and wipes and replays an interrupted one.
- **Merge** (`merge_game_cases.py`): sources in sorted order (game key, process folder name, file order), dedup on (qualname, BEFORE, ARGS) across processes and games (first wins), at most 5000 per function. When more survive, the kept ones are those with the smallest `sha1(qualname\nBEFORE\nARGS)`, in original order, so the sample is spread over all maps. Output `cases_game/<qualname>.cases` and `SUMMARY.tsv` (`recorded`, `dropped_dedup`, `dropped_cap`), byte-identical on a re-run. Games without `COMPLETE` are ignored.
- The pytest cases stay in `lab/cppport/cases/`; the runner reads both trees.
- Tests: `test_merge_game_cases.py` (dedup, cap, determinism, summary, incomplete games), `test_record_games.py` (map selection, matrix, env, resume, failures), and in `test_trace.py` the sampling switch, `set_cases_dir` and the game main.
