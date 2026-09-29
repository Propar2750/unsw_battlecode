"""claudeswarm1's merge endgame: champion election over the gossip, feeders walking to the
champion and dying in its view (swarm.plan_turn, feed_direction, champion_gone; comms
death notices), and the Brain wiring (the "feed" move, the champion never trades).
Skipped for bots without the merge."""
import pytest

swarm = pytest.importorskip("cb.swarm")
if not hasattr(swarm, "feed_direction"):
    pytest.skip("this bot has no merge", allow_module_level=True)

from types import SimpleNamespace

from cb import geometry as g
from cb.budget import Budget
from cb.comms import T_CHAMP, T_DEAD, Gossip, decode, encode
from cb.config import Config
from cb.dragons import reconstruct
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import WorldMap

W = H = 40


def I(x, y):
    return (y % H) * W + x % W


def cfg(**over):
    base = dict(comms_enabled=True, merge_enabled=True, hunt_enabled=True, hunt_min_units=1,
                split_voluntary=False)
    base.update(over)
    return Config(**base)


def snap(rnd=400, my_id=5, length=4, units=20, head=None, facing=g.N, parts=()):
    head = I(10, 10) if head is None else head
    return Snapshot(rnd, my_id, "A", length, units, 64, facing, head, list(parts),
                    g.window_indices(head, 3, W, H), [], W, H)


def gossip_with(c, champ_id, champ_len, champ_head, rnd, facing=g.E):
    go = Gossip(W, H, c)
    go.offer_champ(champ_id, champ_len, champ_head, rnd, facing, rnd)
    return go


def dragons_of(s):
    return reconstruct(s)[0]


def champ_parts(did, cells, facing=g.E):
    return [Part(I(*c), did, True, i == 0, facing) for i, c in enumerate(cells)]


# ------------------------------------------------------------------ roles

def test_we_are_the_champion_when_our_claim_is_best():
    c = cfg()
    s = snap(length=30)
    go = gossip_with(c, 9, 20, I(30, 30), 399)
    go.offer_champ(s.my_id, s.length, s.head, s.round, s.facing, s.round)
    plan = swarm.plan_turn(c, s, go, {})
    assert plan.role == swarm.ROLE_CHAMPION and plan.goal < 0 and not plan.feed
    early = swarm.plan_turn(c, snap(rnd=350, length=30), go, {})
    assert early.role == swarm.ROLE_NORMAL                      # champion protections only from merge_start
    assert swarm.plan_turn(c, s, None, {}).role == swarm.ROLE_NORMAL


def test_feeder_travels_to_the_front_of_the_champion():
    c = cfg()
    go = gossip_with(c, 9, 30, I(30, 10), 399, facing=g.E)
    plan = swarm.plan_turn(c, snap(), go, {})
    assert plan.role == swarm.ROLE_FEEDER and plan.reason == "feed-travel"
    assert plan.goal == I(30 + c.merge_front, 10)


def test_far_feeders_leave_early_near_ones_keep_eating():
    c = cfg(merge_start=400, merge_travel_factor=1.5, merge_travel_earliest=330)
    go = gossip_with(c, 9, 30, I(30, 10), 359)
    # 20 tiles away at round 370: 370 + 30 >= 400 -> travel
    assert swarm.plan_turn(c, snap(rnd=370), go, {}).reason == "feed-travel"
    near = gossip_with(c, 9, 30, I(14, 10), 369)
    assert swarm.plan_turn(c, snap(rnd=370), near, {}).role == swarm.ROLE_NORMAL
    assert swarm.plan_turn(c, snap(rnd=320), go, {}).role == swarm.ROLE_NORMAL   # before the earliest


def test_feed_when_the_champion_head_is_in_view_and_close():
    c = cfg()
    parts = champ_parts(9, [(12, 11), (11, 11), (10, 11)][:1] + [(12, 12), (12, 13)])
    s = snap(parts=parts + [Part(I(10, 10), 5, True, True, g.N)])
    go = gossip_with(c, 9, 30, I(20, 20), 398)        # stale position: our own view wins
    plan = swarm.plan_turn(c, s, go, dragons_of(s))
    assert plan.feed and plan.role == swarm.ROLE_FEEDER
    far = cfg(merge_feed_radius=2)
    assert not swarm.plan_turn(far, s, gossip_with(far, 9, 30, I(20, 20), 398), dragons_of(s)).feed


