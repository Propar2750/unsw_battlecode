"""feat/c12-wait-spacing: involuntary fragmentation.

- split.WaitTracker / emergency_choice(wait_ok): a boxed-in dragon waits (splits off 2)
  at most cfg.emergency_wait_max_turns turns in a row, and only while a blocking foreign
  body's tail advanced last turn; otherwise a keep_front dragon counts as doomed and
  sacrifices its front (the child takes the bulk) when the child can step
Skipped for bots without these options.
"""
import pytest

from cb import geometry as g
from cb.config import Config

if not hasattr(Config, "emergency_wait_max_turns"):
    pytest.skip("this bot has no emergency wait gate", allow_module_level=True)

from cb.dragons import UNKNOWN_VACATE
from cb.movement import Occupancy, first_steps
from cb.split import WaitTracker, emergency_choice
from cb.vision import Part
from cb.world import EDGE_KELP, WorldMap, pack_part

W = H = 30


def I(x, y):
    return g.idx_of(x, y, W)


class Snap:
    def __init__(self, length=20, units=1, limit=64, rnd=10, parts=(), my_id=1):
        self.length, self.unit_count, self.unit_limit, self.round = length, units, limit, rnd
        self.parts, self.my_id = list(parts), my_id


# ------------------------------------------------------------------ emergency_choice(wait_ok)

def boxed(n=20, blocker_vacate=UNKNOWN_VACATE):
    """Head (5,5) with kelp W and E, our neck S, a foreign segment N (vacate given); our
    body runs straight south, so the child's head (our tail) has a SAFE step south."""
    world = WorldMap(W, H)
    world.set_edge(I(5, 5), g.W, EDGE_KELP)
    world.set_edge(I(5, 5), g.E, EDGE_KELP)
    segs = [I(5, 5 + i) for i in range(n)]
    own = {s: n - i for i, s in enumerate(segs)}
    vac = dict(own)
    vac[I(5, 4)] = blocker_vacate
    occ = Occupancy(vac, set(), set(), own)
    dests = [dest for _, _, dest in first_steps(world, occ, segs[0])]
    return world, occ, segs, dests


def test_giant_waits_only_while_allowed():
    world, occ, segs, dests = boxed()
    cfg = Config(emergency_split_huge_length=16)
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg) == 2
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg, None, True) == 2
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg, None, False) == 18    # sacrifice


def test_real_wait_is_gated_too():
    world, occ, segs, dests = boxed(blocker_vacate=3)                 # frees in 3: a real wait
    cfg = Config()
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg, None, True) == 2
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg, None, False) == 18


def test_keep_front_dragon_not_waiting_counts_as_doomed():
    world, occ, segs, dests = boxed()                                 # unknown vacate: may free
    cfg = Config()
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg, None, True) == 10     # halves
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg, None, False) == 18
    assert emergency_choice(world, occ, Snap(20), segs, dests,
                            Config(emergency_sacrifice_front=False), None, False) == 10


def test_short_dragon_unchanged_by_the_gate():
    world, occ, segs, dests = boxed(n=8)                              # below keep_front's 10
    cfg = Config()
    assert emergency_choice(world, occ, Snap(8), segs, dests, cfg, None, True) == 4
    assert emergency_choice(world, occ, Snap(8), segs, dests, cfg, None, False) == 4


def test_stuck_child_still_gets_two():
    world, occ, segs, dests = boxed()
    for d in (g.W, g.E, g.S):                                         # wall in our tail (5,24)
        world.set_edge(segs[-1], d, EDGE_KELP)
    cfg = Config(emergency_split_huge_length=16)
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg, None, False) == 2


# ------------------------------------------------------------------ WaitTracker

def blocker_world(tiles, did=7):
    """A foreign dragon `did` on `tiles` (head first) in world.occ."""
    world = WorldMap(W, H)
    for i, t in enumerate(tiles):
        world.occ[t] = pack_part(False, i == 0, g.S, did)
    return world


def parts_of(tiles, did=7):
    return [Part(t, did, False, i == 0, g.S) for i, t in enumerate(tiles)]


BODY = [I(5, 4), I(5, 3), I(5, 2), I(5, 1)]      # north of our head (5,5), tail (5,1)


