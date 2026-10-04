# Not ported: queen_turn group (test_queen_turn.py, test_queen_bubble.py, test_queen_cpu.py)

| file | test | reason |
|---|---|---|
| test_queen_turn.py | test_defense_goes_first | monkeypatches defense.defend; no C++ seam (the patch returns True without sending anything and the test asserts `ct.sent == []`; the real defend always sends a move when it returns True) |
| test_queen_turn.py | test_defense_acting_wins_over_the_split | monkeypatches defense.defend; no C++ seam (same as above: True with nothing sent) |

Ported on a changed board or with a stand-in for a monkeypatch/spy (each explained in a comment in the .cp; Python passes on the changed board too):
- `no_rule_split` (patched `splitting.decide` -> 0): `hp::SPLIT_UNTIL_ROUND = 0`, so the real decide returns 0 before any log.
- `test_runs_with_the_least_risky_move_when_every_step_is_in_enemy_reach` (patched `fallback.fallback_dir` -> SPLIT): an enemy head added whose reach covers all three of her steps, so the real fallback_dir returns SPLIT.
- `test_no_split_when_an_enemy_in_view_can_reach_her_tile` (patched `defense.defend` -> False): the enemy sits in a kelp pocket that opens only onto her tail, so the real defend returns False and only the split guard (body after the split) sees it reach her.
- `test_split_when_the_enemy_in_view_cannot_reach_her_tile` (patched `defense.defend` -> False): same board; the real defend returns False.
- `test_split_guard_checks_her_body_after_the_split` (spy on `safety.enemy_check`): reads the argument from enemy_check's cache key; a far enemy is added in view so enemy_check gets past its empty-view early return.
- `test_no_strategic_split_from_round_75` (spy on `splitting.decide`): with DEBUG on, decide on this board always logs `SPLIT ...`, so no such log means it was never called.
- Issue #9 rewrites (the first turn runs the normal chain): `test_queens_first_turn_is_cheap_and_takes_an_adjacent_pearl` (now "route", MOVE W), `test_queens_first_turn_splits_only_with_no_legal_step` (now step 1b's split, SPLIT 2), `test_first_turn_trapped_by_a_friendly_calls_distress` (now step 1b's split, no distress), `test_first_turn_never_takes_the_split_step` (now "split", SPLIT 2).
