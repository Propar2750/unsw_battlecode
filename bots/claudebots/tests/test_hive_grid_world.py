"""claudehive1 hive/grid.py and hive/world.py (CB_BOT=claudehive1)."""
from hive.grid import build_step_table, manhattan, step
from hive.world import BLOCKED, EDGE_KELP, EDGE_OPEN, EDGE_PORTAL, UNLINKED, WorldMap


def test_step_table_matches_step():
    for w, h in ((5, 3), (10, 10), (1, 4)):
        table = build_step_table(w, h)
        assert table == [step(i, d, w, h) for i in range(w * h) for d in range(4)]


def test_manhattan_wraps():
    w, h = 10, 8
    assert manhattan(0, 9, w, h) == 1            # (0,0) - (9,0) across the wrap
    assert manhattan(0, 7 * w, w, h) == 1        # (0,0) - (0,7)
    assert manhattan(12, 12, w, h) == 0


def test_kelp_blocks_both_sides_and_is_idempotent():
    wm = WorldMap(6, 6)
    wm.set_edge(7, 1, EDGE_KELP)                 # east side of (1,1)
    assert wm.nbr[7 * 4 + 1] == BLOCKED and wm.nbr[8 * 4 + 3] == BLOCKED
    wm.set_edge(7, 1, EDGE_OPEN)                 # a later contradiction never overwrites
    assert wm.edge[7 * 4 + 1] == EDGE_KELP


def test_portal_links_after_second_end():
    w = 8
    wm = WorldMap(w, 8)
    a = 1 * w + 1                                # (1,1), portal on its east side
    c = 5 * w + 5                                # (5,5), portal on its east side
    wm.set_edge(a, 1, EDGE_PORTAL, 7)
    assert wm.nbr[a * 4 + 1] == UNLINKED
    wm.set_edge(c, 1, EDGE_PORTAL, 7)
    # east out of (1,1) comes out east of the other edge, onto (6,5); and back
    assert wm.nbr[a * 4 + 1] == 5 * w + 6
    assert wm.nbr[(5 * w + 6) * 4 + 3] == a
    assert wm.nbr[(1 * w + 2) * 4 + 3] == c      # west out of (2,1) onto (5,5)


def test_set_tile_edges_open_writes_both_slots():
    wm = WorldMap(4, 4)
    wm.set_tile_edges(5, [EDGE_OPEN, EDGE_KELP, EDGE_OPEN, EDGE_OPEN], [-1] * 4)
    assert wm.edge[1 * 4 + 2] == EDGE_OPEN       # (1,0) south = (1,1) north
    assert wm.nbr[5 * 4 + 1] == BLOCKED


def test_has_pearl_uses_spawn_countdown():
    wm = WorldMap(4, 4)
    wm.last_seen[3] = 10
    wm.next_spawn[3] = 14
    assert not wm.has_pearl(3, 13)
    assert wm.has_pearl(3, 14)
    wm.pearl[5] = 1
    assert wm.has_pearl(5, 0)
    assert not wm.has_pearl(6, 99)               # never seen
