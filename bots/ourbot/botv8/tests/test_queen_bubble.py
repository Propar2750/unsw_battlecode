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


# --- §2 no portals for the queen ---------------------------------------------

def portal_pair(m, a=(5, 5), b=(14, 15), pid=7):
    """A linked portal on the east edges of a and b: east from a lands east of b ((15, 15)), 20 walking steps away."""
    m.set_edge(m.idx(*a), E, 3, pid)
    m.set_edge(m.idx(*b), E, 3, pid)
    return m.idx(b[0] + 1, b[1])


def test_policy_cross_portals():
    assert NORMAL.cross_portals is True
    assert QUEEN.cross_portals is False


def test_queen_why_not_refuses_linked_and_unknown_portals():
    m = open_board()
    head = m.idx(5, 5)
    exit_ = portal_pair(m)
    assert m.nbr[head * 4 + E] == exit_
    assert movement.why_not(m, head, E, NOW, pol=NORMAL) == ""
    assert movement.why_not(m, head, E, NOW, pol=QUEEN) == "portal"
    assert movement.why_not(m, head, N, NOW, pol=QUEEN) == ""      # standing next to it is fine
    m.set_edge(head, W, 3, 8)                                      # exit unknown
    assert movement.why_not(m, head, W, NOW, pol=NORMAL) == ""
    assert movement.why_not(m, head, W, NOW, pol=QUEEN) == "portal"
    assert movement.first_safe(m, head, E, NOW, pol=QUEEN) == S    # E and W refused; right of E is S


def test_queen_sprint_stops_before_a_portal():
    m = open_board()
    portal_pair(m, a=(5, 6))                                       # east of (5, 6), the 1st step's tile
    body = column(m, 9)                                            # head (5, 7)
    assert movement.sprint_steps(m, body, body[-1], [N, E], NOW, pol=NORMAL) == [N, E]
    no_side = QUEEN._replace(avoid_portal_tiles=False)
    assert movement.sprint_steps(m, body, body[-1], [N, E], NOW, pol=no_side) == [N]
    # (5, 6) has the portal edge: the queen won't end there either (queen-survival spec §1)
    assert movement.sprint_steps(m, body, body[-1], [N, E], NOW, pol=QUEEN) == []
    m = open_board()
    portal_pair(m, a=(5, 7))                                       # the first step is the crossing
    assert movement.sprint_steps(m, body, body[-1], [E, N], NOW, pol=NORMAL) == [E, N]
    assert movement.sprint_steps(m, body, body[-1], [E, N], NOW, pol=QUEEN) == []


def test_bfs_without_portals_does_not_cross_and_is_cached_apart():
    m = open_board()
    head = m.idx(5, 5)
    exit_ = portal_pair(m)
    assert pathfinding.bfs(m, head, NOW).dist_to(exit_) == 1
    assert pathfinding.bfs(m, head, NOW, portals=False).dist_to(exit_) == 20
    assert pathfinding.bfs(m, head, NOW).dist_to(exit_) == 1      # the normal search is still its own
    assert pathfinding.bfs(m, head, NOW, portals=False).path(exit_)[0] != E
    # the avoid_first (fresh) search too
    s = pathfinding.bfs(m, head, NOW, avoid_first={m.idx(5, 4)}, portals=False)
    assert s.dist_to(exit_) == 20


def test_known_only_search_without_portals_skips_an_unlinked_portal_quietly():
    m = open_board()
    head = m.idx(5, 5)
    m.set_edge(head, E, 3, 8)                                      # exit unknown
    vb = pathfinding.VirtualBody([head])
    s = pathfinding.Search(m, head, NOW, 0, vb, True).run()
    assert s.unseen_skipped                                       # it leads somewhere unseen
    s = pathfinding.Search(m, head, NOW, 0, vb, True, portals=False).run()
    assert not s.unseen_skipped                                   # the queen never crosses it: kelp to her


def pearl_board():
    """Open 20x20, our body north-going at (5, 7)..(5, 5), a pearl only reachable by the portal east of (5, 5)."""
    from trapboard import put_pearl, stamp_self
    m = open_board()
    exit_ = portal_pair(m)
    body = tiles(m, [(5, 7), (5, 6), (5, 5)])
    stamp_self(m, body)
    put_pearl(m, 15, 15)
    return m, body, exit_


