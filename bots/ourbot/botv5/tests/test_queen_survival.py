"""Queen survival (spec docs/specs/2026-10-02-queen-survival.md): §1 portal-side tiles, §2 portals as her last resort,
§3 the ring round her head, §4 defense never knowingly hides in a trap."""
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


# --- §3 the ring round the queen's head -------------------------------------------

import communication  # noqa: E402
import normal_turn  # noqa: E402
from pathfinding import VirtualBody  # noqa: E402
from test_intel import update as intel_update  # noqa: E402

RNOW = 20


def test_ring_from_sight():
    ct, m, body = intel_update(RNOW, allies=[([(12, 8), (12, 9)], 0)])       # our queen in view
    assert m.reserved == {m.idx(12, 7), m.idx(13, 8), m.idx(12, 9), m.idx(11, 8)}


def test_ring_from_age_0_sonar_but_not_age_1():
    ct, m, body = intel_update(RNOW, sonar=[communication.encode_queen(20, 20, RNOW)])
    assert m.reserved == {m.idx(20, 19), m.idx(21, 20), m.idx(20, 21), m.idx(19, 20)}
    intel.board.reset()
    ct, m, body = intel_update(RNOW, sonar=[communication.encode_queen(20, 20, RNOW - 1)])
    assert intel.board.queen_xy(RNOW) == (20, 20)             # still her position for the relay ...
    assert m.reserved == set()                                # ... but too old for a ring


def test_no_ring_without_our_queen_this_round():
    ct, m, body = intel_update(RNOW)
    assert m.reserved == set()
    intel.board.reset()
    ct, m, body = intel_update(RNOW, allies=[([(12, 8), (12, 9)], 7)])       # an ally, not the queen
    assert m.reserved == set()
    intel.board.reset()
    ct, m, body = intel_update(RNOW, enemies=[([(12, 8), (12, 9)], 1)])      # the enemy queen
    assert m.reserved == set()


def test_the_queens_process_never_fills_the_ring():
    ct, m, body = intel_update(RNOW, pol=QUEEN, sonar=[communication.encode_queen(20, 20, RNOW)])
    assert m.reserved == set()
    m.reserved = {m.idx(1, 1)}
    intel.board.update(ct, m, RNOW, QUEEN)
    assert m.reserved == set()


def test_ring_is_rebuilt_every_turn():
    ct, m, body = intel_update(RNOW, sonar=[communication.encode_queen(20, 20, RNOW)])
    assert m.reserved
    ct.sonar_in = []
    intel.board.update(ct, m, RNOW + 1, NORMAL)               # heard last round: age 1 now
    assert m.reserved == set()


def ring_board(ring_xys):
    m = open_board()
    m.reserved = {m.idx(x, y) for x, y in ring_xys}
    return m


def test_can_enter_and_why_not_treat_the_ring_as_a_wall():
    m = ring_board([(5, 4)])
    head, ring = m.idx(5, 5), m.idx(5, 4)
    assert not pathfinding.can_enter(m, ring, 1, NOW)
    assert not pathfinding.can_enter(m, ring, 5, NOW, body=VirtualBody([m.idx(5, 6), head]))
    assert pathfinding.can_enter(m, m.idx(6, 5), 1, NOW)
    assert movement.why_not(m, head, N, NOW, pol=NORMAL) == "queen"
    assert movement.why_not(m, head, E, NOW, pol=NORMAL) == ""
    m.occ[ring] = pack_occ(0, 0, 0, 7)                         # a dragon on the ring tile: "dragon" first
    assert movement.why_not(m, head, N, NOW, pol=NORMAL) == "dragon"


def test_sprint_steps_stop_before_a_ring_tile():
    m = ring_board([(5, 5)])
    body = [m.idx(5, 7 + 8 - i) for i in range(9)]             # 9 long, head (5, 7) facing north: 3 free steps
    assert movement.sprint_steps(m, body, body[-1], [N] * 3, NOW, pol=NORMAL) == [N]
    m.reserved = {m.idx(5, 6)}
    assert movement.sprint_steps(m, body, body[-1], [N] * 3, NOW, pol=NORMAL) == []
    m.reserved = set()
    assert movement.sprint_steps(m, body, body[-1], [N] * 3, NOW, pol=NORMAL) == [N] * 3


