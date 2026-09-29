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
