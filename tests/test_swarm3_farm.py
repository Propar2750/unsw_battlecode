"""claudeswarm3's every-round tile farming (cb/farm.py, comms T_HOT, strategy "farm",
"farm-split", "farm-approach"). The board: a 1-wide kelp corridor at x = 5 from y = 0
(closed) to y = 5, open to the south onto an open field; its tiles y = 0..4 are hot.
Skipped unless the bot under test is claudeswarm3 (CB_BOT=claudeswarm3)."""
import pytest

from cb.config import Config
if not Config.version.startswith("claudeswarm3"):
    pytest.skip("claudeswarm3 only", allow_module_level=True)

from cb import comms, farm
from cb import geometry as g
from cb.budget import Budget
from cb.comms import Gossip
from cb.movement import Occupancy, first_steps
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import EDGE_KELP, WorldMap

W = H = 16
HOT = [(5, y) for y in range(5)]


def I(x, y):
    return (y % H) * W + x % W


def corridor_world(hot=True):
    world = WorldMap(W, H)
    for y in range(6):
        world.set_edge(I(5, y), g.W, EDGE_KELP)
        world.set_edge(I(5, y), g.E, EDGE_KELP)
    world.set_edge(I(5, 0), g.N, EDGE_KELP)
    world.last_seen = [0] * (W * H)
    if hot:
        for x, y in HOT:
            world.mark_hot(I(x, y))
            world.next_spawn[I(x, y)] = 1
    return world


def cfg(**over):
    base = dict(farm_enabled=True, comms_enabled=True, split_voluntary=False)
    base.update(over)
    return Config(**base)


class Snap:
    def __init__(self, head, length, rnd=20, my_id=3, units=4, limit=64):
        self.head, self.length, self.round, self.my_id = head, length, rnd, my_id
        self.unit_count, self.unit_limit = units, limit


def own_occ(segs):
    n = len(segs)
    own = {s: n - i for i, s in enumerate(segs)}
    return Occupancy(dict(own), set(), set(), own)


def column(x, y0, n, facing):
    """Tiles of a straight body: head (x, y0), the rest opposite `facing`."""
    return [I(x - g.DX[facing] * i, y0 - g.DY[facing] * i) for i in range(n)]


def line(did, mine, head, n, facing):
    return [Part(t, did, mine, i == 0, facing) for i, t in enumerate(column(head[0], head[1], n, facing))]


def snapshot(parts, my_id=3, rnd=20, units=4):
    mine = [p for p in parts if p.dragon_id == my_id]
    head = next(p for p in mine if p.is_head)
    return Snapshot(rnd, my_id, "A", len(mine), units, 64, head.facing, head.idx, parts,
                    g.window_indices(head.idx, 3, W, H), [], W, H)


# ------------------------------------------------------------------ farm.py

def test_pocket_finds_the_dead_end_and_its_hot_tiles():
    world = corridor_world()
    tiles, nhot, closed, busy, food = farm.pocket(world, I(5, 5), I(5, 6), 20, 3, 20, 3)
    assert closed and not busy and nhot == 5 and food == 5 and len(tiles) == 6 and tiles[0] == I(5, 5)
    # from the field, a step is no pocket
    _, _, closed2, _, _ = farm.pocket(world, I(6, 6), I(5, 6), 20, 3, 20, 3)
    assert not closed2
    # a never-seen tile is counted, not expanded
    world.last_seen[I(5, 3)] = -1
    tiles3, _, closed3, _, _ = farm.pocket(world, I(5, 5), I(5, 6), 20, 3, 20, 3)
    assert closed3 and len(tiles3) == 3


def test_pocket_is_busy_with_another_dragon_in_it():
    world = corridor_world()
    world.occ[I(5, 2)] = 1 | (9 << 5)          # dragon 9 seen there this round
    world.occ_seen[I(5, 2)] = 20
    assert farm.pocket(world, I(5, 5), I(5, 6), 20, 3, 20, 3)[3]
    assert not farm.pocket(world, I(5, 5), I(5, 6), 20, 9, 20, 3)[3]   # our own body is not busy
    world.occ_seen[I(5, 2)] = 10                                        # an old sighting
    assert not farm.pocket(world, I(5, 5), I(5, 6), 20, 3, 20, 3)[3]


