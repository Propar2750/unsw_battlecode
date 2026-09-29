"""claudebot13's late-game merge (cb/merge.py, ported from claudeswarm1 without its split
rush, spread and hunting): champion election over the gossip, feeders walking to the
champion and dying in its view, the pile wait and the champion's reserved food, the
champion's safety through cb/threat.py at any length, and the profile switch.
Skipped for bots without cb/merge.py."""
import pytest

merge = pytest.importorskip("cb.merge")
if not hasattr(merge, "feed_direction"):
    pytest.skip("this bot has no merge", allow_module_level=True)

from cb import geometry as g
from cb.budget import Budget
from cb.comms import T_CHAMP, T_DEAD, Gossip, decode, encode
from cb.config import Config, apply_merge_profile
from cb.dragons import reconstruct
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import WorldMap

W = H = 40
BIG = Budget(10 ** 15, 10 ** 15)


def I(x, y):
    return (y % H) * W + x % W


def cfg(**over):
    base = dict(comms_enabled=True, merge_enabled=True, split_voluntary=False)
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


# ------------------------------------------------------------------ profile

def test_config_is_the_plain_bot_and_the_profile_turns_the_merge_on():
    c = Config()
    assert not c.comms_enabled and not c.merge_enabled
    assert apply_merge_profile(c) and c.comms_enabled and c.merge_enabled
    off = Config(merge_profile=False)
    assert not apply_merge_profile(off) and not off.comms_enabled and not off.merge_enabled


def test_without_gossip_or_with_the_merge_off_everyone_is_normal():
    c = cfg()
    go = gossip_with(c, 9, 30, I(30, 10), 399)
    assert merge.plan_turn(c, snap(), None, {}).role == merge.ROLE_NORMAL
    assert merge.plan_turn(cfg(merge_enabled=False), snap(), go, {}).role == merge.ROLE_NORMAL
    assert merge.plan_turn(c, snap(rnd=200), go, {}).role == merge.ROLE_NORMAL


# ------------------------------------------------------------------ roles

def test_we_are_the_champion_when_our_claim_is_best():
    c = cfg()
    s = snap(length=30)
    go = gossip_with(c, 9, 20, I(30, 30), 399)
    go.offer_champ(s.my_id, s.length, s.head, s.round, s.facing, s.round)
    plan = merge.plan_turn(c, s, go, {})
    assert plan.role == merge.ROLE_CHAMPION and plan.goal < 0 and not plan.feed
    assert merge.plan_turn(c, snap(rnd=350, length=30), go, {}).role == merge.ROLE_NORMAL


def test_feeder_travels_to_the_front_of_the_champion():
    c = cfg()
    go = gossip_with(c, 9, 30, I(30, 10), 399, facing=g.E)
    plan = merge.plan_turn(c, snap(), go, {})
    assert plan.role == merge.ROLE_FEEDER and plan.reason == "feed-travel"
    assert plan.goal == I(30 + c.merge_front, 10) and plan.reserve == I(30, 10)


def test_far_feeders_leave_early_near_ones_keep_eating():
    c = cfg(merge_start=400, merge_travel_factor=1.5, merge_travel_earliest=330)
    go = gossip_with(c, 9, 30, I(30, 10), 359)
    assert merge.plan_turn(c, snap(rnd=370), go, {}).reason == "feed-travel"   # 370 + 20 * 1.5 >= 400
    near = gossip_with(c, 9, 30, I(14, 10), 369)
    assert merge.plan_turn(c, snap(rnd=370), near, {}).role == merge.ROLE_NORMAL
    assert merge.plan_turn(c, snap(rnd=320), go, {}).role == merge.ROLE_NORMAL  # before the earliest


def test_feed_when_the_champion_head_is_in_view_and_close():
    c = cfg()
    parts = champ_parts(9, [(12, 11), (12, 12), (12, 13)])
    s = snap(parts=parts + [Part(I(10, 10), 5, True, True, g.N)])
    go = gossip_with(c, 9, 30, I(20, 20), 398)        # stale position: our own view wins
    plan = merge.plan_turn(c, s, go, dragons_of(s))
    assert plan.feed and plan.role == merge.ROLE_FEEDER and plan.reason == "feed"
    far = cfg(merge_feed_radius=2)
    assert not merge.plan_turn(far, s, gossip_with(far, 9, 30, I(20, 20), 398), dragons_of(s)).feed


