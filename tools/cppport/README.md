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

## C++ case runner (spec §7.1, Task 12)

`bots/ourbot/cpptests/cases.{hpp,cpp}` (test-only) replay the golden cases against the C++ port: the gate for every ported function.

```
bots/ourbot/cpptests/build.sh
lab/cppport/bin/tests --case mapping.pack_occ --strict    # exactly one function (the per-function gate)
lab/cppport/bin/tests --cases mapping. --strict           # a qualname prefix (the module gate); --cases "" = all
lab/cppport/bin/tests --list                              # registered qualnames and their case counts
  [--cases-root DIR]...   default lab/cppport/cases and lab/cppport/cases_game (a missing root is noted)
  [--blobs DIR]...        default lab/cppport/blobs (searched in order)
  [--strict]              a dropped case, or a selected case file without an adapter, fails the run
```

**Cached twin (both interpretations).** The tracer writes a Search argument inline even when it is the cached Search in `pathfinding._cache`, so for `pathfinding.Search.run` / `Search.dist_to` the adapter can't tell whether Python ran the cached object or a fresh one that encodes the same (e.g. `bfs` with `avoid_first`, which leaves the cache untouched). Rule: when `cached_twin` finds a twin it calls `ctx.note_twin()`, and the runner runs the case twice, each in a new `CaseCtx` from a clean reload of BEFORE: first as the cached object (`ctx.fresh_twin()` false), then as a separate fresh copy (`fresh_twin()` true, the adapter treats the twin as absent). The case passes if either run fully matches (result, AFTER world, AFTER args, stdout); otherwise the first run's mismatch is reported. Cost: a case could pass on the wrong interpretation, but the replay corpus still catches a real divergence (DECISIONS.md #21). Test: `cases_twin_case_passes_when_the_fresh_interpretation_matches` in `cpptests/test_cases.cpp`.

The default paths are relative to the repo root, so run from the repo root; from another checkout (a worktree), pass absolute `--cases-root` / `--blobs`. The runner only reads them. `tests` with no `--` argument is still the unit-test runner (`run.sh`).

- **Adapters.** `REGISTER("module.function", [](cases::CaseCtx& c) -> Val { ... })` in `cpptests/adapters_<module>.cpp`: decode the arguments from `c`, call the port, return the result as a `Val` (`c.enc(x)` or a `Val` builder). A qualname registered twice aborts at start-up. The first module adapters are in `adapters_mapping.cpp` (Task 13; it replaced the Task 12 smoke adapter).
- **CaseCtx.** `arg<T>(i)` / `kw<T>(name)` give the argument as `T&`, decoded on first request with `cases::ArgCodec<T>` (the world codec: Map, SelfBody, Search, VirtualBody, Route, Intel, Probe, EnemyLengths, MergeTarget, inline Policy, `unswbc::Controller`, and every plain `Codec<T>` type: int, bool, str, double, vector = list, tuple, optional, `set<int>`, `PyDict`, ...), and kept, so it is re-encoded with the same codec after the call. `int_arg` / `bool_arg` (by value), `pol_arg` / `pol_kw` (`&QUEEN` / `&NORMAL` are `policy::QUEEN` / `NORMAL` themselves), `has_kw`, `n_args` (check them for a Python default), `init_self(obj)` for a constructor (positional 0 recorded as `@Type{}`; a Map installed there is identity slot 0), `enc(x)` (a result, with this call's Map identity).
- **Identity.** Every top-level `@Map{..}` (positional, and every implicit map) is decoded before the world loads; `&arg<i>` in the world or inside an argument (`Search.m`) resolves to that object (positional args, then implicit maps). A top-level `&<module>.<name>` (`&intel.board`, `&portalprobe.probe`, `&enemy_length.enemies`, `&communication.merge_target`, `&intel.claimed`, `&pearls.veto`, the logs, caches and `safety._friendly_heads`) binds to the C++ global itself, after the BEFORE world is loaded, and is written back as the same reference.
- **One case.** Read the four blobs (zlib); decode the ARGS 3-tuple and its Maps; null `unswbc::ct` / `unswbc::game` and reset helper's `parse_util` storage (nothing in a case sets them, so an earlier case's pointer must not leak in; an adapter that needs them sets them), and reset `std::cout`'s format state; `load_world(BEFORE, identity)` (this resets every world global) and require it to re-encode to the same text; redirect `std::cout` into a buffer; call the adapter; compare RESULT, `encode_world(identity)` with the AFTER world, the re-encoded ARGS 3-tuple with the AFTER args (a requested argument from its object, any other from its recorded text), and the captured text as the tracer's tee keeps it (complete lines, then a final partial line) with STDOUT.
- **Outcomes.**
  - *match*: all four equal. If Python raised (`!raise X`), the adapter must throw (any C++ exception), and the AFTER world, args and STDOUT must still be equal: the state at the throw is compared too.
  - *mismatch*: anything differs; C++ threw where Python returned (`c++ !raise (<what()>)`); or `cases::AdapterError` (an adapter misusing CaseCtx: an index or keyword that isn't there, one argument requested as two types, a `&QUEEN` asked for as `arg<Policy>`). An AdapterError is a mismatch even where Python raised; so is a result `c.enc(x)` can't encode. A C++ world or args the encoders refuse after the call is a mismatch shown as `<the C++ world does not encode: ...>`, not a crash.
  - *dropped*: the C++ codecs can't represent the case: a BEFORE world that doesn't load or round-trip, an argument that doesn't decode as the requested type, doesn't round-trip, or whose re-encode throws, an unknown `&<module>.<name>`, or (checked only when the case would mismatch) an AFTER world or AFTER argument that doesn't decode. `cases::CaseDrop` and `AdapterError` derive from no std exception, so a port's `catch (const std::exception&)` never swallows them.
  - *error* (hard): a blob that is missing, can't be read, is not gzip, fails to decompress (truncated, bad CRC) or doesn't parse as pyval: the gate is misconfigured, not the port. The function prints `<qualname>: case error: <source>: <reason>`, stops there, and the run fails.
- **Output.** One line per function: `<qualname>: <matched>/<total> match, <dropped> dropped (<pytest>/<game>)`, where the last pair is the cases from pytest and from games (`game:` sources). Then, for the **first** mismatch: the source, the ARGS, both RESULTs, the first differing world path (`hp.PEARL_RADIUS`, `intel.board.claim`, `pathfinding._cache[(3,0,T)].found`: object fields and str keys as `.name`, other keys and indexes as `[..]`) with both values, the first differing AFTER args path (`args[0].my_length`, `kw.pol`, `implicit[0]...`), and both STDOUT lists. Values over 300 characters show a 300-character window around the first difference. Then `first drop: <source>: <reason>` if any case dropped. A case file without an adapter prints `<qualname>: no adapter registered yet (<n> cases)` (it is parsed, so a malformed file still fails). The last line totals functions, matches, mismatches, drops and functions with hard errors.
- **Exit code** 1 on: any mismatch; a selected function with cases and **no** match (also without `--strict`: e.g. everything dropped; printed `FAIL: no case matched`); any hard error; a registered function with zero cases that isn't in `cpptests/no_cases.txt` (`<qualname> <reason>` per line; a line without a reason is an error); an unreadable case file or no_cases.txt; a selection that matches no registered function and no case file; with `--strict`, any drop or a selected case file that has cases but no adapter. Otherwise 0. The world is put back as it was after the run.
- **Blobs** are read with zlib (`gzopen` / `gzread`; `build.sh` links `-lz`).
- **Test fixture.** `tools/cppport/gen_cases_fixture.py` writes `bots/ourbot/cpptests/fixtures/cases/` (committed; deterministic) from the real `world.encode_world()`: `cpptests.echo` (a match, a wrong AFTER `hp.PEARL_RADIUS`, a Python raise), `cpptests.board_ref` (`&intel.board`), `cpptests.map_ref` / `cpptests.search_ref` (`&arg0` and an implicit map, a keyword), `cpptests.drop` (a match and an inline `pearls.claimed`, dropped), `cpptests.drop_all` (only the drop), `cpptests.no_adapter`, `cpptests.untouched` (an unread list argument Python changed), `cpptests.raise_after` (a raise with a changed AFTER world), `cpptests.inline_enemies` (a fresh `EnemyLengths`, separate from the global). `cpptests/test_cases.cpp` runs them with test-only adapters in a local registry, so `--cases` never sees them.
- **Edge cases.** A keyword Map is not in the identity list (the tracer's rule), so a world `&arg<i>` can't point at it. A port that writes with `printf` instead of `std::cout` is not captured. A port that catches `...` would swallow a CaseDrop thrown while it decodes; adapters decode before calling the port.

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
  6. `--sandbox-b` only (native vs wasm32), after rules 1-5: lines that only one runtime prints are dropped from both logs: native's `without --sandbox the seed repeats the pearls but not the bots' own random numbers`, and the sandbox's per-turn `round N: bot I (team X) points <N> memory <N>` and `team X points per turn: <N> (n turns)`. Found on `bots/ourbot/cpp` native vs sandboxed (Task 28); with them dropped, the logs matched line for line.
  Bot stdout (MOVE, SONAR, SPLIT, PROTOCOL, LOG lines), deaths, and all round numbers are compared as printed.
- **Edge cases.** Trailing blank lines are ignored. Logs of different length differ at the first line past the shorter one. If the opponent folder shares a folder name with a word in the log (a folder called `main`), that word is rewritten in both logs alike, so it cannot hide a difference but can look odd in a report. Without `--sandbox` the engine says the seed does not fix the bots' own random numbers; pyref does not use them (two runs matched), a bot that does would show up as `DIFFERENT`.
- Tests: `test_lockstep.py` (normaliser snippets, diff report, fake-runner errors, and two real one-seed games on `maps/default_small.map`: pyref vs pyref all identical, pyref vs botv7 differing with a readable first difference). Needs `lab/cppport/pyref` and `lab/opp/botv7` (`tools/getbot.sh`); the real tests skip without them.

## open-loop corpus and replay (spec §7.2, Task 10)

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++"
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

The raw stdin and stdout of every dragon process of real games, so the native C++ bot can be fed each recorded stdin and its stdout compared with Python's, turn by turn (the whole-bot check, no tracer).

```
.venv/bin/python -m tools.cppport.record_io [--corpus debug nodebug] [--seeds 1 2 3] [--estimate]   # resumable
.venv/bin/python -m tools.cppport.replay --bot-src bots/ourbot/cpp --bin lab/cppport/bin/ourbot [--io lab/cppport/io] [--sanitize] [--only KEY] [--max-procs N]
```

- **Recording copies.** `lab/cppport/pyref_io` (no `debug.flag`) and `pyref_io_debug` (with it) = v22 + `io_tee_main.py` as `main.py` (original: `ref_main.py`). The tee wraps exactly `sys.stdin.readline` and `sys.stdout.write/flush` before `helper` is imported, appends to `<pid>.in` / `<pid>.out` and flushes both at every ENDTURN. After the first turn it appends `<pid> <dragon id> <first round>` to `procs.tsv` with O_APPEND. `lab/cppport/pyref` stays pristine (a test diffs it against a fresh v22 unpack).
- **Engine and layout.** As the game cases (unsandboxed, wall limit lifted, `record_games` runner, 2 games at most, RAM gate, resume by `COMPLETE`). Output in the main checkout's `lab/cppport/io/{debug,nodebug}/<map>__<seed>__<A|B|AB>__<opponent>/` (mirror games hold both colours: `AB`; against botv7 the colour is ours). A crashed Python dragon is restarted by the engine: its new pid shows up in `procs.tsv` and both files are kept.
- **Matrix.** debug: mirror + botv7 on both colours, seed 1 on all 23 maps, seeds 2-3 on the 10 maps/ twins of the arena/ladder maps (the ladder files are byte-identical); nodebug: mirror, seed 1.
- **replay.py** splits both stdouts after each `ENDTURN` (that line stays in its turn; the tail after the last one is a final partial turn and is compared too). It reports per process the first differing turn (1-based), its round (k-th `ROUND` line of the `.in`), the Python `LOG TURN` line, and the first differing line with +-3 lines of both sides; totals of processes and turns identical per corpus; exit 0 only at 100%. It asserts at least 50 split-child first turns (processes whose first round > 0) unless narrowed by `--only` / `--max-procs`.
- **Edge cases.** A recording cut by the engine's kill ends without ENDGAME: the C++ helper aborts with "unexpected end of controller input" there, which is accepted. Any other non-zero exit, a timeout (10 s) or a missing/extra turn is a difference. The binary runs in a temp cwd that holds `debug.flag` only for the debug corpus. Build flags are unswbc's (`-std=c++20 -O2`); `--sanitize` adds `-fsanitize=address,undefined` (binary `<bin>_san`).
- Tests: `test_replay.py` (splitting, diff rendering, a shell-script fake bot echoing the expected output = 100%, debug.flag, timeout, the tee, matrix, pristine pyref).
