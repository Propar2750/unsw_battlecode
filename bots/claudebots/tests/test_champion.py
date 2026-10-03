"""feat/c10-champion: keeping giants alive for the round-500 longest-dragon tiebreak.

- split.reserve_blocks / emergency_allowed / choose_split: the unit reserve exempts only
  dragons at least cfg.emergency_reserve_min_length long, and voluntary splits obey it
- split.emergency_choice: giants wait (split off 2) instead of halving
  (cfg.emergency_wait_huge); no bulk handed to a stuck child (cfg.emergency_stuck_child);
  every answer is a legal split
- movement.trap_limits: the stricter trap check for big dragons
- movement.giant_threat: which RISKY steps a giant avoids
Skipped for bots without these options.
"""
import pytest

from cb import geometry as g
from cb.config import Config

if not hasattr(Config, "emergency_stuck_child"):
    pytest.skip("this bot has no champion split rules", allow_module_level=True)

from cb.dragons import OwnBody, reconstruct
from cb.movement import (Occupancy, build_occupancy, first_steps, giant_threat, split_legal,
                         trap_limits)
from cb.split import choose_split, emergency_allowed, emergency_choice, reserve_blocks
from cb.vision import Part, Snapshot
from cb.world import EDGE_KELP, WorldMap

W = H = 12


def I(x, y):
    return g.idx_of(x, y, W)


class Snap:
    def __init__(self, length, units=1, limit=64, rnd=10):
        self.length, self.unit_count, self.unit_limit, self.round = length, units, limit, rnd


def cfg(**kw):
    base = dict(emergency_reserve_units=12, emergency_reserve_min_length=48, emergency_split_long_length=10,
                emergency_split_max_units=64, emergency_split_long_max_units=64,
                emergency_split_huge_length=48, emergency_keep_front=True, emergency_wait_max=8,
                emergency_wait_huge=True, emergency_stuck_child=True)
    base.update(kw)
    return Config(**base)


# ------------------------------------------------------------------ reserve

def test_reserve_boundaries():
    c = cfg()
    assert not reserve_blocks(Snap(47, 51), c)       # 51 < 64 - 12
    assert reserve_blocks(Snap(47, 52), c)           # inside the reserve
    assert reserve_blocks(Snap(10, 63), c)           # long_length no longer exempts
    assert not reserve_blocks(Snap(48, 63), c)       # exactly the exemption length
    assert emergency_allowed(Snap(47, 51), c)
    assert not emergency_allowed(Snap(47, 52), c)
    assert emergency_allowed(Snap(48, 63), c)
    assert not emergency_allowed(Snap(48, 64), c)    # at the limit no split is legal
    assert not emergency_allowed(Snap(200, 64), c)


def test_reserve_min_length_zero_falls_back_to_long_length():
    c = cfg(emergency_reserve_min_length=0)
    assert not reserve_blocks(Snap(10, 63), c)
    assert reserve_blocks(Snap(9, 52), c)
    c = cfg(emergency_reserve_min_length=0, emergency_split_long_length=0)
    assert reserve_blocks(Snap(100, 52), c)          # no exemption at all
    assert not reserve_blocks(Snap(5, 63), cfg(emergency_reserve_units=0))


def _open_dragon(n=10, units=1, limit=64):
    world = WorldMap(W, H)
    segs = [I(9 - i, 5) for i in range(n)]
    parts = [Part(s, 0, True, i == 0, g.E) for i, s in enumerate(segs)]
    snap = Snapshot(10, 0, "A", n, units, limit, g.E, segs[0], parts, g.window_indices(segs[0], 3, W, H),
                    [], W, H)
    dragons, vac = reconstruct(snap)
    body = OwnBody(W, H)
    body.update(snap, dragons, [], 0)
    return world, build_occupancy(world, snap, dragons, vac, body.vacate_table(), 0), snap, segs


def test_voluntary_split_obeys_the_reserve():
    kw = dict(split_voluntary=True, split_min_length=8, split_child_length=3, split_max_units=64,
              split_cooldown=5, split_child_exits=1)
    world, occ, snap, segs = _open_dragon(units=51)
    assert choose_split(world, occ, snap, segs, cfg(**kw), 99, True) == 3
    world, occ, snap, segs = _open_dragon(units=52)
    assert choose_split(world, occ, snap, segs, cfg(**kw), 99, True) == 0
    assert choose_split(world, occ, snap, segs, cfg(split_respect_reserve=False, **kw), 99, True) == 3


# ------------------------------------------------------------------ wait instead of halving

# feat/c10-sacrifice: a doomed parent (nothing next to the head frees) sacrifices its front
# before the giants' wait; the wait rule is pinned here on its own (tests/test_sacrifice.py)
NOSAC = {"emergency_sacrifice_front": False} if hasattr(Config, "emergency_sacrifice_front") else {}