def test_queen_pearl_search_ignores_a_pearl_behind_a_portal():
    import pearls
    m, body, exit_ = pearl_board()
    head = body[-1]
    assert pearls.find_nearest_pearl(m, head, NOW, body, pol=NORMAL) == (exit_, 1, [E])
    assert pearls.find_nearest_pearl(m, head, NOW, body, pol=QUEEN) is None
    assert pearls.find_remembered_pearl(m, head, NOW, body, pol=QUEEN) is None


def test_queen_route_ignores_a_pearl_behind_a_portal():
    import routes
    m, body, exit_ = pearl_board()
    head = body[-1]
    r = routes.plan(m, head, NOW, body, False, False, pol=NORMAL)
    assert r is not None and r.path == [E]
    assert routes.plan(m, head, NOW, body, False, False, pol=QUEEN) is None


def test_queen_patrol_ignores_a_pearl_tile_behind_a_portal():
    import patrol
    m, body, exit_ = pearl_board()
    head = body[-1]
    assert patrol.target(m, body, head, NOW, 3, pol=NORMAL) == (exit_, [E])
    assert patrol.target(m, body, head, NOW, 3, pol=QUEEN) is None    # 20 walking steps > PATROL_RADIUS


def test_queen_explorer_does_not_plan_through_a_linked_portal():
    import explorer
    m, body, exit_ = pearl_board()
    head = body[-1]
    m.last_seen[exit_] = -1                                        # never seen: the explorer's target
    assert explorer.explore_dir(m, body, head, NOW, N, pol=NORMAL) == [E]
    p = explorer.explore_dir(m, body, head, NOW, N, pol=QUEEN)
    assert len(p) == 20 and p[0] != E                              # the long way round, never the crossing


def test_queen_room_search_does_not_count_tiles_behind_a_portal():
    from trapboard import carve
    m = blank(30, 30, now=NOW)
    carve(m, [(x, 1) for x in range(8)])                           # a dead-end corridor ...
    carve(m, [(x, y) for x in range(10, 30) for y in range(2, 30)])   # ... and a big room, apart
    body = tiles(m, [(0, 1), (1, 1), (2, 1)])
    assert safety.safe_check(m, body, [], NOW, pol=NORMAL) == safety.NO_WAY_BACK
    safety.clear_cache()
    m.set_edge(m.idx(7, 1), E, 3, 9)                               # the corridor's end: a portal ...
    assert safety.safe_check(m, body, [], NOW, pol=NORMAL) == safety.UNKNOWN_NO_PATH   # exit unseen
    assert safety.safe_check(m, body, [], NOW, pol=QUEEN) == safety.NO_WAY_BACK      # kelp to her
    safety.clear_cache()
    m.set_edge(m.idx(20, 20), E, 3, 9)                             # ... into the big room
    assert safety.safe_check(m, body, [], NOW, pol=NORMAL) == safety.ROOM
    assert safety.safe_check(m, body, [], NOW, pol=QUEEN) == safety.NO_WAY_BACK
    # the cache keeps the two apart: the NORMAL answer is still ROOM after the queen's
    assert safety.safe_check(m, body, [], NOW, pol=NORMAL) == safety.ROOM


def test_queen_room_cache_is_per_cross_portals():
    m = open_board()
    body = tiles(m, [(5, 7), (5, 6), (5, 5)])
    safety.safe_check(m, body, [], NOW, pol=QUEEN)
    keys = set(safety._safety_cache)
    assert all(k[-1] is False for k in keys)
    safety.safe_check(m, body, [], NOW, pol=NORMAL._replace(room_tiles=QUEEN.room_tiles))
    assert len(safety._safety_cache) == len(keys) + 1             # same body and room, other portal rule


def test_defense_end_tiles_skip_portals():
    import defense
    m = open_board()
    exit_ = portal_pair(m)
    body = tiles(m, [(5, 7), (5, 6), (5, 5)])
    head = body[-1]
    ends = defense.end_tiles(m, body, head, NOW, 3)
    assert exit_ not in ends
    assert set(ends) == {m.idx(5, 4), m.idx(4, 5)}                 # N and W; E is the portal, S our neck
    long_body = column(m, 9, head=(5, 6))                          # 3 free steps, head (5, 6)
    ends = defense.end_tiles(m, long_body, long_body[-1], NOW, 9)
    assert exit_ not in ends and m.idx(5, 5) in ends               # walks onto (5, 5), never across its east edge
