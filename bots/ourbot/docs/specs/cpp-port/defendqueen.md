# cpp-port: defendqueen

User's request, verbatim:

> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Python: `bots/ourbot/defendqueen.py`. C++: `cpp/defendqueen.{hpp,cpp}`. State: none written except the protocol (`attacking.attack` actions, DEBUG LOG). Reads Map `enemy_view, occ, last_seen`, `intel::board.queen_xy / queen`, `safety::reach_length / _can_reach` under `policy::QUEEN`.

| Python | C++ | Hazards / edge cases |
|---|---|---|
| `threats(m, qt, now)` :44 | `vector<int> threats(const Map&, int qt, int now)` | Heads: `not occ[h] & 4` is `!(occ[h] & 4)`; skipped if already done or last_seen != now. Chebyshev box test against VISION_RADIUS on the wrapped torus; one `_can_reach` per head inside. Sort key (Chebyshev, Manhattan, tile): total order. A head on qt is no threat (_can_reach false). |
| `defend(ct, m, body, now)` :75 | `bool defend(Controller&, const Map&, const SelfBody&, int)` | queen_xy None -> false (may clear the stored queen). head < 0 or no body tiles -> false. First threat with a non-empty sprint_attack_viable: DEBUG `LOG DEFENDQ <now> <h> <qx,qy> <now - queen[2]> <len(dirs)>` then attack, true. Else false. |
