"""Regressions from real matches. Each test names the match it came from and fails on the
code as it was before the fix."""
from cb import geometry as g
from cb.budget import Budget
from cb.config import Config
from cb.dragons import UNKNOWN_VACATE, OwnBody, reconstruct
from cb.movement import (BLOCKED, RISKY, SAFE, build_occupancy, classify_step, fallback_direction,
                         first_steps, flood, reachable_area, trap_rank, trap_safe)
from cb.strategy import Brain
from cb.vision import Part, Snapshot, observe
from cb.world import EDGE_PORTAL, WorldMap
from tests.fakes import Board, FakeController, MapData, make_game

W = H = 12


def I(x, y):
    return g.idx_of(x, y, W)


def pocket_board(pearl_on_pocket: bool) -> Board:
    """arena.map round 67 (claudebot1 vs mybot): head (2,3); the tile north, (2,2), is a
    one-tile pocket whose only other free neighbour is our own tail at (3,2).

        y=1:  . B B B B .        B = body, T = tail, H = head, p = the pocket
        y=2:  . B p T B .
        y=3:  . B H . . .
    """
    m = MapData(W, H)
    m.dragons.append((0, [(2, 3), (1, 3), (1, 2), (1, 1), (2, 1), (3, 1), (4, 1), (4, 2), (3, 2)]))
    board = Board(m)
    if pearl_on_pocket:
        board.pearls.add((2, 2))
    return board


def occupancy_from_board(board: Board, round_num: int = 67, stale: int = 0):
    world = WorldMap(board.w, board.h)
    ct = FakeController(board, 0)
    snap = observe(ct, make_game(board, round_num), world)
    dragons, vac = reconstruct(snap)
    body = OwnBody(world.w, world.h, world.nbr)
    body.update(snap, dragons, [], 0)
    occ = build_occupancy(world, snap, dragons, vac, body.vacate_table(), stale)
    return world, snap, occ, body


# --------------------------------------------------------------------------------------
# arena.map, round 68: "bot 0 (team A) died: hit itself". The head stepped north onto a
# pearl in a one-tile pocket because the tail tile "vacates at t=2"; eating the pearl kept
# the tail where it was and the next turn every neighbour was our own body.

def test_pocket_behind_own_tail_is_unsafe_when_the_pocket_holds_a_pearl():
    world, snap, occ, body = occupancy_from_board(pocket_board(pearl_on_pocket=True))
    pocket, tail = I(2, 2), I(3, 2)
    assert body.complete and body.tail() == tail and occ.vacate[tail] == 1
    # the tail tile is blocked at t=1 (tail rule) and still blocked at t=2 after eating
    assert classify_step(world, occ, snap.head, g.N, 1) == (SAFE, pocket)
    assert occ.blocked_at(tail, 1) and not occ.blocked_at(tail, 2) and occ.blocked_at(tail, 2, eaten=1)
    assert reachable_area(world, occ, pocket, 1, 13, 140, tail) == (1, False)
    assert trap_safe(world, occ, pocket, snap.length, 4, 140, tail) == (False, 1)


def test_same_pocket_is_safe_without_the_pearl_when_zero_tail_slack_is_accepted():
    world, snap, occ, body = occupancy_from_board(pocket_board(pearl_on_pocket=False))
    pocket, tail = I(2, 2), I(3, 2)
    count, reached = reachable_area(world, occ, pocket, 1, 13, 140, tail)
    assert reached and count > 1
    assert trap_safe(world, occ, pocket, snap.length, 4, 140, tail, tail_slack=0)[0]
    # the tail is entered the very step it frees up: zero slack, so one more pearl would kill
    assert trap_rank(world, occ, pocket, snap.length, 4, 140, tail)[1] == 0
    assert not reachable_area(world, occ, pocket, 1, 13, 140, tail, want_slack=1)[1]


def test_brain_never_steps_into_the_pearl_pocket_and_survives_the_next_turn():
    board = pocket_board(pearl_on_pocket=True)
    world = WorldMap(board.w, board.h)
    brain = Brain(Config(), world)
    ct = FakeController(board, 0)
    snap = observe(ct, make_game(board, 67), world)
    decision = brain.decide(snap, Budget(10**12, 10**12))
    assert decision.action.dirs != [g.N], decision.reason
    d = decision.action.dirs[0]
    status, dest = classify_step(world, brain_occ(brain, world, snap), snap.head, d, 1)
    assert status != BLOCKED
    # apply the move on the board (no pearl there, so the tail advances) and check we still have a move
    x, y = g.xy_of(dest, W)
    team, coords = board.dragons[0]
    board.dragons[0] = (team, [(x, y)] + coords[:-1])
    snap2 = observe(ct, make_game(board, 68), world)
    decision2 = brain.decide(snap2, Budget(10**12, 10**12))
    assert decision2.reason != "all-blocked"


