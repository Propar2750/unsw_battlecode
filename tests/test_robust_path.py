"""feat/c12-robust-path: robust target checks (movement.after_path / future_state / trap_rank,
strategy growth control). Skipped on bots without the feature (hasattr(Config, ...))."""
import pytest

from cb import geometry as g
from cb.config import Config
from cb.movement import Occupancy
from cb.world import EDGE_KELP, WorldMap

W = H = 12


def I(x, y):
    return g.idx_of(x, y, W)


def needs(field):
    return pytest.mark.skipif(not hasattr(Config, field), reason=f"bot has no Config.{field}")


def boxed_world(x0, y0, x1, y1):
    """A world whose only open region is the kelp-walled box x0..x1, y0..y1."""
    world = WorldMap(W, H)
    for x in range(x0, x1 + 1):
        world.set_edge(I(x, y0), g.N, EDGE_KELP)
        world.set_edge(I(x, y1), g.S, EDGE_KELP)
    for y in range(y0, y1 + 1):
        world.set_edge(I(x0, y), g.W, EDGE_KELP)
        world.set_edge(I(x1, y), g.E, EDGE_KELP)
    return world


def own_occ(body):
    own = {idx: len(body) - i for i, idx in enumerate(body)}
    return Occupancy(dict(own), set(), set(), dict(own))


# ------------------------------------------------------------------ headroom

@needs("after_path_headroom")
def test_after_path_headroom_needs_room_past_need():
    from cb.movement import after_path
    world = boxed_world(2, 2, 7, 4)            # 18 tiles
    body = [I(3, 3), I(2, 3)]
    occ = own_occ(body)
    path = [I(4, 3)]
    # tail_slack 1000: only room can pass. need = 2 + 12 = 14 <= 18
    safe, _, room, _ = after_path(world, occ, body, 2, path, 12, 140, 1000)
    assert safe and room == 14                  # the flood stops at need
    safe, _, room, _ = after_path(world, occ, body, 2, path, 12, 140, 1000, None, 4, 0.25)
    assert safe and room == 18                  # need 14 + max(4, 0) = 18: exactly the box
    assert not after_path(world, occ, body, 2, path, 12, 140, 1000, None, 5, 0.0)[0]
    # the ratio wins when larger: max(4, int(2 * 3.0)) = 6 -> need 20 > 18
    assert not after_path(world, occ, body, 2, path, 12, 140, 1000, None, 4, 3.0)[0]


@needs("after_path_headroom")
def test_after_path_headroom_zero_is_the_old_check():
    from cb.movement import after_path
    world = boxed_world(2, 2, 7, 4)
    body = [I(3, 3), I(2, 3)]
    occ = own_occ(body)
    for margin in (4, 12, 16, 17):
        assert (after_path(world, occ, body, 2, [I(4, 3)], margin, 140, 1000)
                == after_path(world, occ, body, 2, [I(4, 3)], margin, 140, 1000, None, 0, 0.0))


# ------------------------------------------------------------------ moving heads

def corridor_world():
    """A 1-wide corridor y = 5, x 2..9, kelp on its N and S sides and at x = 2's west end;
    x = 9's east side opens onto the rest of the (open, wrapping) map."""
    world = WorldMap(W, H)
    for x in range(2, 10):
        world.set_edge(I(x, 5), g.N, EDGE_KELP)
        world.set_edge(I(x, 5), g.S, EDGE_KELP)
    world.set_edge(I(2, 5), g.W, EDGE_KELP)
    return world


@needs("after_path_head_reach")
def test_future_state_blocks_tiles_near_heads_close_to_the_path_end():
    from cb.movement import future_state
    world = WorldMap(W, H)
    body = [I(3, 3), I(2, 3)]
    occ = own_occ(body)
    occ.head_tiles = {I(6, 3)}
    fut = future_state(world, occ, body, 2, [I(4, 3)], 2, 6)[0]
    diamond = {i for i in range(W * H) if g.manhattan(i, I(6, 3), W, H) <= 2}
    assert fut.risky_tiles == diamond - {I(4, 3)} and fut.flood_risky == fut.risky_tiles
    # the end is never risky, even next to a head
    fut = future_state(world, occ, body, 2, [I(4, 3), I(5, 3)], 2, 6)[0]
    assert I(5, 3) not in fut.risky_tiles and I(4, 3) in fut.risky_tiles
    # a head farther than head_near from the end, or reach 0, blocks nothing
    assert not future_state(world, occ, body, 2, [I(4, 3)], 2, 1)[0].risky_tiles
    assert not future_state(world, occ, body, 2, [I(4, 3)], 0, 6)[0].risky_tiles


