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

NOW = 100


@pytest.fixture(autouse=True)
def fresh():
    actions.take()
    safety.clear_cache()
    pathfinding.clear_cache()
    enemy_length.enemies.table.clear()
    normal_turn._first = False                 # an ongoing process unless a test says otherwise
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
    ct, m, body = setup(BODY3, pearls={(10, 8)})            # length 3, round 100: no split rule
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


def test_first_turn_of_the_game_is_a_full_turn():
    normal_turn._first = True
    ct, m, body = setup(BODY3, pearls={(10, 8)})
    assert normal_turn.execute_turn(ct, m, body, 0) in ("route", "pearl")   # round 0: not a child


def test_trapped_without_a_split_sends_nothing():
    # length 3 boxed in: kelp N, W, E of the head, neck south
    ct, m, body = setup(BODY3, kelp={(10, 10, 0), (10, 10, 1), (10, 10, 3)})
    assert normal_turn.execute_turn(ct, m, body, NOW) == "none"
    assert ct.sent == []
