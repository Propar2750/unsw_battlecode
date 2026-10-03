"""movement.py, split legality and child viability (claudebot3 on): split_legal,
child_occupancy, split_child_viable. Skipped for bots whose movement has no split checks."""
import pytest

from cb import geometry as g
from cb import movement
from cb.dragons import OwnBody, reconstruct
from cb.vision import Part, Snapshot
from cb.world import EDGE_KELP, WorldMap

if not hasattr(movement, "split_child_viable"):
    pytest.skip("this bot's movement has no split checks", allow_module_level=True)

from cb.movement import (BLOCKED, SAFE, build_occupancy, child_occupancy, classify_step,
                         split_child_viable, split_legal)

W = H = 12


def I(x, y):
    return g.idx_of(x, y, W)


def own_line(n, y=5, x0=9):
    """Our dragon, head (x0, y) facing E, body trailing west: segments head first."""
    segs = [I((x0 - i) % W, y) for i in range(n)]
    parts = [Part(s, 0, True, i == 0, g.E) for i, s in enumerate(segs)]
    return segs, parts


def occ_for(world, parts, head, length, extra=()):
    snap = Snapshot(10, 0, "A", length, 1, 64, g.E, head, list(parts) + list(extra),
                    g.window_indices(head, 3, W, H), [], W, H)
    dragons, vac = reconstruct(snap)
    body = OwnBody(W, H)
    body.update(snap, dragons, [], 0)
    return build_occupancy(world, snap, dragons, vac, body.vacate_table(), 0)


# ------------------------------------------------------------------ split_legal

@pytest.mark.parametrize("length,k,units,limit,ok", [
    (4, 2, 1, 64, True),     # the smallest legal split: 2 + 2
    (6, 4, 1, 64, True),     # the parent keeps exactly 2
    (6, 5, 1, 64, False),    # the parent would keep 1
    (6, 1, 1, 64, False),    # SPLIT 1 is never legal
    (6, 0, 1, 64, False),
    (3, 2, 1, 64, False),    # too short for any split
    (10, 3, 63, 64, True),   # one below the unit limit
    (10, 3, 64, 64, False),  # at the unit limit
    (10, 3, 8, 8, False),    # a map with a smaller limit
])
def test_split_legal(length, k, units, limit, ok):
    assert split_legal(length, k, units, limit) is ok


# ------------------------------------------------------------------ child_occupancy

def test_child_occupancy_vacate_times_heads_and_own_table():
    world = WorldMap(W, H)
    segs, parts = own_line(8)
    occ = occ_for(world, parts, segs[0], 8)
    c = child_occupancy(occ, segs, 3)
    # parent keeps segs[0..4]: it does not move this round, its new tail frees at t = 2
    assert [c.vacate[s] for s in segs[:5]] == [5, 4, 3, 2, 1]
    # the child is segs[7], segs[6], segs[5] (head first): head 3, tail 1
    assert [c.vacate[s] for s in (segs[7], segs[6], segs[5])] == [3, 2, 1]
    assert c.own == {segs[7]: 3, segs[6]: 2, segs[5]: 1}
    assert segs[0] in c.head_tiles           # the parent's head blocks the child
    assert occ.own != c.own                  # occ itself is untouched
    # the child's neck blocks its reverse step; its tail blocks at t = 1
    assert c.blocked_at(segs[6], 1) and c.blocked_at(segs[5], 1) and not c.blocked_at(segs[5], 2)


def test_child_occupancy_keeps_foreign_segments_and_risky_tiles():
    world = WorldMap(W, H)
    segs, parts = own_line(8)
    enemy = [Part(I(2, 7), 1, False, True, g.E), Part(I(1, 7), 1, False, False, g.E),
             Part(I(0, 7), 1, False, False, g.E)]
    occ = occ_for(world, parts, segs[0], 8, enemy)
    c = child_occupancy(occ, segs, 2)
    assert c.risky_tiles == occ.risky_tiles and I(2, 6) in c.risky_tiles
    assert I(2, 7) in c.head_tiles and c.vacate[I(0, 7)] == occ.vacate[I(0, 7)]


