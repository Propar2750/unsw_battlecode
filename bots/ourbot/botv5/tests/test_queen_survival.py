"""Queen survival (spec docs/specs/2026-10-02-queen-survival.md): §1 portal-side tiles, §2 portals as her last resort."""
import pytest

import actions
import config
import defense
import enemy_length
import hyperparameters
import intel
import movement
import pathfinding
import queen_turn
import safety
from conftest import FakeCt
from mapping import Map
from policy import NORMAL, QUEEN
from trapboard import blank, see_all

N, E, S, W = 0, 1, 2, 3
NOW = 5


@pytest.fixture(autouse=True)
def fresh():
    actions.take()
    safety.clear_cache()
    pathfinding.clear_cache()
    enemy_length.enemies.table.clear()
    queen_turn._first = False
    yield


def open_board(w=20, h=20):
    m = see_all(blank(w, h, now=NOW))
    m.my_team = 0
    return m


# --- §1 portal_side -------------------------------------------------------------

def test_portal_side_any_side_linked_or_not():
    m = open_board()
    t = m.idx(5, 5)
    assert not safety.portal_side(m, t)
    m.set_edge(t, S, 3, 4)                                     # exit unknown
    assert safety.portal_side(m, t)
    assert safety.portal_side(m, m.idx(5, 6))                  # the tile across that edge has it too
    assert not safety.portal_side(m, m.idx(5, 4))
    m2 = open_board()
    m2.set_edge(m2.idx(5, 5), E, 3, 7)
    m2.set_edge(m2.idx(14, 15), E, 3, 7)                       # linked
    assert safety.portal_side(m2, m2.idx(5, 5)) and safety.portal_side(m2, m2.idx(14, 15))


def test_portal_side_unknown_tile_and_unseen_edges():
    m = Map(20, 20)                                            # nothing seen: every edge 0
    assert not safety.portal_side(m, m.idx(5, 5))
    assert not safety.portal_side(m, -1)


def test_queen_enemy_check_flags_a_portal_side_tile_with_no_enemy_in_view():
    m = open_board()
    idx = m.idx(5, 5)
    m.set_edge(idx, W, 3, 4)
    body = [m.idx(5, 7), m.idx(5, 6)]
    assert m.enemy_view == []
    assert safety.enemy_check(m, idx, NOW, body, pol=QUEEN) is True
    assert safety.enemy_check(m, idx, NOW, body, pol=NORMAL) is False
    assert safety.enemy_check(m, m.idx(6, 6), NOW, body, pol=QUEEN) is False


def test_enemy_check_pre_matches_enemy_check_on_portal_sides():
    m = open_board()
    idx = m.idx(5, 5)
    m.set_edge(idx, W, 3, 4)
    body = [m.idx(5, 7), m.idx(5, 6)]
    for pol in (QUEEN, NORMAL):
        assert (safety.enemy_check_pre(m, idx, NOW, body, [], pol=pol)
                == safety.enemy_check(m, idx, NOW, body, pol=pol))
    assert safety.enemy_check_pre(m, idx, NOW, body, [], pol=QUEEN, reported=False) is False


def test_portal_side_flag_leaves_the_enemy_cache_alone():
    m = open_board()
    m.enemy_view = [m.idx(0, 0)]                               # something in view, so the cache is used
    idx = m.idx(5, 5)
    m.set_edge(idx, W, 3, 4)
    assert safety.enemy_check(m, idx, NOW, [], pol=QUEEN) is True
    assert safety._enemy_cache == {}


# --- §1 defense -----------------------------------------------------------------

from test_defense import NOW as DNOW, QUEEN3, setup as defense_setup  # noqa: E402


def test_portal_sides_alone_do_not_trigger_defense():
    ct, m, body = defense_setup(QUEEN3)
    for t in (m.idx(9, 10), m.idx(10, 9), m.idx(11, 10)):
        m.set_edge(t, N, 3, 4)
    assert defense.defend(ct, m, body, DNOW) is False
    assert ct.sent == []


def test_defense_avoids_a_portal_side_tile():
    # as test_defense.test_hides_on_a_safe_tile_far_from_the_threat (W chosen over N), but W (9, 10)
    # has a portal on its west side: N now
    ct, m, body = defense_setup(QUEEN3, enemies=[([(12, 10), (13, 10)], 9)], lengths={9: (True, 2)})
    m.set_edge(m.idx(9, 10), W, 3, 4)
    assert defense.defend(ct, m, body, DNOW) is True
    assert ct.sent == ["MOVE N"]


# --- §1 idle and fallback -------------------------------------------------------

from test_queen_turn import setup as queen_setup  # noqa: E402

QUEEN_BODY = [(10, 10), (10, 11), (10, 12)]


def test_idle_keeps_off_a_portal_side_tile(monkeypatch):
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)
    monkeypatch.setattr(hyperparameters, "PATROL_RADIUS", 0)
    ct, m, body = queen_setup(20, 20, QUEEN_BODY)
    m.set_edge(m.idx(10, 9), N, 3, 4)                          # the heading step's tile is portal-side
    assert queen_turn.execute_turn(ct, m, body, NOW) == "idle"
    assert ct.sent == ["MOVE E"]


