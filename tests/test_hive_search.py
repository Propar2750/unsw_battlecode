"""claudehive1 hive/search.py: bounded searches (CB_BOT=claudehive1)."""
from hive.search import distances, reach, room
from hive.view import FOREVER
from hive.world import EDGE_KELP, EDGE_PORTAL, WorldMap
from tests.hive_board import E, N, S, W, add, board, idx, kelp, view_for


def seen_world(w, h):
    wm = WorldMap(w, h)
    wm.last_seen = [0] * (w * h)
    return wm


def test_reach_respects_vacate_times():
    wm = seen_world(8, 8)
    head = 3 * 8 + 3
    blocked = {3 * 8 + 4: 1, 3 * 8 + 2: FOREVER}         # east free from step 2; west never
    r = reach(wm, blocked, head, 100)
    assert 3 * 8 + 4 not in r.first or r.dist[3 * 8 + 4] >= 2
    assert 3 * 8 + 2 not in r.dist
    assert r.dist[2 * 8 + 3] == 1 and r.first[2 * 8 + 3] == N


def test_reach_stops_at_unseen_tiles_and_lists_them():
    wm = WorldMap(8, 8)
    for i in (3 * 8 + 3, 3 * 8 + 4):
        wm.last_seen[i] = 0
    r = reach(wm, {}, 3 * 8 + 3, 100)
    assert 3 * 8 + 5 in r.frontier           # seen (3,4) is expanded, unseen (3,5) is not
    assert 3 * 8 + 6 not in r.dist


def test_reach_lists_unlinked_portals():
    wm = seen_world(8, 8)
    wm.set_edge(3 * 8 + 3, E, EDGE_PORTAL, 9)
    r = reach(wm, {}, 3 * 8 + 3, 100)
    assert (3 * 8 + 3, E) in r.portals


def test_distances_counts_through_free_tiles_only():
    wm = seen_world(8, 8)
    wm.set_edge(0, E, EDGE_KELP)
    d = distances(wm, {2: FOREVER}, 0, 3)
    assert d[1] == 3                          # kelp between (0,0) and (1,0): around it
    assert d[8] == 1 and d[9] == 2 and 2 not in d
    assert distances(wm, {}, 0, 0) == {0: 0}


def test_room_small_pocket_and_open_space():
    b = board(10, 10)
    # a 1-wide dead end going north from (5,5): (5,4), (5,3); closed at the top
    for y in (3, 4):
        kelp(b, 5, y, E)
        kelp(b, 5, y, W)
    kelp(b, 5, 3, N)
    add(b, 0, 0, [(5, 5), (5, 6)])
    v, wm = view_for(b, 0)
    assert room(wm, v.blocked, idx(b, 5, 4), 10) == 2
    assert room(wm, v.blocked, idx(b, 6, 5), 10) == 10
    assert room(wm, v.blocked, idx(b, 5, 6), 10) == 0          # our own neck
    assert room(wm, v.blocked, idx(b, 6, 5), 1) == 1


def test_room_unseen_counts_as_open():
    wm = WorldMap(8, 8)
    wm.last_seen[0] = 0
    assert room(wm, {}, 0, 12) == 12


def test_distances_stops_once_wanted_tiles_are_found():
    wm = seen_world(30, 30)
    full = distances(wm, {}, 0, 20)
    part = distances(wm, {}, 0, 20, wanted={3, 30 * 3})
    assert part[3] == full[3] == 3 and part[90] == full[90] == 3
    assert len(part) < len(full) and max(part.values()) == 3
    one = distances(wm, {}, 0, 20, wanted={2, 9 * 30 + 9})    # second never within 2 of the first
    assert one[2] == 2 and max(one.values()) == 4


def test_distances_node_cap():
    wm = seen_world(30, 30)
    capped = distances(wm, {}, 0, 20, wanted={29 * 30 + 15}, max_nodes=50)   # never found within 20
    assert 50 <= len(capped) < 120
