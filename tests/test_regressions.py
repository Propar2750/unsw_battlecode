"""Regressions from real matches. Each test names the match it came from and fails on the
code as it was before the fix."""
from cb import geometry as g
from cb.budget import Budget
from cb.config import Config
from cb.dragons import UNKNOWN_VACATE, OwnBody, reconstruct
from cb.movement import (BLOCKED, RISKY, SAFE, blind_step, build_occupancy, classify_step,
                         fallback_direction, first_steps, flood, reachable_area, trap_rank, trap_safe)
from cb.strategy import Brain
from cb.vision import Part, Snapshot, observe
from cb.world import EDGE_PORTAL, WorldMap
from tests.conftest import ROOT
from tests.fakes import Board, FakeController, MapData, make_game, parse_map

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


# claudebot3 vs claudebot2 (arena, default, help): all 50 of our head-to-head deaths in 18
# games were two of our own dragons dying together: an all-blocked teammate took the
# "foreign head" in front of it, which was a teammate's. A teammate head now ranks last.

def test_all_blocked_fallback_never_prefers_a_teammate_head():
    import inspect
    import pytest
    if "team_heads" not in inspect.signature(fallback_direction).parameters:
        pytest.skip("this bot's fallback does not know teammate heads")
    steps = [(BLOCKED, g.N, -1), (BLOCKED, g.E, 7), (BLOCKED, g.S, 9), (BLOCKED, g.W, 11)]
    # 9 a teammate head, 11 an enemy head: the enemy head, then the body segment, then kelp
    assert fallback_direction(steps, g.S, head_tiles={9, 11}, team_heads={9}) == g.W
    assert fallback_direction(steps, g.S, head_tiles={9}, team_heads={9}) == g.E
    only = [(BLOCKED, g.N, -1), (BLOCKED, g.E, 9), (BLOCKED, g.S, -1), (BLOCKED, g.W, -1)]
    assert fallback_direction(only, g.E, head_tiles={9}, team_heads={9}) != g.E   # kelp beats a teammate
    # build_occupancy lists teammate heads apart from enemy heads
    m = MapData(12, 12)
    m.dragons.append((0, [(5, 5), (4, 5), (3, 5)]))
    m.dragons.append((0, [(7, 5), (8, 5), (9, 5)]))     # teammate, id 1
    m.dragons.append((1, [(5, 7), (4, 7), (3, 7)]))     # enemy, id 2
    world, snap, occ, body = occupancy_from_board(Board(m))
    assert occ.team_heads == {I(7, 5)} and occ.head_tiles == {I(7, 5), I(5, 7)}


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


# --------------------------------------------------------------------------------------
# queen_of_spades.map, round 117 (as team B, ids 1 and 3): "bot 3 died: lost a head-to-head",
# "bot 1 died: lost a head-to-head". Portal 1 joins the west edge of (4,3) to the west edge
# of (9,33). In round 116 bot 3 (head (8,32)) stepped S onto the pearl at (8,33). In round
# 117 bot 1 (head (4,3), facing W) still remembered that pearl (last seen round 112) and
# stepped W through the portal onto (8,33): the far side was outside its window, so the step
# was only RISKY, and the strategy took the RISKY target step although S was SAFE.

QOS = str(ROOT / "maps" / "queen_of_spades.map")
QW, QH = 25, 35


def QI(x, y):
    return g.idx_of(x, y, QW)


def queen_of_spades_round_117():
    """Board and bot 1's WorldMap as they were: the world knows both portal ends and the pearl."""
    m = parse_map(QOS)
    board = Board(m)
    bot3 = [(8, 32), (7, 32), (6, 32), (6, 31), (7, 31), (8, 31), (9, 31), (9, 32), (9, 33),
            (3, 3), (3, 2), (4, 2), (4, 1), (4, 0)]                    # came through the portal itself
    board.dragons = {
        1: (1, [(4, 3), (5, 3), (6, 3), (6, 2), (7, 2), (7, 1)]),
        2: (0, [(7, 5), (8, 5), (8, 6), (7, 6)]),
        3: (1, bot3),
    }
    board.pearls.add((8, 33))
    world = WorldMap(QW, QH)
    # round 112: bot 1 had seen the far end of the portal and the pearl on (8,33)
    observe(FakeController(board, 3), make_game(board, 112), world)
    observe(FakeController(board, 1), make_game(board, 112), world)     # and the near end
    assert world.dest(QI(4, 3), g.W) == QI(8, 33) and world.pearl[QI(8, 33)]
    # round 116: bot 3 ate it
    board.dragons[3] = (1, [(8, 33)] + bot3)
    board.pearls.discard((8, 33))
    return board, world


