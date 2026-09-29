"""claudeswarm2's sprint defence (cb/threat.py, copied from claudebot12 with its tests): the
sprint threat map, RISKY marking of threatened first steps for long dragons, the decoy split
and its wiring in Brain.decide; plus claudeswarm2's champion gate and bodyguards.
Skipped unless the bot under test is claudeswarm2 (CB_BOT=claudeswarm2).

The 16x16 test board cannot hold a straight 20-long dragon, so the Brain tests lower
cfg.threat_min_length / cfg.threat_split_min_length to the test dragon's length."""
import pytest

from cb.config import Config as _Config
if not _Config.version.startswith("claudeswarm2"):
    pytest.skip("claudeswarm2 only", allow_module_level=True)
threat = pytest.importorskip("cb.threat")

from cb import geometry as g
from cb.budget import Budget
from cb.config import Config
from cb.dragons import reconstruct
from cb.movement import RISKY, SAFE, build_occupancy
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import EDGE_KELP, WorldMap

W = H = 16
ALL = list(range(W * H))


def I(x, y):
    return g.idx_of(x % W, y % H, W)


def body(coords, did, mine):
    """Parts of a dragon from (x, y) coordinates, head first (facings as the engine sets them)."""
    out = []
    for i, (x, y) in enumerate(coords):
        a, b = (coords[1], coords[0]) if i == 0 else (coords[i], coords[i - 1])
        dx, dy = (b[0] - a[0]) % W, (b[1] - a[1]) % H
        f = g.E if dx == 1 else g.W if dx == W - 1 else g.S if dy == 1 else g.N
        out.append(Part(I(x, y), did, mine, i == 0, f))
    return out


def straight(x, y, n, facing):
    """n tiles from (x, y) trailing away from `facing`."""
    return [(x - g.DX[facing] * i, y - g.DY[facing] * i) for i in range(n)]


def me_line(n, x=8, y=8):
    """Our dragon (id 5): head (x, y) facing N, the body trailing south."""
    return straight(x, y, n, g.N)


def snap_of(parts, my_id=5, rnd=1, units=3, limit=64, visible=None):
    mine = [p for p in parts if p.dragon_id == my_id]
    head = next(p for p in mine if p.is_head)
    vis = ALL if visible is None else visible
    return Snapshot(rnd, my_id, "A", len(mine), units, limit, head.facing, head.idx, parts, vis, [], W, H)


def seen_world():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    return world


def threats_for(parts, own_coords, world=None, my_id=5, rnd=1, visible=None, own_len=None, **cfg):
    world = world or seen_world()
    snap = snap_of(parts, my_id, rnd, visible=visible)
    if own_len is not None:
        snap.length = own_len
    dragons, vacate = reconstruct(snap, world.nbr)
    own = [I(x, y) for x, y in own_coords]
    occ = build_occupancy(world, snap, dragons, vacate, {}, 3, True)
    return threat.sprint_threats(world, snap, dragons, occ, own, Config(**cfg))


def decide(parts, my_id=5, units=3, limit=64, brain_split_round=None, **cfg):
    cfg.setdefault("threat_min_length", 8)
    cfg.setdefault("threat_split_min_length", 10)
    world = seen_world()
    snap = snap_of(parts, my_id, units=units, limit=limit)
    brain = Brain(Config(**cfg), world)
    if brain_split_round is not None:
        brain.split_round = brain_split_round
    return brain.decide(snap, Budget(10**15, 10**15))


# ------------------------------------------------------------------ sprint_threats

def test_reach_follows_the_enemy_length():
    me = me_line(10)
    enemy3 = straight(4, 8, 3, g.E)                    # head (4,8): reach 3 - 1 + 1 = 3
    t = threats_for(body(me, 5, True) + body(enemy3, 7, False), me)
    assert I(5, 8) in t and I(6, 8) in t and I(7, 8) in t
    assert I(7, 7) not in t and I(8, 7) not in t       # 4 and 5 steps away
    assert I(8, 8) not in t                            # our head: its neighbour (7,8) is at 3 = reach
    assert t[I(7, 8)] == 3
    enemy4 = straight(4, 8, 4, g.E)                    # reach 4
    t = threats_for(body(me, 5, True) + body(enemy4, 7, False), me)
    assert I(7, 7) in t and I(8, 7) not in t
    assert I(8, 8) in t                                # (7,8) at 3 < 4: it can step onto our head
    t = threats_for(body(me, 5, True) + body(enemy4, 7, False), me, threat_max_steps=2)
    assert I(6, 8) in t and I(7, 8) not in t


