import hyperparameters
import policy


def test_queen_differs_from_normal_in_exactly_the_spec_fields():
    differ = {f for f in policy.Policy._fields
              if getattr(policy.NORMAL, f) != getattr(policy.QUEEN, f)}
    assert differ == set(policy.Policy._fields)        # every field differs (spec table)


def test_values():
    assert policy.QUEEN.room_tiles == hyperparameters.QUEEN_ROOM_TILES == 75
    assert policy.NORMAL.room_tiles == hyperparameters.ROOM_TILES == 50
    assert policy.QUEEN.unsure_enemy_extra == 4 and policy.NORMAL.unsure_enemy_extra == 0
    assert not policy.QUEEN.may_trade and not policy.QUEEN.may_split
    assert policy.QUEEN.avoid_reported_enemies and not policy.NORMAL.avoid_reported_enemies


def test_for_id_queens_are_0_and_1():
    assert policy.for_id(0) is policy.QUEEN and policy.for_id(1) is policy.QUEEN
    assert policy.for_id(2) is policy.NORMAL and policy.for_id(40) is policy.NORMAL
