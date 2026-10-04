# cpp-port: patrol

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)


Python source: `bots/ourbot/patrol.py`. C++: `cpp/patrol.{hpp,cpp}`. State: none; the BFS comes from the per-turn cache (`pathfinding::bfs`, then `run(max_dist=PATROL_RADIUS)` extends the shared Search).

| Python | C++ | Return | Hazards / edge cases |
|---|---|---|---|
| `target(m, tiles, head, now, length, *, pol=QUEEN)` :16 | `optional<tuple<int, optional<vector<int>>>> target(const Map&, const vector<int>&, int, int, int, const Policy& = QUEEN)` | (tile, path) or None | head < 0 or empty tiles -> None. `bfs(..., max_dist=0, portals=pol.cross_portals)` then `run(max_dist=radius)`. For each tile in `pearl_tiles`: `d = dist.get(t)`; `not d` skips None (unreached) AND 0 (under the head); `d > radius` is checked explicitly because the shared Search may have been run deeper (:39). `spawn = now if pearl else next_spawn`; `spawn <= 0 and not pearl` skips. key = `(max(now + -(-d//free) - 1, spawn), d, t)`, strict `<` on the tuple; the key contains the tile, so set iteration order never matters. `-(-d//free)` is `-py_floordiv(-d, free)`. Returns `(best, s.path(best))`. |

Tests: golden cases `patrol.target`.
