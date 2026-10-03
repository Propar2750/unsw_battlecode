import hyperparameters
import policy


def test_queen_differs_from_normal_in_exactly_the_spec_fields():
    differ = {f for f in policy.Policy._fields
              if getattr(policy.NORMAL, f) != getattr(policy.QUEEN, f)}
    # every field differs (spec table) except may_split: the queen splits by the normal rules
    # too (docs/specs/2026-10-02-queen-split.md)
    assert differ == set(policy.Policy._fields) - {"may_split"}


def test_values():
    assert policy.QUEEN.room_tiles == hyperparameters.QUEEN_ROOM_TILES == 75
    assert policy.NORMAL.room_tiles == hyperparameters.ROOM_TILES == 50
    assert policy.QUEEN.unsure_enemy_extra == 4 and policy.NORMAL.unsure_enemy_extra == 0
    assert not policy.QUEEN.may_trade and policy.QUEEN.may_split and policy.NORMAL.may_split
    assert policy.QUEEN.avoid_reported_enemies and not policy.NORMAL.avoid_reported_enemies
    assert policy.QUEEN.avoid_portal_tiles and not policy.NORMAL.avoid_portal_tiles
    assert policy.NORMAL.explore_ally_penalty == hyperparameters.EXPLORE_ALLY_PENALTY == 3
    assert policy.QUEEN.explore_ally_penalty == 0


def test_for_id_queens_are_0_and_1():
    assert policy.for_id(0) is policy.QUEEN and policy.for_id(1) is policy.QUEEN
    assert policy.for_id(2) is policy.NORMAL and policy.for_id(40) is policy.NORMAL