def test_searches_go_round_the_ring():
    m = ring_board([(5, 4)])
    head, ring = m.idx(5, 5), m.idx(5, 4)
    s = pathfinding.bfs(m, head, NOW)
    assert s.dist_to(ring) == -1
    assert s.dist_to(m.idx(5, 3)) == 4                         # round the ring tile, not through it
    vs = pathfinding.bfs(m, head, NOW, body=VirtualBody([m.idx(5, 6), head]), known_only=True)
    assert vs.dist_to(ring) == -1
    assert pathfinding.astar(m, head, ring, NOW)[0] == pathfinding.UNREACHABLE
    d = pathfinding.astar_toward(m, head, m.idx(5, 1), NOW, lambda i: i == m.idx(5, 2), 200)
    assert d in (E, W)


def test_room_search_counts_the_ring_as_a_wall():
    from trapboard import carve
    m = blank(12, 12, now=NOW)
    carve(m, [(x, 5) for x in range(2, 10)])                   # a corridor y=5, x=2..9
    body = [m.idx(2, 5), m.idx(3, 5), m.idx(4, 5)]             # head (4, 5) facing east
    m.reserved = set()
    assert safety._safety(m, body, [], NOW, eat=False, pol=NORMAL)[1] == 5
    safety.clear_cache()
    m.reserved = {m.idx(6, 5)}
    assert safety._safety(m, body, [], NOW, eat=False, pol=NORMAL)[1] == 1


def ring_boxed(length, on_ring=None):
    """A normal dragon (id 5) at (5, 5): kelp E, S, W; north (5, 4) is a ring tile.
    on_ring: "friend" or "enemy" puts that dragon's head (seen this round) on the ring tile."""
    m = ring_board([(5, 4)])
    h = m.idx(5, 5)
    for d in (E, S, W):
        m.set_edge(h, d, 2, -1)
    if on_ring == "friend":
        m.occ[m.idx(5, 4)] = pack_occ(0, 1, 0, 0)
    elif on_ring == "enemy":
        m.occ[m.idx(5, 4)] = pack_occ(1, 1, 0, 9)
    return m, h, FakeCt(20, 20, head=(5, 5), length=length, dragon_id=5)


def test_trapped_normal_splits_rather_than_step_onto_the_ring():
    # §3 amendment (user: "an normal bot shd rather die then go to our queen adjacent tile")
    m, h, ct = ring_boxed(6)
    assert movement.trapped(ct, m, h, NOW, pol=NORMAL) == "split"
    assert ct.sent == ["SPLIT 4"]
    m, h, ct = ring_boxed(6)
    assert movement.step(ct, m, h, N, NOW, pol=NORMAL) == -1    # step()'s safety net splits too
    assert ct.sent == ["SPLIT 4"]


def test_trapped_normal_that_cannot_split_dies_rather_than_step_onto_the_ring():
    m, h, ct = ring_boxed(2)
    assert movement.trapped(ct, m, h, NOW, pol=NORMAL) == "none"
    assert ct.sent == []
    m, h, ct = ring_boxed(2)
    assert movement.step(ct, m, h, N, NOW, pol=NORMAL) == -1
    assert ct.sent == []


def test_trapped_normal_trades_into_an_enemy_head_on_the_ring():
    m, h, ct = ring_boxed(2, on_ring="enemy")
    assert movement.trapped(ct, m, h, NOW, pol=NORMAL) == "trapped"
    assert ct.sent == ["MOVE N"]


