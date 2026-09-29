"""claudeswarm4: the ladder teams' merge cascade (swarm.cascade_feed): from cfg.cascade_start,
or at the unit limit, a dragon with a strictly longer teammate head within
cfg.cascade_radius dies so that teammate eats it. Skipped for bots without it."""
import pytest

from cb.config import Config as _Config

if not hasattr(_Config, "cascade_enabled"):
    pytest.skip("this bot has no merge cascade", allow_module_level=True)

from types import SimpleNamespace

from cb import swarm
from cb.config import Config

W = H = 30


def I(x, y):
    return y * W + x


def dv(did, mine, head, n):
    return SimpleNamespace(dragon_id=did, is_mine=mine, head=head, parts={head + k: None for k in range(n)})


def snap(rnd=350, length=3, units=20, limit=64, head=None):
    return SimpleNamespace(round=rnd, length=length, unit_count=units, unit_limit=limit, my_id=5,
                           head=I(10, 10) if head is None else head, w=W, h=H)


def cfg(**over):
    base = dict(cascade_enabled=True, cascade_start=300, cascade_radius=3, cascade_last_round=490,
                merge_keep_units=4)
    base.update(over)
    return Config(**base)


def test_longer_teammate_within_three_after_the_start():
    ds = {5: dv(5, True, I(10, 10), 3), 7: dv(7, True, I(12, 13), 4)}
    assert swarm.cascade_feed(cfg(), snap(), ds)
    assert not swarm.cascade_feed(cfg(), snap(rnd=299), ds)            # before the start
    assert not swarm.cascade_feed(cfg(), snap(rnd=100, units=64), ds)  # 3 long: no early recycling
    assert swarm.cascade_feed(cfg(), snap(rnd=100, units=64, length=2), ds)   # at the unit limit, 2 long: recycle


def test_not_for_equal_far_enemy_or_small_team():
    c = cfg()
    assert not swarm.cascade_feed(c, snap(), {7: dv(7, True, I(12, 13), 3)})      # equal
    assert not swarm.cascade_feed(c, snap(), {7: dv(7, True, I(14, 10), 9)})      # 4 away
    assert not swarm.cascade_feed(c, snap(), {7: dv(7, False, I(11, 10), 9)})     # an enemy
    assert not swarm.cascade_feed(c, snap(units=4), {7: dv(7, True, I(11, 10), 9)})
    assert not swarm.cascade_feed(c, snap(rnd=491), {7: dv(7, True, I(11, 10), 9)})
    assert not swarm.cascade_feed(cfg(cascade_enabled=False), snap(), {7: dv(7, True, I(11, 10), 9)})
    assert not swarm.cascade_feed(c, snap(), {})


def test_wraps_round_the_board():
    s = snap(head=I(0, 0))
    assert swarm.cascade_feed(cfg(), s, {7: dv(7, True, I(W - 2, H - 3), 5)})


def test_brain_dies_into_its_neck_next_to_a_longer_teammate():
    from cb import geometry as g
    from cb.budget import Budget
    from cb.config import apply_map_profile, apply_swarm_profile
    from cb.strategy import Brain
    from cb.vision import observe
    from cb.world import WorldMap
    from tests.fakes import Board, FakeController, MapData, make_game
    w = h = 30
    m = MapData(w, h)
    m.dragons.append((0, [(10, 10), (9, 10), (8, 10)]))                     # us, facing east
    m.dragons.append((0, [(12, 11), (13, 11), (13, 12), (13, 13), (12, 13)]))  # a longer teammate, in view
    for i in range(5):                                                      # the team has 7 dragons
        m.dragons.append((0, [(25, 2 + 3 * i), (26, 2 + 3 * i)]))
    b = Board(m)

    def run(rnd):
        c = Config()
        apply_map_profile(c, w, h)
        apply_swarm_profile(c, w, h, 64)
        # the cascade mode (off by default since the A/B): no travelling feeders
        c.cascade_enabled, c.merge_adaptive = True, False
        c.merge_start = c.merge_travel_earliest = 500
        c.merge_champion_round = 350
        world = WorldMap(w, h)
        world.last_seen = [0] * (w * h)
        snap = observe(FakeController(b, 0), make_game(b, rnd), world)
        return Brain(c, world).decide(snap, Budget(10 ** 15, 10 ** 15))
    d = run(320)
    assert d.reason == "cascade" and d.action.dirs == [g.W]                 # into our own neck
    assert run(200).reason != "cascade"


def test_no_cascade_while_our_champion_leads():
    from cb.comms import Gossip
    ds = {5: dv(5, True, I(10, 10), 3), 7: dv(7, True, I(12, 13), 4)}
    c = cfg(cascade_lead_hold=True)
    go = Gossip(W, H, c)
    go.offer_champ(9, 30, I(20, 20), 350, 0, 350)
    assert swarm.cascade_feed(c, snap(), ds, go)                         # no enemy seen: merge
    go.see_enemy(70, 20, I(25, 25), 350, 0, 350)
    assert not swarm.cascade_feed(c, snap(), ds, go)                     # 30 leads 20: keep total length
    assert swarm.cascade_feed(c, snap(units=64), ds, go)                 # the unit limit still recycles
    go.see_enemy(71, 40, I(25, 5), 350, 0, 350)
    assert swarm.cascade_feed(c, snap(), ds, go)                         # behind: merge
    assert swarm.cascade_feed(cfg(), snap(), ds, go)