def test_blocker_that_moved_allows_a_wait():
    cfg = Config(emergency_wait_requires_moving=True)
    wt = WaitTracker()
    prev = BODY + [I(5, 0)]                      # last turn its tail was (5,0)
    wt.observe(Snap(rnd=9, parts=parts_of(prev)))
    world = blocker_world(BODY)
    snap = Snap(rnd=10, parts=parts_of(BODY))
    wt.observe(snap)
    occ = Occupancy({}, set(), set())
    assert wt.moved(world, occ, snap, [I(5, 4), -1, -1, -1])
    assert wt.allowed(world, occ, snap, [I(5, 4), -1, -1, -1], cfg)


def test_blocker_that_ate_or_is_stuck_does_not():
    cfg = Config(emergency_wait_requires_moving=True)
    wt = WaitTracker()
    wt.observe(Snap(rnd=9, parts=parts_of(BODY[1:])))    # it ate: its head moved, its tail did not
    world = blocker_world(BODY)
    snap = Snap(rnd=10, parts=parts_of(BODY))
    wt.observe(snap)
    occ = Occupancy({}, set(), set())
    assert not wt.moved(world, occ, snap, [I(5, 4), -1, -1, -1])
    assert not wt.allowed(world, occ, snap, [I(5, 4), -1, -1, -1], cfg)
    assert wt.allowed(world, occ, snap, [I(5, 4), -1, -1, -1], Config(emergency_wait_requires_moving=False))


def test_no_evidence_without_last_round():
    wt = WaitTracker()
    world = blocker_world(BODY)
    snap = Snap(rnd=10, parts=parts_of(BODY))
    wt.observe(snap)                             # a new process: no previous turn
    assert not wt.moved(world, Occupancy({}, set(), set()), snap, [I(5, 4), -1, -1, -1])
    wt2 = WaitTracker()
    wt2.observe(Snap(rnd=7, parts=parts_of(BODY + [I(5, 0)])))
    wt2.observe(snap)                            # three rounds ago: stale
    assert not wt2.moved(world, Occupancy({}, set(), set()), snap, [I(5, 4), -1, -1, -1])


def test_own_body_and_other_dragons_are_not_the_blocker():
    wt = WaitTracker()
    other = [I(9, 9), I(9, 10)]
    wt.observe(Snap(rnd=9, parts=parts_of(BODY) + parts_of(other + [I(9, 11)], did=8)))
    world = blocker_world(BODY)
    for i, t in enumerate(other):
        world.occ[t] = pack_part(False, i == 0, g.S, 8)
    snap = Snap(rnd=10, parts=parts_of(BODY) + parts_of(other, did=8))
    wt.observe(snap)
    occ = Occupancy({}, set(), set())
    assert not wt.moved(world, occ, snap, [I(5, 4), -1, -1, -1])     # 8 moved, but 7 blocks us
    own = Occupancy({I(5, 4): 3}, set(), set(), {I(5, 4): 3})
    assert not wt.moved(world, own, snap, [I(5, 4), -1, -1, -1])


def test_streak_caps_consecutive_waits():
    cfg = Config(emergency_wait_max_turns=3, emergency_wait_requires_moving=False)
    wt = WaitTracker()
    occ = Occupancy({}, set(), set())
    world = WorldMap(W, H)
    for r in range(3):
        wt.observe(Snap(rnd=r))
        assert wt.allowed(world, occ, Snap(rnd=r), [-1] * 4, cfg)
        wt.record(2)
    wt.observe(Snap(rnd=3))
    assert wt.streak == 3 and not wt.allowed(world, occ, Snap(rnd=3), [-1] * 4, cfg)
    assert wt.allowed(world, occ, Snap(rnd=3), [-1] * 4, Config(emergency_wait_max_turns=0,
                                                                  emergency_wait_requires_moving=False))
    wt.record(18)                                # a sacrifice ends the streak
    wt.observe(Snap(rnd=4))
    assert wt.streak == 0
    wt.record(2)
    wt.observe(Snap(rnd=5))                      # a move (no record) ends it too
    wt.observe(Snap(rnd=6))
    assert wt.streak == 0