def test_farm_steps_need_hot_tiles_and_no_claim():
    world = corridor_world()
    c = cfg()
    segs = column(5, 6, 3, g.N)
    occ = own_occ(segs)
    steps = [x for x in first_steps(world, occ, I(5, 6)) if x[0] != 0]
    snap = Snap(I(5, 6), 3)
    fs = farm.farm_steps(world, snap, steps, c, False)
    assert [s[0] for s in fs] == [g.N]
    cold = corridor_world(hot=False)
    assert farm.farm_steps(cold, snap, steps, c, False) == []
    for y in (0, 2, 4):                                    # 3 pearls: not worth an exit split
        cold.pearl[I(5, y)] = 1
    assert farm.farm_steps(cold, snap, steps, c, False) == []
    cold.pearl[I(5, 1)] = 1                                # 4: worth it
    assert [s[0] for s in farm.farm_steps(cold, snap, steps, c, False)] == [g.N]
    go = Gossip(W, H, c)
    go.claim_hot(I(5, 2), 7, 10, 18, True)                 # a teammate is inside
    assert farm.farm_steps(world, snap, steps, c, False, go) == []
    assert farm.farm_steps(world, snap, steps, c, True, go)   # already farming: carry on


def test_farm_split_keeps_two_at_the_dead_end():
    world = corridor_world()
    c = cfg()
    segs = column(5, 0, 9, g.N)                   # head at the dead end, tail at (5, 8) on the field
    occ = own_occ(segs)
    assert farm.farm_split(world, occ, Snap(I(5, 0), 9), segs, c) == 7
    assert farm.farm_split(world, occ, Snap(I(5, 0), 9, units=64), segs, c) == 0   # no free slot
    assert farm.farm_split(world, own_occ(segs[:3]), Snap(I(5, 0), 3), segs[:3], c) == 0   # too short


def test_eligible():
    c = cfg()
    assert farm.eligible(c, Snap(0, 3), False)
    assert not farm.eligible(c, Snap(0, 3), True)                # a feeder
    assert not farm.eligible(c, Snap(0, 3, units=63), False)     # no slot left for the exit split
    assert not farm.eligible(cfg(farm_enabled=False), Snap(0, 3), False)


# ------------------------------------------------------------------ comms T_HOT

def test_hot_words_mark_the_world_and_carry_claims():
    c = cfg()
    world = WorldMap(W, H)
    go = Gossip(W, H, c)
    go.world = world
    word = comms.encode(comms.T_HOT, 7, 12, 5, 2, 30, 0, comms.F_INSIDE)
    assert go.hear([word], 31) == 1
    assert world.hot[I(5, 2)] and go.hot[I(5, 2)] == [7, 12, 30, True]
    assert go.farm_blocked(I(5, 4), 3, 20, 31)                   # inside, fresh: blocked whatever our length
    assert not go.farm_blocked(I(5, 4), 7, 20, 31)               # our own claim
    assert not go.farm_blocked(I(14, 12), 3, 20, 31)             # another corridor
    assert not go.farm_blocked(I(5, 4), 3, 20, 31 + c.farm_busy_rounds + 1)
    nobody = comms.encode(comms.T_HOT, (1 << 14) - 1, 2, 9, 9, 30, 0)
    go.hear([nobody], 31)
    assert world.hot[I(9, 9)] and go.hot[I(9, 9)][0] == -1


def test_walking_claims_block_only_shorter_dragons():
    c = cfg()
    go = Gossip(W, H, c)
    go.claim_hot(I(5, 2), 7, 12, 30, False)
    assert go.farm_blocked(I(5, 2), 3, 10, 31)
    assert not go.farm_blocked(I(5, 2), 3, 13, 31)
    assert go.farm_blocked(I(5, 2), 8, 12, 31) and not go.farm_blocked(I(5, 2), 6, 12, 31)   # ties: lower id
    go.claim_hot(I(5, 2), 3, 13, 29, False)                  # older: ignored
    assert go.hot[I(5, 2)][0] == 7


