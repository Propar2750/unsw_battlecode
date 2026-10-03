"""defendqueen.defend: a normal dragon trades into an enemy head that threatens the queen (spec docs/specs/2026-10-02-sonar.md §4)."""
import pytest

import actions
import config
import defendqueen
import enemy_length
import intel
import normal_turn
import pathfinding
import safety
from conftest import FakeCt
from helper import Team
from mapping import Map
from selfbody import SelfBody

N, E, S, W = 0, 1, 2, 3
NOW = 50
US4 = [(11, 9), (11, 10), (11, 11), (11, 12)]      # head (11, 9) facing north, length 4
QUEEN = (12, 7)                                     # the queen's stored head


@pytest.fixture(autouse=True)
def fresh():
    actions.take()
    safety.clear_cache()
    pathfinding.clear_cache()
    normal_turn._first = False
    yield


def setup(enemies=(), lengths=None, kelp=(), queen=QUEEN, queen_round=NOW, body_xys=US4, w=20, h=20):
    """A normal dragon (id 5, team A); enemies: [(xys head first, id)]; lengths: {id: (sure, n)};
    queen: the stored queen position (None: unknown)."""
    ct = FakeCt(w, h, head=body_xys[0], pearl_time=-1, dragon_id=5)
    ct.set_body(body_xys)
    for xys, did in enemies:
        ct.place(xys, did, Team.B)
    ct.kelp.update(kelp)
    m = Map(w, h)
    body = SelfBody()
    m.update(ct, NOW)
    body.update(ct, m)
    enemy_length.enemies.update(ct, m)
    for did, (sure, n) in (lengths or {}).items():
        enemy_length.enemies.table[did] = (NOW, sure, n)
    if queen is not None:
        intel.board.queen = (queen[0], queen[1], queen_round)
    return ct, m, body


NEXT_TO_US = [([(12, 9), (13, 9)], 9)]            # an enemy head next to us, 2 steps from the queen


def test_trades_into_a_threat_that_sees_and_can_reach_the_queen():
    ct, m, body = setup(NEXT_TO_US, lengths={9: (True, 8)})          # 2 free steps: reaches her
    assert defendqueen.defend(ct, m, body, NOW) is True
    assert ct.sent == ["MOVE E"]


def test_no_trade_when_the_enemy_cannot_reach_her():
    ct, m, body = setup(NEXT_TO_US, lengths={9: (True, 2)})          # 1 free step, can't pay for a 2nd
    assert defendqueen.defend(ct, m, body, NOW) is False
    assert ct.sent == []


def test_unsure_length_counts_as_a_threat():
    ct, m, body = setup(NEXT_TO_US, lengths={9: (False, 2)})         # "at least 2": 2 + 4 for the queen
    assert defendqueen.defend(ct, m, body, NOW) is True
    assert ct.sent == ["MOVE E"]


def test_no_trade_when_the_enemy_cannot_see_her():
    ct, m, body = setup(NEXT_TO_US, lengths={9: (True, 20)}, queen=(12, 2))   # 7 rows off
    assert defendqueen.defend(ct, m, body, NOW) is False


def test_no_trade_when_kelp_keeps_it_from_her():
    walls = {(12, 7, S), (12, 7, E), (12, 7, W), (12, 7, N)}
    ct, m, body = setup(NEXT_TO_US, lengths={9: (True, 20)}, kelp=walls)
    assert defendqueen.defend(ct, m, body, NOW) is False


def test_no_trade_when_our_sprint_cannot_reach_the_threat():
    # a threat right next to the queen, 6 steps from us: past SPRINT_ATTACK_MAX_STEPS
    ct, m, body = setup([([(14, 6), (14, 7)], 9)], lengths={9: (True, 8)}, queen=(14, 4))
    assert defendqueen.threats(m, m.idx(14, 4), NOW) == [m.idx(14, 6)]
    assert defendqueen.defend(ct, m, body, NOW) is False


def test_no_queen_position_no_defense():
    ct, m, body = setup(NEXT_TO_US, lengths={9: (True, 8)}, queen=None)
    assert defendqueen.defend(ct, m, body, NOW) is False


def test_a_queen_position_too_old_is_forgotten():
    ct, m, body = setup(NEXT_TO_US, lengths={9: (True, 8)}, queen_round=NOW - 3)
    assert defendqueen.defend(ct, m, body, NOW) is False
    ct, m, body = setup(NEXT_TO_US, lengths={9: (True, 8)}, queen_round=NOW - 2)
    assert defendqueen.defend(ct, m, body, NOW) is True


def test_closest_threat_to_the_queen_first():
    # two threats we can reach: (12, 9) 2 from the queen, (11, 7) next to her
    enemies = [([(12, 9), (13, 9)], 9), ([(11, 7), (10, 7)], 11)]
    ct, m, body = setup(enemies, lengths={9: (True, 8), 11: (True, 8)})
    assert defendqueen.threats(m, m.idx(*QUEEN), NOW) == [m.idx(11, 7), m.idx(12, 9)]
    assert defendqueen.defend(ct, m, body, NOW) is True
    assert ct.sent == ["MOVE NN"]


def test_debug_logs_the_trade(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    ct, m, body = setup(NEXT_TO_US, lengths={9: (True, 8)}, queen_round=NOW - 1)
    assert defendqueen.defend(ct, m, body, NOW) is True
    assert ct.logs[-1] == f"DEFENDQ {NOW} {m.idx(12, 9)} 12,7 1 1"


def test_normal_turn_defends_the_queen():
    # unsure length 2: not definitely longer than us, so the attack step leaves it to defendqueen
    ct, m, body = setup(NEXT_TO_US, lengths={9: (False, 2)})
    assert normal_turn.execute_turn(ct, m, body, NOW) == "defendqueen"
    assert ct.sent == ["MOVE E"]

