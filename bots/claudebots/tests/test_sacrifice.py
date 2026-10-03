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


# ------------------------------------------------------------------ corridor harvest

needs_harvest = pytest.mark.skipif(not hasattr(Config, "corridor_harvest"), reason="no corridor harvest")

HW = HH = 16


def J(x, y):
    return g.idx_of(x, y, HW)


class HSnap:
    def __init__(self, head, length, units=1, limit=64, my_id=1):
        self.head, self.length, self.unit_count, self.unit_limit, self.my_id = head, length, units, limit, my_id
        self.round = 10


def view(did, mine, tiles):
    from cb.dragons import DragonView
    dv = DragonView(did, mine)
    for i, t in enumerate(tiles):
        dv.parts[t] = None
    dv.head = tiles[0]
    return dv


def farm(pearls=7, closed=True, tail_walled=False):
    """A dead-end corridor x = 8, y 0..6 (kelp W and E, closed N), its mouth (8,7) in an
    open room; `pearls` pearls from (8,0) down. Our 6-long dragon: head (8,8) facing N,
    body south to the tail (8,13)."""
    world = WorldMap(HW, HH)
    for y in range(7):
        world.set_edge(J(8, y), g.W, EDGE_KELP)
        world.set_edge(J(8, y), g.E, EDGE_KELP)
    if closed:
        world.set_edge(J(8, 0), g.N, EDGE_KELP)
    for y in range(pearls):
        world.pearl[J(8, y)] = 1
    if tail_walled:                                  # where our tail is once we reach (8,0)
        for d in (g.W, g.E, g.S):
            world.set_edge(J(8, 12), d, EDGE_KELP)
    segs = [J(8, 8 + i) for i in range(6)]
    n = len(segs)
    own = {s: n - i for i, s in enumerate(segs)}
    occ = Occupancy(dict(own), set(), set(), own, 10)
    path = [J(8, y) for y in range(7, -1, -1)]
    return world, occ, segs, path


def hok(world, occ, segs, path, dragons=None, snap=None, **kw):
    from cb.harvest import harvest_ok
    snap = snap or HSnap(segs[0], len(segs))
    return harvest_ok(world, occ, snap, dragons or {}, segs, path, Config(**kw))


@needs_harvest
def test_harvest_ok_in_a_dead_end():
    from cb.harvest import dead_end_pocket
    world, occ, segs, path = farm()
    tiles, mouth = dead_end_pocket(world, path[::-1] + segs, 10)
    assert mouth == J(8, 7) and tiles == {J(8, y) for y in range(7)}
    assert hok(world, occ, segs, path)


@needs_harvest
def test_harvest_needs_a_dead_end_and_the_net():
    world, occ, segs, path = farm(closed=False)          # wraps round to (8,15): open
    assert not hok(world, occ, segs, path)
    world, occ, segs, path = farm(pearls=3)              # 3 - 2 < 2
    assert not hok(world, occ, segs, path)
    assert hok(world, occ, segs, path, harvest_min_net=1)


@needs_harvest
def test_harvest_enemy_radius():
    world, occ, segs, path = farm()
    near = {7: view(7, False, [J(11, 7), J(12, 7)])}          # head 3 from the mouth
    far = {7: view(7, False, [J(14, 3), J(15, 3)])}           # 6 + 4 away
    assert not hok(world, occ, segs, path, near)
    assert hok(world, occ, segs, path, near, harvest_enemy_radius=2)
    assert hok(world, occ, segs, path, far)


@needs_harvest
def test_harvest_crowding():
    world, occ, segs, path = farm()
    mate_in = {3: view(3, True, [J(12, 12), J(8, 2)])}        # a part inside the pocket
    assert not hok(world, occ, segs, path, mate_in)
    assert hok(world, occ, segs, path, mate_in, harvest_max_per_farm=2)
    enemy_body = {7: view(7, False, [J(14, 14), J(9, 6)])}    # body next to the mouth, head far
    assert not hok(world, occ, segs, path, enemy_body, harvest_max_per_farm=5)
    mate_far = {3: view(3, True, [J(2, 12), J(3, 12)])}
    assert hok(world, occ, segs, path, mate_far)


@needs_harvest
def test_harvest_split_legality_and_reserve():
    world, occ, segs, path = farm()
    assert not hok(world, occ, segs, path, snap=HSnap(segs[0], 6, units=64, limit=64))
    # 13 long at the end, below the reserve exemption (48): 52+ dragons blocks the split
    assert not hok(world, occ, segs, path, snap=HSnap(segs[0], 6, units=52))
    assert hok(world, occ, segs, path, snap=HSnap(segs[0], 6, units=51))
    assert hok(world, occ, segs, path, snap=HSnap(segs[0], 6, units=52), emergency_reserve_units=0)


@needs_harvest
def test_harvest_child_needs_a_way_out():
    world, occ, segs, path = farm(tail_walled=True)
    assert not hok(world, occ, segs, path)
    world, occ, segs, path = farm()
    assert not hok(world, occ, segs, path, harvest_child_margin=400, trap_fill_cap=400)
    assert not hok(world, occ, segs[:4], path, snap=HSnap(segs[0], 6))     # tail unknown


@needs_harvest
def test_harvest_step_enters_from_the_mouth():
    from cb.harvest import harvest_step
    world, occ, segs, path = farm()
    segs = [J(8, 7 + i) for i in range(6)]                    # head on the mouth
    own = {s: 6 - i for i, s in enumerate(segs)}
    occ = Occupancy(dict(own), set(), set(), own, 10)
    steps = first_steps(world, occ, segs[0])
    open_steps = [x for x in steps if x[0] != 0]
    d = harvest_step(world, occ, HSnap(segs[0], 6), {}, segs, open_steps, [g.E, g.W], Config())
    assert d == g.N
    assert harvest_step(world, occ, HSnap(segs[0], 6), {}, segs, open_steps, [g.N, g.E, g.W], Config()) is None