def brain_occ(brain, world, snap):
    dragons, vac = reconstruct(snap)
    return build_occupancy(world, snap, dragons, vac, brain.body.vacate_table(), 0)


# --------------------------------------------------------------------------------------
# arena.map, round 64 -> 65: the flood found a way to the tail that ate two pearls, but the
# countdowns on (2,3) and (3,3) were visible and both spawned the next round, sealing it.

def test_spawn_that_lands_before_we_arrive_counts_as_eaten():
    # corridor: head (2,4) -> dest (2,3) -> (2,2) -> own tail (3,2); (2,2) spawns next round
    m = MapData(W, H)
    m.dragons.append((0, [(2, 4), (1, 4), (1, 3), (1, 2), (1, 1), (2, 1), (3, 1), (4, 1), (4, 2), (3, 2)]))
    board = Board(m)
    board.countdown[(2, 2)] = 1                     # spawns at the tick of round 68, our step t=2
    world, snap, occ, body = occupancy_from_board(board, round_num=67)
    dest, tail = I(2, 3), I(3, 2)
    assert world.next_spawn[I(2, 2)] == 68
    count, room, slack = flood(world, occ, dest, 1, 20, 140, tail)
    assert slack == 0            # tail entered at t=3 having eaten the spawn at t=2: no slack left
    assert room == count - 1     # the spawning tile is not room
    board.countdown[(2, 2)] = 5
    world, snap, occ, body = occupancy_from_board(board, round_num=67)
    assert flood(world, occ, dest, 1, 20, 140, tail)[2] == 1


# --------------------------------------------------------------------------------------
# arena.map, round 49: the body sealed the 9x9 pearl field with itself inside; 44 free tiles
# almost all carrying pearls counted as room for a length-37 dragon.

def test_region_carpeted_with_pearls_is_not_room():
    m = MapData(W, H)
    # a 3x3 box (x 4..6, y 4..6) sealed by kelp except its west door at (4,5); we stand outside
    for x in range(4, 7):
        m.set_edge(x, 4, g.N, 1)
        m.set_edge(x, 6, g.S, 1)
    for y in range(4, 7):
        m.set_edge(6, y, g.E, 1)
        if y != 5:
            m.set_edge(4, y, g.W, 1)
    m.dragons.append((0, [(3, 5), (2, 5), (1, 5)]))
    board = Board(m)
    world, snap, occ, body = occupancy_from_board(board)
    door = I(4, 5)
    assert trap_rank(world, occ, door, 3, 4, 140, body.tail()) == (True, -1, 7, 7)   # stops at need
    for x in range(4, 7):
        for y in range(4, 7):
            board.pearls.add((x, y))
    world, snap, occ, body = occupancy_from_board(board)
    safe, slack, room, count = trap_rank(world, occ, door, 3, 4, 140, body.tail())
    assert (safe, slack, room, count) == (False, -1, 0, 9)


# --------------------------------------------------------------------------------------
# OwnBody after a restart only knows a prefix of the body: its vacate table must use the
# true length, or the last known segment looks like a tail that frees up next turn.

def test_partial_own_body_uses_true_length_for_vacate_times():
    parts = [Part(I((5 - i) % W, 5), 0, True, i == 0, g.E) for i in range(4)]
    snap = Snapshot(1, 0, "A", 9, 1, 64, g.E, I(5, 5), parts, g.window_indices(I(5, 5), 3, W, H), [], W, H)
    body = OwnBody(W, H)
    body.update(snap, reconstruct(snap)[0], [], 0)
    assert not body.complete and len(body.segments) == 4
    assert body.vacate_table() == {I(5, 5): 9, I(4, 5): 8, I(3, 5): 7, I(2, 5): 6}


# --------------------------------------------------------------------------------------
# trophy.map, round 78: a teammate's body walled a corridor; its rearmost visible segment
# sat on the window edge and was treated as a tail vacating next turn.

