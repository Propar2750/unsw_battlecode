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


def test_plain_class_keeps_the_namedtuple_api():
    """Policy is a __slots__ class now (spec docs/specs/2026-10-03-cpu-cuts.md §P)."""
    import pytest
    p = policy.NORMAL._replace(room_tiles=9)
    assert p.room_tiles == 9 and policy.NORMAL.room_tiles == 50 and p.name == "NORMAL"
    assert p != policy.NORMAL and p._replace(room_tiles=50) == policy.NORMAL
    assert hash(p._replace(room_tiles=50)) == hash(policy.NORMAL)
    assert len(policy.Policy._fields) == 16
    with pytest.raises(TypeError):
        policy.Policy("X", True)
    with pytest.raises(ValueError):
        policy.NORMAL._replace(no_such_field=1)


def test_sonar_echoes_from_an_echoes_line(monkeypatch):
    import io
    import sys
    import helper
    game = helper.Game(9, 9, 10)
    ct = helper.Controller(4, helper.Team.A, helper.Direction.NORTH, helper.Vision([], [], [], None, game), 10)
    tiles = [f"{x} {y} 0 -1" for y in range(7) for x in range(7)]
    text = "\n".join(["ROUND 3", "DIR N", "LENGTH 3", "UNITS 1", "SONAR 0", "ECHOES 1 2 3 4 5"] + tiles
                     + ["PARTS 1", "A 4 3 3 N 1"] + [". " * 7] * 8 + [". " * 8] * 7) + "\n"
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))
    assert helper.update(ct, game)
    e = ct.get_sonar_echoes()
    assert (e.kelp, e.ally, e.ally_head, e.enemy, e.enemy_head) == (1, 2, 3, 4, 5)
    assert helper.SonarEchoes().enemy_head == 0
