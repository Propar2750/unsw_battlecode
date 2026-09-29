"""claudeswarm1's coordinated attack: swarm.hunt_goal picks the enemy sighting to converge
on, swarm.goal_target walks the BFS towards it, and Brain.decide takes the "hunt" step.
Skipped for bots without cb/swarm.py hunting."""
import pytest

swarm = pytest.importorskip("cb.swarm")
if not hasattr(swarm, "hunt_goal"):
    pytest.skip("this bot has no hunting", allow_module_level=True)

from types import SimpleNamespace

from cb import geometry as g
from cb.budget import Budget
from cb.comms import T_ENEMY, Gossip, encode
from cb.config import Config
from cb.movement import Occupancy
from cb.pathing import bfs
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import WorldMap

W = H = 30


def I(x, y):
    return (y % H) * W + x % W


def cfg(**over):
    base = dict(comms_enabled=True, hunt_enabled=True, hunt_min_units=1, split_voluntary=False)
    base.update(over)
    return Config(**base)


def snap(length=3, units=10, rnd=50, head=None):
    return SimpleNamespace(round=rnd, length=length, unit_count=units, w=W, h=H, head=head or I(10, 10))


def heard(c, *enemies, now=50):
    go = Gossip(W, H, c)
    for eid, ln, head, rnd in enemies:
        go.see_enemy(eid, ln, head, rnd, 0, now)
    return go


def test_hunts_the_longest_fresh_enemy_in_reach():
    c = cfg()
    go = heard(c, (7, 12, I(14, 10), 50), (8, 20, I(10, 20), 49), (9, 40, I(28, 28), 50))
    assert swarm.hunt_goal(c, snap(), go) == I(10, 20)          # 40 is 36 away, beyond the radius
    assert swarm.hunt_goal(cfg(hunt_radius=40), snap(), go) == I(28, 28)


def test_hunt_gates():
    c = cfg()
    go = heard(c, (7, 12, I(14, 10), 50))
    assert swarm.hunt_goal(c, snap(), go) == I(14, 10)
    assert swarm.hunt_goal(c, snap(length=12), go) == -1         # not longer than us + gain
    assert swarm.hunt_goal(c, snap(length=c.sprint_attack_max_length + 1), heard(c, (7, 99, I(14, 10), 50))) == -1
    assert swarm.hunt_goal(cfg(hunt_min_units=11), snap(), go) == -1
    assert swarm.hunt_goal(cfg(hunt_min_enemy=13), snap(), go) == -1
    assert swarm.hunt_goal(c, snap(rnd=50 + c.hunt_max_age + 1), go) == -1   # too old
    assert swarm.hunt_goal(cfg(hunt_enabled=False), snap(), go) == -1
    assert swarm.hunt_goal(c, snap(), None) == -1


def test_goal_target_closest_reached_tile():
    world = WorldMap(W, H)
    res = bfs(world, Occupancy({}, set(), set()), I(10, 10), 60)
    t = swarm.goal_target(res, I(20, 10), W, H)
    assert t == I(10 + 4, 10) or swarm.wrapped_manhattan(t, I(20, 10), W, H) == min(
        swarm.wrapped_manhattan(i, I(20, 10), W, H) for i in res.order)
    assert swarm.goal_target(res, I(11, 10), W, H) == I(11, 10)
    assert swarm.goal_target(res, I(10, 10), W, H) == -1          # already there: no progress
    assert swarm.goal_target(res, -1, W, H) == -1


def test_wrapped_manhattan():
    assert swarm.wrapped_manhattan(I(0, 0), I(29, 29), W, H) == 2
    assert swarm.wrapped_manhattan(I(3, 4), I(10, 4), W, H) == 7


def test_brain_walks_towards_a_heard_enemy():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)                 # everything seen, nothing to eat
    world.next_spawn = [-1] * (W * H)
    head = I(10, 10)
    me = [Part(I(10, 10), 3, True, True, g.N), Part(I(10, 11), 3, True, False, g.N),
          Part(I(10, 12), 3, True, False, g.N)]
    word = encode(T_ENEMY, 77, 15, 18, 10, 50, 0)   # a 15-long enemy 8 tiles east
    s = Snapshot(50, 3, "A", 3, 10, 64, g.N, head, me, g.window_indices(head, 3, W, H), [word], W, H)
    dec = Brain(cfg(), world).decide(s, Budget(10 ** 15, 10 ** 15))
    assert dec.reason == "hunt" and dec.action.dirs == [g.E]
    s2 = Snapshot(50, 3, "A", 3, 10, 64, g.N, head, me, g.window_indices(head, 3, W, H), [word], W, H)
    dec = Brain(cfg(hunt_enabled=False), world).decide(s2, Budget(10 ** 15, 10 ** 15))
    assert dec.reason != "hunt"