def test_run_ending_on_the_window_edge_has_unknown_vacate():
    mine = [Part(I(5, 5), 0, True, True, g.E), Part(I(4, 5), 0, True, False, g.E)]
    edge = [Part(I(4, 7), 3, False, True, g.E), Part(I(3, 7), 3, False, False, g.E),
            Part(I(2, 7), 3, False, False, g.E)]         # (2,7) is on the window's west edge
    snap = Snapshot(1, 0, "A", 2, 1, 64, g.E, I(5, 5), mine + edge, g.window_indices(I(5, 5), 3, W, H), [], W, H)
    dragons, vac = reconstruct(snap)
    assert dragons[3].tail is None and all(vac[p.idx] == UNKNOWN_VACATE for p in edge)
    inside = [Part(I(5, 7), 3, False, True, g.E), Part(I(4, 7), 3, False, False, g.E),
              Part(I(3, 7), 3, False, False, g.E)]      # (3,7) has all four neighbours in view
    snap = Snapshot(1, 0, "A", 2, 1, 64, g.E, I(5, 5), mine + inside, g.window_indices(I(5, 5), 3, W, H), [], W, H)
    dragons, vac = reconstruct(snap)
    assert dragons[3].tail == I(3, 7) and vac[I(3, 7)] == 1 and vac[I(5, 7)] == 3


# --------------------------------------------------------------------------------------
# trophy.map, round 75: a segment two rounds out of view got vacate 2 and the survival flood
# escaped through it. The remembered guess stays for pathing but the flood ignores it.

def test_flood_does_not_pass_through_remembered_segments():
    m = MapData(W, H)
    m.dragons.append((0, [(5, 5), (4, 5), (3, 5)]))
    board = Board(m)
    world, snap, occ, body = occupancy_from_board(board, round_num=10, stale=3)
    far = I(5, 9)                                    # just outside the 7x7 window (y 2..8)
    world.occ[far], world.occ_seen[far] = 1 | (3 << 5), 8
    occ = build_occupancy(world, snap, reconstruct(snap)[0], reconstruct(snap)[1], body.vacate_table(), 3)
    assert occ.blocked_at(far, 2) and not occ.blocked_at(far, 3) and far in occ.remembered
    count, room, _ = flood(world, occ, I(5, 8), 1, 10_000, 10_000)
    assert far not in occ.own and count == W * H - 1         # everything (our body vacates in time) but `far`


# --------------------------------------------------------------------------------------
# trophy.map, round 17 (as team B): a kelp pocket whose only exit an enemy head could seal.

def test_pocket_sealable_by_an_enemy_head_is_not_room():
    m = MapData(W, H)
    m.set_edge(5, 3, g.N, 1)
    m.set_edge(5, 3, g.E, 1)                          # (5,3) has kelp N and E; exits W (4,3) and S (5,4)
    m.dragons.append((0, [(5, 4), (5, 5), (5, 6)]))
    m.dragons.append((1, [(3, 3), (2, 3), (1, 3)]))   # enemy head at (3,3) can step onto (4,3)
    board = Board(m)
    world, snap, occ, body = occupancy_from_board(board)
    assert I(4, 3) in occ.risky_tiles
    assert trap_rank(world, occ, I(5, 3), 3, 4, 140, body.tail())[0] is False


def test_all_blocked_fallback_prefers_a_foreign_head_over_own_body_over_kelp():
    steps = [(BLOCKED, g.N, -1), (BLOCKED, g.E, 7), (BLOCKED, g.S, 9), (BLOCKED, g.W, -1)]
    assert fallback_direction(steps, g.N, head_tiles={9}) == g.S
    assert fallback_direction(steps, g.N, head_tiles=set()) == g.E
    assert fallback_direction(steps, g.N) == g.E


# --------------------------------------------------------------------------------------
# trophy.map, round 116: a portal step whose far side was out of view landed on an enemy.

def test_portal_step_to_an_unseen_tile_is_risky_not_safe():
    m = MapData(W, H)
    m.set_edge(5, 5, g.N, 2, 1)
    m.set_edge(5, 11, g.S, 2, 1)                       # partner far away: (5,11)'s south side
    m.dragons.append((0, [(5, 5), (5, 6), (5, 7)]))
    board = Board(m)
    world = WorldMap(W, H)
    ct = FakeController(board, 0)
    snap = observe(ct, make_game(board, 1), world)
    # see the far end too so the portal links (the fake window is the only writer of edges)
    world.set_edge(I(5, 11), g.S, EDGE_PORTAL, 1)
    assert world.dest(I(5, 5), g.N) >= 0 and world.dest(I(5, 5), g.N) not in snap.visible
    dragons, vac = reconstruct(snap)
    body = OwnBody(W, H, world.nbr)
    body.update(snap, dragons, [], 0)
    occ = build_occupancy(world, snap, dragons, vac, body.vacate_table(), 0)
    assert classify_step(world, occ, snap.head, g.N, 1)[0] == RISKY
    assert classify_step(world, occ, snap.head, g.E, 1)[0] == SAFE
    assert [s for s, _, _ in first_steps(world, occ, snap.head)] == [RISKY, SAFE, BLOCKED, SAFE]
