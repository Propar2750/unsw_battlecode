"""claudeswarm4's head safety, tuned to the ladder teams (docs/ladder-analysis-2026-09-29.md):
tiles a step or a 2-step sprint of an enemy head not longer than us can reach are RISKY
(threat.near_threats), an adjacent enemy head at least as long as us is traded first
(hunt.even_trade), and an outnumbered dragon backs off (Brain._back_off).
Skipped for bots without it."""
import pytest

from cb.config import Config as _Config

if not hasattr(_Config, "safety_enabled"):
    pytest.skip("this bot has no head safety", allow_module_level=True)

from cb import geometry as g
from cb.budget import Budget
from cb.config import Config
from cb.dragons import reconstruct
from cb.hunt import even_trade
from cb.movement import build_occupancy
from cb.strategy import Brain
from cb.threat import near_threats
from cb.vision import observe
from cb.world import WorldMap
from tests.fakes import Board, FakeController, MapData, make_game

W = H = 20


def I(x, y):
    return g.idx_of(x, y, W)


def cfg(**over):
    base = dict(safety_enabled=True, safety_trade_first=True, safety_crowd=True, split_voluntary=False)
    base.update(over)
    return Config(**base)


def board(ours, enemies, mates=((2, 2), (2, 3))):
    """Our dragon (id 0), a far teammate (id 1, so the team has 2 units) unless mates is
    None, then the enemies (ids 2...)."""
    m = MapData(W, H)
    m.dragons.append((0, list(ours)))
    m.dragons.append((0, list(mates)) if mates else (0, [(18, 18), (18, 17)]))
    for e in enemies:
        m.dragons.append((1, list(e)))
    b = Board(m)
    if mates is None:
        del b.dragons[1]
    return b


def observe_for(b, c, rnd=50):
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    snap = observe(FakeController(b, 0), make_game(b, rnd), world)
    return world, snap


def threats_for(b, c):
    world, snap = observe_for(b, c)
    dragons, vacate = reconstruct(snap, world.nbr)
    occ = build_occupancy(world, snap, dragons, vacate, {}, c.occupancy_stale_turns, c.flood_seen_only)
    return near_threats(world, snap, dragons, occ, [], c)


def decide(b, c, rnd=50):
    world, snap = observe_for(b, c, rnd)
    brain = Brain(c, world)
    return brain.decide(snap, Budget(10 ** 15, 10 ** 15))


OURS_E = [(10, 10), (9, 10), (8, 10)]                   # 3 long, facing east


EQUAL = [(11, 12), (12, 12), (12, 11)]                 # 3 long, wholly in our window (tail enclosed)


def test_equal_enemy_threatens_two_steps():
    c = cfg()
    t = threats_for(board(OURS_E, [EQUAL]), c)
    assert I(11, 10) in t and I(10, 11) in t              # our E and S steps: 2 from its head
    assert I(10, 9) not in t                              # our N step: 4 away


def test_longer_enemy_is_no_near_threat():
    c = cfg()
    long_enemy = [(11, 12), (11, 13), (12, 13), (13, 13), (13, 12), (13, 11)]
    assert threats_for(board(OURS_E, [long_enemy]), c) == {}


def test_unknown_length_counts_as_not_longer():
    c = cfg()
    t = threats_for(board(OURS_E, [[(13, 10), (14, 10), (15, 10), (16, 10), (17, 10), (18, 10)]]), c)
    assert I(11, 10) in t                                 # only its head in view: 2 steps reach


def test_two_long_enemy_reaches_one_tile_without_a_pearl():
    c = cfg()
    t = threats_for(board(OURS_E, [[(12, 11), (12, 12)]]), c)
    assert I(11, 11) in t and I(11, 10) not in t


def test_off_means_no_threats():
    assert threats_for(board(OURS_E, [EQUAL]), cfg(safety_enabled=False)) == {}


def test_step_avoids_the_sprint_reach():
    c = cfg()
    d = decide(board(OURS_E, [EQUAL]), c)
    assert d.action.dirs[0] == g.N


def test_adjacent_equal_or_longer_head_is_traded_first():
    c = cfg()
    d = decide(board(OURS_E, [[(11, 10), (12, 10), (13, 10)]]), c)
    assert d.reason == "even-trade" and d.action.dirs == [g.E]
    d = decide(board(OURS_E, [[(11, 10), (12, 10), (13, 10), (14, 10)]]), c)
    assert d.reason == "even-trade"


def test_adjacent_shorter_head_is_not_traded():
    c = cfg()
    d = decide(board(OURS_E, [[(11, 10), (12, 10)]]), c)
    assert d.reason != "even-trade" and d.action.dirs[0] != g.E


def test_last_dragon_does_not_trade():
    c = cfg()
    d = decide(board(OURS_E, [[(11, 10), (12, 10), (13, 10)]], mates=None), c)
    assert d.reason != "even-trade"


def test_even_trade_needs_the_switch():
    c = cfg(safety_trade_first=False)
    world, snap = observe_for(board(OURS_E, [[(11, 10), (12, 10), (13, 10)]]), c)
    dragons, _ = reconstruct(snap, world.nbr)
    assert even_trade(world, snap, dragons, c) is None
    assert even_trade(world, snap, dragons, cfg()) == g.E


OURS_N = [(10, 10), (10, 11), (10, 12)]                 # 3 long, facing north
CROWD = [[(13, 9), (14, 9), (15, 9), (16, 9), (17, 9)], [(13, 11), (14, 11), (15, 11), (16, 11), (17, 11)]]


def test_outnumbered_backs_off():
    d = decide(board(OURS_N, CROWD), cfg())
    assert d.action.dirs[0] == g.W                        # the one step away from both heads


def test_not_outnumbered_with_a_teammate_in_view():
    c = cfg()
    b = board(OURS_N, CROWD, mates=((8, 9), (7, 9)))       # 2 of ours vs 2 of theirs in view
    world, snap = observe_for(b, c)
    brain = Brain(c, world)
    assert brain._back_off([g.N, g.E, g.W], [(2, g.N, I(10, 9)), (2, g.E, I(11, 10)), (2, g.W, I(9, 10))],
                           [I(13, 9), I(13, 11)], W, H) == [g.W]
    assert decide(b, c).reason != "even-trade"


def test_any_length_counts_longer_enemies_for_the_grower():
    c = cfg()
    long_enemy = [(11, 12), (12, 12), (12, 11), (13, 11), (13, 12), (13, 13)]    # wholly in view? 6 long
    b = board(OURS_E, [long_enemy])
    world, snap = observe_for(b, c)
    dragons, vacate = reconstruct(snap, world.nbr)
    occ = build_occupancy(world, snap, dragons, vacate, {}, c.occupancy_stale_turns, c.flood_seen_only)
    assert near_threats(world, snap, dragons, occ, [], c) == {}
    t = near_threats(world, snap, dragons, occ, [], c, any_length=True)
    assert I(11, 10) in t and I(10, 11) in t
