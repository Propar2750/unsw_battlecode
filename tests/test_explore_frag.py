"""Portal exploration and the big-map split cap (claudebot10, feat/c10-explore-frag).

- WorldMap.unlinked_portal_tiles lists the tiles next to a portal seen from one end only.
- score_targets(portals=...) makes those tiles KIND_PORTAL targets.
- Brain: an exploring dragon (idle, or in a crowd of teammates) walks to such a tile and
  steps through the portal; with cfg.blind_portal_explore off the portal stays blocked.
  The home room of stronghold.map reaches the rest of the map only through portal 0 at
  (10,0)|(11,0), whose far end is never in view from inside the room.
Skipped for bots without the feature.
"""
import pytest

from cb import config as config_mod

if not hasattr(config_mod.Config, "blind_portal_explore"):
    pytest.skip("this bot has no portal exploration", allow_module_level=True)

from pathlib import Path

from cb import geometry as g
from cb.actions import Move
from cb.budget import Budget
from cb.config import Config, apply_map_profile
from cb.movement import Occupancy
from cb.pathing import bfs
from cb.strategy import Brain
from cb.targets import KIND_PORTAL, score_targets
from cb.vision import Snapshot, observe
from cb.world import EDGE_PORTAL, NBR_UNLINKED, WorldMap
from tests.fakes import Board, FakeController, make_game, parse_map

ROOT = Path(__file__).resolve().parent.parent
BIG = Budget(10**12, 10**12)


# ------------------------------------------------------------------ WorldMap.unlinked_portal_tiles

def test_unlinked_portal_tiles_lists_both_sides_until_the_far_end_is_seen():
    world = WorldMap(12, 12)
    assert world.unlinked_portal_tiles() == []
    a = g.idx_of(3, 3, 12)
    world.set_edge(a, g.E, EDGE_PORTAL, 7)           # (3,3)|(4,3), far end unknown
    assert sorted(world.unlinked_portal_tiles()) == sorted([a, g.idx_of(4, 3, 12)])
    assert world.nbr[a * 4 + g.E] == NBR_UNLINKED
    world.set_edge(g.idx_of(8, 9, 12), g.E, EDGE_PORTAL, 7)   # second end: linked
    assert world.unlinked_portal_tiles() == []
    assert world.nbr[a * 4 + g.E] == g.idx_of(9, 9, 12)


# ------------------------------------------------------------------ score_targets(portals=...)

W = H = 12
NOW = 20
HEAD = g.idx_of(5, 5, W)


def fresh():
    world = WorldMap(W, H)
    for idx in range(world.n):
        world.observe_tile(idx, NOW, False, 100, 0)
    snap = Snapshot(NOW, 0, "A", 3, 1, 64, g.W, HEAD, [], g.window_indices(HEAD, 3, W, H), [], W, H)
    res = bfs(world, Occupancy({}, set(), set()), HEAD, 10_000)
    return world, snap, res


def test_portal_tiles_are_targets_at_distance_plus_one():
    world, snap, res = fresh()
    cfg = Config()
    tile = g.idx_of(5, 8, W)                           # distance 3, first step S
    targets = score_targets(world, snap, res, cfg, [], {}, portals=[tile])
    assert [(t.idx, t.kind, t.dist, t.first) for t in targets] == [(tile, KIND_PORTAL, 3, g.S)]
    assert targets[0].score == pytest.approx(cfg.value_portal_explore / 5)


def test_no_portals_changes_nothing():
    world, snap, res = fresh()
    world.pearl[g.idx_of(7, 7, W)] = 1
    cfg = Config()
    plain = score_targets(world, snap, res, cfg, [], {})
    assert [(t.idx, t.kind) for t in score_targets(world, snap, res, cfg, [], {}, portals=None)] == \
        [(t.idx, t.kind) for t in plain]
    assert [(t.idx, t.kind) for t in score_targets(world, snap, res, cfg, [], {}, portals=[])] == \
        [(t.idx, t.kind) for t in plain]


def test_unreached_portal_tile_and_start_are_not_targets():
    world, snap, res = fresh()
    assert score_targets(world, snap, res, Config(), [], {}, portals=[HEAD]) == []


