"""Endgame merge with the queen first (spec docs/specs/2026-10-02-attack-merge.md §2)."""
import pytest

import actions
import communication
import enemy_length
import intel
import merge
import normal_turn
import pathfinding
import queen_turn
import safety
from conftest import FakeCt
from helper import Direction
from mapping import Map
from policy import NORMAL, QUEEN
from selfbody import SelfBody

END = 450                      # inside the last MERGE_ROUNDS (75) rounds of 500
BODY3 = [(10, 10), (10, 11), (10, 12)]


@pytest.fixture(autouse=True)
def fresh():
    actions.take()
    safety.clear_cache()
    pathfinding.clear_cache()
    enemy_length.enemies.table.clear()
    communication.merge_target.best = None
    normal_turn._first = False
    queen_turn._first = False
    yield


def setup(now, dragon_id=5, body_xys=BODY3, sonar=()):
    """As main's turn start: map, body, then the sonar inbox (intel.board.update)."""
    ct = FakeCt(30, 30, head=body_xys[0], pearl_time=-1, dragon_id=dragon_id)
    ct.set_body(body_xys)
    ct.sonar_in = list(sonar)
    m = Map(30, 30)
    body = SelfBody()
    m.update(ct, now)
    body.update(ct, m)
    intel.board.update(ct, m, now, QUEEN if dragon_id <= 1 else NORMAL)
    return ct, m, body


def sent_words(ct):
    return [communication.decode(int(s.split()[2])) for s in ct.sent if s.startswith("SONAR")]


def after_a_move(ct, m, body):
    actions.move(ct, Direction.NORTH)
    body.predict(ct, m)
    ct.sent.clear()


def test_queen_broadcasts_her_position_in_the_endgame_heard_as_the_max_length():
    ct, m, body = setup(END, dragon_id=0)
    after_a_move(ct, m, body)
    intel.board.send(ct, m, body, END, QUEEN)
    word = communication.encode_queen(10, 9, END)
    assert sent_words(ct) == [communication.decode(word)] * 4
    setup(END, sonar=[word])                                          # a normal dragon hears it
    assert intel.board.merge_msgs == [(10, 9, communication.MAX_LENGTH)]


def test_normal_dragon_sends_no_status_before_the_endgame():
    ct, m, body = setup(400)
    after_a_move(ct, m, body)
    intel.board.send(ct, m, body, 400, NORMAL)
    assert ct.sent == []


def test_normal_dragon_broadcasts_its_real_length():
    ct, m, body = setup(END)
    after_a_move(ct, m, body)
    intel.board.send(ct, m, body, END, NORMAL)
    assert sent_words(ct) == [(communication.TYPE_STATUS, 10, 9, 3)] * 4


def test_normal_dragon_suicides_next_to_the_queen():
    word = communication.encode_queen(12, 9, END)                     # the queen, 2 tiles away
    ct, m, body = setup(END, sonar=[word])
    assert normal_turn.execute_turn(ct, m, body, END) == "merge-suicide"
    assert ct.sent == []


def test_normal_dragon_walks_towards_the_queen_out_of_range():
    word = communication.encode_queen(10, 20, END)                    # 10 tiles south, out of vision
    ct, m, body = setup(END, sonar=[word])
    assert normal_turn.execute_turn(ct, m, body, END) == "merge-walk"
    assert len(ct.sent) == 1 and ct.sent[0].startswith("MOVE")


def test_the_queen_is_the_merge_target_over_a_longer_normal_ally():
    near_normal = communication.encode_status(10, 22, 50)
    queen = communication.encode_queen(20, 10, END)
    ct, m, body = setup(END, sonar=[queen, near_normal])
    merge.suicide_now(ct, m, END)
    assert communication.merge_target.get(END, 3) == (20, 10)


def test_queen_never_merges():
    word = communication.encode_status(12, 9, communication.MAX_LENGTH)     # even a "longer" message next to her
    ct, m, body = setup(END, dragon_id=0, sonar=[word])
    assert queen_turn.execute_turn(ct, m, body, END) not in ("merge-suicide", "merge-walk", "none")
    assert ct.sent and ct.sent[0].startswith("MOVE")