@needs("after_path_head_reach")
def test_after_path_counts_a_head_that_can_seal_the_lane():
    from cb.movement import after_path
    world = corridor_world()
    body = [I(3, 5), I(2, 5)]
    occ = own_occ(body)
    occ.head_tiles = {I(9, 4)}      # across the kelp from the corridor's mouth
    path = [I(4, 5)]
    # without heads the corridor opens onto the map: room for need = 2 + 10
    assert after_path(world, occ, body, 2, path, 10, 140, 1000)[0]
    # the head reaches (10,5) in two steps and seals the mouth: x 4..9 (our tail blocks x <= 3)
    safe, _, room, _ = after_path(world, occ, body, 2, path, 10, 140, 1000, None, 0, 0.0, 2, 6)
    assert not safe and room == 6


# ------------------------------------------------------------------ strict cap

@needs("after_path_cap_strict_length")
def test_after_path_strict_cap_is_not_open_for_long_dragons():
    from cb.movement import after_path
    world = WorldMap(W, H)                    # 144 open tiles
    body = [I(3, 3), I(2, 3)]                 # only the front is known: the tail cannot pass
    occ = own_occ(body)
    path = [I(4, 3)]
    # length 40, need 48: a 10-node cap stops the flood early and calls the region open
    assert after_path(world, occ, body, 40, path, 8, 10, 1)[0]
    # strict from 40: at the cap is no longer open ...
    assert not after_path(world, occ, body, 40, path, 8, 10, 1, None, 0, 0.0, 0, 0, 40, 10)[0]
    # ... but the cap rises to min(cap_max, 2 * 40) = 80 nodes, enough to count 48 rooms
    safe, _, room, _ = after_path(world, occ, body, 40, path, 8, 10, 1, None, 0, 0.0, 0, 0, 40, 300)
    assert safe and room >= 48
    # a dragon shorter than strict_length keeps the old rule
    assert after_path(world, occ, body, 39, path, 8, 10, 1, None, 0, 0.0, 0, 0, 40, 10)[0]


# ------------------------------------------------------------------ growth control

@needs("growth_control_length")
def test_trap_rank_fill_measures_further_but_keeps_the_verdict():
    from cb.movement import trap_rank
    world = boxed_world(2, 2, 7, 4)            # 18 tiles
    body = [I(3, 3), I(2, 3)]
    occ = own_occ(body)
    base = trap_rank(world, occ, I(4, 3), 2, 4, 140, None, 1)
    ok, slack, room, count, is_open = trap_rank(world, occ, I(4, 3), 2, 4, 140, None, 1, None, 40, True)
    assert base[0] and ok and base[2] == 6 and room == 18 and count == 18 and not is_open
    # a cap reached before the fill reports open, and the verdict stays with need
    ok, _, room, _, is_open = trap_rank(world, occ, I(4, 3), 2, 30, 3, None, 1, None, 40, True)
    assert is_open and ok and room < 32


@needs("growth_control_length")
def test_best_local_prefers_steps_that_eat_nothing_when_cramped():
    from cb.movement import SAFE
    from cb.strategy import Brain
    brain = Brain(Config(), WorldMap(W, H))
    steps = [(SAFE, g.N, I(5, 4)), (SAFE, g.E, I(6, 5)), (SAFE, g.S, I(5, 6))]
    areas = {g.N: (0, 20, 30), g.E: (0, 20, 16), g.S: (0, 20, 14)}
    assert brain._best_local(steps, areas, g.N, 40) == g.N           # the largest count
    pearls = {g.N: 1, g.E: 0, g.S: 0}
    assert brain._best_local(steps, areas, g.N, 40, pearls) == g.E   # 16 >= 30 / 2, no pearl
    areas[g.E] = (0, 10, 14)
    assert brain._best_local(steps, areas, g.N, 40, pearls) == g.N   # 14 < 15: not a real option
    # reaching our tail still comes first
    areas[g.S] = (1, 5, 5)
    pearls[g.S] = 1
    assert brain._best_local(steps, areas, g.N, 40, pearls) == g.S


@needs("growth_roomy_fallback")
def test_best_local_with_the_growth_fill_prefers_the_roomier_region():
    from cb.movement import SAFE
    from cb.strategy import Brain
    brain = Brain(Config(), WorldMap(W, H))
    steps = [(SAFE, g.N, I(5, 4)), (SAFE, g.E, I(6, 5))]
    areas = {g.N: (0, 50, 50), g.E: (0, 90, 90)}
    assert brain._best_local(steps, areas, g.N, 48) == g.N       # both past need: keep facing
    assert brain._best_local(steps, areas, g.N, 80) == g.E       # up to the fill: the larger one
