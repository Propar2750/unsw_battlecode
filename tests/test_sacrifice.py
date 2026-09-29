"""feat/c10-sacrifice: dead ends and kelp corridors.

- split.emergency_choice, cfg.emergency_sacrifice_front: a doomed parent keeps 2 at the
  front and hands the rest to the child, only when the child has a SAFE first step
  (or, with cfg.emergency_sacrifice_blind, when our tail is out of sight)
- split.trapped_split, cfg.trapped_split_loose_child: a child with a SAFE first step
  that can split again (>= 4) or reaches pearls is accepted without full room
Skipped for bots without these options.
"""
import pytest

from cb import geometry as g
from cb.config import Config

if not hasattr(Config, "emergency_sacrifice_front"):
    pytest.skip("this bot has no sacrifice-front rule", allow_module_level=True)

from cb.movement import (Occupancy, first_steps, split_child_loose, split_child_safe_steps, split_legal,
                         trap_rank)
from cb.split import emergency_choice, trapped_split
from cb.world import EDGE_KELP, WorldMap

W = H = 12


def I(x, y):
    return g.idx_of(x, y, W)


class Snap:
    def __init__(self, length, units=1, limit=64, rnd=10):
        self.length, self.unit_count, self.unit_limit, self.round = length, units, limit, rnd


def column_world(x=5, y0=0, y1=11):
    """A 1-wide kelp column at x from y0 to y1, closed at both ends."""
    world = WorldMap(W, H)
    for y in range(y0, y1 + 1):
        world.set_edge(I(x, y), g.W, EDGE_KELP)
        world.set_edge(I(x, y), g.E, EDGE_KELP)
    world.set_edge(I(x, y0), g.N, EDGE_KELP)
    world.set_edge(I(x, y1), g.S, EDGE_KELP)
    return world


def own_occ(segs, extra=None, heads=None, risky=None, length=None):
    n = length or len(segs)
    own = {s: n - i for i, s in enumerate(segs)}
    vac = dict(own)
    vac.update(extra or {})
    return Occupancy(vac, set(heads or ()), set(risky or ()), own)


def dests_of(world, occ, head):
    return [dest for _, _, dest in first_steps(world, occ, head)]


# ------------------------------------------------------------------ sacrifice the front

# head (5,0) at the closed north end of a column, body south to (5,5): the tail (5,5)
# is the child's head and (5,6) below it is free
SEGS6 = [I(5, y) for y in range(6)]


def test_doomed_parent_keeps_two_when_the_child_can_step():
    world = column_world()
    occ = own_occ(SEGS6)
    dests = dests_of(world, occ, SEGS6[0])
    assert split_child_safe_steps(world, occ, SEGS6, 4) == [I(5, 6)]
    assert emergency_choice(world, occ, Snap(6), SEGS6, dests, Config()) == 4
    assert emergency_choice(world, occ, Snap(6), SEGS6, dests, Config(emergency_sacrifice_front=False)) == 3


def test_every_length_from_four_sacrifices():
    world = column_world()
    for n in range(4, 11):
        segs = [I(5, y) for y in range(n)]
        occ = own_occ(segs)
        k = emergency_choice(world, occ, Snap(n), segs, dests_of(world, occ, segs[0]), Config())
        assert k == n - 2 and split_legal(n, k, 1, 64)
    segs = SEGS6[:3]
    occ = own_occ(segs)
    assert emergency_choice(world, occ, Snap(3), segs, dests_of(world, occ, segs[0]), Config()) == 0


def test_no_sacrifice_when_the_child_has_no_safe_step():
    world = column_world(y1=5)                                  # the column ends at our tail
    occ = own_occ(SEGS6)
    dests = dests_of(world, occ, SEGS6[0])
    assert split_child_safe_steps(world, occ, SEGS6, 4) == []
    assert emergency_choice(world, occ, Snap(6), SEGS6, dests, Config()) == 3     # halving as before


def test_risky_child_step_is_not_safe():
    world = column_world()
    occ = own_occ(SEGS6, extra={I(5, 7): 1 << 20}, heads={I(5, 7)}, risky={I(5, 6)})
    assert split_child_safe_steps(world, occ, SEGS6, 4) == []
    assert emergency_choice(world, occ, Snap(6), SEGS6, dests_of(world, occ, SEGS6[0]), Config()) == 3