def test_trapped_normal_never_steps_onto_a_ring_tile_holding_a_friend():
    m, h, ct = ring_boxed(6, on_ring="friend")
    assert movement.trapped(ct, m, h, NOW, pol=NORMAL) == "split"
    assert ct.sent == ["SPLIT 4"]
    m, h, ct = ring_boxed(2, on_ring="friend")
    assert movement.trapped(ct, m, h, NOW, pol=NORMAL) == "none"
    assert ct.sent == []


def test_the_queen_never_takes_a_ring_step():
    m, h, _ = ring_boxed(3)
    ct = FakeCt(20, 20, head=(5, 5), length=3, dragon_id=0)
    assert movement.trapped(ct, m, h, NOW, pol=QUEEN) == "none"
    assert ct.sent == []


def test_normal_first_turn_keeps_off_the_ring(monkeypatch):
    monkeypatch.setattr(normal_turn, "_first", True)
    ct, m, body = intel_update(RNOW, allies=[([(10, 8), (11, 8)], 0)])      # her head 2 north of ours
    assert m.idx(10, 9) in m.reserved
    assert normal_turn.execute_turn(ct, m, body, RNOW) == "first"
    assert ct.sent == ["MOVE E"]


# --- §4 trap_class --------------------------------------------------------------

from trapboard import carve, tiles  # noqa: E402


def test_trap_class_room_maybe_trapped():
    m = see_all(blank(now=NOW))
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    assert safety.trap_class(m, body, NOW, pol=QUEEN)[0] == safety.ROOM
    # a dead end whose far edge is unseen: maybe trapped (the queen's safe_check calls it NO_WAY_BACK)
    m = blank(now=NOW)
    carve(m, [(x, 5) for x in range(2, 9)] + [(8, 6), (8, 7)], unseen=[(8, 7, S)])
    body = tiles(m, [(5, 5), (6, 5), (7, 5)])
    code, reached = safety.trap_class(m, body, NOW, pol=QUEEN)
    assert code == safety.UNKNOWN_NO_PATH and reached > 0
    assert safety.safe_check(m, body, [], NOW, eat=False, pol=QUEEN) == safety.NO_WAY_BACK
    # the same dead end, every edge seen: definitely trapped
    m = blank(now=NOW)
    carve(m, [(x, 5) for x in range(2, 9)] + [(8, 6), (8, 7)])
    assert safety.trap_class(m, body, NOW, pol=QUEEN)[0] == safety.NO_WAY_BACK


def test_trap_class_reached_ranks_pockets():
    # head (6, 5) facing west in a 1-wide corridor closed at both ends: 2 tiles ahead, then 5
    m = blank(now=NOW)
    carve(m, [(x, 5) for x in range(4, 9)])
    small = safety.trap_class(m, tiles(m, [(8, 5), (7, 5), (6, 5)]), NOW, pol=QUEEN)
    m2 = blank(now=NOW)
    carve(m2, [(x, 5) for x in range(1, 9)])
    big = safety.trap_class(m2, tiles(m2, [(8, 5), (7, 5), (6, 5)]), NOW, pol=QUEEN)
    assert small[0] == big[0] == safety.NO_WAY_BACK
    assert big[1] > small[1]


def test_trap_class_empty_body_or_unknown_head():
    m = see_all(blank(now=NOW))
    assert safety.trap_class(m, [], NOW, pol=QUEEN) == (safety.NO_WAY_BACK, 0)
    assert safety.trap_class(m, [m.idx(2, 2), -1], NOW, pol=QUEEN) == (safety.NO_WAY_BACK, 0)


# --- §4 defense.choose ------------------------------------------------------------

ROOM, MAYBE, TRAPPED = safety.ROOM, safety.UNKNOWN_NO_PATH, safety.NO_WAY_BACK


def fake_choose(monkeypatch, cands, flagged=()):
    """cands: [(tile, dist, steps, class, reached)] in path order. trap_class answers from the table;
    returns (choose's answer, tiles checked in order)."""
    table = {t: (code, reached) for t, _, _, code, reached in cands}
    calls = []

    def trap_class(m, body, now, *, pol):
        calls.append(body)
        return table[body]

    monkeypatch.setattr(safety, "trap_class", trap_class)
    ends = {t: ([N] * steps, None, t) for t, _, steps, _, _ in cands}
    dist = {t: d for t, d, _, _, _ in cands}
    return defense.choose(None, ends, set(flagged), dist, NOW), calls


