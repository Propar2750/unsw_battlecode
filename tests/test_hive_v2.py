"""claudehive2-only rules (CB_BOT=claudehive2); skipped for every other bot."""
import pytest

from tests.conftest import BOT_DIR

if BOT_DIR.name != "claudehive2":
    pytest.skip("claudehive2-only tests", allow_module_level=True)

from hive.brain import decide  # noqa: E402
from hive.danger import threats  # noqa: E402
from hive.roam import Roam  # noqa: E402
from hive.steer import choose_step, farmable  # noqa: E402
from tests.hive_board import E, N, S, W, add, board, kelp, view_for  # noqa: E402


def pocket(b, x, y_top, y_bottom):
    """A 1-wide dead end in column x from y_top (closed) down to y_bottom (open below)."""
    for y in range(y_top, y_bottom + 1):
        kelp(b, x, y, E)
        kelp(b, x, y, W)
    kelp(b, x, y_top, N)


def step_of(b, did, **kw):
    v, wm = view_for(b, did, **kw)
    return choose_step(v, wm, threats(v, wm)), v


# ------------------------------------------------------------ pocket farming

def test_farmable_needs_food_length_and_a_unit_slot():
    assert farmable(2, 2, 10, 64)
    assert not farmable(2, 1, 10, 64)                    # one pearl does not pay for the stub
    assert not farmable(9, 5, 10, 64)                    # too long
    assert not farmable(2, 2, 63, 64)                    # no slot for the way-out split


def test_short_dragon_farms_a_pocket_with_two_pearls():
    b = board()
    pocket(b, 5, 2, 4)                                   # (5,2)..(5,4), open to (5,5)
    add(b, 0, 0, [(5, 5), (5, 6), (6, 6)])
    b.pearls.update({(5, 3), (5, 2)})
    c, _ = step_of(b, 0)
    assert c.d == N and not c.trapped and c.food == 2


def test_a_farmed_pocket_is_eaten_out_before_the_split():
    b = board()
    pocket(b, 5, 1, 4)                                   # 4 tiles
    add(b, 0, 0, [(5, 3), (5, 4), (5, 5), (5, 6)])       # length 4, inside, one pearl left ahead
    b.pearls.add((5, 1))
    v, wm = view_for(b, 0, round_num=20, units=3)
    assert decide(v, wm, Roam()) == "MOVE N"


def test_fountain_tiles_count_as_food():
    b = board()
    pocket(b, 5, 2, 4)
    add(b, 0, 0, [(5, 5), (5, 6), (6, 6)])
    b.countdown[(5, 2)] = 1                              # due next round (a fountain tile)
    b.countdown[(5, 3)] = 1
    c, _ = step_of(b, 0)
    assert c.d == N and c.food == 2


# ------------------------------------------------------------ merge: feed next to the head

from hive.merge import FINAL_ROUND, MERGE_ROUND, feed_target, should_merge  # noqa: E402


def test_merge_only_next_to_a_longer_teammates_head():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5)])
    add(b, 1, 0, [(6, 6), (6, 7), (6, 8)])               # longer, head 2 away (diagonal)
    v, _ = view_for(b, 0, round_num=MERGE_ROUND, units=10)
    assert feed_target(v).id == 1 and not should_merge(v)
    v, _ = view_for(b, 0, round_num=FINAL_ROUND, units=10)
    assert should_merge(v)                               # no time left to walk
    b.dragons[1] = (0, [(6, 5), (7, 5), (8, 5)])          # head next to ours
    v, _ = view_for(b, 0, round_num=MERGE_ROUND - 1, units=10)
    assert not should_merge(v)
    v, _ = view_for(b, 0, round_num=MERGE_ROUND, units=10)
    assert should_merge(v)
    v, _ = view_for(b, 0, round_num=100, units=64)
    assert should_merge(v)                               # at the cap, a 2-long frees a slot
    b.dragons[1] = (0, [(6, 5), (7, 5)])                  # equal: never
    v, _ = view_for(b, 0, round_num=FINAL_ROUND, units=10)
    assert feed_target(v) is None and not should_merge(v)


def test_feeder_walks_to_the_longer_teammate():
    b = board()
    add(b, 0, 0, [(5, 5), (5, 6)])                       # facing N
    add(b, 1, 0, [(8, 6), (8, 7), (8, 8), (7, 8)])       # longer, 4 steps away
    v, wm = view_for(b, 0, round_num=MERGE_ROUND, units=10)
    assert decide(v, wm, Roam()) == "MOVE E"


# ------------------------------------------------------------ split reserve below the cap

from hive.economy import escape_split, split_size  # noqa: E402


def test_voluntary_splits_stop_two_below_the_cap_escape_splits_do_not():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5), (2, 5)])
    v, wm = view_for(b, 0, round_num=20, units=61)
    assert split_size(v, wm) == 2
    v, wm = view_for(b, 0, round_num=20, units=62)
    assert split_size(v, wm) == 0 and escape_split(v) == 2


# ------------------------------------------------------------ long dragons do not gamble

from hive.danger import LONG, keeps_away, we_trade  # noqa: E402
from hive.view import Dragon  # noqa: E402


def _enemy(count, exact):
    d = Dragon(9, False)
    d.count, d.exact = count, exact
    return d


def test_long_dragon_trades_only_proven_longer_enemies_and_fears_all():
    assert we_trade(3, _enemy(2, False))                 # short: unknown counts as equal
    assert not we_trade(LONG, _enemy(LONG - 1, False))   # long: partial body is no proof
    assert we_trade(LONG, _enemy(LONG, False))
    assert not keeps_away(3, _enemy(5, True))
    assert keeps_away(LONG, _enemy(LONG + 5, True))


# ------------------------------------------------------------ growers

from hive.economy import GROW_EVERY, GROW_LEN, GROW_ROUND, is_grower  # noqa: E402


def test_growers_keep_their_length_from_grow_round():
    b = board()
    add(b, 1, 0, [(5, 5), (4, 5), (3, 5), (2, 5)])       # id 1: not picked by id
    v, wm = view_for(b, 1, round_num=GROW_ROUND, units=5)
    assert not is_grower(v) and split_size(v, wm) == 2
    b.dragons[GROW_EVERY] = b.dragons.pop(1)              # id GROW_EVERY: picked
    v, wm = view_for(b, GROW_EVERY, round_num=GROW_ROUND, units=5)
    assert is_grower(v) and split_size(v, wm) == 0
    v, wm = view_for(b, GROW_EVERY, round_num=GROW_ROUND - 1, units=5)
    assert not is_grower(v)
    b.dragons[1] = (0, [(x, 5) for x in range(5, 5 - GROW_LEN, -1)])
    v, wm = view_for(b, 1, round_num=GROW_ROUND, units=5)
    assert is_grower(v) and split_size(v, wm) == 0
