"""normal_turn.execute_turn: attack, defend the queen, pearl or split, explore, fallback (spec 2026-10-02 §5)."""
import pytest

import actions
import attacking
import defendqueen
import enemy_length
import hyperparameters
import normal_turn
import pathfinding
import safety
import splitting
from conftest import FakeCt
from mapping import Map
from selfbody import SelfBody

NOW = 150                                      # past SPLIT_FREE_UNTIL_ROUND (125): split rule 1 is off


@pytest.fixture(autouse=True)
def fresh():
    actions.take()
    safety.clear_cache()
    pathfinding.clear_cache()
    enemy_length.enemies.table.clear()
    normal_turn._first = False                 # an ongoing process unless a test says otherwise
    normal_turn._load_rest()                     # its planning modules, as on any turn but the first
    yield


def setup(body_xys, pearls=(), kelp=(), w=20, h=20):
    ct = FakeCt(w, h, head=body_xys[0], pearl_time=-1, dragon_id=5)
    ct.set_body(body_xys)
    ct.pearls.update(pearls)
    ct.kelp.update(kelp)
    m = Map(w, h)
    body = SelfBody()
    m.update(ct, NOW)
    body.update(ct, m)
    enemy_length.enemies.update(ct, m)
    return ct, m, body


BODY3 = [(10, 10), (10, 11), (10, 12)]       # head (10, 10) facing north


def test_attack_comes_first(monkeypatch):
    monkeypatch.setattr(attacking, "find_attack", lambda *a: [0])
    monkeypatch.setattr(splitting, "decide", lambda *a, **k: 2)
    ct, m, body = setup(BODY3)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "attack"
    assert ct.sent == ["MOVE N"]


def test_defend_queen_before_pearls(monkeypatch):
    monkeypatch.setattr(defendqueen, "defend", lambda *a: True)
    ct, m, body = setup(BODY3, pearls={(10, 9)})
    assert normal_turn.execute_turn(ct, m, body, NOW) == "defendqueen"
    assert ct.sent == []


def test_split_when_splitting_says_so(monkeypatch):
    monkeypatch.setattr(splitting, "decide", lambda *a, **k: 2)
    ct, m, body = setup(BODY3, pearls={(10, 9)})
    assert normal_turn.execute_turn(ct, m, body, NOW) == "split"
    assert ct.sent == ["SPLIT 2"]


def test_pearl_when_no_split():
    ct, m, body = setup(BODY3, pearls={(10, 8)})            # length 3, round 150: no split rule
    assert normal_turn.execute_turn(ct, m, body, NOW) in ("route", "pearl")
    assert ct.sent == ["MOVE N"]


def test_explore_then_fallback(monkeypatch):
    ct, m, body = setup(BODY3)                               # no pearls; unseen tiles beyond the view
    assert normal_turn.execute_turn(ct, m, body, NOW) == "explore"
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)
    ct, m, body = setup(BODY3)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "fallback"


def test_split_childs_first_turn_takes_an_adjacent_pearl():
    normal_turn._first = True
    ct, m, body = setup(BODY3, pearls={(9, 10)})             # pearl west of the head, heading north
    assert normal_turn.execute_turn(ct, m, body, NOW) == "first"
    assert ct.sent == ["MOVE W"]


def test_first_turn_of_the_game_is_cheap_too():
    # round 0 is a process's first turn as well: imports cost ~50M, so no full planning
    normal_turn._first = True
    ct, m, body = setup(BODY3, pearls={(10, 8)})
    assert normal_turn.execute_turn(ct, m, body, 0) == "first"
    assert ct.sent == ["MOVE N"]


def test_trapped_without_a_split_sends_nothing():
    # length 3 boxed in: kelp N, W, E of the head, neck south
    ct, m, body = setup(BODY3, kelp={(10, 10, 0), (10, 10, 1), (10, 10, 3)})
    assert normal_turn.execute_turn(ct, m, body, NOW) == "none"
    assert ct.sent == []


