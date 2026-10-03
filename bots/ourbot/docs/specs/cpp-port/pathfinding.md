# cpp-port: pathfinding (Task 14)

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Source: `bots/ourbot/pathfinding.py` (tag v22). Port: `bots/ourbot/cpp/pathfinding.{hpp,cpp}`, namespace `pathfinding`.
Adapters: `bots/ourbot/cpptests/adapters_pathfinding.cpp`. Hand tests: `bots/ourbot/cpptests/test_pathfinding.cpp`.
State: `VirtualBody`, `Search` (fields fixed by Task 7a, unchanged), `_cache`, `_cache_m`, `_cache_now`.

## Types used across the module

- `Goal = std::function<bool(int idx, int t)>`, `Cross = std::function<bool(int cur, int nxt)>`: an empty function is Python's `None`.
- `avoid_first`: `const std::set<int>*`; `nullptr` is `None`. Python tests its truthiness, so `nullptr` and an empty set both mean "no avoid set".
- `body`: `const VirtualBody*`; `nullptr` is `None` (our real body). The Search keeps the pointer, as Python keeps the reference: the caller keeps the VirtualBody alive while it uses the Search.
- **`bfs` returns `std::shared_ptr<Search>`, and `_cache` holds `std::shared_ptr<Search>`.** In Python the cached Search and the object a caller holds are one object: a later `bfs` call on the same key resumes it, and the caller sees the change. A `PyDict<CacheKey, Search>` would store it by value in a vector, so a later insert would move it and leave the caller's reference dangling. The shared pointer keeps Python's reference semantics. It also keeps a running Search alive if a goal callback ends up clearing the cache. This changes the type of `_cache` (Task 7a declared it by value) and the world codec's cache encode/decode. That change is in its own commit.

## Functions

