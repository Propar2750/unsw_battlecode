# cpp-port: mapping (Task 13)

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Source: `bots/ourbot/mapping.py` (tag v22). Port: `bots/ourbot/cpp/mapping.{hpp,cpp}`, namespace `mapping`.
Adapters: `bots/ourbot/cpptests/adapters_mapping.cpp`. State: `mapping::Map` (fields fixed by Task 7a, unchanged).

## Functions

| Python | C++ | Return encoding | Hazards (file:line) | Edge cases |
|---|---|---|---|---|
| `pack_occ(team, is_head, d, dragon_id) -> int` | `int64_t pack_occ(int64_t, int64_t, int64_t, int64_t)` | int | `id << 5` in int64 (spec §5) | bit 0 always 1; stored into `occ` (int: ids are small) |
| `unpack_occ(val) -> (team, is_head, d, id)` | `std::tuple<int64_t,int64_t,int64_t,int64_t> unpack_occ(int64_t)` | 4-tuple | `>>` on a negative val floors in both languages (C++20 arithmetic shift) | caller checks val != 0; 0 unpacks to (0,0,0,0) |
| `Map.__init__(w, h, lazy=False)` | `Map(int w, int h, bool lazy = false)` | constructor | slices at 204-216 → per-slot formula (same values) | eager: 1-wide E/W and 1-high N/S slots are the tile itself; eager `w == 0` raises in Python (`range(0, 0, 0)`, :209) → C++ throws `std::invalid_argument`; lazy: nbr all -1, `_built` all 0, `_todo = h`, `complete = False` (stays False even when h == 0) |
| `Map.idx(x, y)` | `int idx(int x, int y) const` | int | none | no wrap: `y*w + x` as given |
| `Map.xy(idx)` | `std::tuple<int,int> xy(int) const` | 2-tuple | negative % and // at 229 → `py_mod`/`py_floordiv` | |
| `Map.geo(slot)` | `int geo(int) const` | int | negative % at 243, 244; `slot >> 2` / `slot & 3` on negatives match Python | 1-wide E/W and 1-high N/S land on the tile itself |
| `Map.build_rows(y, r)` | `void build_rows(int y, int r)` | None | `yy %= h` at 264 with y-r < 0 → `py_mod` | complete: nothing; `2r+1 >= h` → `build_all`; built rows skipped |
| `Map.build_all()` | `void build_all()` | None | | complete: nothing |
| `Map._build_row(y, ids)` | `void _build_row(int y)` | None | `(y-1) % h` at 294 → `py_mod` | `ids` is always `range(n)` / `list(range(n))` in the bot, so `ids[k] == k`; the adapter checks the recorded ids are exactly 0..n-1. No "already built" check (Python has none): `_todo` drops on every call, `complete` set when it reaches 0 |
| `Map._build_rows_of(*tiles)` | `void _build_rows_of(const std::vector<int>& tiles)` | None | `t // w` (t ≥ 0 at every call) | rows already built skipped |
| `Map.set_edge(idx, d, edge_type, pid)` | `void set_edge(int idx, int d, int edge_type, int pid)` | None | early return when `edge` and `portal_id` of slot1 already equal (331); lazy: rows of both tiles built after the edge/portal_id writes and before the nbr writes (344-349) | edge_type other than 1/2/3 writes edge/portal_id and nothing in nbr |
| `Map._register_portal(pid, slot1, slot2, d)` | `void _register_portal(int pid, int slot1, int slot2, int d)` | None | `_portals` is an insertion-ordered `PyDict`; endpoint `[0]` decides `d_opp` (§6.4, 392-394) | first endpoint: both slots -2; same canonical slot again: nothing; a THIRD endpoint is appended and `[0]`,`[1]` are linked again (385-394) |
| `Map._link_portal_pair(canon_a, canon_b, d_hint)` | `void _link_portal_pair(int canon_a, int canon_b, int d_hint)` | None | `d_opp` from endpoint a for both endpoints (414, 417, 421) | lazy: rows of the 4 tiles built first (424); `d_a` not N/W: rows built, no nbr write; `d_hint` unused |
| `Map.probable_pearl(idx, now)` | `bool probable_pearl(int, int) const` | bool | | `0 < ns <= now and last_seen < ns` |
| `Map.is_self(idx)` | `bool is_self(int) const` | bool | | |
| `Map.self_index(idx)` | `int self_index(int) const` | int | | meaningful only if is_self |
| `Map.is_friend(idx, now, max_age)` | `bool is_friend(int, int, int) const` | bool | | |
| `Map.is_enemy(idx, now, max_age)` | `bool is_enemy(int, int, int) const` | bool | | |
| `Map.blocked_by_dragon(idx, now, max_age)` | `bool blocked_by_dragon(int, int, int) const` | bool | | |
| `Map.update(ct, round_num)` + `Map._update_objects(ct, round_num)` | ONE `void update(unswbc::Controller& ct, int round_num)` | None | window order (566-567, 579), edge order N,E,S,W (622, 718), `next_spawn == 0` doubling as unknown (593), 4-known-edges skip (615-616), negative % at 566-567 → `py_mod` | see below |
| `_build_enum_maps()` | no port | None | | builds test-only helper-enum tables (`_DIR_MAP` …), excluded from the world; adapter is a no-op returning None |

