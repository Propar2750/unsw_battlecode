"""pathing.bfs: bounded, time-aware BFS over WorldMap.nbr."""
import pytest

from cb import geometry as g
from cb.movement import Occupancy
from cb.pathing import bfs
from cb.world import EDGE_KELP, EDGE_PORTAL, NBR_UNLINKED, WorldMap

W = H = 12
EMPTY = Occupancy({}, set(), set())


def I(x, y):
    return g.idx_of(x, y, W)


def test_open_map_distances_are_wrapped_manhattan():
    world = WorldMap(W, H)
    start = I(0, 0)
    res = bfs(world, EMPTY, start, 10_000)
    assert not res.exhausted
    assert res.start == start and res.dist[start] == 0 and start not in res.first
    assert len(res.order) == W * H - 1 and start not in res.order
    assert res.dist[I(11, 11)] == 2          # around the corner via the wrap
    assert res.dist[I(6, 6)] == 12           # the far side
    for idx in res.order:
        assert res.dist[idx] == g.manhattan(start, idx, W, H)
    # order is non-decreasing in distance
    dists = [res.dist[idx] for idx in res.order]
    assert dists == sorted(dists)


def test_first_direction_is_consistent_for_every_reached_tile():
    world = WorldMap(W, H)
    start = I(3, 4)
    res = bfs(world, EMPTY, start, 10_000)
    for idx in res.order:
        d = res.first[idx]
        assert d in g.DIRS
        via = g.step(start, d, W, H)
        # stepping `d` first must still allow a shortest path: the rest is dist - 1 long
        assert g.manhattan(via, idx, W, H) == res.dist[idx] - 1
        assert res.first_dir(idx) == d
    assert res.first_dir(start) is None


def test_bfs_respects_kelp():
    world = WorldMap(W, H)
    start = I(0, 0)
    world.set_edge(start, g.E, EDGE_KELP)
    res = bfs(world, EMPTY, start, 10_000)
    assert res.dist[I(1, 0)] == 3
    assert res.first[I(1, 0)] in (g.N, g.S)
    assert all(f != g.E for f in res.first.values())
    assert len(res.order) == W * H - 1       # still everything reachable


def test_bfs_goes_through_a_linked_portal():
    world = WorldMap(W, H)
    A, B = I(2, 2), I(3, 2)
    C, D = I(8, 8), I(9, 8)
    world.set_edge(A, g.E, EDGE_PORTAL, 1)
    world.set_edge(C, g.E, EDGE_PORTAL, 1)
    assert world.dest(A, g.E) == D
    res = bfs(world, EMPTY, A, 10_000)
    assert res.dist[D] == 1 and res.first[D] == g.E
    assert res.dist[B] == 3 and res.first[B] in (g.N, g.S)   # the portal edge is not a plain step
    assert res.dist[C] == 4
    # tiles beyond the far end are reached through the portal with the first step recorded as E
    assert res.dist[I(10, 8)] == 2 and res.first[I(10, 8)] == g.E


def test_bfs_treats_unlinked_portal_as_blocked():
    world = WorldMap(W, H)
    A, B = I(2, 2), I(3, 2)
    world.set_edge(A, g.E, EDGE_PORTAL, 1)
    assert world.dest(A, g.E) == NBR_UNLINKED
    res = bfs(world, EMPTY, A, 10_000)
    assert res.dist[B] == 3 and res.first[B] != g.E


def test_allowed_first_restricts_the_first_step():
    world = WorldMap(W, H)
    start = I(0, 0)
    res = bfs(world, EMPTY, start, 10_000, allowed_first=[g.E])
    assert res.order and all(f == g.E for f in res.first.values())
    assert res.dist[I(1, 0)] == 1
    assert res.dist[I(11, 0)] == 5           # E, then around the start tile, never through it
    assert res.dist[I(0, 1)] == 3            # E, S, W
    assert len(res.order) == W * H - 1       # everything is still reachable
    two = bfs(world, EMPTY, start, 10_000, allowed_first=(g.N, g.S))
    assert set(two.first.values()) == {g.N, g.S}
    assert two.dist[I(1, 0)] == 3
    none = bfs(world, EMPTY, start, 10_000, allowed_first=[])
    assert none.order == [] and none.dist == {start: 0} and not none.exhausted


def test_max_nodes_stops_the_search_and_sets_exhausted():
    world = WorldMap(W, H)
    start = I(5, 5)
    res = bfs(world, EMPTY, start, 5)
    assert res.exhausted
    assert 4 <= len(res.order) <= 4 + 4 * 5
    assert len(res.order) < W * H - 1
    for idx in res.order:
        assert res.dist[idx] == g.manhattan(start, idx, W, H)
    full = bfs(world, EMPTY, start, W * H)
    assert not full.exhausted and len(full.order) == W * H - 1


