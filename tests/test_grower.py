"""The grower role (claudebot10 feat/c10-grower): a process whose first turn is round 0
makes no voluntary split once long (split.grower_holds), so the team keeps one long
dragon for the round-500 tiebreak. Skipped for bots without cfg.grower."""
import pytest

from cb.config import Config

if not hasattr(Config, "grower"):
    pytest.skip("this bot has no grower role", allow_module_level=True)

from cb import geometry as g
from cb.actions import Split
from cb.budget import Budget
from cb.split import choose_split, grower_holds, is_grower
from cb.strategy import Brain
from cb.vision import Part, Snapshot, observe
from cb.world import WorldMap
from tests.conftest import ROOT
from tests.fakes import Board, FakeController, make_game, parse_map
from tests.test_split_policy import COMPACT, open_board, setup


def cfg(**kw):
    base = dict(split_voluntary=True, split_min_length=8, split_max_length=24, split_child_length=3,
                split_child_ratio=0.0, split_max_units=16, split_stop_round=400, split_cooldown=5,
                split_child_margin=4, split_child_exits=1, grower=True, grower_min_length=10,
                grower_never_split=False, grower_late_round=0, grower_late_length=12)
    base.update(kw)
    return Config(**base)


def snap_of(length, rnd=100, units=1):
    return Snapshot(rnd, 0, "A", length, units, 64, g.E, 0, [], [], [], 12, 12)


def big():
    return Budget(10**12, 10**12)


# ------------------------------------------------------------------ grower_holds

@pytest.mark.parametrize("kw,length,rnd,grower,holds", [
    ({}, 10, 100, True, True),                              # at the threshold
    ({}, 9, 100, True, False),                              # below it: old policy
    ({}, 30, 100, False, False),                            # a child never holds
    ({"grower": False}, 30, 100, True, False),              # role off
    ({"grower_min_length": 6}, 6, 100, True, True),
    ({"grower_min_length": 16}, 15, 100, True, False),
    ({"grower_never_split": True}, 4, 100, True, True),     # never, at any length
    ({"grower_never_split": True}, 4, 100, False, False),
    ({"grower_late_round": 300}, 12, 299, False, False),    # late rule not yet
    ({"grower_late_round": 300}, 12, 300, False, True),     # late rule: children too
    ({"grower_late_round": 300}, 11, 300, False, False),    # ... only when long enough
])
def test_grower_holds(kw, length, rnd, grower, holds):
    assert grower_holds(snap_of(length, rnd), cfg(**kw), grower) is holds


@pytest.mark.parametrize("min_team,units,grower,holds", [
    (0, 40, True, False),                                   # off
    (3, 2, True, False),                                    # team still small: the grower splits
    (3, 3, True, True),                                     # enough spare lives: it grows
    (3, 30, False, False),                                  # children are unaffected
])
def test_grower_min_team(min_team, units, grower, holds):
    assert grower_holds(snap_of(5, 100, units), cfg(grower_min_team=min_team), grower) is holds


def test_choose_split_respects_the_grower_threshold():
    world, occ, snap, segs = setup()                        # length 10, round 10
    assert choose_split(world, occ, snap, segs, cfg(), 99, True, grower=True) == 0
    assert choose_split(world, occ, snap, segs, cfg(grower_min_length=11), 99, True, grower=True) == 3
    assert choose_split(world, occ, snap, segs, cfg(), 99, True, grower=False) == 3
    assert choose_split(world, occ, snap, segs, cfg(grower=False), 99, True, grower=True) == 3
    assert choose_split(world, occ, snap, segs, cfg(), 99, True) == 3     # default: not a grower


def teammates(n):
    """n of our other dragons (length 2, facing E) in rows 1-3 and 7-8 of the window, heads away from ours."""
    spots = [(7, 3), (10, 3), (7, 7), (10, 7), (7, 8), (10, 8)][:n]
    parts = []
    for i, (x, y) in enumerate(spots):
        parts += [Part(y * 12 + x, 10 + i, True, True, g.E), Part(y * 12 + x - 1, 10 + i, True, False, g.E)]
    return parts


