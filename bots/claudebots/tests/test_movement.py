"""movement.py: the single owner of legality. Time convention under test: a tile holding
a segment with vacate_after == v is blocked at step t iff v >= t (t = 1 is this turn's move)."""
import pytest

from cb import geometry as g
from cb.dragons import UNKNOWN_VACATE, OwnBody, reconstruct
from cb.movement import (BLOCKED, RISKY, SAFE, Occupancy, build_occupancy, classify_step,
                         fallback_direction, first_steps, reachable_area, sprint_affordable,
                         trap_safe)
from cb.vision import Part, Snapshot
from cb.world import EDGE_KELP, EDGE_PORTAL, NBR_UNLINKED, WorldMap, pack_part

W = H = 12
EMPTY = Occupancy({}, set(), set())


def I(x, y):
    return g.idx_of(x, y, W)


def snap_with(parts, head=None, length=None, my_id=0, rnd=1, facing=g.E):
    """A Snapshot whose visible window is the real 7x7 around the head."""
    if head is None:
        head = next(p.idx for p in parts if p.is_mine and p.is_head)
    if length is None:
        length = sum(1 for p in parts if p.is_mine) or 3
    return Snapshot(rnd, my_id, "A", length, 1, 64, facing, head, parts,
                    g.window_indices(head, 3, W, H), [], W, H)


def straight_dragon(x0, y, n, did, mine, facing=g.E):
    """Head at (x0, y) facing east, body trailing west."""
    return [Part(g.idx_of((x0 - i) % W, y, W), did, mine, i == 0, facing) for i in range(n)]


def coiled_own_dragon():
    """Length 4 in a square: head (5,5) facing N, then (5,6), (4,6), tail (4,5) just west of the head."""
    return [Part(I(5, 5), 0, True, True, g.N), Part(I(5, 6), 0, True, False, g.N),
            Part(I(4, 6), 0, True, False, g.E), Part(I(4, 5), 0, True, False, g.S)]


def occupancy_for(world, snap, stale=0):
    """The occupancy the strategy would build on a fresh turn (no move history)."""
    dragons, vac = reconstruct(snap)
    body = OwnBody(world.w, world.h)
    body.update(snap, dragons, [], 0)
    return build_occupancy(world, snap, dragons, vac, body.vacate_table(), stale)


# --------------------------------------------------------------- classify_step

def test_kelp_is_blocked_with_no_destination():
    world = WorldMap(W, H)
    world.set_edge(I(5, 5), g.N, EDGE_KELP)
    assert classify_step(world, EMPTY, I(5, 5), g.N, 1) == (BLOCKED, -1)
    assert classify_step(world, EMPTY, I(5, 4), g.S, 1) == (BLOCKED, -1)    # same physical edge
    assert classify_step(world, EMPTY, I(5, 5), g.E, 1) == (SAFE, I(6, 5))


def test_unlinked_portal_is_blocked():
    world = WorldMap(W, H)
    world.set_edge(I(5, 5), g.E, EDGE_PORTAL, 9)
    assert world.dest(I(5, 5), g.E) == NBR_UNLINKED
    assert classify_step(world, EMPTY, I(5, 5), g.E, 1) == (BLOCKED, -1)
    assert classify_step(world, EMPTY, I(6, 5), g.W, 1) == (BLOCKED, -1)


def test_own_tail_blocked_this_turn_but_free_next_step():
    world = WorldMap(W, H)
    snap = snap_with(coiled_own_dragon(), facing=g.N)
    occ = occupancy_for(world, snap)
    tail = I(4, 5)
    assert occ.vacate[tail] == 1
    assert classify_step(world, occ, I(5, 5), g.W, 1) == (BLOCKED, tail)
    assert classify_step(world, occ, I(5, 5), g.W, 2) == (SAFE, tail)


def test_own_neck_blocked_until_it_vacates():
    world = WorldMap(W, H)
    occ = occupancy_for(world, snap_with(coiled_own_dragon(), facing=g.N))
    neck = I(5, 6)      # 3 segments from the tail (tail=1, (4,6)=2, neck=3)
    assert occ.vacate[neck] == 3
    for t in (1, 2, 3):
        assert classify_step(world, occ, I(5, 5), g.S, t) == (BLOCKED, neck)
    assert classify_step(world, occ, I(5, 5), g.S, 4) == (SAFE, neck)