### `Map::update` (the one update path)

Ports the raw-lines path (`mapping.py:550-628`) onto the C++ helper's objects; the adapters for both `mapping.Map.update` and
`mapping.Map._update_objects` call it.

1. `my_id = ct.get_id()`, `my_team = 0` for team A, 1 for B. `self_view`, `enemy_view`, `ally_heads` are cleared (Python makes new ones).
2. Window: `x0 = hx - 3`, `y0 = hy - 3` from `ct.get_position()`; `idxs[i] = py_mod(y0 + i/7, h) * w + py_mod(x0 + i%7, w)`, i = 0..48 (row-major from the top-left, wrapped).
3. For each i in order: `last_seen[idx] = round_num`; `pearl[idx]`, `next_spawn`, `spawns`, `pearl_tiles` from `get_tiles()[i]` (the i-th tile line, as Python's `tok[2::4]` / `tok[3::4]`):
   - pearl_time −1: `next_spawn = -1`, `spawns = 2`, `pearl_tiles` add if pearl else discard;
   - else `next_spawn = round_num + pt` (0 when round_num + pt == 0, the "unknown" value: copied), `spawns` 0 → 1, add to `pearl_tiles`.
4. Dragon part on the tile at idx (looked up by position, as Python's `parts` dict keyed by `y*w + x`): none → `occ = 0`; our id → `occ = 0` and `self_view[idx]` = **`ct.get_dir()` if the part is a head** (the DIR line, mapping.py:603; DECISIONS.md #7), else the part's facing; another dragon → `occ = pack_occ(team, is_head, facing, id)`, then enemy → `enemy_view`, ally head → `ally_heads` (window order).
5. A tile whose four `edge` slots are all non-zero is skipped (615-616). Else the tile's edges N, E, S, W (`edges[0..3]` of the tile at idx, which the helper fills from the edge lines by window position) go through `set_edge`: EMPTY → (1, -1), KELP → (2, -1), PORTAL → (3, portal id).

Edge cases: a window position with no tile in the vision can't happen with the engine (the helper throws while parsing); C++ throws `std::runtime_error`. Fewer than 49 tiles: Python's `hps[i]` raises IndexError; C++ `at(i)` throws. Maps are at least 7x7, so the window never repeats a tile.

Differences from `_update_objects` (the tests' FakeCt path), which these cases exercise: `_update_objects` takes `idx` from each tile's own position and the head's facing from the tile's part. With FakeCt both agree with the raw path (FakeCt's tiles are the wrapped window in row-major order, and `set_body` makes the heading the head part's facing). Any case where they differ is reported as a harness mismatch.

## State read and written

- Reads: `w, h, n, edge, portal_id, _built, _todo, complete, _portals, pearl, next_spawn, last_seen, occ, self_seq, head_seq, my_length, my_team`.
- Writes: `__init__` everything; `update`: `my_id, my_team, self_view, enemy_view, ally_heads, last_seen, pearl, next_spawn, spawns, pearl_tiles, occ` and via `set_edge`: `edge, portal_id, nbr, _portals, _built, _todo, complete`.
- Not touched here: `reserved` (intel / portalprobe), `self_seq / head_seq / my_length` (selfbody).
- Module globals: none ported (`_DIR_MAP`, `_TEAM_MAP`, `_EDGE_MAP`, `_DIR_LIST` are test-only and excluded from the world).