def test_no_feeding_too_late_or_with_a_small_team():
    c = cfg()
    parts = champ_parts(9, [(12, 11), (12, 12), (12, 13)])
    s = snap(rnd=497, parts=parts)
    assert merge.plan_turn(c, s, gossip_with(c, 9, 30, I(12, 11), 496), dragons_of(s)).role == merge.ROLE_NORMAL
    s = snap(units=c.merge_keep_units, parts=parts)
    assert not merge.plan_turn(c, s, gossip_with(c, 9, 30, I(12, 11), 399), dragons_of(s)).feed
    s = snap(units=c.merge_keep_units + 1, parts=parts)
    assert merge.plan_turn(c, s, gossip_with(c, 9, 30, I(12, 11), 399), dragons_of(s)).feed


def test_feeder_waits_while_the_champion_has_food_and_never_takes_it():
    c = cfg(merge_feed_pile=2, merge_pile_radius=4, merge_reserve_radius=5)
    parts = champ_parts(9, [(12, 11), (12, 12), (12, 13)])
    s = snap(parts=parts)
    world = WorldMap(W, H)
    go = gossip_with(c, 9, 30, I(12, 11), 399)
    assert merge.plan_turn(c, s, go, dragons_of(s), world).feed
    world.pearl[I(13, 11)] = 1
    world.pearl[I(11, 10)] = 1
    plan = merge.plan_turn(c, s, go, dragons_of(s), world)
    assert not plan.feed and plan.reason == "feed-wait" and plan.reserve == I(12, 11)
    assert merge.plan_turn(cfg(merge_feed_pile=0), s, go, dragons_of(s), world).feed


def test_block_radius_feeds_despite_the_pile_and_giants_are_not_fed():
    parts = champ_parts(9, [(11, 11), (11, 12), (11, 13)])
    s = snap(parts=parts)
    world = WorldMap(W, H)
    for t in (I(12, 11), I(12, 12), I(11, 10), I(10, 12)):
        world.pearl[t] = 1
    c = cfg(merge_feed_pile=2, merge_block_radius=0)
    assert merge.plan_turn(c, s, gossip_with(c, 9, 30, I(11, 11), 399), dragons_of(s), world).reason == "feed-wait"
    c = cfg(merge_feed_pile=2, merge_block_radius=2)
    assert merge.plan_turn(c, s, gossip_with(c, 9, 30, I(11, 11), 399), dragons_of(s), world).feed
    c = cfg(merge_max_champion=30)
    assert merge.plan_turn(c, snap(), gossip_with(c, 9, 30, I(30, 10), 399), {}).role == merge.ROLE_NORMAL
    c = cfg(merge_max_champion=31)
    assert merge.plan_turn(c, snap(), gossip_with(c, 9, 30, I(30, 10), 399), {}).reason == "feed-travel"


# ------------------------------------------------------------------ champion death

def test_champion_gone_only_when_surely_dead():
    s = snap(parts=[Part(I(10, 10), 5, True, True, g.N)])
    d = dragons_of(s)
    assert merge.champion_gone(s, d, (9, 30, I(11, 11), 400, 0))
    assert merge.champion_gone(s, None, (9, 30, I(11, 11), 400, 0))        # nothing in view at all
    assert not merge.champion_gone(s, d, (9, 30, I(11, 11), 398, 0))      # too old to be sure
    assert not merge.champion_gone(s, d, (9, 30, I(13, 10), 400, 0))      # near the window's edge
    assert not merge.champion_gone(s, d, (5, 30, I(11, 11), 400, 0))      # ourselves
    s2 = snap(parts=[Part(I(10, 10), 5, True, True, g.N)] + champ_parts(9, [(12, 12), (12, 13)]))
    assert not merge.champion_gone(s2, dragons_of(s2), (9, 30, I(11, 11), 400, 0))