def test_foreign_segment_k_from_tail_blocked_for_t_up_to_k():
    world = WorldMap(W, H)
    enemy = straight_dragon(5, 5, 4, did=7, mine=False)     # head (5,5), tail (2,5)
    mine = straight_dragon(5, 10, 3, did=0, mine=True)
    occ = occupancy_for(world, snap_with(enemy + mine))
    tail, seg2 = I(2, 5), I(3, 5)
    assert occ.vacate[tail] == 1 and occ.vacate[seg2] == 2
    assert classify_step(world, occ, I(2, 4), g.S, 1) == (BLOCKED, tail)
    assert classify_step(world, occ, I(2, 4), g.S, 2) == (SAFE, tail)
    assert classify_step(world, occ, I(3, 4), g.S, 1) == (BLOCKED, seg2)
    assert classify_step(world, occ, I(3, 4), g.S, 2) == (BLOCKED, seg2)
    assert classify_step(world, occ, I(3, 4), g.S, 3) == (SAFE, seg2)


def test_other_head_is_blocked_and_its_neighbours_are_risky():
    world = WorldMap(W, H)
    enemy = straight_dragon(5, 5, 3, did=7, mine=False)     # head (5,5)
    mine = straight_dragon(5, 10, 3, did=0, mine=True)
    occ = occupancy_for(world, snap_with(enemy + mine))
    head = I(5, 5)
    assert classify_step(world, occ, I(6, 5), g.W, 1) == (BLOCKED, head)
    assert classify_step(world, occ, I(5, 4), g.S, 1) == (BLOCKED, head)
    # free tiles the enemy head could step onto next
    assert classify_step(world, occ, I(7, 5), g.W, 1) == (RISKY, I(6, 5))
    assert classify_step(world, occ, I(5, 3), g.S, 1) == (RISKY, I(5, 4))
    assert classify_step(world, occ, I(5, 7), g.N, 1) == (RISKY, I(5, 6))
    # two tiles away is plain safe
    assert classify_step(world, occ, I(8, 5), g.W, 1) == (SAFE, I(7, 5))


def test_plain_free_tile_is_safe():
    world = WorldMap(W, H)
    occ = occupancy_for(world, snap_with(straight_dragon(5, 5, 3, did=0, mine=True)))
    assert classify_step(world, occ, I(9, 9), g.E, 1) == (SAFE, I(10, 9))
    assert classify_step(world, occ, I(5, 5), g.N, 1) == (SAFE, I(5, 4))


def test_wraps_across_the_map_border():
    world = WorldMap(W, H)
    assert classify_step(world, EMPTY, I(0, 5), g.W, 1) == (SAFE, I(11, 5))
    assert classify_step(world, EMPTY, I(11, 5), g.E, 1) == (SAFE, I(0, 5))
    assert classify_step(world, EMPTY, I(5, 0), g.N, 1) == (SAFE, I(5, 11))
    assert classify_step(world, EMPTY, I(5, 11), g.S, 1) == (SAFE, I(5, 0))
    # kelp on the wrap edge blocks from both sides
    world.set_edge(I(0, 5), g.W, EDGE_KELP)
    assert classify_step(world, EMPTY, I(0, 5), g.W, 1) == (BLOCKED, -1)
    assert classify_step(world, EMPTY, I(11, 5), g.E, 1) == (BLOCKED, -1)
    # a body across the border blocks too
    occ = Occupancy({I(5, 11): 2}, set(), set())
    assert classify_step(world, occ, I(5, 0), g.N, 1) == (BLOCKED, I(5, 11))
    assert classify_step(world, occ, I(5, 0), g.N, 3) == (SAFE, I(5, 11))


