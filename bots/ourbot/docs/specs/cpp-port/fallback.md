# fallback port spec

> User (verbatim): "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

| Python | C++ (`fallback.hpp`) | Return | Hazards / edge cases |
|---|---|---|---|
| `_pick(m, body_tiles, head, now, dirs, *, pol)` :15 | `std::tuple<int,int> _pick(m, body_tiles, head, now, dirs, pol)` | (dir, code); code -1 = unchecked | no body_tiles: (dirs[0], -1); nbr<0 skipped; first ROOM returns at once; first UNKNOWN_NO_PATH kept; strict `>` on room (:35) so first of equals wins; best_room>=0 gives NO_WAY_BACK else -1 |
| `fallback_dir(..., heading=0, avoid_heads=True, *, pol)` :42 | `int fallback_dir(m, body_tiles, head, now, heading, avoid_heads, pol)` | dir, SPLIT (-2), or -1 | head<0 gives -1; order heading,+1,+3,+2 (:85); friendly pass only if pol.avoid_boxing_allies and 0 < unboxed < legal; portal_check short-circuits friendly_check (:91); its answer taken only for ROOM/UNKNOWN_NO_PATH |
| `_decide(...)` :99 | `std::tuple<int,int> _decide(...)` | (answer, code) | no clear dir: (SPLIT,-1); clear subset with NO_WAY_BACK: first clear dir whose nbr<0, else SPLIT (`next(gen, SPLIT)` :116), code -1 |
| `first_turn_dir(..., heading=0, *, pol)` :120 | `int first_turn_dir(...)` | dir, SPLIT, -1 | head<0 gives -1; first legal non-enemy step; SPLIT if legal but all flagged |

State: reads Map (`nbr`) and the safety caches via safety calls; writes only those caches. No own state.