def test_pearl_slack_needs_a_pearl_on_the_way_with_pearl_seen():
    me = me_line(10)
    parts = body(me, 5, True) + body(straight(4, 8, 3, g.E), 7, False)   # head (4,8), E = 3
    t = threats_for(parts, me, threat_pearl_seen=True)                   # no pearl: reach 2
    assert I(6, 8) in t and I(7, 8) not in t
    world = seen_world()
    world.pearl[I(5, 8)] = 1                                             # a pearl 1 step away
    t = threats_for(parts, me, world=world, threat_pearl_seen=True)
    assert I(7, 8) in t and I(7, 7) not in t
    world = seen_world()
    world.pearl[I(7, 7)] = 1                                             # 4 steps away: too far to pay
    t = threats_for(parts, me, world=world, threat_pearl_seen=True)
    assert I(7, 8) not in t
    assert I(7, 8) in threats_for(parts, me)                             # off: the slack always counts


def test_longer_enemies_and_teammates_do_not_count():
    me = me_line(10)
    assert threats_for(body(me, 5, True) + body(straight(1, 8, 10, g.E), 7, False), me) == {}
    assert threats_for(body(me, 5, True) + body(straight(1, 8, 9, g.E), 7, False), me) != {}
    assert threats_for(body(me, 5, True) + body(straight(1, 8, 9, g.E), 7, False), me, threat_min_gain=2) == {}
    assert threats_for(body(me, 5, True) + body(straight(4, 8, 3, g.E), 7, True), me) == {}


def test_kelp_and_bodies_block_the_sprint():
    me = me_line(10)
    parts = body(me, 5, True) + body(straight(4, 8, 3, g.E), 7, False)
    world = seen_world()
    world.set_edge(I(5, 8), g.E, EDGE_KELP)
    t = threats_for(parts, me, world=world)
    assert I(6, 8) not in t and I(6, 7) in t           # round the kelp: 4 steps to (6,8)
    wall = body([(6, y) for y in range(12, 3, -1)], 9, True)    # a long teammate, head (6,12)
    t = threats_for(parts + wall, me)
    assert I(7, 8) not in t and I(5, 8) in t
    assert I(6, 8) not in t                            # a body tile is never entered


def test_our_tail_is_free_only_when_our_body_is_known():
    me = [(8, 8), (8, 9), (8, 10), (7, 10), (6, 10), (5, 10), (5, 9)]   # tail (5,9)
    enemy = straight(4, 9, 3, g.E)                     # head (4,9), reach 3
    parts = body(me, 5, True) + body(enemy, 7, False)
    assert I(6, 9) in threats_for(parts, me)           # through our tail: 2 steps
    assert I(6, 9) not in threats_for(parts, me[:5])   # tail unknown: 4 steps round it


def test_portals_carry_the_sprint():
    me = me_line(10)
    world = seen_world()
    world.nbr[I(4, 3) * 4 + g.S] = I(7, 7)             # a linked portal south of (4,3) comes out at (7,7)
    parts = body(me, 5, True) + body(straight(4, 3, 3, g.E), 7, False)   # 5+ steps away on the grid
    t = threats_for(parts, me, world=world)
    assert I(7, 7) in t and I(7, 8) in t and I(8, 7) in t


def test_incomplete_enemy_gets_hidden_slack_and_only_the_window_counts():
    me = me_line(10)
    window = g.window_indices(I(8, 8), 3, W, H)        # x, y in 5..11
    enemy = body(straight(5, 8, 3, g.E), 7, False)[:1]   # only its head (5,8) is in view
    parts = body(me, 5, True)[:4] + enemy
    t = threats_for(parts, me, visible=window, own_len=10)
    assert I(7, 8) in t and I(6, 7) in t               # 1 + 2 hidden: reach 3
    assert I(8, 7) not in t
    assert all(x in window for x in t)
    t = threats_for(parts, me, visible=window, own_len=10, threat_hidden_extra=0)
    assert I(6, 8) in t and I(7, 8) not in t           # reach 1


def test_last_round_skips_lower_ids():
    me = me_line(10)
    for did, rnd, hit in ((3, 499, False), (3, 498, True), (7, 499, True)):
        parts = body(me, 5, True) + body(straight(4, 8, 3, g.E), did, False)
        assert (I(7, 8) in threats_for(parts, me, rnd=rnd)) == hit


def test_node_budget_bounds_the_work():
    me = me_line(10)
    parts = body(me, 5, True) + body(straight(4, 8, 3, g.E), 7, False)
    assert threats_for(parts, me, threat_max_nodes=0) == {}


# ------------------------------------------------------------------ first steps in Brain

def _status(dec, d):
    return next(s for s, dd, _ in dec.steps if dd == d)


def test_threatened_first_step_is_risky_only_for_long_dragons():
    parts = body(me_line(10), 5, True) + body(straight(4, 8, 3, g.E), 7, False)
    dec = decide(parts, split_voluntary=False)
    assert _status(dec, g.W) == RISKY and _status(dec, g.N) == SAFE
    assert dec.action.dirs != [g.W]
    assert _status(decide(parts, split_voluntary=False, threat_min_length=11), g.W) == SAFE
    assert _status(decide(parts, split_voluntary=False, threat_defence=False), g.W) == SAFE


# ------------------------------------------------------------------ decoy split

