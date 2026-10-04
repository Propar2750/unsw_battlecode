# cpp-port: attacking

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)


Python source: `bots/ourbot/attacking.py`. C++: `cpp/attacking.{hpp,cpp}`. State: none of its own; reads `Map.occ/nbr/edge/pearl/last_seen/enemy_view`, `enemy_length.enemies.table`, `hp::SPRINT_ATTACK_MAX_STEPS`, `hp::CHASE_RADIUS`; `pathfinding::bfs` fills the per-turn cache; `attack` writes `actions::_sent` and the protocol line. Python's None is `std::optional`; direction lists are `std::vector<int>`.

| Python | C++ | Return | Hazards / edge cases |
|---|---|---|---|
| `sprint_attack_viable(m, body_tiles, head, target, now)` :31 | `optional<vector<int>> sprint_attack_viable(const Map&, const vector<int>&, int, int, int)` | direction ints or None | head < 0, target < 0 or empty body: None. Target must have occ bit 2 and `m.is_enemy(target, now, 0)`. BFS `max_dist = max_steps-1`, `known_only=True` (shared cached Search). For d in 0..3: skip nb < 0 or not in dist; for/else finds the first d2 with `nbr[nb*4+d2]==target and edge != 0`, else skip (portals: not always d reversed). Candidates sorted by length with a **stable sort** (:69; ties keep d order 0..3); first with `n <= max_steps and simulate` wins. Python None from `path_tiles` would be a TypeError; the port uses `.value()`. |
| `simulate(m, body_tiles, path_tiles)` :76 | `bool simulate(const Map&, const vector<int>&, const vector<int>&)` | bool | `free = max(1,(len+3)//4)` fixed at the start. `paid and len(body) <= 2` -> False BEFORE the `i == last` return (the last step must be payable); last tile not checked for collision; `t in body` includes the tail; `drop = (0 if pearl else 1) + (1 if paid)`, `del body[:drop]` clamps. Empty path -> True. |
| `find_attack(m, body_tiles, head, now, my_length)` :103 | `optional<vector<int>> find_attack(...)` | dirs or None | Heads in `enemy_view` only; no table record -> skip; `rec[2] > my_length` strict. Sorted `(len, t)` descending (:126): `stable_sort` with a greater-than comparator, so ties go to the larger tile first (never sort-then-reverse). First viable; `if dirs:` is truthiness (never an empty list in practice; ported as non-empty). |
| `attack(ct, dirs)` :134 | `void attack(Controller&, const vector<int>&)` | None | 1 dir: `actions::move`, else `actions::moves`. `DIRS[d]` out of range is an IndexError (`py_at`). |
| `enemy_queen_head(m, now)` :143 | `int enemy_queen_head(const Map&, int)` | tile or -1 | First in `enemy_view` with bit 2, `v >> 6 == 0` (ids 0 and 1), `last_seen == now`. |
| `kill_queen(m, body_tiles, head, now)` :162 | `optional<vector<int>> kill_queen(...)` | dirs or None | No queen head -> None, else `sprint_attack_viable` (any length). |
| `chase_path(m, head, now, q)` :170 | `optional<vector<int>> chase_path(const Map&, int, int, int)` | dirs or None | head or q < 0: None. **Set order hazard (spec §6.1):** `next_to = {nbr[q*4+d] ...} - {-1,-2}` is built with `PySmallIntSet` (add in d order, then `.difference({-1,-2})`); the candidate tiles are iterated in that CPython set order and `min(key=dist)` keeps the first minimum (`py_min_by`, default -1). The goal lambda is membership only. Filter `t in dist and t != head`. Empty set: None; best < 0: None; result is `Search.path(best)`. |

Tests: golden cases `attacking.*` (all seven have cases).
