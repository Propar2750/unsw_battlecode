# cpp-port: Python oddities found while porting (ported unchanged)

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Each entry: where, what, and why it is copied as it is. None is fixed in the port.

## mapping (Task 13)

1. **`_link_portal_pair` uses endpoint A's orientation for both endpoints** (`mapping.py:414, 421`). `d_opp` comes from `canon_a`, and `slot_b_opp = idx_b_other * 4 + d_opp`. If a portal pairs a horizontal edge (canonical N) with a vertical one (canonical W), the write meant for B's second slot lands on another slot (B's west neighbour's S slot), and B's real E-side slot keeps its geometric neighbour (hand test: `nbr[142] = 9` while `nbr[141]` stays 36). Only `d_a` picks the N or W branch. Harmless if the engine only pairs edges of the same orientation.
2. **A third endpoint for one portal id** (`mapping.py:385-394`) is appended to `_portals[pid]`, and `[0]`/`[1]` are linked again. The third endpoint's own slots are not set to -2 and not linked: they keep their geometric neighbours, so the map treats that portal edge as open ground. The engine pairs exactly two edges per id, so it can't happen in a game. Hand test: `test_mapping.cpp` `mapping_portal_third_endpoint_relinks_the_first_two`.
3. **An eager `Map(0, h)` raises** `ValueError` (`range(0, 0, 0)`, `mapping.py:209`); a lazy one doesn't. Ported as a `std::invalid_argument`. No caller builds a 0-wide map.

## pathfinding (Task 14)

1. **`Search.dist_to` leaves `found` alone when it doesn't search** (`pathfinding.py:192-203`). The docstring says it "overwrites .found like any other query". But it calls `run` only when idx is unreached and the queue is non-empty. When idx is already reached, or the search is complete, `found` keeps the previous query's answer. Ported as written.
2. **`Search(start=-1)` (head unknown) has a reachable tile -1** (`pathfinding.py:144-148`): `dist = {-1: 0}`, so `reached(-1)` is True, `dist_to(-1)` is 0, and `path(-1)` / `path_tiles(-1)` are `[]`. `bfs(m, -1, now)` caches this empty Search under the key `(-1, max_age, portals)`. Callers check `head < 0` before asking, so it doesn't show. Ported as written.
