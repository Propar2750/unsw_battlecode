"""claudeswarm2's feeding rules: feeders never step on the champion's food (merge_reserve_steps),
never die behind its head (swarm.behind, merge_feed_front) and balance the colours of the
pearls in front of it (swarm.colour_ok, merge_feed_colour).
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
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import WorldMap

W = H = 40


def I(x, y):
    return (y % H) * W + x % W


def cfg(**over):
    base = dict(comms_enabled=True, merge_enabled=True, split_voluntary=False, merge_feed_pile=0)
    base.update(over)
    return Config(**base)


def line(did, mine, head, n, facing):
    x, y = head
    return [Part(I(x - g.DX[facing] * i, y - g.DY[facing] * i), did, mine, i == 0, facing) for i in range(n)]


def snap(parts, my_id=5, rnd=420, units=20):
    mine = [p for p in parts if p.dragon_id == my_id]
    head = next(p for p in mine if p.is_head)
    return Snapshot(rnd, my_id, "A", len(mine), units, 64, head.facing, head.idx, parts,
                    g.window_indices(head.idx, 3, W, H), [], W, H)


def gossip(c, head, rnd=419, facing=g.N):
    go = Gossip(W, H, c)
    go.offer_champ(9, 30, head, rnd, facing, rnd)
    return go


def test_behind_follows_the_champion_facing():
    head = I(10, 10)
    assert swarm.behind(I(10, 12), head, g.N, W, H)          # south of a north-facing head
    assert not swarm.behind(I(10, 8), head, g.N, W, H)
    assert not swarm.behind(I(12, 10), head, g.N, W, H)      # level with it
    assert swarm.behind(I(8, 10), head, g.E, W, H)
    assert swarm.behind(I(10, 0), I(10, 39), g.S, W, H) is False   # across the wrap: ahead


def test_no_feeding_behind_the_champion():
    champ = line(9, True, (10, 9), 4, g.N)                   # head (10,9) facing N, body south
    me = line(5, True, (12, 11), 3, g.N)                     # (12,11): 2 behind
    s = snap(me + champ)
    d = reconstruct(s)[0]
    c = cfg(merge_feed_front=True)
    assert not swarm.plan_turn(c, s, gossip(c, I(10, 9)), d, WorldMap(W, H)).feed
    assert swarm.plan_turn(cfg(merge_feed_front=False), s, gossip(c, I(10, 9)), d, WorldMap(W, H)).feed
    ahead_me = line(5, True, (12, 8), 3, g.N)
    s2 = snap(ahead_me + champ)
    assert swarm.plan_turn(c, s2, gossip(c, I(10, 9)), reconstruct(s2)[0], WorldMap(W, H)).feed


def test_colour_balancing():
    champ = line(9, True, (10, 9), 4, g.N)
    me = line(5, True, (12, 8), 3, g.N)                      # head colour (12 + 8) & 1 = 0
    s = snap(me + champ)
    d = reconstruct(s)[0]
    world = WorldMap(W, H)
    for t in (I(10, 8), I(9, 7), I(11, 7)):                  # colour 0, 0, 0
        world.pearl[t] = 1
    assert not swarm.colour_ok(world, s, I(10, 9), 4)
    c = cfg(merge_feed_colour=True, merge_feed_front=False)
    plan = swarm.plan_turn(c, s, gossip(c, I(10, 9)), d, world)
    assert not plan.feed and plan.reason == "feed-colour" and plan.reserve == I(10, 9)
    world.pearl[I(10, 7)] = 1                                # colour 1: 3 vs 1 is still too many
    assert not swarm.colour_ok(world, s, I(10, 9), 4)
    world.pearl[I(11, 8)] = 1                                # 3 vs 2: fine
    assert swarm.colour_ok(world, s, I(10, 9), 4)
    assert swarm.plan_turn(c, s, gossip(c, I(10, 9)), d, world).feed
    assert swarm.colour_ok(WorldMap(W, H), s, I(10, 9), 4)   # no pearls


def test_feeder_does_not_step_on_the_champion_food():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    champ = line(9, True, (10, 5), 4, g.S)                   # 5 north of us, out of feed range
    me = line(5, True, (10, 10), 3, g.N)
    world.pearl[I(10, 9)] = 1                                # right in front of us, 4 from the champion
    s = snap(me + champ, rnd=420)
    c = cfg(merge_reserve_steps=True, merge_reserve_radius=8, merge_feed_radius=4)
    brain = Brain(c, world)
    brain.gossip.offer_champ(9, 30, I(10, 5), 419, g.S, 420)
    dec = brain.decide(s, Budget(10 ** 15, 10 ** 15))
    assert brain.plan.reserve == I(10, 5)
    assert dec.action.dirs[0] != g.N
    world2 = WorldMap(W, H)
    world2.last_seen = [0] * (W * H)
    world2.pearl[I(10, 9)] = 1
    free = Brain(cfg(merge_reserve_steps=False, merge_reserve_radius=8, merge_feed_radius=4), world2)
    free.gossip.offer_champ(9, 30, I(10, 5), 419, g.S, 420)
    assert free.decide(s, Budget(10 ** 15, 10 ** 15)).action.dirs[0] == g.N


def test_block_radius_feeder_does_not_feed_a_carpet():
    champ = line(9, True, (10, 9), 4, g.N)
    me = line(5, True, (11, 8), 3, g.N)                      # 2 from the champion's head
    s = snap(me + champ)
    d = reconstruct(s)[0]
    world = WorldMap(W, H)
    carpet = [I(x, y) for x in range(8, 13) for y in range(6, 9) if (x, y) not in ((10, 8), (11, 8), (11, 7))]
    for t in carpet[:9]:
        world.pearl[t] = 1
    base = dict(merge_feed_pile=4, merge_block_radius=2, merge_feed_front=False, merge_feed_colour=False)
    assert swarm.plan_turn(cfg(**base, merge_carpet_pile=0), s, gossip(cfg(), I(10, 9)), d, world).feed
    plan = swarm.plan_turn(cfg(**base, merge_carpet_pile=8), s, gossip(cfg(), I(10, 9)), d, world)
    assert not plan.feed and plan.reason == "feed-wait"


def test_waiting_feeder_keeps_out_of_the_champion_space():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    champ = line(9, True, (10, 7), 4, g.S)                   # head (10,7) facing S, 3 north of us
    me = line(5, True, (10, 10), 3, g.N)
    for t in (I(9, 8), I(11, 8), I(12, 9), I(8, 9)):         # a pile: we wait instead of feeding
        world.pearl[t] = 1
    s = snap(me + champ)
    base = dict(merge_feed_pile=4, merge_feed_front=False, merge_feed_colour=False, merge_reserve_radius=0)
    brain = Brain(cfg(**base, merge_space=2), world)
    brain.gossip.offer_champ(9, 30, I(10, 7), 419, g.S, 420)
    dec = brain.decide(s, Budget(10 ** 15, 10 ** 15))
    assert brain.plan.reason == "feed-wait" and brain.plan.space == I(10, 7)
    assert dec.action.dirs[0] != g.N                          # (10,9) is 2 from its head
    assert swarm.plan_turn(cfg(**base, merge_space=0), s, gossip(cfg(), I(10, 7), facing=g.S),
                           reconstruct(s)[0], world).space == -1
