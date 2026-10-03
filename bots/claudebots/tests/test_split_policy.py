"""split.py's voluntary split policy (claudebot3 on): child_length, choose_split, the
legality of every emergency split, and the Brain wiring. Skipped for older bots."""
import pytest

from cb import geometry as g
from cb import split as split_mod

if not hasattr(split_mod, "child_length"):
    pytest.skip("this bot has no voluntary split policy", allow_module_level=True)

from cb.actions import Move, Split
from cb.budget import Budget
from cb.config import Config
from cb.dragons import OwnBody, reconstruct
from cb.movement import build_occupancy, split_legal
from cb.split import child_length, choose_split, emergency_split
from cb.strategy import Brain
from cb.vision import Part, Snapshot, observe
from cb.world import EDGE_KELP, WorldMap
from tests.conftest import ROOT
from tests.fakes import Board, FakeController, make_game, parse_map

W = H = 12


def I(x, y):
    return g.idx_of(x, y, W)


def setup(n=10, rnd=10, units=1, limit=64, extra=()):
    """Our straight dragon of length n, head (9,5) facing E, on an open 12x12 world."""
    world = WorldMap(W, H)
    segs = [I((9 - i) % W, 5) for i in range(n)]
    parts = [Part(s, 0, True, i == 0, g.E) for i, s in enumerate(segs)] + list(extra)
    snap = Snapshot(rnd, 0, "A", n, units, limit, g.E, segs[0], parts, g.window_indices(segs[0], 3, W, H),
                    [], W, H)
    dragons, vac = reconstruct(snap)
    body = OwnBody(W, H)
    body.update(snap, dragons, [], 0)
    occ = build_occupancy(world, snap, dragons, vac, body.vacate_table(), 0)
    return world, occ, snap, segs


def cfg(**kw):
    base = dict(split_voluntary=True, split_min_length=8, split_child_length=3, split_child_ratio=0.0,
                split_max_units=16, split_stop_round=400, split_cooldown=5, split_child_margin=4,
                split_child_exits=1)
    base.update(kw)
    return Config(**base)


# ------------------------------------------------------------------ child_length

@pytest.mark.parametrize("length,kw,k", [
    (3, {}, 0),                                     # no legal split
    (4, {}, 2),                                     # 2 + 2 is the only split
    (5, {"split_child_length": 3}, 2),              # capped at length // 2
    (10, {"split_child_length": 3}, 3),
    (10, {"split_child_length": 1}, 2),             # never below 2
    (20, {"split_child_ratio": 0.25}, 5),           # the ratio wins when larger
    (20, {"split_child_ratio": 0.9}, 10),           # ... capped at length // 2
    (20, {"split_child_length": 15}, 10),
])
def test_child_length(length, kw, k):
    assert child_length(length, cfg(**kw)) == k


def test_child_length_is_always_legal():
    for length in range(4, 80):
        for c in (2, 3, 5, 40):
            k = child_length(length, cfg(split_child_length=c))
            assert split_legal(length, k, 1, 64) and length - k >= k


# ------------------------------------------------------------------ choose_split

def test_splits_a_short_child_in_open_space():
    world, occ, snap, segs = setup()
    assert choose_split(world, occ, snap, segs, cfg(), 99, True) == 3
    assert choose_split(world, occ, snap, segs, cfg(split_min_length=10, split_max_length=10), 5, True) == 3


@pytest.mark.parametrize("kw,rnd,since,safe", [
    ({"split_voluntary": False}, 10, 99, True),     # policy off
    ({}, 400, 99, True),                            # stop round reached
    ({"split_min_length": 11}, 10, 99, True),       # too short
    ({"split_max_length": 9}, 10, 99, True),        # too long: left to grow
    ({}, 10, 4, True),                              # cooldown not over
    ({}, 10, 99, False),                            # the parent itself has no survivable step
])
def test_no_split_when_a_condition_fails(kw, rnd, since, safe):
    world, occ, snap, segs = setup(rnd=rnd)
    assert choose_split(world, occ, snap, segs, cfg(**kw), since, safe) == 0