def _cornered(n=12):
    """Our 12-long dragon, head (8,8); enemies of length 3 threaten W, N and E; tail (8,3)."""
    return (body(me_line(n), 5, True) + body(straight(6, 7, 3, g.E), 7, False)
            + body(straight(10, 7, 3, g.W), 8, False))


def test_decoy_split_when_every_survivable_step_is_threatened():
    dec = decide(_cornered(), split_voluntary=False, threat_split=True)
    assert dec.reason == "threat-split"
    assert dec.action.count == 10


def test_no_decoy_split_with_an_unthreatened_step():
    parts = body(me_line(12), 5, True) + body(straight(6, 7, 3, g.E), 7, False)   # E is free
    dec = decide(parts, split_voluntary=False, threat_split=True)
    assert dec.reason != "threat-split" and dec.action.dirs == [g.E]


def test_no_decoy_split_when_the_child_head_is_threatened():
    parts = _cornered() + body(straight(6, 3, 3, g.E), 9, False)   # reaches our tail (8,3)
    assert decide(parts, split_voluntary=False, threat_split=True, sprint_attack=False).reason != "threat-split"


def test_decoy_split_switches_and_thresholds():
    assert decide(_cornered(), split_voluntary=False, threat_split=False).reason != "threat-split"
    assert decide(_cornered(), split_voluntary=False, threat_split=False).reason != "threat-split"
    assert decide(_cornered(), split_voluntary=False, threat_split=True, threat_split_min_length=13).reason != "threat-split"
    assert decide(_cornered(), split_voluntary=False, threat_split=True, threat_min_length=13).reason != "threat-split"
    assert decide(_cornered(), split_voluntary=False, threat_split=True, threat_defence=False).reason != "threat-split"


def test_decoy_split_legality_and_unit_reserve():
    assert decide(_cornered(), units=63, limit=64, split_voluntary=False, threat_split=True,
                  emergency_reserve_units=0).reason == "threat-split"
    assert decide(_cornered(), units=64, limit=64, split_voluntary=False, threat_split=True,
                  emergency_reserve_units=0).reason != "threat-split"
    # the reserve (split.reserve_blocks): a dragon shorter than the exemption length leaves the last slots
    assert decide(_cornered(), units=60, limit=64, split_voluntary=False, threat_split=True,
                  emergency_reserve_units=8, emergency_reserve_min_length=13).reason != "threat-split"
    assert decide(_cornered(), units=55, limit=64, split_voluntary=False, threat_split=True,
                  emergency_reserve_units=8, emergency_reserve_min_length=13).reason == "threat-split"
    assert decide(_cornered(), units=60, limit=64, split_voluntary=False, threat_split=True,
                  emergency_reserve_units=8, emergency_reserve_min_length=12).reason == "threat-split"


def test_decoy_split_needs_the_child_head_clear_of_enemy_heads():
    # tail (8,3); enemy heads (6,7) and (10,7) are 6 away
    assert decide(_cornered(), split_voluntary=False, threat_split=True,
                  threat_split_child_clear=6).reason == "threat-split"
    assert decide(_cornered(), split_voluntary=False, threat_split=True,
                  threat_split_child_clear=7).reason != "threat-split"
    # a longer enemy (never a threat) 2 tiles from our tail still blocks the split
    parts = _cornered() + body(straight(10, 3, 14, g.W), 9, False)
    assert decide(parts, split_voluntary=False, threat_split=True, sprint_attack=False).reason != "threat-split"
    assert decide(parts, split_voluntary=False, threat_split=True, sprint_attack=False,
                  threat_split_child_clear=0).reason == "threat-split"


def test_brain_decoy_split_bookkeeping():
    world = seen_world()
    snap = snap_of(_cornered())
    brain = Brain(Config(split_voluntary=False, threat_split=True, threat_min_length=8,
                         threat_split_min_length=10), world)
    dec = brain.decide(snap, Budget(10**15, 10**15))
    assert dec.reason == "threat-split"
    assert brain.last_split == 10 and brain.split_round == snap.round and brain.last_moves == []


# ------------------------------------------------------------------ voluntary split gate

def test_no_voluntary_split_while_our_head_is_in_sprint_reach():
    me = me_line(8)
    parts = body(me, 5, True) + body(straight(5, 8, 3, g.E), 7, False)   # (7,8) 2 steps: head in reach
    assert decide(parts, brain_split_round=-10, threat_defence=False).reason == "split"
    assert decide(parts, brain_split_round=-10).reason != "split"
    assert decide(parts, brain_split_round=-10, threat_min_length=9).reason == "split"


def test_default_scope_is_valuable_dragons_only():
    cfg = Config()
    assert cfg.threat_defence and cfg.threat_min_length == 20
    assert cfg.threat_split and cfg.threat_split_min_length == 20 and not cfg.threat_pearl_seen
    parts = body(me_line(10), 5, True) + body(straight(4, 8, 3, g.E), 7, False)
    world = seen_world()
    dec = Brain(Config(split_voluntary=False), world).decide(snap_of(parts), Budget(10**15, 10**15))
    assert _status(dec, g.W) == SAFE
