"""claudeswarm4: a short dragon that can still split counts pearl tiles as room in the survival
flood (Occupancy.pearl_room, set by strategy for cfg.pearl_room_max_length). Skipped for
bots without it."""
import pytest

from cb.config import Config as _Config

if not hasattr(_Config, "pearl_room_max_length"):
    pytest.skip("this bot has no pearl-room rule", allow_module_level=True)

from cb import geometry as g
from cb.movement import Occupancy, after_path, child_occupancy, flood
from cb.world import EDGE_KELP, WorldMap

W = H = 12


def I(x, y):
    return g.idx_of(x, y, W)


def pearl_room(lo=6):
    """A sealed room (4..lo, 4..lo), every tile holding a pearl."""
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    for x in range(4, lo + 1):
        world.set_edge(I(x, 4), g.N, EDGE_KELP)
        world.set_edge(I(x, lo), g.S, EDGE_KELP)
    for y in range(4, lo + 1):
        world.set_edge(I(4, y), g.W, EDGE_KELP)
        world.set_edge(I(lo, y), g.E, EDGE_KELP)
        for x in range(4, lo + 1):
            world.pearl[I(x, y)] = 1
    return world


def test_pearls_are_no_room_by_default():
    world = pearl_room()
    occ = Occupancy({}, set(), set())
    count, room, _ = flood(world, occ, I(5, 5), 1, 20, 140)
    assert count == 9 and room == 0


def test_pearls_are_room_for_a_splitting_dragon():
    world = pearl_room()
    occ = Occupancy({}, set(), set())
    occ.pearl_room = True
    count, room, _ = flood(world, occ, I(5, 5), 1, 20, 140)
    assert count == 9 and room == 9


def test_the_flag_follows_after_path_and_the_child():
    world = pearl_room(8)
    occ = Occupancy({}, set(), set())
    occ.pearl_room = True
    body = [I(5, 5), I(5, 6), I(4, 6), I(4, 5)]
    assert after_path(world, occ, body, 4, [I(6, 5)], 1, 140)[0]
    assert child_occupancy(occ, body, 2).pearl_room