def test_first_steps_lists_all_four_in_direction_order():
    world = WorldMap(W, H)
    occ = occupancy_for(world, snap_with(coiled_own_dragon(), facing=g.N))
    steps = first_steps(world, occ, I(5, 5))
    assert [d for _, d, _ in steps] == list(g.DIRS)
    assert steps[g.N] == (SAFE, g.N, I(5, 4))
    assert steps[g.E] == (SAFE, g.E, I(6, 5))
    assert steps[g.S] == (BLOCKED, g.S, I(5, 6))
    assert steps[g.W] == (BLOCKED, g.W, I(4, 5))


# ------------------------------------------------------------ sprint_affordable

def test_sprint_affordable():
    assert sprint_affordable(2, 1)
    assert not sprint_affordable(2, 2)
    assert sprint_affordable(3, 2)
    assert not sprint_affordable(3, 3)
    assert sprint_affordable(5, 4) and not sprint_affordable(5, 5)
    assert not sprint_affordable(2, 0)
    assert not sprint_affordable(10, 0)
    assert not sprint_affordable(3, -1)


# ------------------------------------------------------- reachable_area / trap

def test_sealed_pocket_is_unsafe():
    world = WorldMap(W, H)
    pocket = I(6, 5)
    for d in (g.N, g.E, g.S):
        world.set_edge(pocket, d, EDGE_KELP)
    snap = snap_with(straight_dragon(5, 5, 3, did=0, mine=True))   # head (5,5) is the pocket's only door
    occ = occupancy_for(world, snap)
    tail = I(3, 5)
    assert reachable_area(world, occ, pocket, 1, 7, 140, tail) == (1, False)
    assert trap_safe(world, occ, pocket, 3, 4, 140, tail) == (False, 1)


def test_corridor_that_opens_when_own_tail_vacates_is_safe():
    world = WorldMap(W, H)
    # a sealed 2x2 box: (5,5) (6,5) / (5,6) (6,6)
    for idx, d in ((I(5, 5), g.N), (I(5, 5), g.W), (I(6, 5), g.N), (I(6, 5), g.E),
                   (I(5, 6), g.S), (I(5, 6), g.W), (I(6, 6), g.S), (I(6, 6), g.E)):
        world.set_edge(idx, d, EDGE_KELP)
    # we fill three of the four tiles: head (5,5) facing N, neck (5,6), tail (6,6)
    parts = [Part(I(5, 5), 0, True, True, g.N), Part(I(5, 6), 0, True, False, g.N),
             Part(I(6, 6), 0, True, False, g.W)]
    occ = occupancy_for(world, snap_with(parts, facing=g.N))
    dest, tail = I(6, 5), I(6, 6)
    assert occ.vacate == {I(5, 5): 3, I(5, 6): 2, tail: 1}
    # from dest at t=1 the tail is free at t=2, then the neck at t=3, then the old head tile
    assert reachable_area(world, occ, dest, 1, 7, 140, tail) == (4, True)
    assert trap_safe(world, occ, dest, 3, 4, 140, tail) == (True, 4)
    # without knowing our tail the same pocket looks fatal
    assert trap_safe(world, occ, dest, 3, 4, 140, None) == (False, 4)


def test_open_area_is_safe_and_counting_stops_at_need():
    world = WorldMap(W, H)
    assert reachable_area(world, EMPTY, I(5, 5), 1, 10, 1000) == (10, False)
    assert reachable_area(world, EMPTY, I(5, 5), 1, 1, 1000)[0] == 1
    assert trap_safe(world, EMPTY, I(5, 5), 3, 4, 140, None) == (True, 7)
    assert trap_safe(world, EMPTY, I(5, 5), 1, 0, 140, None)[0]        # need floors at 2


def test_flood_cap_is_respected():
    world = WorldMap(W, H)
    count, found = reachable_area(world, EMPTY, I(5, 5), 1, 10_000, 5)
    assert 1 < count <= 1 + 4 * 5
    assert not found
    _, found = reachable_area(world, EMPTY, I(5, 5), 1, 10_000, 5, want=I(5, 4))
    assert found


def test_reachable_area_start_counts_even_if_blocked():
    world = WorldMap(W, H)
    occ = Occupancy({I(5, 5): UNKNOWN_VACATE}, set(), set())
    count, found = reachable_area(world, occ, I(5, 5), 1, 3, 100, want=I(5, 5))
    assert count == 3 and found