@pytest.mark.parametrize("crowd,n,k", [
    (0, 4, 3),                                              # off
    (3, 2, 3),                                              # 2 teammates in view: splits
    (3, 3, 0),                                              # 3: crowded
    (3, 4, 0),
])
def test_no_split_in_a_crowd_of_teammates(crowd, n, k):
    world, occ, snap, segs = setup(extra=teammates(n), units=8)
    assert len(occ.team_heads) == n
    assert choose_split(world, occ, snap, segs, cfg(split_max_team_in_view=crowd), 99, True) == k


# ------------------------------------------------------------------ is_grower

@pytest.mark.parametrize("first_round,first_length,inherit,grower", [
    (0, 3, 0, True),                                        # an original
    (0, 14, 6, True),
    (37, 2, 0, False),                                      # a voluntary child
    (37, 12, 0, False),                                     # a long child, inheritance off
    (37, 12, 6, True),                                      # ... on: it took the bulk
    (37, 5, 6, False),
    (37, 2, 2, True),                                       # threshold is inclusive
    (120, 3, 6, False),                                     # a short process restarted mid-game
])
def test_is_grower(first_round, first_length, inherit, grower):
    assert is_grower(first_round, first_length, cfg(grower_inherit_length=inherit)) is grower


# ------------------------------------------------------------------ Brain: who is the grower

def first_decision(rnd, **kw):
    board = open_board()                                    # our length-10 dragon, pearl-free
    world = WorldMap(board.w, board.h)
    brain = Brain(cfg(**kw), world)
    snap = observe(FakeController(board, 0), make_game(board, rnd), world)
    return brain, brain.decide(snap, big())


def test_round_0_process_is_the_grower_and_does_not_split_once_long():
    brain, dec = first_decision(0)
    assert brain.grower is True and dec.reason != "split"
    brain, dec = first_decision(0, grower_min_length=11)    # below the threshold: splits at once
    assert brain.grower is True and dec.reason == "split" and dec.action.count == 3


def test_round_0_grower_never_split_holds_at_any_length():
    brain, dec = first_decision(0, grower_min_length=40, grower_never_split=True)
    assert brain.grower is True and dec.reason != "split"


def test_a_child_is_no_grower_and_splits_as_before():
    brain, dec = first_decision(50)                         # first turn after round 0: a child
    assert brain.grower is False and dec.reason != "split"  # (the fresh-process cooldown)
    board = open_board()
    world = WorldMap(board.w, board.h)
    brain = Brain(cfg(), world)
    brain.grower, brain.split_round = False, 0              # a child past its cooldown
    snap = observe(FakeController(board, 0), make_game(board, 10), world)
    dec = brain.decide(snap, big())
    assert dec.reason == "split" and isinstance(dec.action, Split)


def test_a_restarted_process_is_no_grower_and_the_role_sticks():
    brain, _ = first_decision(120)                          # an original restarted after a CPU timeout
    assert brain.grower is False
    brain, _ = first_decision(120, grower_inherit_length=6)  # ... unless it starts long
    assert brain.grower is True
    brain, _ = first_decision(0)
    board = open_board()
    board.dragons[0] = (0, list(COMPACT))
    snap = observe(FakeController(board, 0), make_game(board, 1), brain.world)
    brain.decide(snap, big())
    assert brain.grower is True                             # decided on the first turn only


def test_default_config_keeps_the_grower_defaults_consistent():
    c = Config()
    assert c.grower_min_length >= 4 and c.grower_late_length >= 4 and c.grower_late_round >= 0


# ------------------------------------------------------------------ emergency splits are unaffected

COIL_XY = [(5, 5), (5, 6), (6, 6), (6, 5), (6, 4), (5, 4), (4, 4), (4, 5), (4, 6)]


def test_grower_still_emergency_splits():
    board = Board(parse_map(str(ROOT / "maps" / "arena.map")))
    board.dragons = {0: (0, list(COIL_XY))}                 # coiled: every step blocked
    world = WorldMap(board.w, board.h)
    brain = Brain(cfg(grower_never_split=True, grower_late_round=1, grower_late_length=4,
                      emergency_split_long_length=9), world)
    s = observe(FakeController(board, 0), make_game(board, 0), world)
    dec = brain.decide(s, big())
    assert brain.grower is True
    assert dec.reason == "emergency-split" and isinstance(dec.action, Split)