def test_a_dead_champion_is_replaced_and_the_notice_spreads():
    c = cfg()
    s = snap(length=4, parts=[Part(I(10, 10), 5, True, True, g.N)])
    go = gossip_with(c, 9, 30, I(11, 11), 400)
    plan = merge.plan_turn(c, s, go, dragons_of(s))
    assert plan.role == merge.ROLE_CHAMPION and go.champ[0] == 5 and go.dead == {9: 400}
    words = [decode(w) for w in go.outgoing(400, 0) if w is not None]
    assert (T_DEAD, 9) in [(w[0], w[1]) for w in words]
    other = Gossip(W, H, c)
    other.offer_champ(9, 30, I(11, 11), 399, 0, 400)
    other.hear([encode(T_DEAD, 9, 2, 0, 0, 400, 0)], 401)
    assert other.champ is None


# ------------------------------------------------------------------ helpers

def test_feed_direction_is_our_neck():
    world = WorldMap(W, H)
    s = snap(head=I(10, 10), facing=g.N)
    assert merge.feed_direction(world.nbr, s, [I(10, 10), I(10, 11), I(10, 12)]) == g.S
    assert merge.feed_direction(world.nbr, s, [I(10, 10), I(9, 10)]) == g.W
    assert merge.feed_direction(world.nbr, s, [I(10, 10)]) == g.S            # unknown body: facing
    assert merge.feed_direction(world.nbr, s, [I(3, 3), I(3, 4)]) == g.S     # stale body: facing


def test_ahead_diamond_and_pile():
    assert merge.ahead(I(39, 5), g.E, 2, W, H) == I(1, 5)
    assert merge.ahead(I(5, 0), g.N, 1, W, H) == I(5, 39)
    d = merge.diamond(I(0, 0), 2, W, H)
    assert len(d) == 13 and I(39, 39) in d and I(0, 38) in d and I(2, 1) not in d
    assert merge.diamond(I(5, 5), -1, W, H) == set()
    world = WorldMap(W, H)
    for t in (I(10, 10), I(12, 10), I(30, 30)):
        world.pearl[t] = 1
    assert merge.pile_near(world, snap(), I(11, 10), 1) == 2      # (30, 30) is out of view


def test_goal_target_moves_closer_or_gives_up():
    from cb.movement import Occupancy
    from cb.pathing import bfs
    world = WorldMap(W, H)
    res = bfs(world, Occupancy({}, set(), set()), I(10, 10), 60)
    tgt = merge.goal_target(res, I(30, 10), W, H)
    assert tgt >= 0 and merge.wrapped_manhattan(tgt, I(30, 10), W, H) < 20
    assert merge.goal_target(res, I(11, 10), W, H) == I(11, 10)       # reached: the goal itself
    assert merge.goal_target(res, -1, W, H) == -1
    assert merge.goal_target(res, I(10, 10), W, H) == -1              # already there: no progress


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
    assert score_targets(world, s, res, Config(), [], {})[0].idx == I(11, 10)
    best = score_targets(world, s, res, Config(), [], {}, forbid={I(11, 10)})[0]
    assert best.idx == I(10, 13) and best.kind == KIND_VISIBLE
    assert score_targets(world, s, res, Config(), [], {}, forbid=set())[0].idx == I(11, 10)


# ------------------------------------------------------------------ Brain

def _brain_snap(sonar, rnd=400, extra=()):
    head = I(10, 10)
    me = [Part(I(10, 10), 5, True, True, g.N), Part(I(10, 11), 5, True, False, g.N),
          Part(I(10, 12), 5, True, False, g.N)]
    return Snapshot(rnd, 5, "A", 3, 20, 64, g.N, head, me + list(extra), g.window_indices(head, 3, W, H),
                    list(sonar), W, H)


def test_brain_feeds_into_its_neck():
    champ = champ_parts(9, [(12, 9), (13, 9)], facing=g.W)     # runs on out of view: length unknown
    word = encode(T_CHAMP, 9, 30, 12, 9, 399, g.W)
    brain = Brain(cfg(), WorldMap(W, H))
    dec = brain.decide(_brain_snap([word], extra=champ), BIG)
    assert dec.reason == "feed" and dec.action.dirs == [g.S] and dec.sonar
    plain = Brain(Config(split_voluntary=False), WorldMap(W, H))
    assert plain.decide(_brain_snap([word], extra=champ), BIG).reason != "feed"