# --------------------------------------------------------- fallback_direction

def steps_of(n, e, s, w):
    return [(n, g.N, 0), (e, g.E, 0), (s, g.S, 0), (w, g.W, 0)]


def test_fallback_keeps_facing_when_all_safe():
    assert fallback_direction(steps_of(SAFE, SAFE, SAFE, SAFE), g.E) == g.E
    assert fallback_direction(steps_of(SAFE, SAFE, SAFE, SAFE), g.N) == g.N


def test_fallback_prefers_safe_over_risky_over_blocked():
    assert fallback_direction(steps_of(RISKY, BLOCKED, SAFE, BLOCKED), g.E) == g.S
    assert fallback_direction(steps_of(RISKY, BLOCKED, BLOCKED, BLOCKED), g.E) == g.N
    assert fallback_direction(steps_of(BLOCKED, SAFE, RISKY, BLOCKED), g.N) == g.E


def test_fallback_reverses_only_when_everything_else_is_blocked():
    assert fallback_direction(steps_of(BLOCKED, BLOCKED, BLOCKED, SAFE), g.E) == g.W
    assert fallback_direction(steps_of(BLOCKED, BLOCKED, BLOCKED, RISKY), g.E) == g.W
    assert fallback_direction(steps_of(BLOCKED, BLOCKED, BLOCKED, BLOCKED), g.E) in g.DIRS


def test_fallback_takes_risky_sideways_over_safe_reverse():
    assert fallback_direction(steps_of(RISKY, BLOCKED, BLOCKED, SAFE), g.E) == g.N


# ------------------------------------------------------------ build_occupancy

def test_own_body_table_overrides_visible_reconstruction():
    world = WorldMap(W, H)
    snap = snap_with(straight_dragon(5, 5, 3, did=0, mine=True))
    dragons, vac = reconstruct(snap)
    tail = I(3, 5)
    vac[tail] = UNKNOWN_VACATE                    # pretend the window could not place the tail
    occ = build_occupancy(world, snap, dragons, vac, {I(5, 5): 3, I(4, 5): 2, tail: 1}, 0)
    assert occ.vacate[tail] == 1
    assert occ.blocked_at(tail, 1) and not occ.blocked_at(tail, 2)
    # own segments outside the window come only from the exact table
    far = I(11, 11)
    occ = build_occupancy(world, snap, dragons, vac, {far: 4}, 0)
    assert occ.blocked_at(far, 4) and not occ.blocked_at(far, 5)
    assert not occ.head_tiles and not occ.risky_tiles


def test_foreign_heads_become_head_tiles_and_neighbours_risky_except_through_kelp():
    world = WorldMap(W, H)
    enemy_head = I(8, 5)
    world.set_edge(enemy_head, g.N, EDGE_KELP)
    parts = straight_dragon(8, 5, 3, did=3, mine=False) + straight_dragon(5, 5, 3, did=0, mine=True)
    snap = snap_with(parts)
    dragons, vac = reconstruct(snap)
    occ = build_occupancy(world, snap, dragons, vac, {}, 0)
    assert occ.head_tiles == {enemy_head}
    assert {I(9, 5), I(8, 6), I(7, 5)} <= occ.risky_tiles
    assert I(8, 4) not in occ.risky_tiles
    assert I(5, 5) not in occ.head_tiles          # our own head is not a hazard
    assert occ.blocked_at(enemy_head, 1)