def test_trapped_splits_off_all_but_2_before_dying():
    body5 = [(10, 10), (10, 11), (10, 12), (10, 13), (10, 14)]
    ct, m, body = setup(body5, kelp={(10, 10, 0), (10, 10, 1), (10, 10, 3)})
    assert normal_turn.execute_turn(ct, m, body, NOW) == "split"
    assert ct.sent == ["SPLIT 3"]


def test_first_turn_with_no_legal_step_splits():
    normal_turn._first = True
    body4 = [(10, 10), (10, 11), (10, 12), (10, 13)]
    ct, m, body = setup(body4, kelp={(10, 10, 0), (10, 10, 1), (10, 10, 3)})
    assert normal_turn.execute_turn(ct, m, body, NOW) == "split"
    assert ct.sent == ["SPLIT 2"]


def test_doomed_by_the_queens_distress_sends_nothing(monkeypatch):
    import communication
    import config
    import intel
    monkeypatch.setattr(config, "DEBUG", True)
    normal_turn._first = True                                    # before the first-turn step too
    ct, m, body = setup(BODY3, pearls={(10, 9)})
    ct.sonar_in = [communication.encode_distress([5])]           # setup's dragon is id 5
    intel.board.update(ct, m, NOW, normal_turn.POL)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "distress-die"
    assert ct.sent == []
    assert ct.logs[-1] == f"DISTRESS die {NOW} 5"


# --- attack: the enemy queen (head only), then a definitely-longer enemy, then the chase

from helper import Team  # noqa: E402


def with_enemy(body_xys, enemy_xys, enemy_id, pearls=()):
    ct = FakeCt(20, 20, head=body_xys[0], pearl_time=-1, dragon_id=5)
    ct.set_body(body_xys)
    ct.place(enemy_xys, enemy_id, Team.B)
    ct.pearls.update(pearls)
    m = Map(20, 20)
    body = SelfBody()
    m.update(ct, NOW)
    body.update(ct, m)
    enemy_length.enemies.update(ct, m)
    return ct, m, body


def test_kills_the_enemy_queen_at_any_length():
    # we are team A and the enemy queen is id 1 (the local id order); her head is right in front of ours, and she is longer
    queen = [(10, 9), (10, 8), (10, 7), (10, 6), (10, 5)]
    ct, m, body = with_enemy(BODY3, queen, 1)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "attack-queen"
    assert ct.sent == ["MOVE N"]


def test_kills_the_enemy_queen_with_id_0_too():
    # spec 2026-10-02-queen-id.md §5.3: we are team A, but on the ladder the enemy queen can hold id 0
    queen = [(10, 9), (10, 8), (10, 7), (10, 6), (10, 5)]
    ct, m, body = with_enemy(BODY3, queen, 0)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "attack-queen"
    assert ct.sent == ["MOVE N"]


def test_does_not_attack_an_ordinary_enemy_that_is_not_longer():
    ct, m, body = with_enemy(BODY3, [(10, 9), (10, 8)], 7)       # id 7, length 2: not the queen, not longer
    assert normal_turn.execute_turn(ct, m, body, NOW) not in ("attack", "attack-queen")


def test_chases_the_enemy_queen_out_of_reach():
    # her head (13, 10) is 3 steps east: a length-3 dragon can't pay for that sprint, so it closes in
    queen = [(13, 10), (14, 10), (15, 10)]
    ct, m, body = with_enemy(BODY3, queen, 1)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "chase"
    assert ct.sent == ["MOVE E"]


def test_no_chase_with_only_her_body_in_view():
    # her head (10, 5) is out of view (5 north); only the tail end of her body is in view
    queen = [(10, 5), (10, 6), (10, 7)]
    ct, m, body = with_enemy(BODY3, queen, 1)
    assert normal_turn.execute_turn(ct, m, body, NOW) not in ("chase", "attack-queen")
