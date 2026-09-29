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