def test_no_feeding_too_late_or_with_a_small_team():
    c = cfg()
    parts = champ_parts(9, [(12, 11), (12, 12), (12, 13)])
    s = snap(rnd=497, parts=parts)
    assert not swarm.plan_turn(c, s, gossip_with(c, 9, 30, I(12, 11), 496), dragons_of(s)).feed
    s = snap(units=c.merge_keep_units, parts=parts)
    assert not swarm.plan_turn(c, s, gossip_with(c, 9, 30, I(12, 11), 399), dragons_of(s)).feed
    s = snap(units=c.merge_keep_units + 1, parts=parts)
    assert swarm.plan_turn(c, s, gossip_with(c, 9, 30, I(12, 11), 399), dragons_of(s)).feed


def test_feeder_hunts_an_enemy_that_threatens_the_champion():
    c = cfg()
    go = gossip_with(c, 9, 20, I(30, 30), 399)
    go.see_enemy(70, 18, I(14, 10), 400, 0, 400)       # 18 >= 0.75 * 20
    plan = swarm.plan_turn(c, snap(), go, {})
    assert plan.reason == "hunt" and plan.goal == I(14, 10) and plan.role == swarm.ROLE_FEEDER
    go2 = gossip_with(c, 9, 40, I(30, 30), 399)
    go2.see_enemy(70, 18, I(14, 10), 400, 0, 400)      # 18 < 30: not a threat, keep feeding
    assert swarm.plan_turn(c, snap(), go2, {}).reason == "feed-travel"


# ------------------------------------------------------------------ helpers

def test_feed_direction_is_our_neck():
    world = WorldMap(W, H)
    s = snap(head=I(10, 10), facing=g.N)
    assert swarm.feed_direction(world.nbr, s, [I(10, 10), I(10, 11), I(10, 12)]) == g.S
    assert swarm.feed_direction(world.nbr, s, [I(10, 10), I(9, 10)]) == g.W
    assert swarm.feed_direction(world.nbr, s, [I(10, 10)]) == g.S            # unknown body: facing
    assert swarm.feed_direction(world.nbr, s, [I(3, 3), I(3, 4)]) == g.S     # stale body: facing


def test_ahead_wraps():
    assert swarm.ahead(I(39, 5), g.E, 2, W, H) == I(1, 5)
    assert swarm.ahead(I(5, 0), g.N, 1, W, H) == I(5, 39)


def test_champion_gone_only_when_surely_dead():
    s = snap(parts=[Part(I(10, 10), 5, True, True, g.N)])
    d = dragons_of(s)
    assert swarm.champion_gone(s, d, (9, 30, I(11, 11), 400, 0))
    assert not swarm.champion_gone(s, d, (9, 30, I(11, 11), 398, 0))      # too old to be sure
    assert not swarm.champion_gone(s, d, (9, 30, I(13, 10), 400, 0))      # near the window's edge
    assert not swarm.champion_gone(s, d, (5, 30, I(11, 11), 400, 0))      # ourselves
    s2 = snap(parts=[Part(I(10, 10), 5, True, True, g.N)] + champ_parts(9, [(12, 12), (12, 13)]))
    assert not swarm.champion_gone(s2, dragons_of(s2), (9, 30, I(11, 11), 400, 0))


def test_a_dead_champion_is_replaced_and_the_notice_spreads():
    c = cfg()
    s = snap(length=4, parts=[Part(I(10, 10), 5, True, True, g.N)])
    go = gossip_with(c, 9, 30, I(11, 11), 400)
    plan = swarm.plan_turn(c, s, go, dragons_of(s))
    assert plan.role == swarm.ROLE_CHAMPION and go.champ[0] == 5 and go.dead == {9: 400}
    words = [decode(w) for w in go.outgoing(400, 0) if w is not None]
    assert (T_DEAD, 9) in [(w[0], w[1]) for w in words]
    other = Gossip(W, H, c)
    other.offer_champ(9, 30, I(11, 11), 399, 0, 400)
    other.hear([encode(T_DEAD, 9, 2, 0, 0, 400, 0)], 401)
    assert other.champ is None
    other.offer_champ(9, 30, I(11, 11), 400, 0, 401)       # a claim no newer than the death: refused
    assert other.champ is None
    other.offer_champ(9, 31, I(11, 12), 401, 0, 401)       # alive after all
    assert other.champ[0] == 9 and 9 not in other.dead