def test_time_aware_entry_uses_vacate_times():
    world = WorldMap(W, H)
    start, Y = I(0, 0), I(2, 0)
    # Y is two steps away: a segment gone after 1 turn does not slow us down
    res = bfs(world, Occupancy({Y: 1}, set(), set()), start, 10_000)
    assert res.dist[Y] == 2 and res.first[Y] == g.E
    # a segment that lasts 2 turns forces a detour: enter Y at step 4 from a neighbour
    res = bfs(world, Occupancy({Y: 2}, set(), set()), start, 10_000)
    assert res.dist[Y] == 4
    # a segment that never vacates keeps Y out of the result
    res = bfs(world, Occupancy({Y: 1 << 20}, set(), set()), start, 10_000)
    assert Y not in res.dist
    assert len(res.order) == W * H - 2


def test_adjacent_tile_blocked_now_is_reached_later_by_detour():
    world = WorldMap(W, H)
    start, X = I(0, 0), I(1, 0)
    res = bfs(world, Occupancy({X: 1}, set(), set()), start, 10_000)
    assert res.dist[X] == 3 and res.first[X] in (g.N, g.S)
    assert X not in [idx for idx in res.order if res.dist[idx] == 1]


def test_blocked_corridor_tile_without_detour_is_unreachable():
    world = WorldMap(W, H)
    start, Y = I(0, 0), I(2, 0)
    for d in (g.N, g.E, g.S):
        world.set_edge(Y, d, EDGE_KELP)      # only reachable from (1,0), i.e. at step 2
    res = bfs(world, Occupancy({Y: 2}, set(), set()), start, 10_000)
    assert Y not in res.dist
    res = bfs(world, Occupancy({Y: 1}, set(), set()), start, 10_000)
    assert res.dist[Y] == 2


def test_t0_offsets_the_time_axis():
    world = WorldMap(W, H)
    start, X = I(0, 0), I(1, 0)
    res = bfs(world, Occupancy({X: 1}, set(), set()), start, 10_000, t0=1)
    assert res.dist[start] == 1 and res.dist[X] == 2 and res.first[X] == g.E


def test_max_nodes_zero_gives_empty_order():
    world = WorldMap(W, H)
    start = I(5, 5)
    res = bfs(world, EMPTY, start, 0)
    assert res.order == []
    assert res.dist == {start: 0} and res.first == {}


def test_bfs_stops_on_the_search_budget_after_min_nodes():
    from cb.budget import Budget
    world = WorldMap(W, H)
    start = I(0, 0)
    spent = Budget(10**15, 10**15, search_ns=0)          # already over the search threshold
    full = bfs(world, EMPTY, start, 10_000)
    none = bfs(world, EMPTY, start, 10_000, budget=spent, min_nodes=0)
    some = bfs(world, EMPTY, start, 10_000, budget=spent, min_nodes=20)
    fresh = bfs(world, EMPTY, start, 10_000, budget=Budget(10**15, 10**15), min_nodes=0)
    assert none.exhausted and len(none.order) == 4        # only the first ring was reached
    assert some.exhausted and 4 < len(some.order) < len(full.order)
    assert some.order == full.order[:len(some.order)]     # a prefix of the same search
    assert not fresh.exhausted and fresh.order == full.order


# ------------------------------------------------------------------ path_to

def test_path_to_returns_the_tiles_after_the_start_ending_at_the_target():
    from cb.pathing import path_to
    world = WorldMap(W, H)
    start = I(2, 2)
    res = bfs(world, EMPTY, start, 10_000)
    path = path_to(world, res, I(5, 4))
    assert len(path) == res.dist[I(5, 4)] == 5 and path[-1] == I(5, 4)
    assert path[0] == world.nbr[start * 4 + res.first[I(5, 4)]]
    prev = start
    for idx in path:                       # every step is to a neighbour
        assert idx in world.nbr[prev * 4:prev * 4 + 4]
        prev = idx
    assert path_to(world, res, start) == []


def test_path_to_an_unreached_tile_is_none_and_it_follows_portals():
    from cb.pathing import path_to
    world = WorldMap(W, H)
    start = I(2, 2)
    world.set_edge(I(2, 2), g.N, EDGE_PORTAL, 5)
    world.set_edge(I(8, 8), g.S, EDGE_PORTAL, 5)          # N of (2,2) leads out of (8,8)'s south side
    res = bfs(world, EMPTY, start, 10_000, allowed_first=[g.N])
    target = I(8, 10)
    assert res.first[target] == g.N
    path = path_to(world, res, target)
    assert path is not None and path[0] == world.nbr[start * 4 + g.N] and path[-1] == target
    assert len(path) == res.dist[target]
    small = bfs(world, EMPTY, start, 2)
    assert path_to(world, small, I(6, 6)) is None