def test_qos_117_blind_portal_step_onto_a_teammate_head_is_not_taken():
    board, world = queen_of_spades_round_117()
    ct = FakeController(board, 1)
    snap = observe(ct, make_game(board, 117), world)
    assert snap.head == QI(4, 3) and snap.facing == g.W and QI(8, 33) not in snap.visible
    brain = Brain(Config(), world)
    decision = brain.decide(snap, Budget(10**12, 10**12))
    steps = {d: (s, dest) for s, d, dest in decision.steps}
    assert steps[g.N] == (BLOCKED, QI(4, 2)) and steps[g.E] == (BLOCKED, QI(5, 3))     # bot 3's body, own body
    assert steps[g.S] == (SAFE, QI(4, 4))
    assert steps[g.W] == (RISKY, QI(8, 33))          # blind portal: at most RISKY, never SAFE
    assert decision.action.dirs == [g.S], (decision.reason, decision.target)


def test_qos_117_bot3_then_survives_its_own_turn():
    board, world = queen_of_spades_round_117()
    ct = FakeController(board, 3)
    snap = observe(ct, make_game(board, 117), world)
    decision = Brain(Config(), world).decide(snap, Budget(10**12, 10**12))
    status, _ = classify_step(world, brain_occ_of(world, snap), snap.head, decision.action.dirs[0], 1)
    assert status != BLOCKED


def brain_occ_of(world, snap):
    dragons, vac = reconstruct(snap)
    body = OwnBody(world.w, world.h, world.nbr)
    body.update(snap, dragons, [], 0)
    return build_occupancy(world, snap, dragons, vac, body.vacate_table(), 0)


def test_visible_head_on_the_far_side_of_a_portal_is_blocked():
    # 12x12: portal from (5,5)'s north edge to (5,8)'s south edge, so N from (5,5) lands on (5,8)
    m = MapData(W, H)
    m.set_edge(5, 5, g.N, 2, 7)
    m.set_edge(5, 8, g.S, 2, 7)
    m.dragons.append((0, [(5, 5), (5, 6), (5, 7)]))
    m.dragons.append((0, [(5, 8), (4, 8), (3, 8)]))        # teammate's head on the far side, in view
    m.dragons.append((1, [(8, 8), (9, 8), (10, 8)]))      # enemy head at the window's corner
    board = Board(m)
    world, snap, occ, body = occupancy_from_board(board)
    far = world.dest(I(5, 5), g.N)
    assert far == I(5, 8) and far in snap.visible
    assert classify_step(world, occ, snap.head, g.N, 1) == (BLOCKED, far)
    assert not blind_step(world, occ, snap.head, g.N)
    # the enemy's head at (8,8) is in view: (8,7) is a tile it may enter next, so RISKY
    assert I(8, 8) in snap.visible and I(8, 8) in occ.head_tiles
    assert classify_step(world, occ, I(7, 7), g.E, 1) == (RISKY, I(8, 7))


def test_higher_id_teammate_neighbours_are_risky_and_the_lower_id_yields():
    # we are id 0; teammate id 1 sits diagonally at (6,4): (6,5) and (5,4) are tiles it may enter
    m = MapData(W, H)
    m.dragons.append((0, [(5, 5), (4, 5), (3, 5)]))
    m.dragons.append((0, [(6, 4), (7, 4), (8, 4)]))
    board = Board(m)
    board.pearls.add((6, 5))
    world, snap, occ, body = occupancy_from_board(board)
    assert occ.risky_tiles >= {I(6, 5), I(5, 4)} and I(6, 4) in occ.head_tiles
    assert classify_step(world, occ, snap.head, g.E, 1) == (RISKY, I(6, 5))
    assert classify_step(world, occ, snap.head, g.N, 1) == (RISKY, I(5, 4))
    assert classify_step(world, occ, snap.head, g.S, 1) == (SAFE, I(5, 6))
    decision = Brain(Config(), world).decide(snap, Budget(10**12, 10**12))
    assert decision.action.dirs == [g.S], decision.reason          # not the pearl: the teammate may take it
    # the same layout seen from the teammate (id 1): our head (id 0) has already moved this
    # round, so its neighbours are not risky, and the pearl is simply taken
    ct = FakeController(board, 1)
    world1 = WorldMap(W, H)
    snap1 = observe(ct, make_game(board, 67), world1)
    occ1 = brain_occ_of(world1, snap1)
    assert I(5, 5) in occ1.head_tiles and not occ1.risky_tiles
    assert classify_step(world1, occ1, snap1.head, g.S, 1) == (SAFE, I(6, 5))
    assert Brain(Config(), world1).decide(snap1, Budget(10**12, 10**12)).action.dirs == [g.S]


