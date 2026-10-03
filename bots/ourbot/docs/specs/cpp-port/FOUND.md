# cpp-port: Python oddities found while porting (ported unchanged)

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Each entry: where, what, and why it is copied as it is. None is fixed in the port.

## mapping (Task 13)

1. **`_link_portal_pair` uses endpoint A's orientation for both endpoints** (`mapping.py:414, 421`). `d_opp` comes from `canon_a`, and `slot_b_opp = idx_b_other * 4 + d_opp`. If a portal pairs a horizontal edge (canonical N) with a vertical one (canonical W), the write meant for B's second slot lands on another slot (B's west neighbour's S slot), and B's real E-side slot keeps its geometric neighbour (hand test: `nbr[142] = 9` while `nbr[141]` stays 36). Only `d_a` picks the N or W branch. Harmless if the engine only pairs edges of the same orientation.
2. **A third endpoint for one portal id** (`mapping.py:385-394`) is appended to `_portals[pid]`, and `[0]`/`[1]` are linked again. The third endpoint's own slots are not set to -2 and not linked: they keep their geometric neighbours, so the map treats that portal edge as open ground. The engine pairs exactly two edges per id, so it can't happen in a game. Hand test: `test_mapping.cpp` `mapping_portal_third_endpoint_relinks_the_first_two`.
3. **An eager `Map(0, h)` raises** `ValueError` (`range(0, 0, 0)`, `mapping.py:209`); a lazy one doesn't. Ported as a `std::invalid_argument`. No caller builds a 0-wide map. An eager `Map(w, 0)` with `w > 0` raises too (`ValueError: attempt to assign sequence of size w to extended slice of size 0`, `mapping.py:204`, the `nbr[N::4] = ...` slice assignment); also ported as a `std::invalid_argument`. A lazy `Map(w, 0, True)` is fine (`_todo` 0, `complete` False).

## selfbody (Task 15)

1. **Loop variable `i` is shadowed between step 4 and step 6** (`selfbody.py:181-194` vs `:212` vs `:226`). Step 4 counts the linked parts in `i`; the step-5 `for i, t in enumerate(tiles)` overwrites it with `n - 1`; step 6's guard `len(view) > n - i` was meant as "more parts in view than the chain linked" but always evaluates `len(view) > 1`. Effect: step 6 usually runs its loop. The loop body only writes `occ` for unstamped parts, which are none when everything was linked, so the result is the same and only CPU differs. Ported with a single shared `i`; in Python the guard is `len(view) > 1`, and the C++ now copies that by setting `i = n - 1` after the step-5 loop (a C++ `for` leaves `i == n`, which made the guard `len(view) > 0`; a one-entry view then wrote occ where Python does not; fixed in the level-review wave). `t` is shadowed the same way (unused afterwards).
2. **`length == 0` crashes `update`** (`selfbody.py:138, 162, 169`). `[-1]*(-1)` is empty, so tiles = `[head]`, then `del tiles[:1]` empties it and `tiles[-1]` raises IndexError, after `self.predicted` was cleared. C++ throws `std::out_of_range` at the same point. The engine never reports length 0.

## pathfinding (Task 14)

1. **`Search.dist_to` leaves `found` alone when it doesn't search** (`pathfinding.py:192-203`). The docstring says it "overwrites .found like any other query". But it calls `run` only when idx is unreached and the queue is non-empty. When idx is already reached, or the search is complete, `found` keeps the previous query's answer. Ported as written.
2. **`Search(start=-1)` (head unknown) has a reachable tile -1** (`pathfinding.py:144-148`): `dist = {-1: 0}`, so `reached(-1)` is True, `dist_to(-1)` is 0, and `path(-1)` / `path_tiles(-1)` are `[]`. `bfs(m, -1, now)` caches this empty Search under the key `(-1, max_age, portals)`. Callers check `head < 0` before asking, so it doesn't show. Ported as written.

## safety (Task 19)

1. **`_enemy_cache` is keyed by `pol.name`, not by the policy's values** (`safety.py:577, 662`). Two policies with the same name but different `fear_all_enemy_heads`, `unsure_enemy_extra`, `avoid_reported_enemies` or `avoid_portal_tiles` share entries within a turn. For example, a `_replace`d copy of NORMAL is still named "NORMAL", so it gets NORMAL's cached answer. The in-view answer depends on `fear_all_enemy_heads` and `unsure_enemy_extra`, so such a hit can be stale. The bot only uses NORMAL and QUEEN, whose names differ, so it can't happen in a game. Ported with the same key (`EnemyKey.name`).
2. **The three caches leave out mutable inputs** (`safety.py:171, 269, 577, 662, 793`). The occupancy behind `_raw`'s search, the `enemy_length` table, `intel.board.reported` (outside the cache anyway), and the `reaches` that `enemy_check_pre` was given are not in the keys. The docstrings say so ("Needed only if the Map (or the enemy length table) is edited mid-turn"), and a stale hit is current behaviour. Ported as written.

## movement (Task 20)

1. **`step` with `d = -1` sends WEST and returns -1** (`movement.py:227, 238`). `why_not` reads slot `head * 4 - 1`, which is the west edge of the tile before `head`, not one of head's own edges. If that edge is safe, `actions.move(ct, DIRS[-1])` sends WEST (Python's negative index). The return value is still -1, so the caller reads "no move sent". No caller passes -1: `normal_turn` calls `step(first_safe(...))` only when a legal step exists. Ported with `py_at` (hand test `movement_step_negative_direction_wraps_dirs`).
2. **`SPRINT_MAX_CHECKS <= 0` crashes every sprint that has a step to check** (`movement.py:351-352`). `range(top, max(top - SPRINT_MAX_CHECKS, 0), -1)` is then empty, and `ks[-1]` raises IndexError before the "k = 1 as a last try" is appended. The docstring promises that last try. The hyperparameter is 3, so this doesn't happen today. C++ throws `std::out_of_range` (`py_at`).

## routes (Task 22)

1. **`candidates` slices `m.nbr[hb:hb + 4]` with no head check** (`routes.py:78-79`). With head -1 the slice is `nbr[-4:0]`, which is empty, so no first step is avoided. With head <= -2 it wraps: the first-step checks run on the last tiles' neighbours instead of the head's. `plan` returns before `candidates` when head < 0, and `candidates` has no other caller, so it can't happen in a game. Ported with Python's slice bounds.

## defense (Task 23)

1. **`DEFENSE_ROOM_CHECKS <= 0` crashes `defend`** (`defense.py:221, 88`). `cands[:0]` checks nothing, so `choose` returns `(-1, NO_WAY_BACK, 0, 0)`, and `defend`'s `ends[e]` raises KeyError for e = -1 (before the DEBUG line, after the safety caches were filled). A negative cap is a Python slice from the end: `-1` checks every candidate but the last, and `-n` for n >= the candidate count checks nothing (the same crash). The hyperparameter is 8, so this doesn't happen today. C++ applies the same slice rule and throws `std::out_of_range` from `PyDict::get` (hand test `defense_choose_ranking_like_fake_choose`).
