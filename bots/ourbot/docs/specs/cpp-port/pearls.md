# cpp-port: pearls

User's request, verbatim:

> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Python: `bots/ourbot/pearls.py`. C++: `cpp/pearls.{hpp,cpp}`. State: `veto` (tile -> last round skipped), `claimed` (reference to `intel::claimed`, read only). Reads Map `nbr, pearl, last_seen, pearl_tiles, _portals, probable_pearl, geo`; pathfinding `bfs`/`Search`; safety `portal_check, enemy_check, friendly_check, safe_check`. No LOG lines. Return: `optional<tuple<idx, dist, dirs>>` (None = nullopt).

| Python | C++ | Hazards / edge cases |
|---|---|---|
| `find_nearest_pearl(m, head, now, body_tiles, *, pol)` :46 | `PearlResult find_nearest_pearl(const Map&, int, int, const vector<int>&, const Policy&)` | head < 0 or empty body -> None; empty pearl_tiles -> None before any search. avoid = first-step tiles (can be -1 / -2) where `portal_check(d) or enemy_check or friendly_check` (short-circuit in that order: caches and DEBUG log). Non-empty avoid forces a fresh Search, else the shared cached one. Candidates arrive in BFS callback order (in pearl_tiles, probable_pearl(idx, now-1+t), claimed < now); first ROOM returned. Every NO_WAY_BACK checked before it writes veto[idx] = now + PEARL_VETO_ROUNDS. First UNKNOWN_NO_PATH kept; then its first step alone (`path[:1]`, eat = len(path)==1) must be ROOM. |
| `find_remembered_pearl(...)` :162 | same shape | head < 0 / no body -> None. `_remembered_in_reach` false -> None before any check or BFS. Candidate: pearl[idx], t > PEARL_RADIUS, `-(-t//free) - last_seen <= MEMORY_PEARL_BUDGET - now` (ceil), veto < now, claimed < now. `ok` memo keyed by first direction (also when cached False the candidate is vetoed); first passing candidate returned; every refused one before it is vetoed; all of them if None. eat = bool(pearl[step]); only NO_WAY_BACK refuses. |
| `_remembered_in_reach(m, head, now, free)` :226 | `bool _remembered_in_reach(const Map&, int, int, int)` | lo = ceil((PEARL_RADIUS+1)/free) + now - BUDGET. Pass over pearl_tiles: True at the first qualifying pearl within wrapped Manhattan MEMORY_PEARL_RADIUS; else far; no far -> False; then linked portals (len(ends)==2): torus_dist(head, c>>2) or torus_dist(head, geo(c)) < R -> True. Iteration order of pearl_tiles / _portals is irrelevant (boolean). |