def test_fallback_never_reverses_while_a_risky_sideways_step_exists():
    steps = [(RISKY, g.N, 5), (BLOCKED, g.E, -1), (BLOCKED, g.S, 9), (SAFE, g.W, 7)]
    assert fallback_direction(steps, g.E) == g.N
    assert fallback_direction(steps, g.W) == g.W


# ======================================================================================
# claudebot2: self-trap ("hit itself") deaths from the refbot smoke tournament and the
# claudebot2 development runs. Each test replays the recorded match (tests/fixtures,
# tests/fakes.replay_fixture) up to the round where the wrong decision was made.

FIXTURES = ROOT / "tests" / "fixtures"


def replayed(name, cfg=None):
    from tests.fakes import replay_fixture
    brain, world, snap, decision = replay_fixture(FIXTURES / name, cfg)
    dragons, vac = reconstruct(snap)
    occ = build_occupancy(world, snap, dragons, vac, brain.body.vacate_table(),
                          brain.cfg.occupancy_stale_turns, brain.cfg.flood_seen_only)
    return brain, world, snap, decision, occ


def area_of(brain, world, snap, occ, d):
    """trap_rank of stepping d this turn, with the brain's own settings."""
    cfg = brain.cfg
    dest = world.nbr[snap.head * 4 + d]
    margin = cfg.trap_fill_margin + int(snap.length * cfg.trap_fill_ratio)
    own_tail = brain.body.tail() if brain.body.complete else None
    return trap_rank(world, occ, dest, snap.length, margin, cfg.trap_fill_cap, own_tail, cfg.trap_tail_slack)


# arena.map, claudebot1 (A) vs greedy, round 28 (died round 32, hit itself). The enemy
# body left the window westwards: its segment (1,1) faces W, so (0,1) holds the next
# one, but (0,1) was out of view and the flood took it for an open way round to our
# tail. We went W along the kelp-lined top row into a dead end.

def test_arena_greedy_r28_hidden_segment_blocks_the_way_west():
    brain, world, snap, decision, occ = replayed("arena_greedy_A_r28.json.gz")
    hidden = g.idx_of(0, 1, world.w)
    assert snap.round == 28 and hidden not in snap.visible
    assert occ.blocked_at(hidden, 1) and occ.vacate[hidden] == UNKNOWN_VACATE
    assert area_of(brain, world, snap, occ, g.W)[0] is False
    assert decision.action.dirs != [g.W]


# schooltime.map, hunter vs claudebot1 (B), round 180 (died round 181, hit itself).
# Every step was a pocket: N and S had one pearl-free tile each and nothing behind it,
# E had 23 reachable tiles, all pearls (room 0). The fallback ranked room first, went N
# and was walled in the next turn; 23 tiles are 23 turns alive.

def test_schooltime_hunter_r180_trapped_ranking_takes_the_most_tiles():
    brain, world, snap, decision, occ = replayed("schooltime_hunter_B_r180.json.gz")
    assert decision.reason == "all-trapped"
    tail, room, count = decision.areas[g.E]
    assert room == 0 and count > 20 and decision.areas[g.N][2] == 1
    assert decision.action.dirs == [g.E]


# schooltime.map, claudebot1 (A) vs hunter, round 72 (died round 90, hit itself). East
# was a kelp classroom carpeted with pearls whose far wall we had not seen. Every
# direction had the room we needed; east only "more" because the fill passed more
# pearls to get it. We went in, ate every step and filled the room with ourselves.

def test_schooltime_hunter_r72_does_not_walk_into_the_pearl_classroom():
    brain, world, snap, decision, occ = replayed("schooltime_hunter_A_r72.json.gz")
    assert snap.round == 72
    e_room, e_count = decision.areas[g.E][1:]
    assert decision.action.dirs != [g.E]
    d = decision.action.dirs[0]
    assert decision.areas[d][2] - decision.areas[d][1] < e_count - e_room   # fewer pearls


# default.map, claudebot2 dev build (A) vs claudebot1, round 296 (died round 312, hit
# itself). North led through a portal into a small kelp room we had never seen, full of
# pearls; the flood treated its unseen edges as open. With the flood stopping at tiles
# never seen, north is a pocket and we stay out.

def _no_mirror(**kw):
    """A Config without symmetry mirror fill (claudebot4+), for tests about unseen tiles."""
    if "mirror_fill" in Config._FIELDS:
        kw["mirror_fill"] = False
    return Config(**kw)