def test_remembered_occupancy_outside_window_blocks_briefly_and_stale_does_not():
    world = WorldMap(W, H)
    now = 10
    snap = snap_with(straight_dragon(5, 5, 3, did=0, mine=True), rnd=now)
    dragons, vac = reconstruct(snap)
    body = pack_part(False, False, g.E, 3)
    recent, edge, stale, inside = I(9, 5), I(5, 9), I(5, 1), I(6, 6)
    world.occ[recent], world.occ_seen[recent] = body, now - 1
    world.occ[edge], world.occ_seen[edge] = body, now - 3       # exactly stale_turns old
    world.occ[stale], world.occ_seen[stale] = body, now - 4     # one round too old
    world.occ[inside], world.occ_seen[inside] = body, now       # visible: the window decides, not memory
    occ = build_occupancy(world, snap, dragons, vac, {}, 3)
    assert occ.blocked_at(recent, 1) and occ.blocked_at(recent, 2) and not occ.blocked_at(recent, 3)
    assert occ.blocked_at(edge, 1)
    assert not occ.blocked_at(stale, 1)
    assert not occ.blocked_at(inside, 1)
    # memory is ignored entirely when stale_turns is 0
    occ0 = build_occupancy(world, snap, dragons, vac, {}, 0)
    assert not occ0.blocked_at(recent, 1)


def test_flood_stops_on_the_soft_budget_after_16_nodes():
    from cb.budget import Budget
    from cb.movement import flood
    world = WorldMap(W, H)
    start = I(0, 0)
    full = flood(world, EMPTY, start, 0, 10_000, 10_000)
    cut = flood(world, EMPTY, start, 0, 10_000, 10_000, budget=Budget(0, 10**15))
    fresh = flood(world, EMPTY, start, 0, 10_000, 10_000, budget=Budget(10**15, 10**15))
    assert full[0] == W * H and fresh == full
    assert 16 < cut[0] < full[0]            # 16 nodes expanded, their neighbours counted


# ------------------------------------------------- flood(report_open) and trap_rank

def test_flood_reports_open_only_when_the_cap_stopped_it_with_tiles_still_queued():
    from cb.budget import Budget
    from cb.movement import flood
    world = WorldMap(W, H)
    start = I(0, 0)
    assert flood(world, EMPTY, start, 0, 10_000, 30, report_open=True)[3] is True       # cap
    assert flood(world, EMPTY, start, 0, 10, 10_000, report_open=True)[3] is False      # need
    assert flood(world, EMPTY, start, 0, 10_000, 10_000, report_open=True)[3] is False  # ran dry
    cut = flood(world, EMPTY, start, 0, 10_000, 10_000, budget=Budget(0, 10**15), report_open=True)
    assert cut[3] is False                                                              # budget
    assert flood(world, EMPTY, start, 0, 10_000, 30) == flood(world, EMPTY, start, 0, 10_000, 30,
                                                            report_open=True)[:3]


def test_long_dragon_in_a_pearl_field_is_safe_once_the_flood_hits_its_cap():
    # help vs greedy: need (length + margin) above what a capped flood can count in a pearl
    # field made every step "trapped" for 73 turns
    from cb.movement import trap_rank
    world = WorldMap(W, H)
    for i in range(0, W * H, 2):
        world.pearl[i] = 1                     # every other tile has a pearl
    safe, slack, room, count = trap_rank(world, EMPTY, I(5, 5), 200, 4, 40, None)
    assert safe and room < 204 and slack == -1
    # the same flood that runs dry before the cap is a pocket: not safe
    small = WorldMap(W, H)
    for d in (g.N, g.E, g.S, g.W):
        small.set_edge(I(5, 5), d, EDGE_KELP)
    assert trap_rank(small, EMPTY, I(5, 5), 200, 4, 40, None)[0] is False


# ------------------------------------------------------------------ after_path

def test_after_path_judges_the_end_of_the_path_with_the_grown_body():
    from cb.movement import after_path
    world = WorldMap(W, H)
    # a kelp box x 7..9, y 4..6 whose only door is (7,5)'s west side; pearls fill it
    for x in range(7, 10):
        world.set_edge(I(x, 4), g.N, EDGE_KELP)
        world.set_edge(I(x, 6), g.S, EDGE_KELP)
    for y in range(4, 7):
        world.set_edge(I(9, y), g.E, EDGE_KELP)
        if y != 5:
            world.set_edge(I(7, y), g.W, EDGE_KELP)
    body = [I(4, 5), I(3, 5), I(2, 5)]          # head (4,5) facing east, length 3
    occ = Occupancy({I(4, 5): 3, I(3, 5): 2, I(2, 5): 1}, set(), set(), {I(4, 5): 3, I(3, 5): 2, I(2, 5): 1})
    path = [I(5, 5), I(6, 5), I(7, 5), I(8, 5)]
    # without pearls the box plus the corridor behind us is plenty for length 3
    assert after_path(world, occ, body, 3, path, 4, 140, 1)[0]
    for x in range(7, 10):
        for y in range(4, 7):
            world.pearl[I(x, y)] = 1
    safe, slack, room, count = after_path(world, occ, body, 3, path, 4, 140, 1)
    # eating (7,5) and (8,5) makes us 5 long: the body [8,5 7,5 6,5 5,5 4,5] plugs the door
    assert not safe and slack == -1 and count == 8 and room == 1


