"""Portal warning: ally heads named by sonar block the step across a portal onto them."""
import communication
import enemy_length
import fallback
import main
import movement
import pathfinding
import pearls
import safety
from conftest import FakeCt
from helper import Direction, Game, Team
from mapping import Map
from selfbody import SelfBody

N, E, S, W = 0, 1, 2, 3


def board(pearl_time=50):
    """20x20. Our head (5,5) facing N, body south. A portal on the N edge of (5,5) whose
    partner is the N edge of (15,15): crossing N from (5,5) lands on (15,14), out of view.
    The far side was seen one round earlier (a view from (15,12)), so its edges are known."""
    ct = FakeCt(20, 20, head=(15, 12), pearl_time=pearl_time)
    ct.portals[(5, 5, N)] = 1
    ct.portals[(15, 15, N)] = 1
    m = Map(20, 20)
    m.update(ct, 9)                               # the earlier view of the far side
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    return ct, m


def run_turn(ct, m, rnd):
    pathfinding.clear_cache()
    safety.clear_cache()
    main.ct, main.game = ct, Game(ct.w, ct.h, 10)
    main.game.round_num = rnd
    main.m = m
    main.body = SelfBody()
    enemy_length.enemies.table.clear()
    main.enemies = enemy_length.enemies
    main.first_turn = False
    m.update(ct, rnd)
    main.body.update(ct, m)
    main.enemies.update(ct, m)
    main.read_inbox()
    main.execute_turn()
    main.body.predict(ct, m)


def test_portal_dirs_skips_the_way_back():
    ct, m = board()
    m.update(ct, 10)
    head = m.idx(5, 5)
    assert communication.portal_dirs(m, head, N) == [N]
    assert communication.portal_dirs(m, head, E) == [N]
    assert communication.portal_dirs(m, head, S) == []      # N is behind us: that ray leaves the tail
    assert communication.portal_dirs(m, -1, N) == []


def test_blind_is_a_portal_step_onto_a_tile_out_of_view():
    ct, m = board()
    m.update(ct, 10)
    head = m.idx(5, 5)
    assert m.nbr[head * 4 + N] == m.idx(15, 14)
    assert movement.blind(m, head, N, 10)
    assert not movement.blind(m, head, E, 10)


def test_read_inbox_fills_ally_heads():
    ct, m = board()
    ct.sonar_in = [communication.encode(15, 14, 4), 12345]
    run_turn(ct, m, 10)
    assert m.ally_heads == {m.idx(15, 14)}


def test_warned_portal_step_is_not_a_legal_move():
    ct, m = board()
    ct.sonar_in = [communication.encode(15, 14, 4)]
    run_turn(ct, m, 10)
    head = m.idx(5, 5)
    assert movement.why_not(m, head, N, 10) == "ally head"
    assert not movement.can_move(m, head, N, 10)
    assert ct.sent and ct.sent[0] != "MOVE N"


def test_pearl_across_a_warned_portal_is_not_chased():
    ct, m = board()
    far = m.idx(15, 13)
    m.pearl[far] = 1
    m.pearl_tiles.add(far)
    m.update(ct, 10)
    main.body = SelfBody()
    main.body.update(ct, m)
    tiles = main.body.tiles
    head = m.idx(5, 5)
    pathfinding.clear_cache()
    safety.clear_cache()
    got = pearls.find_nearest_pearl(m, head, 10, tiles)
    assert got is not None and got[0] == far and got[2] == N
    m.ally_heads = {m.idx(15, 14)}
    pathfinding.clear_cache()
    safety.clear_cache()
    got = pearls.find_nearest_pearl(m, head, 10, tiles)
    assert got is None or got[2] != N


def test_send_status_warns_through_the_portal_before_merge_rounds():
    ct, m = board()
    ct.set_body([(5, 6), (5, 7), (5, 8)])         # one step south of the portal tile, facing N
    ct.pearls.add((5, 5))                         # so we step onto the portal tile
    run_turn(ct, m, 10)
    assert ct.sent == ["MOVE N"]
    main.send_status(10)
    w = communication.encode(5, 5, 4)             # head after eating: length 4
    assert ct.sent == ["MOVE N", f"SONAR N {w}"]


def test_send_status_quiet_off_portal_tiles():
    ct, m = board()
    ct.set_body([(5, 7), (5, 8), (5, 9)])
    run_turn(ct, m, 10)
    main.send_status(10)
    assert not any(c.startswith("SONAR") for c in ct.sent)


def test_first_turn_prefers_a_step_in_view():
    ct, m = board()
    m.update(ct, 10)
    head = m.idx(5, 5)
    assert fallback.first_turn_dir(m, head, 10, N) == E


def test_first_turn_takes_the_blind_step_when_it_is_the_only_one():
    ct, m = board()
    for xy in ((6, 5), (4, 5)):
        ct.place([xy, (xy[0], 4)], 7, Team.A, heading=Direction.SOUTH)
    m.update(ct, 10)
    main.body = SelfBody()
    main.body.update(ct, m)
    head = m.idx(5, 5)
    assert fallback.first_turn_dir(m, head, 10, N) == N


def test_unlinked_portal_is_blocked_by_an_ally_head_out_of_view():
    ct = FakeCt(20, 20, head=(5, 5), pearl_time=50)
    ct.portals[(5, 5, N)] = 1                     # partner never seen: unlinked
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m = Map(20, 20)
    m.update(ct, 10)
    head = m.idx(5, 5)
    assert m.nbr[head * 4 + N] == -2
    assert movement.can_move(m, head, N, 10)
    m.ally_heads = {m.idx(5, 3)}                  # in view: says nothing about the portal
    assert movement.can_move(m, head, N, 10)
    m.ally_heads = {m.idx(15, 14)}                # out of view: most likely through the portal
    assert movement.why_not(m, head, N, 10) == "ally head"