# ------------------------------------------------------------------ Brain on stronghold

def stronghold(coords):
    board = Board(parse_map(str(ROOT / "maps" / "stronghold.map")))
    board.dragons = {0: (0, list(coords))}
    return board


def brain_for(board, **kw):
    cfg = Config(**kw)
    apply_map_profile(cfg, board.w, board.h)
    world = WorldMap(board.w, board.h)
    return Brain(cfg, world), world


def decide(brain, world, board, rnd):
    snap = observe(FakeController(board, 0), make_game(board, rnd), world)
    return brain.decide(snap, BIG)


def test_exploring_dragon_steps_through_the_unlinked_portal():
    board = stronghold([(10, 0), (10, 1), (10, 2)])    # head on the portal tile, facing N
    brain, world = brain_for(board, blind_portal_explore=True, blind_portal_idle_rounds=0, split_voluntary=False)
    dec = decide(brain, world, board, 30)
    assert dec.reason == "portal-explore" and isinstance(dec.action, Move) and dec.action.dirs == [g.E]
    assert brain.last_moves == [g.E]


def test_without_the_flag_the_unlinked_portal_stays_blocked():
    board = stronghold([(10, 0), (10, 1), (10, 2)])
    brain, world = brain_for(board, blind_portal_explore=False, split_voluntary=False)
    dec = decide(brain, world, board, 30)
    assert dec.reason != "portal-explore" and dec.action.dirs != [g.E]


def test_a_dragon_that_is_not_idle_does_not_explore():
    board = stronghold([(10, 0), (10, 1), (10, 2)])
    brain, world = brain_for(board, blind_portal_explore=True, blind_portal_idle_rounds=20,
                             blind_portal_crowd=6, split_voluntary=False)
    dec = decide(brain, world, board, 30)          # first turn: fed_round = 30, idle 0 rounds
    assert dec.reason != "portal-explore"


def test_an_idle_dragon_walks_to_the_portal_tile():
    board = stronghold([(10, 3), (10, 4), (10, 5)])    # three tiles south of the portal tile
    brain, world = brain_for(board, blind_portal_explore=True, blind_portal_idle_rounds=0, split_voluntary=False)
    dec = decide(brain, world, board, 30)
    assert dec.target is not None and dec.target.kind == KIND_PORTAL
    assert dec.target.idx == g.idx_of(10, 0, board.w) and dec.action.dirs == [g.N]


def test_growing_resets_the_idle_clock():
    board = stronghold([(5, 5), (5, 6), (5, 7)])
    brain, world = brain_for(board, blind_portal_explore=True, split_voluntary=False)
    decide(brain, world, board, 10)
    assert brain.fed_round == 10
    board.dragons[0] = (0, [(5, 4), (5, 5), (5, 6)])
    decide(brain, world, board, 11)
    assert brain.fed_round == 10                   # same length: still idle since 10
    board.dragons[0] = (0, [(5, 3), (5, 4), (5, 5), (5, 6)])
    decide(brain, world, board, 12)
    assert brain.fed_round == 12                   # grew


def test_small_maps_never_explore():
    cfg = Config(blind_portal_explore=True)
    apply_map_profile(cfg, 11, 11)
    assert not cfg.blind_portal_explore


# ------------------------------------------------------------------ big-map split cap

def test_small_maps_keep_their_own_split_cap():
    cfg = Config()
    apply_map_profile(cfg, 16, 16)
    assert cfg.split_max_units == Config.small_split_max_units


def test_big_maps_use_the_base_split_cap():
    cfg = Config()
    apply_map_profile(cfg, 48, 24)
    assert cfg.split_max_units == Config.split_max_units


def test_taking_a_visible_pearl_target_resets_the_idle_clock():
    board = stronghold([(5, 5), (5, 6), (5, 7)])
    brain, world = brain_for(board, blind_portal_explore=True, split_voluntary=False)
    decide(brain, world, board, 10)
    board.pearls.add((5, 3))
    dec = decide(brain, world, board, 15)
    assert dec.reason == "target" and dec.target.idx == g.idx_of(5, 3, board.w)
    assert brain.fed_round == 15
