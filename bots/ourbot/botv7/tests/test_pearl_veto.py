"""Pearl veto (issue #21, spec docs/specs/2026-10-02-pearl-veto.md): find_nearest_pearl
writes pearls.veto for NO_WAY_BACK candidates; find_remembered_pearl skips them until
their expiry. conftest's autouse fixture empties pearls.veto around every test."""
from policy import NORMAL
import hyperparameters
import pearls
from trapboard import blank, carve, put_pearl, see_all, stamp_self, tiles

N, E, S, W = 0, 1, 2, 3
R = hyperparameters.PEARL_VETO_ROUNDS


def near(m, head, now, body):
    return pearls.find_nearest_pearl(m, head, now, body, pol=NORMAL)


def remembered(m, head, now, body):
    return pearls.find_remembered_pearl(m, head, now, body, pol=NORMAL)


def body_at(m, xys_tail_first):
    b = tiles(m, xys_tail_first)
    stamp_self(m, b)
    return b


POCKET = [(6, 1), (6, 2), (6, 3)]                 # 1-wide dead end, mouth at (6, 4)
UP_TO_POCKET = [(6, 8), (6, 7), (6, 6)]           # head (6, 6) facing north: (6, 2) is 4 away


def pocket_board(w=12, h=12, now=1):
    """Open board, all seen in round `now`, with a kelp pocket at POCKET (as in test_pearls)."""
    m = see_all(blank(w, h, now=now))
    for x, y in POCKET:
        m.set_edge(m.idx(x, y), E, 2, -1)
        m.set_edge(m.idx(x, y), W, 2, -1)
    m.set_edge(m.idx(6, 1), N, 2, -1)
    return m


def room_and_corridor():
    """A seen room x 0..5 plus a corridor y=5 x 6..9 whose far end leads into unseen space."""
    m = blank()
    room = [(x, y) for x in range(6) for y in range(12)]
    corridor = [(x, 5) for x in range(6, 10)]
    carve(m, room + corridor, unseen=[(9, 5, E)])
    return m


# --- find_nearest_pearl records ---

def test_no_way_back_candidate_is_vetoed_and_room_pick_is_not():
    m = pocket_board()
    trap = put_pearl(m, 6, 2)                     # 4 away, inside the pocket: NO_WAY_BACK
    safe = put_pearl(m, 1, 6)                     # 5 away, open ground: ROOM
    got = near(m, m.idx(6, 6), 1, body_at(m, UP_TO_POCKET))
    assert got[0] == safe
    assert pearls.veto == {trap: 1 + R}


def test_veto_expiry_is_overwritten_while_still_no_way_back():
    m = pocket_board()
    trap = put_pearl(m, 6, 2)
    body = body_at(m, UP_TO_POCKET)
    assert near(m, m.idx(6, 6), 1, body) is None
    assert pearls.veto == {trap: 1 + R}
    assert near(m, m.idx(6, 6), 5, body) is None
    assert pearls.veto == {trap: 5 + R}


def test_candidates_after_the_first_room_are_not_judged():
    m = pocket_board()
    put_pearl(m, 6, 2)                            # 4 away, in the pocket, but never checked
    first = put_pearl(m, 5, 6)                    # 1 west: ROOM, returned first
    got = near(m, m.idx(6, 6), 1, body_at(m, UP_TO_POCKET))
    assert got[0] == first
    assert pearls.veto == {}


def test_unknown_no_path_candidate_is_not_vetoed():
    m = room_and_corridor()
    put_pearl(m, 8, 5)                            # 3 away, only exit unseen: UNKNOWN_NO_PATH
    room = put_pearl(m, 5, 9)                     # 4 away, in the seen room
    got = near(m, m.idx(5, 5), 1, body_at(m, [(3, 5), (4, 5), (5, 5)]))
    assert got[0] == room
    assert pearls.veto == {}


def test_unknown_first_step_check_never_vetoes():
    # taken by its first step, and refused by its first step: neither writes the veto
    m = room_and_corridor()
    put_pearl(m, 8, 5)
    assert near(m, m.idx(3, 5), 1, body_at(m, [(1, 5), (2, 5), (3, 5)]))[0] == m.idx(8, 5)
    assert pearls.veto == {}
    m = room_and_corridor()
    put_pearl(m, 8, 5)
    assert near(m, m.idx(5, 5), 1, body_at(m, [(3, 5), (4, 5), (5, 5)])) is None
    assert pearls.veto == {}


def test_near_search_ignores_the_veto():
    m = pocket_board()
    i = put_pearl(m, 1, 6)                        # 5 away, ROOM
    pearls.veto[i] = 1 + R
    assert near(m, m.idx(6, 6), 1, body_at(m, UP_TO_POCKET))[0] == i


# --- find_remembered_pearl skips ---

SOUTH_TAIL = [(5, 7), (5, 6), (5, 5)]      # head (5, 5) facing north


def big(now=10):
    """30x30 open board, all seen in round `now`, head (5, 5) facing north (len 3)."""
    m = see_all(blank(30, 30, now=now))
    return m, body_at(m, SOUTH_TAIL)


def test_remembered_skips_vetoed_tile_through_expiry_round():
    m, body = big(now=10)
    i = put_pearl(m, 13, 5)                       # 8 east
    pearls.veto[i] = 12
    assert remembered(m, m.idx(5, 5), 12, body) is None       # now == expiry: still vetoed
    got = remembered(m, m.idx(5, 5), 13, body)                # expiry + 1: a candidate again
    assert got is not None and got[0] == i and got[1] == 8


def test_remembered_takes_next_pearl_past_a_vetoed_one():
    m, body = big(now=10)
    vetoed = put_pearl(m, 13, 5)                  # 8 east
    farther = put_pearl(m, 16, 5)                 # 11 east
    assert remembered(m, m.idx(5, 5), 10, body)[0] == vetoed
    pearls.veto[vetoed] = 10 + R
    got = remembered(m, m.idx(5, 5), 10, body)
    assert got is not None and got[0] == farther and got[1] == 11 and got[2][0] == E


# --- issue #21: the pocket crossing the 5/6-step boundary ---

def stripes_like(now=10):
    """30x30 open board with the kelp pocket (pearl on (6, 2)) and an open-ground pearl
    on (13, 8). Built afresh per turn so each turn stamps its own body."""
    m = pocket_board(30, 30, now=now)
    trap = put_pearl(m, 6, 2)
    outside = put_pearl(m, 13, 8)
    return m, trap, outside


def test_issue21_remembered_picks_outside_pearl_not_the_vetoed_pocket():
    # turn 1: head (6, 6), the pocket pearl is 4 away; the near search rates it NO_WAY_BACK
    m, trap, outside = stripes_like()
    body = body_at(m, UP_TO_POCKET)
    assert near(m, m.idx(6, 6), 10, body) is None
    assert pearls.veto == {trap: 10 + R}
    # turn 2: one step back, head (6, 8): the pocket pearl is 6 away, the outside one 7
    m, trap, outside = stripes_like()
    body = body_at(m, [(6, 10), (6, 9), (6, 8)])
    head = m.idx(6, 8)
    assert near(m, head, 11, body) is None        # nothing within PEARL_RADIUS
    got = remembered(m, head, 11, body)
    assert got is not None and got[0] == outside and got[1] == 7
    # without the veto it would walk back into the pocket (the circling in match 870468)
    pearls.veto.clear()
    assert remembered(m, head, 11, body)[0] == trap
