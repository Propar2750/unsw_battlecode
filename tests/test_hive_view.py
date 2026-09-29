"""claudehive1 hive/view.py: parsing a round block into a View (CB_BOT=claudehive1)."""
from tests.hive_board import E, add, board, idx, portal, turn_for, view_for
from hive.view import FOREVER, observe
from hive.world import EDGE_PORTAL, WorldMap


def test_own_body_vacates_from_the_tail():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5), (2, 5)])       # heading east, length 4
    v, _ = view_for(b, 0)
    assert v.head == idx(b, 5, 5) and v.length == 4 and v.facing == E
    assert v.body == [idx(b, x, 5) for x in (5, 4, 3, 2)]
    assert v.blocked[idx(b, 2, 5)] == 1                  # tail: free from step 2
    assert v.blocked[idx(b, 3, 5)] == 2
    assert v.blocked[idx(b, 4, 5)] == 3
    assert v.blocked[idx(b, 5, 5)] == 4                  # the head's own tile frees last


def test_other_dragons_count_and_exactness():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5)])
    add(b, 1, 1, [(6, 6), (6, 7), (7, 7)])               # fully inside the window
    add(b, 2, 0, [(8, 3), (9, 3), (10, 3)])              # crosses the window's edge (x=8)
    v, _ = view_for(b, 0)
    enemy, ally = v.dragons[1], v.dragons[2]
    assert not enemy.mine and enemy.head == idx(b, 6, 6) and enemy.count == 3 and enemy.exact
    assert ally.mine and ally.count == 1 and not ally.exact
    assert v.blocked[idx(b, 6, 7)] == FOREVER
    assert [d.id for d in v.heads(False)] == [1]
    assert [d.id for d in v.heads(True)] == [2]


def test_neck_behind_a_portal_is_blocked():
    # we just came east through a portal: our neck is on its far side, out of view
    b = board(20, 20)
    portal(b, 2, 2, E, 5)        # between (2,2) and (3,2)
    portal(b, 12, 12, E, 5)      # between (12,12) and (13,12)
    add(b, 0, 0, [(13, 12), (2, 2)])
    world = WorldMap(b.w, b.h)
    world.set_edge(idx(b, 2, 2), E, EDGE_PORTAL, 5)       # we saw the entry end earlier
    t = turn_for(b, 0)
    t.facing = "E"                                       # fakes cannot see through portals
    v = observe(t, world)
    neck = world.nbr[v.head * 4 + 3]
    assert neck == idx(b, 2, 2)
    assert v.blocked.get(neck, 0) >= 1


def test_window_and_pearls_are_recorded():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5)])
    b.pearls.add((6, 5))
    v, world = view_for(b, 0, round_num=7)
    assert len(v.window) == 49
    assert world.pearl[idx(b, 6, 5)] == 1
    assert world.last_seen[idx(b, 8, 8)] == 7 and world.last_seen[idx(b, 9, 5)] == -1
