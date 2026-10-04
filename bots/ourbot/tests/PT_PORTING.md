# Porting a v22 pytest file to C++

> "1. we should stop doing the full golden-case_check but have tests similar to pytests dont u think ? like golden case isnt the aim" / "Yeah port the 805 pytest tests , to c++ unit tests but im doing a lot of changes right now in 6-7 more claude agents so communicate that the changes are appropriatelly communicated. use a swarm of subagents to get it ported really fast." (user, 2026-10-04, verbatim)

Rules: `docs/specs/2026-10-04-port-pytests.md` §2 (names `<stem>__<test>`, same board/calls/asserts, PORT-BUG, NOT_PORTED.md). Example: `tests/pt_conftest.cp`.

```cpp
// Port of the v22 tests/test_x.py.
#include "check.hh"
#include "pt_fake.hh"        // FakeCt, conftest helpers, PT_TEST, reset, capture, CHECK_EQ printing
#include "pt_trapboard.hh"   // only if the Python imports trapboard
#include "x.hpp"             // the bot modules the Python imports
using namespace pt;          // never `using namespace` a bot namespace (mapping::N vs pt::N ...)
namespace { /* file-local helpers + constants: ALL test files link into one binary */ }
PT_TEST(x__test_name) { ... }
```
Build + run: `bots/ourbot/run_tests.sh x__` (always `JOBS=2`; each compile takes ~1 GB of shared RAM).

| Python | C++ |
|---|---|
| `FakeCt(20, 20, head=(5, 5), dragon_id=5, pearl_time=-1)` | `FakeCt ct(20, 20, {5, 5}); ct.dragon_id = 5; ct.pearl_time = -1;` (or positional: w, h, head, length, dragon_id, team, heading, pearl_time). Set fields **before** `set_body`/`place`. |
| `ct.set_body([(5,5),(5,6)], heading=D.N, facings={(x,y): D.W})` | `ct.set_body({{5,5},{5,6}}, D::NORTH, {{{x,y}, D::WEST}})` (`std::nullopt` for no heading) |
| `ct.place(xys, dragon_id=4, team=Team.B)` | `ct.place(xys, 4, Team::B)`; ValueError -> `std::invalid_argument` |
| `bot.f(ct, ...)` | `bot::f(ct, ...)`: FakeCt converts to `unswbc::Controller&` (rebuilt from the fields each time) |
| `ct.sent`, `ct.logs` (+ `.clear()`) | `ct.sent`, `ct.logs`: `pt::Strs` (`std::vector<std::string>`), same strings |
| `ct.parts[(3,2)][2]`, `[0]`, `[1]`, `[3]` | `ct.parts.at({3,2}).facing`, `.id`, `.team`, `.is_head` (`std::map<XY, Part>`) |
| `ct.parts = {k: v ... if v[0] != 9}` | `std::erase_if(ct.parts, [](auto& kv) { return kv.second.id == 9; });` |
| `ct.pearls.add/update`, `ct.kelp.add((x,y,d))`, `ct.portals[(x,y,d)] = 1` | `ct.pearls.insert({x,y})`, `ct.kelp.insert({x,y,d})`, `ct.portals[{x,y,d}] = 1` (std::set/std::map) |
| `ct.head_xy = (8, 9)`, `ct.sonar_in = [w]`, `ct.unit_count = ct.unit_limit` | same field names: `ct.head_xy = {8, 9}`, `ct.sonar_in = {w}` (`uint64_t`) |
| `ct.echoes = SonarEchoes(kelp=1)` | `ct.echoes = unswbc::SonarEchoes{.kelp = 1};` |
| `ct.get_tiles()[24].get_dragon().is_head()` | `ct.get_tiles()[24].get_dragon()->is_head()` (nullptr = None); other getters: `ct.ctl().get_id()` |
| `dir_between(a, b, w, h) is None` / `== 0` | `dir_between(a, b, w, h) == std::nullopt` / `== 0` (`std::optional<int>`); `DIRS`, `OFF` too |
| `blank(16,16,now=N)`, `see_all`, `carve(m, xy, unseen=[...])`, `tiles`, `stamp_self`, `put_pearl`, `put_spawn`, `N E S W` | same names in `pt` (pt_trapboard.hh); `see_all(blank(...))` works; `tiles(m, {{1,1}, std::nullopt})` |
| `Map(w, h)`, `SelfBody()`, `NORMAL` | `mapping::Map m(w, h)`, `selfbody::SelfBody`, `policy::NORMAL` / `policy::QUEEN` |
| `monkeypatch.setattr(hyperparameters/hp/config, "X", v)` | `hp::X = v;` / `config::DEBUG = true;` (PT_TEST restores all; `pt::HpGuard g;` restores at scope end) |
| `monkeypatch` of `normal_turn.pocket_left`/`unit_limit`, `routes.*` counters | assign directly (reset() puts back 0/false) |
| `monkeypatch.setattr(<module>, "<bot function>", ...)` | no seam: build the board so the real function returns that, else NOT_PORTED.md (spec §2.3) |
| `capsys.readouterr().out` | `std::string out = pt::capture([&] { ... });` (it swallows FakeCt output inside it too) |
| `monkeypatch.setattr(sys, "stdin", io.StringIO(t))` | `std::istringstream in(t); auto* old = std::cin.rdbuf(in.rdbuf()); ...; std::cin.rdbuf(old);` |
| `with pytest.raises(E): f()` | `bool threw = false; try { f(); } catch (const E&) { threw = true; } CHECK(threw);` |
| `@pytest.mark.parametrize("a,b", [...])` | one PT_TEST; `for (auto [a, b] : std::vector<std::tuple<...>>{...}) { pt::reset(); ... }` (fresh fixtures per param; set hp:: after the reset) |
| `setup_function(): actions.take()` | nothing: reset() clears it |
| `actions.take() == ("move", [D.E])` / `("split", 2)` / `is None` | `actions::take() == move_action({D::EAST})` / `split_action(2)` / `== std::nullopt` |
| `int(s.split()[2])`, `s.startswith("SONAR")` | `std::stoull(split(s)[2])`, `startswith(s, "SONAR")` |
| `enemy_length.enemies.table == {20: (1, True, 3)}` | `CHECK_EQ(items(enemy_length::enemies.table), (std::vector<std::pair<int, std::tuple<int,bool,int>>>{{20, {1, true, 3}}}))` |
| `pytest.approx(x)` | `CHECK(std::abs(a - x) < 1e-9)` |

