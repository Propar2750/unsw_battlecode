"""claudehive1 rule modules: danger, trade, merge, economy, roam (CB_BOT=claudehive1)."""
import pytest

from hive.danger import max_steps, they_dive, threats, we_trade
from hive.economy import escape_split, split_size
from hive.merge import MERGE_ROUND, should_merge
from hive.roam import GOAL_ROUNDS, Roam, goal_for
from hive.trade import find_trade
from hive.view import Dragon
from tests.conftest import BOT_DIR
from tests.hive_board import add, board, idx, view_for

HIVE1_ONLY = pytest.mark.skipif(BOT_DIR.name != "claudehive1", reason="claudehive2 merges only next to the head")


def dragon(count, exact=True):
    d = Dragon(9, False)
    d.count, d.exact = count, exact
    return d


# ------------------------------------------------------------------ danger

@pytest.mark.skipif(BOT_DIR.name != "claudehive1", reason="claudehive2: long dragons need proof")
def test_trade_and_dive_rules():
    assert we_trade(3, dragon(3)) and we_trade(3, dragon(5)) and not we_trade(3, dragon(2))
    assert we_trade(9, dragon(2, exact=False))           # unknown length counts as equal
    assert they_dive(3, dragon(3)) and they_dive(3, dragon(2)) and not they_dive(3, dragon(4))
    assert not they_dive(3, dragon(4, exact=False))      # 4 visible parts: surely longer
    assert max_steps(dragon(2)) == 1 and max_steps(dragon(3)) == 2 and max_steps(dragon(9)) == 3
    assert max_steps(dragon(2, exact=False)) == 3


def test_threats_mark_reach_of_diving_heads_only():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5)])
    add(b, 1, 1, [(7, 5), (7, 6)])                       # length 2: dives, cannot sprint
    add(b, 2, 1, [(5, 2), (5, 1), (5, 0)])               # head on the window's edge: unknown
    add(b, 3, 1, [(2, 7), (2, 8), (3, 8), (4, 8), (4, 7)])   # 4 parts in view, surely longer
    v, wm = view_for(b, 0)
    t = threats(v, wm)
    assert t.penalty[idx(b, 6, 5)] == 3000               # 1 step for #1; #2 needs 4
    assert t.penalty[idx(b, 5, 4)] == 600                # 2 steps for #2
    assert idx(b, 2, 6) not in t.penalty                 # #3 is longer: it does not dive
    assert sorted(t.enemy_heads) == sorted([idx(b, 7, 5), idx(b, 5, 2), idx(b, 2, 7)])
    assert t.head_k == 3                                 # #2 sprints S S S into our head


def test_head_k_for_adjacent_diver():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5)])
    add(b, 1, 1, [(6, 5), (7, 5)])
    v, wm = view_for(b, 0)
    assert threats(v, wm).head_k == 1


# ------------------------------------------------------------------- trade

def test_adjacent_trade_when_not_longer():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5)])
    add(b, 1, 1, [(6, 5), (6, 6), (6, 7)])               # equal length
    v, wm = view_for(b, 0)
    assert find_trade(v, wm) == "MOVE E"


def test_equal_trade_every_other_round():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5)])
    add(b, 1, 1, [(6, 5), (6, 6), (6, 7)])               # equal length
    v, wm = view_for(b, 0, round_num=2)
    assert find_trade(v, wm) is None
    add(b, 1, 1, [(6, 5), (6, 6), (6, 7), (7, 7)])       # longer: always
    v, wm = view_for(b, 0, round_num=2)
    assert find_trade(v, wm) == "MOVE E"


def test_no_trade_when_longer():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5)])
    add(b, 1, 1, [(6, 5), (6, 6)])                       # shorter, whole body in view
    v, wm = view_for(b, 0)
    assert find_trade(v, wm) is None


def test_sprint_trade_needs_length():
    b = board()
    add(b, 1, 1, [(7, 5), (7, 6), (7, 7)])
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5)])               # length 3: a 2-step sprint is fine
    v, wm = view_for(b, 0)
    assert find_trade(v, wm) == "MOVE EE"
    b.dragons[0] = (0, [(5, 5), (4, 5)])                 # length 2 cannot sprint
    v, wm = view_for(b, 0)
    assert find_trade(v, wm) is None