def test_fallback_takes_a_portal_side_step_when_it_is_the_only_one(monkeypatch):
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)
    monkeypatch.setattr(hyperparameters, "PATROL_RADIUS", 0)
    ct, m, body = queen_setup(20, 20, QUEEN_BODY, kelp={(10, 10, E), (10, 10, W)})   # only north is legal
    m.set_edge(m.idx(10, 9), N, 3, 4)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "risky"
    assert ct.sent == ["MOVE N"]


def test_first_turn_keeps_off_a_portal_side_tile():
    queen_turn._first = True
    ct, m, body = queen_setup(20, 20, QUEEN_BODY)
    m.set_edge(m.idx(10, 9), N, 3, 4)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "first"
    assert ct.sent == ["MOVE E"]


def test_no_strategic_split_while_her_head_tile_is_portal_side():
    ct, m, body = queen_setup(20, 20, [(10, 10), (10, 11), (10, 12), (10, 13)])
    head = m.idx(10, 10)
    assert queen_turn._split_safe(m, body.tiles, head, 2, NOW) is True
    m.set_edge(head, W, 3, 4)
    safety.clear_cache()
    assert queen_turn._split_safe(m, body.tiles, head, 2, NOW) is False


# --- §2 portals as the queen's last resort --------------------------------------

from mapping import pack_occ  # noqa: E402


def portal_box():
    """Queen head (5, 5) on a seen 10x10 board: kelp E and S, an unknown-exit portal N,
    a linked portal W (partner on the east edge of (2, 2)). Returns (m, head, west exit tile)."""
    m = see_all(blank(10, 10, now=NOW))
    m.my_team = 0
    h = m.idx(5, 5)
    m.set_edge(h, E, 2, -1)
    m.set_edge(h, S, 2, -1)
    m.set_edge(h, N, 3, 8)                                     # exit unknown
    m.set_edge(h, W, 3, 7)
    m.set_edge(m.idx(2, 2), E, 3, 7)
    exit_w = m.nbr[h * 4 + W]
    assert exit_w >= 0 and m.nbr[h * 4 + N] == -2
    return m, h, exit_w


def test_trapped_queen_splits_before_taking_a_portal():
    m, h, _ = portal_box()
    ct = FakeCt(10, 10, head=(5, 5), length=6, dragon_id=0)
    assert movement.trapped(ct, m, h, NOW, pol=QUEEN) == "split"
    assert ct.sent == ["SPLIT 2"]


def test_trapped_queen_takes_a_linked_portal_before_an_unknown_one(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    m, h, _ = portal_box()
    ct = FakeCt(10, 10, head=(5, 5), length=3, dragon_id=0)    # can't split 2
    assert movement.trapped(ct, m, h, NOW, pol=QUEEN) == "portal"
    assert ct.sent == ["MOVE W"]
    assert ct.logs[-1] == f"QUEEN portal {NOW} {W}"


def test_trapped_queen_skips_a_linked_portal_whose_exit_holds_a_dragon():
    m, h, exit_w = portal_box()
    m.occ[exit_w] = pack_occ(1, 0, 0, 9)                       # seen this round (last_seen == NOW)
    ct = FakeCt(10, 10, head=(5, 5), length=3, dragon_id=0)
    assert movement.trapped(ct, m, h, NOW, pol=QUEEN) == "portal"
    assert ct.sent == ["MOVE N"]                               # the unknown exit
    m.last_seen[exit_w] = NOW - 1                              # an old sighting doesn't block
    ct = FakeCt(10, 10, head=(5, 5), length=3, dragon_id=0)
    assert movement.trapped(ct, m, h, NOW, pol=QUEEN) == "portal"
    assert ct.sent == ["MOVE W"]


def test_trapped_queen_with_no_portal_sends_nothing():
    m = see_all(blank(10, 10, now=NOW))
    h = m.idx(5, 5)
    for d in range(4):
        m.set_edge(h, d, 2, -1)
    ct = FakeCt(10, 10, head=(5, 5), length=3, dragon_id=0)
    assert movement.trapped(ct, m, h, NOW, pol=QUEEN) == "none"
    assert ct.sent == []
    m, h, _ = portal_box()
    ct = FakeCt(10, 10, head=(5, 5), length=3, dragon_id=0)
    assert movement.trapped(ct, m, -1, NOW, pol=QUEEN) == "none"    # head unknown: no portal step


def test_normal_trapped_never_takes_the_portal_step():
    m, h, _ = portal_box()
    assert movement.portal_step(m, h, NOW) == W
    ct = FakeCt(10, 10, head=(5, 5), length=3, dragon_id=5)
    assert movement.trapped(ct, m, h, NOW, pol=NORMAL) == "none"
    assert ct.sent == []


def test_queen_turn_returns_portal_from_her_fallback_and_first_turn():
    kelp = {(10, 10, N), (10, 10, E)}
    for first in (False, True):
        ct, m, body = queen_setup(20, 20, QUEEN_BODY, kelp=kelp)
        m.set_edge(m.idx(10, 10), W, 3, 8)                     # unknown exit west: her only way out
        safety.clear_cache()
        pathfinding.clear_cache()
        queen_turn._first = first
        assert queen_turn.execute_turn(ct, m, body, NOW) == "portal"
        assert ct.sent == ["MOVE W"]
