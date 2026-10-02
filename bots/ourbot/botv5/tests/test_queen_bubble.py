"""The queen's 3x3 bubble and no portals for the queen (spec docs/specs/2026-10-02-queen-bubble.md)."""
import pytest

import enemy_length
import hyperparameters
import movement
import pathfinding
import safety
from policy import NORMAL, QUEEN
from trapboard import blank, see_all, tiles

N, E, S, W = 0, 1, 2, 3
NOW = 5


@pytest.fixture(autouse=True)
def fresh():
    safety.clear_cache()
    pathfinding.clear_cache()
    enemy_length.enemies.table.clear()
    yield


def open_board(w=20, h=20):
    m = see_all(blank(w, h, now=NOW))
    m.my_team = 0
    return m


def column(m, n, head=(5, 7)):
    """Our body, n long, straight south of head (facing north): tail first."""
    x, y = head
    return tiles(m, [(x, (y + n - 1 - i) % m.h) for i in range(n)])


# --- §1 the bubble ------------------------------------------------------------

def test_policy_sprint_radius():
    assert NORMAL.sprint_radius == 3                           # VISION_RADIUS: the 7x7 view
    assert QUEEN.sprint_radius == hyperparameters.QUEEN_SPRINT_RADIUS == 1


def test_queen_straight_sprint_is_cut_to_one_step():
    m = open_board()
    body = column(m, 9)                                        # 3 free steps
    assert movement.sprint_steps(m, body, body[-1], [N] * 3, NOW, pol=NORMAL) == [N] * 3
    assert movement.sprint_steps(m, body, body[-1], [N] * 3, NOW, pol=QUEEN) == [N]


def test_queen_l_shaped_sprint_keeps_two_steps_inside_the_3x3():
    m = open_board()
    body = column(m, 9)
    # (5, 7) -> N (5, 6) -> E (6, 6), a corner of the 3x3 -> E (7, 6) is 2 away: cut
    assert movement.sprint_steps(m, body, body[-1], [N, E, E], NOW, pol=NORMAL) == [N, E, E]
    assert movement.sprint_steps(m, body, body[-1], [N, E, E], NOW, pol=QUEEN) == [N, E]


def test_queen_bubble_wraps_round_the_board():
    m = open_board()
    body = column(m, 9, head=(0, 7))                           # head on the west edge
    # W wraps to (19, 7), 1 away; N to (19, 6), still a corner; W to (18, 6) is 2 away
    assert movement.sprint_steps(m, body, body[-1], [W, N, W], NOW, pol=QUEEN) == [W, N]


def test_queen_sprint_sends_one_step_on_a_straight_path():
    from conftest import FakeCt
    m = open_board()
    body = column(m, 9)
    ct = FakeCt(20, 20, head=(5, 7))
    assert movement.sprint(ct, m, body, body[-1], [N] * 3, NOW, pol=QUEEN) == [N]
    assert ct.sent == ["MOVE N"]