@pytest.mark.parametrize("n,k", [(8, 1), (8, 7), (3, 2), (4, 3)])
def test_child_occupancy_illegal_split_is_none(n, k):
    world = WorldMap(W, H)
    segs, parts = own_line(n)
    assert child_occupancy(occ_for(world, parts, segs[0], n), segs, k) is None


# ------------------------------------------------------------------ split_child_viable

def test_child_in_open_space_is_viable():
    world = WorldMap(W, H)
    segs, parts = own_line(8)
    occ = occ_for(world, parts, segs[0], 8)
    assert split_child_viable(world, occ, segs, 3, 4, 140)
    assert split_child_viable(world, occ, segs, 3, 4, 140, exits=3)   # N, S and W of (2,5) are open
    # the reverse step is the child's own neck
    assert classify_step(world, child_occupancy(occ, segs, 3), segs[-1], g.E, 1)[0] == BLOCKED


def test_child_boxed_in_by_kelp_is_not_viable():
    world = WorldMap(W, H)
    segs, parts = own_line(8)           # tail (2,5)
    for d in (g.N, g.S, g.W):
        world.set_edge(segs[-1], d, EDGE_KELP)
    occ = occ_for(world, parts, segs[0], 8)
    assert not split_child_viable(world, occ, segs, 3, 4, 140)
    assert split_child_viable(world, occ, segs, 3, 4, 140, exits=0)     # check opted out


def test_child_whose_only_exit_is_next_to_an_enemy_head_is_not_viable():
    world = WorldMap(W, H)
    segs, parts = own_line(8)           # tail (2,5)
    world.set_edge(segs[-1], g.N, EDGE_KELP)
    world.set_edge(segs[-1], g.S, EDGE_KELP)
    enemy = [Part(I(0, 5), 1, False, True, g.N), Part(I(0, 6), 1, False, False, g.N)]
    occ = occ_for(world, parts, segs[0], 8, enemy)
    c = child_occupancy(occ, segs, 3)
    assert classify_step(world, c, segs[-1], g.W, 1)[0] != SAFE      # (1,5) touches the enemy head
    assert not split_child_viable(world, occ, segs, 3, 4, 140)


def test_child_in_a_pocket_too_small_for_it_is_not_viable():
    world = WorldMap(W, H)
    segs, parts = own_line(8)           # tail (2,5); open W only, into a 1-tile dead end (1,5)
    world.set_edge(segs[-1], g.N, EDGE_KELP)
    world.set_edge(segs[-1], g.S, EDGE_KELP)
    for d in (g.N, g.S, g.W):
        world.set_edge(I(1, 5), d, EDGE_KELP)
    occ = occ_for(world, parts, segs[0], 8)
    assert not split_child_viable(world, occ, segs, 3, 4, 140)


def test_child_viable_needs_as_many_exits_as_asked():
    world = WorldMap(W, H)
    segs, parts = own_line(8)
    world.set_edge(segs[-1], g.N, EDGE_KELP)
    world.set_edge(segs[-1], g.S, EDGE_KELP)
    occ = occ_for(world, parts, segs[0], 8)
    assert split_child_viable(world, occ, segs, 3, 4, 140, exits=1)
    assert not split_child_viable(world, occ, segs, 3, 4, 140, exits=2)


def test_child_viable_is_false_for_an_illegal_split():
    world = WorldMap(W, H)
    segs, parts = own_line(8)
    occ = occ_for(world, parts, segs[0], 8)
    assert not split_child_viable(world, occ, segs, 7, 4, 140)
    assert not split_child_viable(world, occ, segs, 1, 4, 140)
    assert not split_child_viable(world, occ, [], 2, 4, 140)
