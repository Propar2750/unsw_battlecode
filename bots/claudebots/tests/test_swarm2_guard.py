"""claudeswarm2's champion guard: the merge's champion runs the sprint defence (cb/threat.py)
at any length and decoy-splits from cfg.champion_split_min_length; bodyguards
(swarm.guard_targets, hunt.guard_trade) trade enemy heads that threaten the champion.
Skipped unless the bot under test is claudeswarm2 (CB_BOT=claudeswarm2)."""
import pytest

from cb.config import Config
if not Config.version.startswith("claudeswarm2"):
    pytest.skip("claudeswarm2 only", allow_module_level=True)

from cb import geometry as g
from cb import swarm
from cb.budget import Budget
from cb.comms import Gossip
from cb.dragons import reconstruct
from cb.hunt import guard_trade
from cb.movement import RISKY, SAFE
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import WorldMap

W = H = 40
BIG = Budget(10 ** 15, 10 ** 15)


def I(x, y):
    return (y % H) * W + x % W


def cfg(**over):
    base = dict(comms_enabled=True, merge_enabled=True, guard_enabled=True, split_voluntary=False,
                champion_guard_cap=0)
    base.update(over)
    return Config(**base)


def line(did, mine, head, n, facing):
    """A straight dragon: head at `head` (x, y), the body trailing away from `facing`."""
    x, y = head
    out = []
    for i in range(n):
        out.append(Part(I(x - g.DX[facing] * i, y - g.DY[facing] * i), did, mine, i == 0, facing))
    return out


def snap(parts, my_id=5, rnd=420, units=20, visible=None):
    mine = [p for p in parts if p.dragon_id == my_id]
    head = next(p for p in mine if p.is_head)
    vis = g.window_indices(head.idx, 3, W, H) if visible is None else visible
    return Snapshot(rnd, my_id, "A", len(mine), units, 64, head.facing, head.idx, parts, vis, [], W, H)


def seen_world():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    return world


def champ_record(did, length, head, rnd=419):
    return (did, length, I(*head), rnd, g.N)


# ------------------------------------------------------------------ guard_targets

def test_guard_targets_short_enemies_in_reach_of_a_visible_champion():
    me = line(5, True, (10, 12), 3, g.N)
    champ = line(9, True, (10, 9), 6, g.W)            # head (10,9), body east of it
    foe = line(70, False, (8, 11), 3, g.N)             # 3 long, head 3 from the champion's head
    s = snap(me + champ + foe)
    d = reconstruct(s)[0]
    c = cfg()
    assert swarm.guard_targets(c, s, champ_record(9, 30, (10, 9)), d) == {I(8, 11)}
    # the foe is wholly in view: reach 3 - 1 + 1 (pearl slack) = 3; 4 away needs the margin
    assert swarm.guard_targets(cfg(guard_margin=0), s, champ_record(9, 30, (10, 9)), d) == set()
    # an enemy as long as the champion never gains by a head-on
    short = line(9, True, (10, 9), 3, g.W)
    s3 = snap(me + short + foe)
    assert swarm.guard_targets(c, s3, champ_record(9, 3, (10, 9)), reconstruct(s3)[0]) == set()


def test_guard_targets_needs_the_champion_in_view_and_the_merge_on():
    me = line(5, True, (10, 12), 3, g.N)
    foe = line(70, False, (8, 11), 3, g.N)
    champ = line(9, True, (10, 9), 6, g.W)
    s = snap(me + foe)                                  # champion not in view
    assert swarm.guard_targets(cfg(), s, champ_record(9, 30, (10, 9)), reconstruct(s)[0]) == set()
    s = snap(me + champ + foe)
    d = reconstruct(s)[0]
    assert swarm.guard_targets(cfg(guard_enabled=False), s, champ_record(9, 30, (10, 9)), d) == set()
    assert swarm.guard_targets(cfg(merge_champion_round=450), s, champ_record(9, 30, (10, 9)), d) == set()
    assert swarm.guard_targets(cfg(), s, None, d) == set()
    # we are the champion: we defend ourselves instead
    assert swarm.guard_targets(cfg(), s, champ_record(5, 30, (10, 12)), d) == set()


def test_guard_targets_far_enemy_is_ignored():
    me = line(5, True, (10, 12), 3, g.N)
    champ = line(9, True, (10, 9), 6, g.W)
    foe = line(70, False, (13, 13), 2, g.N)             # 2 long: reach 2 (+1 margin); 7 away
    s = snap(me + champ + foe)
    assert swarm.guard_targets(cfg(), s, champ_record(9, 30, (10, 9)), reconstruct(s)[0]) == set()


# ------------------------------------------------------------------ guard_trade and the Brain

def test_guard_trade_ignores_the_length_gates():
    me = line(5, True, (10, 12), 6, g.N)                # 6 long
    foe = line(70, False, (9, 11), 3, g.S)              # 3 long, shorter than us, head (9,11)
    s = snap(me + foe)
    d = reconstruct(s)[0]
    c = cfg()
    assert guard_trade(seen_world(), s, d, [p.idx for p in me], c, {I(9, 11)}) is not None
    assert guard_trade(seen_world(), s, d, [p.idx for p in me], c, set()) is None
    assert guard_trade(seen_world(), s, d, [p.idx for p in me], cfg(trade_enabled=False), {I(9, 11)}) is None


def test_brain_bodyguard_trades_the_threat_before_feeding():
    me = line(5, True, (10, 12), 6, g.N)
    champ = line(9, True, (10, 9), 6, g.W)
    foe = line(70, False, (9, 11), 3, g.S)
    s = snap(me + champ + foe)
    brain = Brain(cfg(), seen_world())
    brain.gossip.offer_champ(9, 30, I(10, 9), 419, g.W, 420)
    dec = brain.decide(s, BIG)
    assert dec.reason == "guard-trade"
    off = Brain(cfg(guard_enabled=False), seen_world())
    off.gossip.offer_champ(9, 30, I(10, 9), 419, g.W, 420)
    assert off.decide(s, BIG).reason != "guard-trade"


# ------------------------------------------------------------------ the champion's own defence

def _status(dec, d):
    return next(st for st, dd, _ in dec.steps if dd == d)


def test_short_champion_marks_threatened_steps_risky():
    me = line(5, True, (10, 10), 8, g.N)                # 8 long, below threat_min_length 20
    foe = line(70, False, (7, 10), 3, g.E)              # head 3 west, body out of view: reach 3
    s = snap(me + foe)
    brain = Brain(cfg(), seen_world())
    dec = brain.decide(s, BIG)
    assert brain.plan.role == swarm.ROLE_CHAMPION
    assert _status(dec, g.W) == RISKY and dec.action.dirs != [g.W]
    off = Brain(cfg(champion_threat=False), seen_world())
    assert _status(off.decide(s, BIG), g.W) == SAFE
    normal = Brain(cfg(merge_enabled=False), seen_world())    # not a champion: 8 < 20
    assert _status(normal.decide(s, BIG), g.W) == SAFE


def test_champion_decoy_split_from_its_own_min_length():
    me = line(5, True, (10, 10), 10, g.N)              # tail (10,19)
    foes = line(70, False, (8, 9), 3, g.E) + line(71, False, (12, 9), 3, g.W)
    s = snap(me + foes, visible=list(range(W * H)))
    brain = Brain(cfg(), seen_world())
    dec = brain.decide(s, BIG)
    assert brain.plan.role == swarm.ROLE_CHAMPION
    assert dec.reason == "threat-split" and dec.action.count == 8
    high = Brain(cfg(champion_split_min_length=11), seen_world())
    assert high.decide(s, BIG).reason != "threat-split"
