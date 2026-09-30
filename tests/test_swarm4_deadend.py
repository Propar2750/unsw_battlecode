"""claudeswarm4: a dragon too short to split out (cfg.deadend_max_length) never steps into a
static dead end (movement.dead_end: a closed, cycle-free region behind the step).
Skipped for bots without it."""
import pytest

from cb.config import Config as _Config

if not hasattr(_Config, "deadend_max_length"):
    pytest.skip("this bot has no dead-end rule", allow_module_level=True)

from cb import geometry as g
from cb.movement import dead_end
from cb.world import EDGE_KELP, WorldMap

W = H = 12


def I(x, y):
    return g.idx_of(x, y, W)


def corridor(end_open=False, room=False):
    """A 1-wide corridor east from (5,5): tiles (6..8, 5) with kelp above and below, closed
    at the east end of (8,5) unless end_open. With room, (7,6) and (8,6) open below (7,5) and
    (8,5) and closed elsewhere: a 2x2 block (a cycle) at the end."""
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    for x in (6, 7, 8):
        world.set_edge(I(x, 5), g.N, EDGE_KELP)
        if not (room and x in (7, 8)):
            world.set_edge(I(x, 5), g.S, EDGE_KELP)
    if not end_open:
        world.set_edge(I(8, 5), g.E, EDGE_KELP)
    if room:
        world.set_edge(I(8, 6), g.E, EDGE_KELP)
        for x in (7, 8):
            world.set_edge(I(x, 6), g.S, EDGE_KELP)
        world.set_edge(I(7, 6), g.W, EDGE_KELP)
    return world


def test_one_wide_dead_end_is_found():
    assert dead_end(corridor(), I(5, 5), I(6, 5), 24) == 3


def test_open_corridor_is_no_dead_end():
    assert dead_end(corridor(end_open=True), I(5, 5), I(6, 5), 24) == 0


def test_a_room_with_a_cycle_is_no_dead_end():
    assert dead_end(corridor(room=True), I(5, 5), I(6, 5), 24) == 0


def test_unseen_tile_or_big_region_is_no_dead_end():
    world = corridor()
    world.last_seen[I(8, 5)] = -1
    assert dead_end(world, I(5, 5), I(6, 5), 24) == 0
    assert dead_end(corridor(), I(5, 5), I(6, 5), 2) == 0         # bigger than the cap: open


def test_open_water_and_edge_cases():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    assert dead_end(world, I(5, 5), I(6, 5), 24) == 0
    assert dead_end(world, I(5, 5), -1, 24) == 0
    assert dead_end(world, I(5, 5), I(5, 5), 24) == 0


def _deep_corridor_decision(**over):
    """Our 3-long dragon, head (5,5) facing east, at the mouth of a 1-wide dead end (6..15, 5),
    deeper than the survival margin, with a pearl on its first tile; open water elsewhere."""
    from cb.budget import Budget
    from cb.config import Config
    from cb.strategy import Brain
    from cb.vision import observe
    from tests.fakes import Board, FakeController, MapData, make_game
    w = h = 20
    m = MapData(w, h)
    for x in range(6, 16):
        m.set_edge(x, 5, g.N, 1)
        m.set_edge(x, 5, g.S, 1)
    m.set_edge(15, 5, g.E, 1)
    m.dragons.append((0, [(5, 5), (4, 5), (3, 5)]))
    m.dragons.append((0, [(15, 15), (15, 16)]))
    b = Board(m)
    b.pearls.add((6, 5))
    world = WorldMap(w, h)
    world.last_seen = [0] * (w * h)
    for x in range(6, 16):
        world.set_edge(g.idx_of(x, 5, w), g.N, EDGE_KELP)
        world.set_edge(g.idx_of(x, 5, w), g.S, EDGE_KELP)
    world.set_edge(g.idx_of(15, 5, w), g.E, EDGE_KELP)
    c = Config(split_voluntary=False, **over)
    snap = observe(FakeController(b, 0), make_game(b, 40), world)
    return Brain(c, world).decide(snap, Budget(10 ** 15, 10 ** 15))


def test_short_dragon_does_not_enter_a_deep_dead_end():
    assert _deep_corridor_decision(deadend_max_length=3, trap_fill_margin=1).action.dirs[0] != g.E
    # the rule is what keeps it out: the survival flood alone counts the corridor as room
    assert _deep_corridor_decision(deadend_max_length=0, trap_fill_margin=1).action.dirs[0] == g.E


def test_split_parent_needs_a_way_out():
    from cb.movement import Occupancy, split_parent_viable
    segs = [I(7, 5), I(6, 5), I(5, 5), I(4, 5)]                    # head in the corridor, facing E
    own = {s: 4 - i for i, s in enumerate(segs)}
    occ = Occupancy(dict(own), set(), set(), dict(own))
    occ.visible = set(range(W * H))
    # closed corridor: the 2-long front would have only the dead end (8,5) ahead
    assert not split_parent_viable(corridor(), occ, segs, 2, 1, 140, 1, None, 3, 24)
    # the corridor opens at its east end: the front walks out
    assert split_parent_viable(corridor(end_open=True), occ, segs, 2, 1, 140, 1, None, 3, 24)
    assert not split_parent_viable(corridor(end_open=True), occ, segs, 3, 1, 140)    # parent of 1: illegal


def _room_decision(rnd):
    """An 8-long dragon, head (5,5) facing east, body straight west; east of it an 11-tile room
    (x 6..8, y 4..6, plus (9,5), (10,5)) whose only door is (5,5)-(6,5), a pearl at the door."""
    from cb.budget import Budget
    from cb.config import Config, apply_map_profile, apply_swarm_profile
    from cb.strategy import Brain
    from cb.vision import observe
    from tests.fakes import Board, FakeController, MapData, make_game
    w = h = 24
    room = {(x, y) for x in range(6, 9) for y in range(4, 7)} | {(9, 5), (10, 5)}
    m = MapData(w, h)
    world = WorldMap(w, h)
    world.last_seen = [0] * (w * h)
    for (x, y) in room:
        for d, (dx, dy) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
            nb = (x + dx, y + dy)
            if nb not in room and not ((x, y) == (6, 5) and nb == (5, 5)):
                m.set_edge(x, y, d, 1)
                world.set_edge(g.idx_of(x, y, w), d, EDGE_KELP)
    m.dragons.append((0, [(5 - i, 5) for i in range(8)]))
    m.dragons.append((0, [(20, 20), (20, 21)]))
    b = Board(m)
    b.pearls.add((6, 5))
    c = Config()
    apply_map_profile(c, w, h)
    apply_swarm_profile(c, w, h, 64)
    c.split_voluntary = False
    c.merge_enabled = False
    c.cascade_enabled = False
    c.late_caution_round = 400          # off in the swarm profile since the ablation; pinned here
    snap = observe(FakeController(b, 0), make_game(b, rnd), world)
    return Brain(c, world).decide(snap, Budget(10 ** 15, 10 ** 15))


def test_long_dragon_takes_no_late_pocket():
    assert _room_decision(450).action.dirs[0] != g.E
    assert _room_decision(100).action.dirs[0] == g.E        # margin 1 early: the room holds it