| Python | C++ | Return encoding | Hazards (file:line) | Edge cases |
|---|---|---|---|---|
| `can_enter(m, idx, t, now, max_age=0, body=None) -> bool` | `bool can_enter(const Map&, int idx, int t, int now, int max_age = 0, const VirtualBody* body = nullptr)` | bool | none: idx ≥ 0 at every call (a tile from `nbr`) | `body` given: the Map's self layer is ignored; `reserved` blocks at every step; `max_age` < 0: no other dragon blocks |
| `VirtualBody.__init__(tiles)` | `explicit VirtualBody(std::vector<int> tiles)` | constructor | `dict(zip(tiles, range(L-1, -1, -1)))` (98): a repeated tile keeps its **first** slot and its **last** value (the head-side index): `PyDict::set` overwrites in place. `del seg[-1]` (100): `PyDict::erase` | `known_prefix = tiles[::-1].index(-1)` (101) is reached only when -1 is a key of seg, i.e. when -1 is in tiles, so `.index` always finds it and the ValueError path can't happen. C++: index of the last -1 counted from the end. No -1: `known_prefix = L`. Empty tiles: length 0, seg {}, known_prefix 0 |
| `Search.__init__(m, start, now, max_age=0, body=None, known_only=False, avoid_first=None, portals=True)` | `Search(const Map&, int start, int now, int max_age = 0, const VirtualBody* = nullptr, bool known_only = false, const std::set<int>* avoid_first = nullptr, bool portals = true)` | constructor | `start = -1` writes key -1 into dist/parent/first and order (144-147), the queue stays empty (148) | `avoid_first` truthy and `start >= 0`: `_expand_start` (151) |
| `Search._expand_start(avoid)` | `void _expand_start(const std::set<int>& avoid)` | None | N, E, S, W order; `nxt in avoid or nxt in dist or not can_enter(.., 1, ..)` in that order (177) | pops the start. `unseen_skipped` set as in `run` |
| `Search.reached(idx)` | `bool reached(int) const` | bool | | |
| `Search.complete()` | `bool complete() const` | bool | | empty queue |
| `Search.dist_to(idx)` | `int dist_to(int)` | int | runs `run(goal = idx ==)` only when idx is unreached and the queue is non-empty (200) | -1 if unreachable; overwrites `found` only when it runs |
| `Search.path_tiles(idx)` | `std::optional<std::vector<int>> path_tiles(int) const` | list or N | | None if idx not in parent; `[]` for idx == start |
| `Search.path(idx)` | `std::optional<std::vector<int>> path(int) const` | list or N | | as path_tiles |
| `Search.run(goal=None, max_dist=-1, cross=None)` | `Search& run(const Goal& = {}, int max_dist = -1, const Cross& = {})` | self | §6.2: the goal is checked on `order[1:]` first, stopping at the first tile with `t > max_dist` when `max_dist >= 0` (243-250); then the BFS loop: a node is left queued if `t > max_dist` (276-277); each of N, E, S, W is finished before the `found` check (315); a new tile is checked by the goal only while `found < 0` (313); `cross` only for an already-reached tile, only while `found < 0` (293); `first[nxt] = d if fc < 0 else fc` (310). `can_enter` inlined (296-307), same reads | `found` reset to -1 at the start; with no goal it runs to `max_dist` or to the end |
| `clear_cache()` | `void clear_cache()` | None | | `_cache` cleared, `_cache_m = nullptr`, `_cache_now = nullopt` |
| `bfs(m, start, now, goal=None, max_dist=-1, max_age=0, body=None, known_only=False, cross=None, avoid_first=None, portals=True)` | `std::shared_ptr<Search> bfs(const Map&, int start, int now, const Goal& = {}, int max_dist = -1, int max_age = 0, const VirtualBody* = nullptr, bool known_only = false, const Cross& = {}, const std::set<int>* avoid_first = nullptr, bool portals = true)` | the Search | §6.3: the cache resets when `_cache_m is not m` (pointer identity) or `_cache_now != now` (None differs from every int); key `(start, max_age, portals)`; a cached Search **resumes** where it stopped; a mid-turn Map edit leaves the cached results stale until `(m, now)` changes (copied) | body / known_only / truthy avoid_first: a fresh, uncached Search, and the cache is not even reset. start < 0: an empty Search (found -1) |
| `free_steps(length)` | `int free_steps(int)` | int | `(length + 3) // 4` (385) → `py_floordiv` (length can be ≤ -4) | at least 1 |
| `tiles_to_dirs(m, start, tiles)` | `std::optional<std::vector<int>> tiles_to_dirs(const Map&, int start, const std::vector<int>& tiles)` | list or N | for/else (399-404): no direction matches → None. `nbr[b + d]` goes through `py_at` (a start of -1 would wrap in Python) | `[]` for empty tiles; the first matching direction wins (N, E, S, W) |
| `torus_dist(m, a, b)` | `int torus_dist(const Map&, int a, int b)` | int | `a % w`, `a // w` (412-413) → `py_mod`, `py_floordiv` | w == 0: Python raises ZeroDivisionError; C++ throws `std::domain_error` (h is never a divisor) |
| `astar(m, start, target, now, max_age=0, max_nodes=-1)` | `std::tuple<int, std::optional<std::vector<int>>> astar(const Map&, int start, int target, int now, int max_age = 0, int max_nodes = -1)` | `(code, path)` | heap of unique `(f, -g, idx)` tuples → `std::priority_queue` with `std::greater` (same pops); the first step uses `max(max_age, 0)` (478) | start/target < 0: `(UNREACHABLE, None)`; start == target: `(FOUND, [])`; `max_nodes < 0`: no cap |
| `astar_toward(m, start, target, now, goal, max_nodes, avoid_first=None)` | `int astar_toward(const Map&, int start, int target, int now, const std::function<bool(int)>& goal, int max_nodes, const std::set<int>* avoid_first = nullptr)` | int | best partial key `(h, -g)` compared with strict `<` (536): the first expanded tile wins a tie; `can_enter` and `torus_dist` inlined, `% w` / `// w` → `py_mod` / `py_floordiv` | -1 for start/target < 0, for nothing but the start expanded, or for `max_nodes <= 1`; goal never checked on start |