def test_default_r296_unseen_room_behind_a_portal_is_not_room():
    brain, world, snap, decision, occ = replayed("default_claudebot1_A_r296.json.gz", _no_mirror())
    assert snap.round == 296 and occ.seen_only
    assert area_of(brain, world, snap, occ, g.N)[0] is False
    # (claudebot3 splits here instead of moving: also not a step north)
    assert getattr(decision.action, "dirs", None) != [g.N]
    loose = _no_mirror(flood_seen_only=False)
    b2, w2, s2, d2, o2 = replayed("default_claudebot1_A_r296.json.gz", loose)
    assert area_of(b2, w2, s2, o2, g.N)[0] is True          # the old, optimistic verdict


# The same turn with symmetry mirror fill (claudebot4): by round 296 the dragon has
# inferred default.map's 180-degree symmetry, so the room north is no longer unseen: its
# kelp is known from the mirror image, correctly, and the flood measures it (24 pearl-free
# tiles, as many as a length-16 dragon needs) instead of stopping at its edge.

def test_default_r296_mirror_fill_knows_the_room_behind_the_portal():
    if "mirror_fill" not in Config._FIELDS:
        import pytest
        pytest.skip("no mirror fill before claudebot4")
    brain, world, snap, decision, occ = replayed("default_claudebot1_A_r296.json.gz")
    assert world.sym.resolved == g.SYM_ROT and world.sym.timing_confirmed
    truth = parse_map(str(ROOT / "maps" / "default.map"))
    wrong = [(i, d) for i in range(world.n) for d in g.DIRS
             if world.edge[i * 4 + d] and world.edge[i * 4 + d] != truth.edge_at(i % world.w, i // world.w, d)[0] + 1]
    assert wrong == []
    assert sum(world.mirrored) > 100
    safe, _, room, _ = area_of(brain, world, snap, occ, g.N)
    assert safe and room >= snap.length + brain.cfg.trap_fill_margin


# help.map, claudebot1 (A) vs greedy, round 100 (died round 150, hit itself). Length 95
# in a field where every tile holds a pearl: the capped flood (140 tiles) could never
# find length + margin pearl-free tiles, so every step was "trapped" for 47 turns and
# the fallback ate its way into its own coils. A flood that hits its cap with tiles
# still queued is open space, not a pocket.

def test_help_greedy_r100_long_dragon_in_open_pearl_field_is_not_trapped():
    brain, world, snap, decision, occ = replayed("help_greedy_A_r100.json.gz")
    # feat/c12-robust-path: with a strict cap (after_path_cap_strict_length) a giant no longer
    # takes a pearl target whose end is only "open" at the cap; it still has a safe step
    strict = 0 < getattr(brain.cfg, "after_path_cap_strict_length", 0) <= snap.length
    assert snap.length > 90 and decision.reason in (("target", "targets-trap") if strict else ("target",))
    d = decision.action.dirs[0]
    safe, slack, room, count = area_of(brain, world, snap, occ, d)
    assert safe and room < snap.length and count > brain.cfg.trap_fill_cap


# help.map round 0: dragon 10 (and 11, its mirror) spawns coiled round its head; every
# step is into its own body and it died at round 0 ("hit itself"). A split moves nothing.
# (cfg.emergency_split is off in claudebot2's shipped config, see config.py.)

def test_help_round_0_coiled_spawn_splits_instead_of_dying():
    from cb.actions import Split
    board = Board(parse_map(str(ROOT / "maps" / "help.map")))
    world = WorldMap(board.w, board.h)
    brain = Brain(Config(emergency_split=True), world)
    ct = FakeController(board, 10)
    snap = observe(ct, make_game(board, 0), world)
    assert snap.length == 9 and all(s == BLOCKED for s, _, _ in first_steps(world, brain_occ(brain, world, snap), snap.head))
    decision = brain.decide(snap, Budget(10**12, 10**12))
    assert decision.reason == "emergency-split" and isinstance(decision.action, Split)
    k = decision.action.count
    assert 2 <= k <= snap.length - 2
    freed = brain.body.segments[snap.length - k]          # the child's tail, free once it moves
    assert freed in [world.nbr[snap.head * 4 + d] for d in g.DIRS]
    # the parent's own-body tracking drops the child's segments next turn
    assert brain.last_split == k and brain.last_moves == []
    no_split = Brain(Config(emergency_split=False), WorldMap(board.w, board.h))
    snap0 = observe(ct, make_game(board, 0), no_split.world)
    assert no_split.decide(snap0, Budget(10**12, 10**12)).reason == "all-blocked"