Module globals: `enemy_length::enemies.table`, `intel::board` (`.queen`, `.claim`, `.reset()`...), `intel::claimed` == `pearls::claimed`, `pearls::veto`, `portalprobe::probe`, `communication::merge_target`, `actions::_sent` / `actions::take()`, `safety::friendly_log`, `explorer::ally_log`, `routes::checks/escape_fails/no_pearl`, `normal_turn::pocket_left/unit_limit`. Constants: `safety::ROOM/UNKNOWN_NO_PATH/NO_WAY_BACK`, `fallback::SPLIT`, `pathfinding::FOUND/UNREACHABLE/TOO_COSTLY`, `routes::ROOM/POCKET`. Python dicts are `PyDict` (bots/ourbot/pyutil.hpp): `d[k]` -> `d.get(k)`, `k in d` -> `d.contains(k)`, `d[k] = v` -> `d.set(k, v)`, `len` -> `size()`, insertion-order iteration. Python sets of ints are `std::set<int>`. `None` returns are `std::optional`/`nullptr`; tuples are `std::tuple` (`std::get<i>`). Python `%`/`//`/negative index: `py_mod`, `py_floordiv`, `py_at` (pyutil.hpp); repr/str of LOG values: `py_str`, `py_tuple`, `py_dir_repr` (pyfmt.hpp). Read the bot `.hpp` for each signature: argument order and kwargs differ from Python (`pol=NORMAL` is positional; defaults may sit elsewhere).

PT_TEST runs `pt::reset()` before and after the body: the five autouse fixtures plus safety/pathfinding caches, friendly_log, ally_log, actions::_sent, normal_turn/routes globals, merge_target, every `hp::` value, `config::DEBUG = false`, `unswbc::game/ct = nullptr`. An uncaught exception fails the test (named in stderr) instead of aborting the run.

Gotchas
- CHECK_EQ is a macro: wrap any argument with a top-level comma or braces in parentheses: `CHECK_EQ(ct.sent, (Strs{"MOVE N"}))`.
- CHECK_EQ prints both sides, so they need `operator<<`: pt_fake.hh gives vector/optional/pair/tuple/set/map/nullopt/Team/Position/Part/Action (Python repr style). Bot structs (Route, Search...) have none: CHECK_EQ their fields, or `CHECK(a == b)`.
- `-Wall -Wextra -Werror`: `CHECK_EQ(v.size(), 3)` is a sign-compare error, write `3u`; unused variables/params fail the build.
- FakeCt can't be copied (Python aliases it): pass `FakeCt&`; a setup helper returns a struct holding it (`struct Setup { FakeCt ct; mapping::Map m; ... };`, then `auto [ct, m] = setup(...)` or `auto s = setup(...)`).
- Output goes to the FakeCt most recently converted to a Controller (or `ct.ctl()`); with two FakeCts, assert after each one's call. Bare `std::cout` lines (pyfmt `log_line`) are routed the same way.
- Python FakeCt `sent` never sees DOT/LINE/INDICATOR (Python's FakeCt lacks them); C++ would put them in `sent`.
- A second Map in one test, built after a search ran on the first in the same round (a scoped block, a reassigned `m`, a temporary, a loop without `pt::reset()`): call `pt::fresh_board()` before it. The safety/pathfinding caches are keyed by the Map's address, and the new Map can reuse a dead one's address and read its cached results.
- The Python file's module-level constants (`NOW`, `BODY3`, ...) go in the anonymous namespace as `const`; keep mutable state out of it (nothing resets it).