def test_champion_never_trades():
    enemy = [Part(I(10, 9), 70, False, True, g.S)] + [Part(I(x, 9), 70, False, False, g.E) for x in (9, 8, 7, 6, 5)]
    trade = dict(sprint_min_gain=1, sprint_max_enemy_heads=0, sprint_min_units=1)
    trader = Brain(cfg(merge_enabled=False, **trade), WorldMap(W, H))
    assert trader.decide(_brain_snap([], extra=enemy), BIG).reason == "trade"
    champ = Brain(cfg(**trade), WorldMap(W, H))
    dec = champ.decide(_brain_snap([], extra=enemy), BIG)
    assert champ.plan.role == merge.ROLE_CHAMPION and dec.reason != "trade"


def test_champion_runs_the_sprint_defence_at_any_length():
    """A 4-long champion heading east, a complete 3-long enemy (head (12, 12), tail
    (12, 10)): (11, 10) and (10, 11) are within its sprint reach (3), (10, 9) is not."""
    from cb.movement import build_occupancy
    from cb.threat import defence_threats
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    head = I(10, 10)
    me = [Part(I(x, 10), 5, True, x == 10, g.E) for x in (10, 9, 8, 7)]
    foe = [Part(I(12, 12), 70, False, True, g.S), Part(I(12, 11), 70, False, False, g.S),
           Part(I(12, 10), 70, False, False, g.S)]
    s = Snapshot(420, 5, "A", 4, 20, 64, g.E, head, me + foe, g.window_indices(head, 3, W, H), [], W, H)
    c = cfg()
    dragons, vacate = reconstruct(s, world.nbr)
    occ = build_occupancy(world, s, dragons, vacate, {}, c.occupancy_stale_turns, c.flood_seen_only)
    segs = [I(x, 10) for x in (10, 9, 8, 7)]
    assert defence_threats(world, s, dragons, occ, segs, c) == {}       # 4 < threat_min_length
    threats = defence_threats(world, s, dragons, occ, segs, c, None, c.merge_champion_threat_length)
    assert I(11, 10) in threats and I(10, 11) in threats and I(10, 9) not in threats
    brain = Brain(c, world)
    dec = brain.decide(s, BIG)
    assert brain.plan.role == merge.ROLE_CHAMPION and dec.action.dirs[0] == g.N
    blind = Brain(cfg(merge_champion_threat_length=99), world)     # no defence: straight on
    assert blind.decide(s, BIG).action.dirs[0] == g.E


def _open_world():
    world = WorldMap(W, H)
    for idx in range(world.n):
        world.observe_tile(idx, 400, False, 100, 0)
    return world


def test_feeders_never_split_voluntarily():
    """A 4-long dragon in open water splits when it plays normally (split_stop_round
    moved to 450 for the test); as a feeder it walks towards the champion instead."""
    head = I(10, 10)
    body = [Part(I(10, 10 + i), 5, True, i == 0, g.N) for i in range(4)]
    word = encode(T_CHAMP, 9, 30, 30, 30, 419, g.E)
    for on, want in ((True, "feed-travel"), (False, "split")):
        s = Snapshot(420, 5, "A", 4, 5, 64, g.N, head, body, g.window_indices(head, 3, W, H), [word], W, H)
        c = cfg(split_voluntary=True, split_stop_round=450, split_cooldown=0, merge_enabled=on)
        assert Brain(c, _open_world()).decide(s, BIG).reason == want


def test_a_champion_seen_shorter_than_us_is_not_fed():
    """The gossip says champion 9 is 30 long, but it just decoy-split: we see all of it,
    2 segments, next to our head. Our 3 segments make us the champion; no feeding."""
    mate = champ_parts(9, [(11, 9), (12, 9)], facing=g.W)
    word = encode(T_CHAMP, 9, 30, 11, 9, 399, g.W)
    brain = Brain(cfg(), WorldMap(W, H))
    dec = brain.decide(_brain_snap([word], extra=mate), BIG)
    assert brain.gossip.champ[0] == 5 and brain.plan.role == merge.ROLE_CHAMPION and dec.reason != "feed"
