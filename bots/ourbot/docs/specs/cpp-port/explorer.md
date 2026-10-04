# explorer port spec

> User (verbatim): "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

| Python | C++ (`explorer.hpp`) | Return | Hazards / edge cases |
|---|---|---|---|
| `explore_dir(m, body_tiles, head, now, heading, *, pol)` :29 | `std::optional<std::vector<int>> explore_dir(...)` | path of dirs or nullopt (None) | head<0 or no body_tiles: None; head-portal candidates (dist 1, idx=head) come first (:99-101); BFS only if fewer than EXPLORE_TRIES; `collect` may add several entries before the `>= tries` stop (:108-117), goal not called for the start tile; `cands[:tries]` after the sort (:122); check order can_move, portal_check, then nxt==-2 or (enemy, friendly, safe != NO_WAY_BACK) (:126-129); rejected set by first step; idx==head gives [] + crossing |
| `_sort(m, cands, head, now, heading, *, pol)` :136 | `void _sort(m, std::vector<Cand>&, head, now, heading, pol)` | in place | key (dist, first step != heading) with `std::stable_sort` (:174,:188); allies = ally_heads with `(occ>>5) > 1` only if penalty != 0; penalty once per candidate if any ally strictly closer (tie not penalised), never for target == head; DEBUG: old first = first minimum (strict `<` scan, :177); log `("EXPLORE ally", now, "x,y", "->", "x,y")` only if first candidate changed |

State: `explorer::ally_log` (DEBUG lines, normal_turn prints and empties). Reads Map `nbr`, `last_seen`, `occ`, `ally_heads`; shared BFS cache via `pathfinding::bfs`; safety caches via checks.
