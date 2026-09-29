"""claudeswarm1: an idle swarm dragon steps through a portal whose far side is unseen
(Config.blind_portal_idle_turns, Brain._blind_idle_ok). Skipped for bots without it."""
import pytest

from cb.config import Config as _Config

if not hasattr(_Config, "blind_portal_idle_turns"):
    pytest.skip("this bot has no idle blind portals", allow_module_level=True)

from cb import geometry as g
from cb.budget import Budget
from cb.config import Config
from cb.strategy import Brain
from cb.vision import observe
from cb.world import WorldMap
from tests.fakes import Board, FakeController, MapData, make_game

W = H = 14


def board(enemy=False):
    """Our 3-long dragon, head (6,6) facing east, in open water; the north side of (6,6)
    is a portal whose other end (north side of (12,12)) is outside the window."""
    m = MapData(W, H)
    m.set_edge(6, 6, g.N, 2, 5)
    m.set_edge(12, 12, g.N, 2, 5)
    m.dragons.append((0, [(6, 6), (5, 6), (4, 6)]))
    if enemy:
        m.dragons.append((1, [(9, 8), (10, 8)]))
    return Board(m)


def decide(cfg, idle=0, rnd=20, b=None, linked=False):
    b = b or board()
    world = WorldMap(W, H)
    if linked:
        # the far end seen on an earlier visit: the portal is linked, its far side out of view
        world.set_edge(g.idx_of(12, 12, W), g.N, 3, 5)
    brain = Brain(cfg, world)
    brain.idle_turns = idle
    snap = observe(FakeController(b, 0), make_game(b, rnd), world)
    return brain.decide(snap, Budget(10**15, 10**15)), brain


def cfg(**over):
    base = dict(blind_portal_idle_turns=3, blind_portal_min_units=1, split_voluntary=False)
    base.update(over)
    return Config(**base)


def test_idle_long_enough_takes_the_blind_portal():
    dec, brain = decide(cfg(), idle=2)                       # never seen the other end
    assert dec.reason == "blind-portal" and dec.action.dirs == [g.N] and brain.idle_turns == 0
    dec, brain = decide(cfg(), idle=2, linked=True)          # linked, far side out of view
    assert dec.reason == "blind-portal" and dec.action.dirs == [g.N]


def test_not_idle_long_enough_or_off():
    dec, brain = decide(cfg(), idle=0)
    assert dec.action.dirs != [g.N] and brain.idle_turns == 1
    dec, _ = decide(Config(split_voluntary=False), idle=10)
    assert dec.action.dirs != [g.N]


def test_gates_length_units_enemy():
    assert decide(cfg(blind_portal_max_length=2), idle=5)[0].reason != "blind-portal"
    assert decide(cfg(blind_portal_min_units=2), idle=5)[0].reason != "blind-portal"
    assert decide(cfg(), idle=5, b=board(enemy=True))[0].reason != "blind-portal"