def test_outgoing_sends_our_claim():
    c = cfg()
    go = Gossip(W, H, c)
    go.offer_champ(3, 5, I(1, 1), 30, g.N, 30)
    go.note_hot(I(9, 9), 30)
    go.claim_hot(I(5, 2), 3, 5, 30, True)
    go.own_claim = I(5, 2)
    words = [w for w in go.outgoing(30, 0) if w is not None]
    hot = [comms.decode(w) for w in words if (w >> 62) == comms.T_HOT]
    assert hot and hot[0][1] == 3 and (hot[0][3], hot[0][4]) == (5, 2)


# ------------------------------------------------------------------ strategy

def test_brain_farms_into_the_corridor_and_splits_at_its_end():
    world = corridor_world()
    brain = Brain(cfg(), world)
    s = snapshot(line(3, True, (5, 6), 3, g.N))
    dec = brain.decide(s, Budget(10 ** 15, 10 ** 15))
    assert dec.reason == "farm" and dec.action.dirs == [g.N]
    assert brain.gossip.hot[I(5, 4)][0] == 3 and brain.gossip.hot[I(5, 4)][3]
    # at the dead end, 9 long, every step fatal: keep 2, the child walks out
    world2 = corridor_world()
    brain2 = Brain(cfg(), world2)
    brain2.farm_until = 30
    s2 = snapshot(line(3, True, (5, 0), 9, g.N), rnd=25)
    dec2 = brain2.decide(s2, Budget(10 ** 15, 10 ** 15))
    assert dec2.reason == "farm-split" and dec2.action.count == 7


def test_brain_without_farming_stays_out():
    world = corridor_world()
    brain = Brain(cfg(farm_enabled=False), world)
    dec = brain.decide(snapshot(line(3, True, (5, 6), 3, g.N)), Budget(10 ** 15, 10 ** 15))
    assert dec.reason != "farm" and dec.action.dirs != [g.N]


# ------------------------------------------------------------------ lean farm maps

def test_lean_map_needs_hot_tiles_and_few_spawning_tiles():
    from cb.world import SPAWN_NEVER, SPAWN_YES
    c = cfg(farm_lean_units=6)
    world = corridor_world()
    world.spawns = [SPAWN_NEVER] * (W * H)
    for t in range(20):
        world.spawns[t] = SPAWN_YES
    go = Gossip(W, H, c)
    assert farm.lean_map(c, world, go) and go.lean                 # 20 of 256 tiles spawn, hot tiles known
    assert not farm.lean_map(cfg(farm_lean_units=0), world, None)
    rich = corridor_world()
    rich.spawns = [SPAWN_YES] * (W * H)
    assert not farm.lean_map(c, rich, Gossip(W, H, c))
    nothing = corridor_world(hot=False)
    nothing.spawns = [0] * (W * H)
    assert not farm.lean_map(c, nothing, None)                     # nothing classified yet
    # a teammate's word makes a fresh process lean at once
    child = Gossip(W, H, c)
    child.world = WorldMap(W, H)
    go.note_hot(I(5, 2), 30)
    words = [w for w in go.outgoing(30, 0) if w is not None]
    child.hear(words, 30)
    assert child.lean and farm.lean_map(c, WorldMap(W, H), child)


def test_pocket_target_finds_the_dead_end_behind_a_path():
    world = corridor_world(hot=False)
    for y in range(4):
        world.pearl[I(5, y)] = 1
    snap = Snap(I(7, 7), 3)
    path = [I(6, 7), I(5, 7), I(5, 6), I(5, 5), I(5, 4), I(5, 3)]
    assert farm.pocket_target(world, path, snap, cfg())
    world.pearl[I(5, 0)] = 0
    assert not farm.pocket_target(world, path, snap, cfg())        # 3 pearls
    assert not farm.pocket_target(world, [I(8, 7), I(9, 7)], snap, cfg())   # open field
    assert not farm.pocket_target(world, [], snap, cfg())


def test_no_farming_on_small_maps():
    c = cfg()
    c.small_map_active = True
    assert not farm.eligible(c, Snap(0, 3), False)
    c.farm_small_maps = True
    assert farm.eligible(c, Snap(0, 3), False)