# ------------------------------------------------------------------ Brain

def _brain_snap(sonar, rnd=400, extra=()):
    head = I(10, 10)
    me = [Part(I(10, 10), 5, True, True, g.N), Part(I(10, 11), 5, True, False, g.N),
          Part(I(10, 12), 5, True, False, g.N)]
    parts = me + list(extra)
    length = 3
    return Snapshot(rnd, 5, "A", length, 20, 64, g.N, head, parts, g.window_indices(head, 3, W, H),
                    list(sonar), W, H)


def test_brain_feeds_into_its_neck():
    champ = champ_parts(9, [(12, 9), (13, 9), (14, 9)], facing=g.W)
    word = encode(T_CHAMP, 9, 30, 12, 9, 399, g.W)
    brain = Brain(cfg(), WorldMap(W, H))
    dec = brain.decide(_brain_snap([word], extra=champ), Budget(10 ** 15, 10 ** 15))
    assert dec.reason == "feed" and dec.action.dirs == [g.S]


def test_champion_never_trades():
    enemy = [Part(I(10, 9), 70, False, True, g.S)] + [Part(I(x, 9), 70, False, False, g.E) for x in (9, 8, 7, 6, 5)]
    c = cfg(sprint_min_gain=1, sprint_max_enemy_heads=0, sprint_min_units=1)
    trader = Brain(cfg(merge_enabled=False, sprint_min_gain=1, sprint_max_enemy_heads=0, sprint_min_units=1),
                   WorldMap(W, H))
    assert trader.decide(_brain_snap([], extra=enemy), Budget(10 ** 15, 10 ** 15)).reason == "trade"
    champ = Brain(c, WorldMap(W, H))
    dec = champ.decide(_brain_snap([], extra=enemy), Budget(10 ** 15, 10 ** 15))
    assert champ.plan.role == swarm.ROLE_CHAMPION and dec.reason != "trade"


def test_champion_round_starts_the_champion_early_but_not_the_feeders():
    c = cfg(merge_champion_round=250)
    s = snap(rnd=260, length=6)
    go = Gossip(W, H, c)
    go.offer_champ(s.my_id, s.length, s.head, s.round, s.facing, s.round)
    assert swarm.plan_turn(c, s, go, {}).role == swarm.ROLE_CHAMPION
    other = gossip_with(c, 9, 30, I(30, 10), 259)
    plan = swarm.plan_turn(c, snap(rnd=260), other, {})
    assert plan.role == swarm.ROLE_NORMAL and plan.goal < 0
    assert swarm.plan_turn(cfg(), snap(rnd=260, length=6), go, {}).role == swarm.ROLE_NORMAL


def test_brain_offers_complete_teammates_as_champion():
    mate = champ_parts(9, [(12, 10), (13, 10), (14, 10), (15, 10), (16, 10)], facing=g.W)
    brain = Brain(cfg(), WorldMap(W, H))
    brain.decide(_brain_snap([], rnd=100, extra=mate), Budget(10 ** 15, 10 ** 15))
    assert brain.gossip.champ[0] == 9 and brain.gossip.champ[1] == 5
    off = Brain(cfg(comms_view_claims=False), WorldMap(W, H))
    off.decide(_brain_snap([], rnd=100, extra=mate), Budget(10 ** 15, 10 ** 15))
    assert off.gossip.champ[0] == 5


def test_feeder_waits_while_the_champion_has_food_and_never_takes_it():
    c = cfg(merge_feed_pile=2, merge_pile_radius=4, merge_reserve_radius=5)
    parts = champ_parts(9, [(12, 11), (12, 12), (12, 13)])
    s = snap(parts=parts)
    world = WorldMap(W, H)
    go = gossip_with(c, 9, 30, I(12, 11), 399)
    assert swarm.plan_turn(c, s, go, dragons_of(s), world).feed
    world.pearl[I(13, 11)] = 1
    world.pearl[I(11, 10)] = 1
    plan = swarm.plan_turn(c, s, go, dragons_of(s), world)
    assert not plan.feed and plan.reason == "feed-wait" and plan.reserve == I(12, 11)
    assert swarm.plan_turn(cfg(merge_feed_pile=0), s, go, dragons_of(s), world).feed