def test_a_flagged_room_tile_beats_an_unflagged_trapped_one(monkeypatch):
    (e, code, reached, checked), calls = fake_choose(
        monkeypatch, [(1, 9, 1, TRAPPED, 3), (2, 2, 1, ROOM, 40)], flagged={2})
    assert (e, code, reached, checked) == (2, ROOM, 40, 2)
    assert calls == [1, 2]                                      # unflagged checked first


def test_maybe_beats_trapped_and_trapped_ranks_by_reached(monkeypatch):
    (e, code, _, _), _ = fake_choose(monkeypatch, [(1, 9, 1, TRAPPED, 30), (2, 1, 1, MAYBE, 2)])
    assert (e, code) == (2, MAYBE)
    (e, _, reached, _), _ = fake_choose(monkeypatch, [(1, 9, 1, TRAPPED, 3), (2, 1, 1, TRAPPED, 7),
                                                      (3, 5, 1, TRAPPED, 5)])
    assert (e, reached) == (2, 7)                               # the biggest pocket, not the farthest


def test_unflagged_before_flagged_within_a_class(monkeypatch):
    (e, _, _, _), _ = fake_choose(monkeypatch, [(1, 9, 1, MAYBE, 50), (2, 1, 1, MAYBE, 4)], flagged={1})
    assert e == 2


def test_room_tiles_rank_by_distance_not_by_reached(monkeypatch):
    # ROOM searches stop as soon as they find room: their counts say nothing, distance decides
    (e, _, _, _), _ = fake_choose(monkeypatch, [(1, 3, 1, ROOM, 75), (2, 6, 1, ROOM, 10)], flagged={1, 2})
    assert e == 2


def test_all_flagged_takes_the_best_class(monkeypatch):
    (e, code, _, _), _ = fake_choose(monkeypatch, [(1, 9, 1, TRAPPED, 9), (2, 5, 1, MAYBE, 3),
                                                   (3, 1, 1, MAYBE, 6)], flagged={1, 2, 3})
    assert (e, code) == (3, MAYBE)


def test_checks_stop_at_the_first_unflagged_room(monkeypatch):
    (e, _, _, checked), calls = fake_choose(
        monkeypatch, [(1, 2, 1, TRAPPED, 5), (2, 8, 1, ROOM, 75), (3, 9, 1, ROOM, 75)], flagged={3})
    assert calls == [2] and checked == 1 and e == 2             # 2 is the farthest unflagged tile: checked first


def test_checks_are_capped(monkeypatch):
    monkeypatch.setattr(hyperparameters, "DEFENSE_ROOM_CHECKS", 8)
    cands = [(t, 20 - t, 1, MAYBE, 1) for t in range(1, 11)]
    cands.append((11, 0, 1, ROOM, 75))                          # nearest to the threats: never checked
    (e, code, _, checked), calls = fake_choose(monkeypatch, cands)
    assert checked == 8 and calls == list(range(1, 9))
    assert (e, code) == (1, MAYBE)


def test_defense_takes_a_flagged_room_tile_over_an_unflagged_dead_end():
    # W is a one-tile pocket (kelp all round): unflagged but definitely trapped. N has a portal on its
    # north side (flagged, portal-side) but room. E is next to the enemy's reach. Old order: W.
    pocket = {(9, 10, N), (9, 10, W), (9, 10, S)}
    ct, m, body = defense_setup(QUEEN3, enemies=[([(12, 10), (13, 10)], 9)], lengths={9: (True, 2)},
                                kelp=pocket)
    m.set_edge(m.idx(10, 9), N, 3, 4)
    assert defense.defend(ct, m, body, DNOW) is True
    assert ct.sent == ["MOVE N"]