def test_sprint_path_avoids_bodies():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5), (2, 5)])
    add(b, 1, 1, [(7, 5), (7, 6), (7, 7), (8, 7)])
    add(b, 2, 0, [(6, 4), (6, 3)])                       # an ally head north of the direct path
    b.dragons[3] = (0, [(6, 6), (6, 7)])                 # and one south; (6,5) is still free
    v, wm = view_for(b, 0)
    assert find_trade(v, wm) == "MOVE EE"
    b.dragons[4] = (0, [(6, 5), (5, 6)])                 # now (6,5) is blocked too
    b.dragons[3] = (0, [(9, 9), (9, 10)])
    v, wm = view_for(b, 0)
    assert find_trade(v, wm) is None                     # every way to (7,5) is blocked


# ------------------------------------------------------------------- merge

@HIVE1_ONLY
def test_merge_only_late_or_at_cap_next_to_longer_ally():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5)])
    add(b, 1, 0, [(6, 6), (6, 7), (6, 8)])
    v, _ = view_for(b, 0, round_num=MERGE_ROUND - 1, units=10)
    assert not should_merge(v)
    v, _ = view_for(b, 0, round_num=MERGE_ROUND, units=10)
    assert should_merge(v)
    v, _ = view_for(b, 0, round_num=5, units=64)
    assert should_merge(v)
    b.dragons[1] = (0, [(6, 6), (6, 7)])                 # equal: no merge
    v, _ = view_for(b, 0, round_num=MERGE_ROUND)
    assert not should_merge(v)


# ----------------------------------------------------------------- economy

def test_split_sizes():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5), (2, 5)])
    v, wm = view_for(b, 0, round_num=10, units=5)
    assert split_size(v, wm) == 2 and escape_split(v) == 2
    v, wm = view_for(b, 0, round_num=10, units=64)
    assert split_size(v, wm) == 0 and escape_split(v) == 0
    b.dragons[0] = (0, [(5, 5), (4, 5), (3, 5)])
    v, wm = view_for(b, 0, round_num=10, units=5)
    assert split_size(v, wm) == 0 and escape_split(v) == 0
    b.dragons[0] = (0, [(x, 5) for x in range(8, 1, -1)])     # length 7
    v, wm = view_for(b, 0, round_num=10, units=5)
    assert split_size(v, wm) == 3 and escape_split(v) == 5
    v, wm = view_for(b, 0, round_num=MERGE_ROUND, units=5)
    assert split_size(v, wm) == 0                            # late: long dragons keep growing


@pytest.mark.skipif(BOT_DIR.name != "claudehive1", reason="claudehive2: dragon 0 is a grower")
def test_late_split_only_when_alone():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5), (2, 5)])
    v, wm = view_for(b, 0, round_num=MERGE_ROUND, units=5)
    assert split_size(v, wm) == 2
    add(b, 1, 0, [(7, 7), (7, 8)])
    v, wm = view_for(b, 0, round_num=MERGE_ROUND, units=5)
    assert split_size(v, wm) == 0


# -------------------------------------------------------------------- roam

def test_roam_goal_is_kept_then_redrawn():
    b = board(30, 30)
    add(b, 0, 0, [(5, 5), (4, 5)])
    v, _ = view_for(b, 0, round_num=1)
    roam = Roam()
    g = goal_for(roam, v)
    assert 0 <= g < 900 and roam.since == 1
    v, _ = view_for(b, 0, round_num=2)
    assert goal_for(roam, v) == g or abs(g % 30 - 5) + abs(g // 30 - 5) <= 3
    v, _ = view_for(b, 0, round_num=1 + GOAL_ROUNDS)
    goal_for(roam, v)
    assert roam.since == 1 + GOAL_ROUNDS


def test_no_split_when_the_child_would_be_boxed_in():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5), (3, 6)])       # tail at (3,6)
    add(b, 1, 0, [(2, 6), (2, 7), (3, 7), (4, 7), (4, 6)])   # wraps round our tail
    v, wm = view_for(b, 0, round_num=10, units=5)
    assert split_size(v, wm) == 0
    b.dragons[1] = (0, [(8, 8), (8, 7)])
    v, wm = view_for(b, 0, round_num=10, units=5)
    assert split_size(v, wm) == 2


@HIVE1_ONLY
def test_at_the_cap_only_two_long_dragons_merge_early():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5)])
    add(b, 1, 0, [(6, 6), (6, 7), (6, 8), (7, 8)])
    v, _ = view_for(b, 0, round_num=100, units=64)
    assert not should_merge(v)
    v, _ = view_for(b, 0, round_num=MERGE_ROUND, units=64)
    assert should_merge(v)