def test_diamond_and_pile():
    d = swarm.diamond(I(0, 0), 2, W, H)
    assert len(d) == 13 and I(39, 39) in d and I(0, 38) in d and I(2, 1) not in d
    assert swarm.diamond(I(5, 5), -1, W, H) == set()
    world = WorldMap(W, H)
    s = snap()
    for t in (I(10, 10), I(12, 10), I(30, 30)):
        world.pearl[t] = 1
    assert swarm.pile_near(world, s, I(11, 10), 1) == 2      # (30, 30) is out of view


def test_forbidden_pearls_are_not_targets():
    from cb.movement import Occupancy
    from cb.pathing import bfs
    from cb.targets import KIND_VISIBLE, score_targets
    world = WorldMap(W, H)
    for idx in range(world.n):
        world.observe_tile(idx, 400, False, 100, 0)
    world.pearl[I(11, 10)] = 1
    world.pearl[I(10, 13)] = 1
    s = snap()
    res = bfs(world, Occupancy({}, set(), set()), s.head, 2000)
    best = score_targets(world, s, res, Config(), [], {})[0]
    assert best.idx == I(11, 10)
    best = score_targets(world, s, res, Config(), [], {}, forbid={I(11, 10)})[0]
    assert best.idx == I(10, 13) and best.kind == KIND_VISIBLE


def test_sprint_threats_and_the_champion_keeps_out_of_reach():
    enemy = [Part(I(12, 10), 70, False, True, g.W), Part(I(13, 10), 70, False, False, g.W),
             Part(I(13, 11), 70, False, False, g.N)]
    s = snap(parts=[Part(I(10, 10), 5, True, True, g.N)] + enemy)
    threats = swarm.sprint_threats(dragons_of(s), 5, 8)
    assert threats == [(I(12, 10), 5)]                       # its tail is on the window edge: not complete
    assert swarm.sprint_threats(dragons_of(s), 1, 8) == [(I(12, 10), 2)]
    assert swarm.sprint_threats(dragons_of(s), 5, 3) == [(I(12, 10), 3)]
    assert swarm.threatened(I(11, 10), [(I(14, 10), 3)], W, H)
    assert not swarm.threatened(I(10, 9), [(I(14, 10), 3)], W, H)
    # a champion 3 long heading north; an enemy head 3 east of (11, 10): it turns away
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    head = I(10, 10)
    me = [Part(I(10, 10), 5, True, True, g.E), Part(I(9, 10), 5, True, False, g.E),
          Part(I(8, 10), 5, True, False, g.E)]
    foe = [Part(I(13, 11), 70, False, True, g.S), Part(I(13, 10), 70, False, False, g.S),
           Part(I(13, 9), 70, False, False, g.S)]
    snap2 = Snapshot(420, 5, "A", 3, 20, 64, g.E, head, me + foe, g.window_indices(head, 3, W, H), [], W, H)
    brain = Brain(cfg(champion_guard_unknown=3), world)
    dec = brain.decide(snap2, Budget(10 ** 15, 10 ** 15))
    assert brain.plan.role == swarm.ROLE_CHAMPION and dec.action.dirs[0] == g.N
    free = Brain(cfg(champion_guard_cap=0), world)
    assert free.decide(snap2, Budget(10 ** 15, 10 ** 15)).action.dirs[0] == g.E


def test_block_radius_feeds_despite_the_pile_and_giants_are_not_fed():
    parts = champ_parts(9, [(11, 11), (11, 12), (11, 13)])
    s = snap(parts=parts)
    world = WorldMap(W, H)
    for t in (I(12, 11), I(12, 12), I(11, 10), I(10, 12)):
        world.pearl[t] = 1
    c = cfg(merge_feed_pile=2, merge_block_radius=0)
    go = gossip_with(c, 9, 30, I(11, 11), 399)
    assert swarm.plan_turn(c, s, go, dragons_of(s), world).reason == "feed-wait"
    c = cfg(merge_feed_pile=2, merge_block_radius=2)          # 2 from its head: in the way
    assert swarm.plan_turn(c, s, gossip_with(c, 9, 30, I(11, 11), 399), dragons_of(s), world).feed
    c = cfg(merge_max_champion=30)
    plan = swarm.plan_turn(c, snap(), gossip_with(c, 9, 30, I(30, 10), 399), {})
    assert plan.role == swarm.ROLE_NORMAL and plan.goal < 0
    c = cfg(merge_max_champion=31)
    assert swarm.plan_turn(c, snap(), gossip_with(c, 9, 30, I(30, 10), 399), {}).reason == "feed-travel"