def test_giant_waits_instead_of_halving():
    segs = [I(5, 5 + i) for i in range(6)]            # only the front of us is known
    boxed = [-1, -1, -1, -1]                          # no own segment next to the head
    occ = Occupancy({}, set(), set())
    assert emergency_choice(None, occ, Snap(60), segs, boxed, cfg(**NOSAC)) == 2
    assert emergency_choice(None, occ, Snap(48), segs, boxed, cfg(**NOSAC)) == 2
    assert emergency_choice(None, occ, Snap(47), segs, boxed, cfg(**NOSAC)) == 23     # below huge: halves
    assert emergency_choice(None, occ, Snap(60), segs, boxed, cfg(emergency_wait_huge=False, **NOSAC)) == 30
    assert emergency_choice(None, occ, Snap(60), segs, boxed, cfg(emergency_split_huge_length=0, **NOSAC)) == 30


def test_giant_candidate_segment_still_beats_waiting():
    coil = [I(5, 5), I(5, 6), I(6, 6), I(6, 5), I(6, 4), I(5, 4)] + [I(4, 4 + i) for i in range(6)]
    k = emergency_choice(None, Occupancy({}, set(), set()), Snap(60), coil,
                         [I(5, 4), I(6, 5), I(5, 6), I(4, 5)], cfg(emergency_stuck_child=False))
    assert k == 60 - 7                                # keep_front: the furthest candidate j = 7


# ------------------------------------------------------------------ stuck child

# head (5,5) boxed by kelp N and W, its neck S; our own segment 3 is east of the head,
# so keep_front splits off 9 of 12 (parent 3). The tail (7,2) is the child's head.
COIL = [I(5, 5), I(5, 6), I(6, 6), I(6, 5), I(7, 5), I(8, 5), I(9, 5), I(9, 4), I(9, 3), I(9, 2),
        I(8, 2), I(7, 2)]


def _coil_world(tail_walled):
    world = WorldMap(W, H)
    world.set_edge(I(5, 5), g.N, EDGE_KELP)
    world.set_edge(I(5, 5), g.W, EDGE_KELP)
    if tail_walled:
        for d in (g.N, g.W, g.S):
            world.set_edge(I(7, 2), d, EDGE_KELP)
    n = len(COIL)
    own = {s: n - i for i, s in enumerate(COIL)}
    occ = Occupancy(dict(own), set(), set(), own)
    dests = [dest for _, _, dest in first_steps(world, occ, COIL[0])]
    return world, occ, dests


def test_stuck_child_gets_two_instead_of_the_bulk():
    world, occ, dests = _coil_world(tail_walled=True)
    assert emergency_choice(world, occ, Snap(12), COIL, dests, cfg(emergency_stuck_child=False)) == 9
    assert emergency_choice(world, occ, Snap(12), COIL, dests, cfg()) == 2


def test_free_child_keeps_the_bulk_split():
    world, occ, dests = _coil_world(tail_walled=False)
    assert emergency_choice(world, occ, Snap(12), COIL, dests, cfg()) == 9


def test_stuck_rule_needs_the_whole_body():
    world, occ, dests = _coil_world(tail_walled=True)
    assert emergency_choice(world, occ, Snap(13), COIL, dests, cfg()) == 13 - 3


def test_stuck_rule_respects_the_unit_limit():
    world, occ, dests = _coil_world(tail_walled=True)
    assert emergency_choice(world, occ, Snap(12, 64, 64), COIL, dests, cfg()) == 0
    assert emergency_choice(world, occ, Snap(12, 63, 64), COIL, dests, cfg()) == 2


def test_every_emergency_choice_is_legal():
    occ = Occupancy({}, set(), set())
    segs = [I(5, 5 + i) for i in range(6)]
    for length in range(2, 90):
        for units, limit in ((1, 64), (62, 64), (63, 64), (64, 64), (8, 8)):
            for kw in ({}, {"emergency_wait_huge": False}, {"emergency_keep_front": False}):
                k = emergency_choice(WorldMap(W, H), occ, Snap(length, units, limit), segs, [-1, -1, -1, -1], cfg(**kw))
                assert k == 0 or (split_legal(length, k, units, limit) and k >= 2 and length - k >= 2)
                if units >= limit or length < 4:
                    assert k == 0


# ------------------------------------------------------------------ big-dragon trap check

@pytest.mark.parametrize("length,want", [
    (59, (8, 140)),         # below big_length: unchanged
    (60, (23, 140)),        # margin + 15; 2 * 60 < 140 keeps the cap
    (100, (33, 200)),
    (200, (58, 300)),       # capped at big_trap_cap_max
])
def test_trap_limits(length, want):
    assert trap_limits(length, 8, 140, 60, 0.25, 300) == want


def test_trap_limits_off():
    assert trap_limits(500, 8, 140, 0, 0.25, 300) == (8, 140)
    assert trap_limits(500, 8, 400, 60, 0.0, 300) == (8, 400)    # a larger cap is kept


# ------------------------------------------------------------------ giant_threat

def test_giant_threat_only_counts_enemy_heads():
    world = WorldMap(W, H)
    occ = Occupancy({}, set(), set())
    head = I(5, 5)
    assert giant_threat(world, occ, head, g.E, [I(7, 5)])       # (6,5) is next to the enemy head
    assert not giant_threat(world, occ, head, g.W, [I(7, 5)])
    assert not giant_threat(world, occ, head, g.E, [])          # a teammate's head is not passed