def test_not_doomed_when_a_foreign_body_frees_soon():
    # head (5,5) in open space: kelp W and E, our neck S, a foreign tail N freeing in 2
    world = WorldMap(W, H)
    world.set_edge(I(5, 5), g.W, EDGE_KELP)
    world.set_edge(I(5, 5), g.E, EDGE_KELP)
    segs = [I(5, 5 + i) for i in range(6)]
    occ = own_occ(segs, extra={I(5, 4): 2})
    dests = dests_of(world, occ, segs[0])
    assert emergency_choice(world, occ, Snap(6), segs, dests, Config()) == 3
    far = own_occ(segs, extra={I(5, 4): 20})                    # frees too late: doomed
    assert emergency_choice(world, far, Snap(6), segs, dests, Config()) == 4
    unknown = own_occ(segs, extra={I(5, 4): 1 << 20})           # unknown: may free, not doomed
    assert emergency_choice(world, unknown, Snap(6), segs, dests, Config()) == 3


def test_own_segment_next_to_the_head_still_wins():
    # a coil: segment 3 (6,5) is east of the head, the rest of us leaves south-east
    world = WorldMap(W, H)
    world.set_edge(I(5, 5), g.N, EDGE_KELP)
    world.set_edge(I(5, 5), g.W, EDGE_KELP)
    coil = [I(5, 5), I(5, 6), I(6, 6), I(6, 5), I(7, 5), I(8, 5), I(9, 5), I(9, 6)]
    occ = own_occ(coil)
    assert emergency_choice(world, occ, Snap(8), coil, dests_of(world, occ, coil[0]), Config()) == 5


def test_blind_sacrifice_with_our_tail_out_of_sight():
    world = column_world()
    front = SEGS6[:4]                                           # 4 of 20 segments known
    occ = own_occ(front, length=20)
    dests = dests_of(world, occ, front[0])
    assert emergency_choice(world, occ, Snap(20), front, dests, Config()) == 18
    assert emergency_choice(world, occ, Snap(20), front, dests,
                            Config(emergency_sacrifice_blind=False, emergency_wait_huge=False)) == 10


def test_doomed_giant_sacrifices_before_waiting():
    world = column_world()
    front = SEGS6[:4]
    occ = own_occ(front, length=60)
    dests = dests_of(world, occ, front[0])
    assert emergency_choice(world, occ, Snap(60), front, dests, Config()) == 58
    assert emergency_choice(world, occ, Snap(60), front, dests, Config(emergency_sacrifice_front=False)) == 2


def test_sacrifice_respects_the_unit_limit():
    world = column_world()
    occ = own_occ(SEGS6)
    dests = dests_of(world, occ, SEGS6[0])
    assert emergency_choice(world, occ, Snap(6, units=64, limit=64), SEGS6, dests, Config()) == 0


# ------------------------------------------------------------------ trapped split, loose child

def trapped(n, pearls=(), **kw):
    """Head (5,2) facing N in a closed column (x = 5, y 0..11): the only step, N, is a
    2-tile pocket. The body runs south to (5, n + 1)."""
    world = column_world()
    for p in pearls:
        world.pearl[p] = 1
    segs = [I(5, 2 + i) for i in range(n)]
    occ = own_occ(segs)
    dest = I(5, 1)
    _, slack, room, count = trap_rank(world, occ, dest, n, 8, 140, segs[-1], 1)
    cfg = Config(**kw)
    return trapped_split(world, occ, Snap(n), segs, cfg, (1 if slack >= 0 else 0, room, count), dest)


def test_trapped_split_accepts_a_child_that_can_split_again():
    assert trapped(8) == 6                                      # parent keeps 2, child 6 >= 4
    assert trapped(8, trapped_split_loose_child=False) == 0     # split_child_viable wants room


def test_trapped_split_short_child_needs_pearls():
    # n = 5: child 3 long, head (5,6); tiles (5,7)..(5,11) below it
    assert trapped(5) == 0
    assert trapped(5, pearls=(I(5, 8), I(5, 9))) == 3
    assert trapped(5, pearls=(I(5, 8),)) == 0
    assert trapped(5, pearls=(I(5, 8),), trapped_loose_min_pearls=1) == 3


def test_loose_child_needs_a_safe_step():
    world = column_world(y1=9)                                  # the column ends at the tail
    segs = [I(5, 2 + i) for i in range(8)]
    occ = own_occ(segs)
    assert not split_child_loose(world, occ, segs, 6, 2, 12)
    world = column_world()
    assert split_child_loose(world, own_occ(segs), segs, 6, 2, 12)