Constants: `N, E, S, W = 0..3`, `FOUND = 0`, `UNREACHABLE = 1`, `TOO_COSTLY = 2`. `_SKIP` (321) becomes a function of `(known_only, portals)` with the same result: no edge is read for `(False, True)`; code 0 is skipped with known_only; code 3 is skipped without portals.

## Crash paths kept

- `astar` / `astar_toward` with a start ≥ n index `nbr` past its end (Python IndexError): `py_at` throws.
- `torus_dist` / `astar_toward` on a 0-wide map: Python's ZeroDivisionError becomes `std::domain_error`.
- `Search.path` / `path_tiles` follow `parent` with `PyDict::get` (throws on a missing key, as Python's KeyError would). The chain always reaches start, so this can't happen.

## State read and written

- `can_enter`, `Search`, `astar*` read `Map.nbr, edge, occ, last_seen, reserved, self_seq, head_seq, my_length, w, h`. They never write to the Map.
- `Search` writes only its own fields. `bfs` and `clear_cache` write `_cache`, `_cache_m`, `_cache_now`.
- `_cache_m` is compared by address. A new Map could in principle reuse the address of a freed one and look like the same Map. There is one Map per process in the bot, so it can't happen.

## Waivers and test-harness notes

- **Search identity in Search-method cases.** The tracer writes a Search argument inline, even when it is the cached Search in `pathfinding._cache`. When Python resumes a cached Search through `run` or `dist_to`, the AFTER world shows the cache changed (57 `run` and 2 `dist_to` cases). The adapters for `Search.run` and `Search.dist_to` therefore call the method on the cached object when the argument is the cached Search. That is the case when: the cache is for this Map and round; the argument has no body and is not known_only; the cache has its key; and both encode to the same text. The adapter then copies the result back into the argument. A fresh Search that happens to encode exactly like the cached one would be taken for it. No case in the data is like that: all 416 + 10 cases match.
- **`VirtualBody(tiles)` with a tuple** (10 pytest cases, all from `test_virtual_body_matches_the_old_loops_on_random_bodies`): Python's self then holds `tiles=(..)`, while the C++ `tiles` is a `std::vector<int>`. The bot passes a list at every call site (`routes._leg`, `safety._raw`, `safety.escape_check`). The adapter decodes the argument with an adapter-only list-or-tuple type and re-encodes the constructed VirtualBody's tiles in the same container kind. So these cases compare every field instead of being dropped. The port itself has no such flag.

## Hand tests (`cpptests/test_pathfinding.cpp`)

- `astar_toward` (no golden case: its goal is a callable): the five pytest tests, the docstring edge cases (goal never called on start, `max_nodes` 0 / 1 / 2, the neck blocking the first step, a 0-wide map raising), and **Python's answers on 400 seeded random boards** (`astar_toward_table.inc`, written by `tools/cppport/gen_astar_toward_table.py` with the real Python function). The boards have kelp, linked portals, dragons seen now or a round ago, our body, a reserved ring, `avoid_first` and caps 0..10^6, with the merge-walk goal `cheb <= reach`.
- `Search.run` with goal and cross callables (§6.2; never recorded): **Python's call log on 300 seeded random boards** (`search_run_table.inc`, from `tools/cppport/gen_search_run_table.py`). Each board runs 3 queries in a row on one Search. Each query has a goal and a cross that turn True on their k-th call (or never, or None) and a max_dist. The boards add seen-open edges, unlinked portals, a VirtualBody, known_only, portals=False, negative max_age and avoid_first. A 64-bit FNV-1a hash covers every goal and cross call in order, each `found`, the final order, queue and unseen_skipped, and every reached tile's dist / first / parent.