def test_no_split_at_either_unit_cap():
    world, occ, snap, segs = setup(units=16)
    assert choose_split(world, occ, snap, segs, cfg(split_max_units=16), 99, True) == 0
    world, occ, snap, segs = setup(units=8, limit=8)                  # the map's own limit
    assert choose_split(world, occ, snap, segs, cfg(split_max_units=64), 99, True) == 0
    world, occ, snap, segs = setup(units=15)
    assert choose_split(world, occ, snap, segs, cfg(split_max_units=16), 99, True) == 3


def test_no_split_without_the_whole_body():
    world, occ, snap, segs = setup()
    assert choose_split(world, occ, snap, segs[:7], cfg(), 99, True) == 0


def test_no_split_next_to_a_foreign_head():
    enemy = [Part(I(9, 4), 1, False, True, g.E), Part(I(8, 4), 1, False, False, g.E)]
    world, occ, snap, segs = setup(extra=enemy)
    assert snap.head in occ.risky_tiles
    assert choose_split(world, occ, snap, segs, cfg(), 99, True) == 0


def test_no_split_when_the_child_would_be_trapped():
    world, occ, snap, segs = setup()                 # tail (0,5)
    for d in (g.N, g.S, g.W):
        world.set_edge(segs[-1], d, EDGE_KELP)
    assert choose_split(world, occ, snap, segs, cfg(), 99, True) == 0


# ------------------------------------------------------------------ emergency_split legality

def test_every_emergency_split_is_legal():
    for length in range(2, 30):
        segs = [I(i % W, (i // W) % H) for i in range(length)]
        for units in (1, 63, 64):
            s = Snapshot(1, 0, "A", length, units, 64, g.N, segs[0], [], [], [], W, H)
            for known in (length, 2, 1):
                k = emergency_split(s, segs[:known], segs[1:5])
                assert k == 0 or split_legal(length, k, units, 64)
                if length < 4 or units >= 64:
                    assert k == 0


# ------------------------------------------------------------------ Brain wiring

# length 10, all inside the 7x7 window round the head (5,5): E along y=5 from (3,5),
# up to y=3, then east to (7,3) and down to the tail (7,4)
COMPACT = [(5, 5), (4, 5), (3, 5), (3, 4), (3, 3), (4, 3), (5, 3), (6, 3), (7, 3), (7, 4)]


def open_board():
    """arena.map (11x11, rim of kelp) with only our dragon (id 0), pearl-free."""
    board = Board(parse_map(str(ROOT / "maps" / "arena.map")))
    board.dragons = {0: (0, list(COMPACT))}
    return board


def test_brain_splits_when_the_policy_allows_and_tracks_its_body():
    board = open_board()
    world = WorldMap(board.w, board.h)
    brain = Brain(cfg(), world)
    snap = observe(FakeController(board, 0), make_game(board, 10), world)
    brain.split_round = 0
    dec = brain.decide(snap, Budget(10**12, 10**12))
    assert dec.reason == "split" and isinstance(dec.action, Split) and dec.action.count == 3
    assert brain.last_split == 3 and brain.last_moves == [] and brain.split_round == 10
    # next turn: the cooldown holds and the parent moves
    board.dragons[0] = (0, board.dragons[0][1][:7])
    snap = observe(FakeController(board, 0), make_game(board, 11), world)
    dec = brain.decide(snap, Budget(10**12, 10**12))
    assert isinstance(dec.action, Move) and brain.body.segments == [g.idx_of(x, y, 11) for x, y in COMPACT[:7]]


def test_a_fresh_process_mid_game_waits_the_cooldown_but_round_0_does_not():
    board = open_board()
    world = WorldMap(board.w, board.h)
    brain = Brain(cfg(), world)
    snap = observe(FakeController(board, 0), make_game(board, 50), world)
    assert brain.decide(snap, Budget(10**12, 10**12)).reason != "split"      # a child: waits
    world = WorldMap(board.w, board.h)
    brain = Brain(cfg(), world)
    snap = observe(FakeController(board, 0), make_game(board, 0), world)
    assert brain.decide(snap, Budget(10**12, 10**12)).reason == "split"      # the opening