def test_after_path_with_an_empty_path_judges_where_we_stand_and_unknown_tail():
    from cb.movement import after_path
    world = WorldMap(W, H)
    body = [I(4, 5), I(3, 5), I(2, 5)]
    occ = Occupancy({I(4, 5): 3, I(3, 5): 2, I(2, 5): 1}, set(), set(), {I(4, 5): 3, I(3, 5): 2, I(2, 5): 1})
    assert after_path(world, occ, body, 3, [], 4, 140, 1)[0]
    # a partial body (true length 9, 3 known): tail unknown, only room decides
    safe, slack, room, count = after_path(world, occ, body, 9, [I(5, 5)], 4, 140, 1)
    assert safe and slack == -1 and room >= 13


def test_after_path_ages_other_segments_and_forgets_risky_tiles():
    from cb.movement import after_path, flood
    world = WorldMap(W, H)
    for y in range(H):
        world.set_edge(I(0, y), g.W, EDGE_KELP)       # cut the wrap: x runs 0..11 as a strip
    wall = [I(6, y) for y in range(H)]
    body = [I(5, 5), I(4, 5)]
    own = {I(5, 5): 2, I(4, 5): 1}
    # an enemy wall on x = 6 that clears in 2 turns: from (5,4) right now it blocks at t = 1
    occ = Occupancy({**own, **{i: 2 for i in wall}}, set(), set(), dict(own))
    assert flood(world, occ, I(5, 4), 1, 10_000, 10_000)[0] == W * H   # reached later, in time
    now_count = after_path(world, occ, body, 2, [], 10_000, 10_000, 10_000)[3]
    later = after_path(world, occ, body, 2, [I(5, 4), I(5, 3)], 10_000, 10_000, 10_000)
    assert later[3] == W * H and now_count == W * H
    # an unknown vacate time never ages: the strip east of the wall stays out of reach
    occ = Occupancy({**own, **{i: UNKNOWN_VACATE for i in wall}}, set(), set(), dict(own))
    assert after_path(world, occ, body, 2, [I(5, 4), I(5, 3)], 10_000, 10_000, 10_000)[3] == 6 * H
    # risky tiles (a head's neighbours now) do not block at the end of a path
    occ = Occupancy(dict(own), set(), set(wall), dict(own))
    assert flood(world, occ, I(5, 4), 1, 10_000, 10_000)[0] == 6 * H
    assert after_path(world, occ, body, 2, [I(5, 4)], 10_000, 10_000, 10_000)[3] == W * H


def test_seen_only_flood_counts_unseen_tiles_but_does_not_expand_them():
    from cb.movement import flood
    world = WorldMap(W, H)
    for x in range(3, 8):                      # a seen strip y = 5, x 3..7
        world.last_seen[I(x, 5)] = 1
    loose = Occupancy({}, set(), set())
    strict = Occupancy({}, set(), set(), seen_only=True)
    assert flood(world, loose, I(5, 5), 1, 10_000, 10_000)[0] == W * H
    # the strip (5) plus its unseen neighbours: (2,5), (8,5) and the 10 above and below
    count, room, _ = flood(world, strict, I(5, 5), 1, 10_000, 10_000)
    assert count == 5 + 2 + 10 and room == count
    # an unseen start is still expanded: we stand on it
    assert flood(world, strict, I(0, 0), 1, 10_000, 10_000)[0] == 5
    # the pocket check stops early all the same once room reaches need
    assert flood(world, strict, I(5, 5), 1, 4, 10_000)[1] == 4
