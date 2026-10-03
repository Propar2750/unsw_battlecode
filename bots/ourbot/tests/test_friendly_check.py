"""safety.friendly_check: don't take an ally head's last free neighbour (Level 1).

Spec docs/specs/2026-10-02-friendly-check.md §1-2, tests §7. The ally head H
sits on (5, 5) unless a test says otherwise; we are team 0, the round is 5.
"""
import pytest

import enemy_length
import explorer
import fallback
import hyperparameters
import movement
import pathfinding
import pearls
import routes
import safety
from mapping import pack_occ
from policy import NORMAL, QUEEN
from trapboard import blank, carve, stamp_self, tiles

N, E, S, W = 0, 1, 2, 3
NOW = 5


@pytest.fixture(autouse=True)
def fresh_caches():
    pathfinding.clear_cache()
    safety.clear_cache()
    yield
    pathfinding.clear_cache()
    safety.clear_cache()


def board(w=16, h=16, now=NOW):
    """Open w x h board, every edge seen and open, seen this round; we are team 0, id 7."""
    m = blank(w, h, now=now)
    carve(m, [(x, y) for x in range(w) for y in range(h)])
    m.my_team = 0
    m.my_id = 7
    return m


def kelp(m, x, y, d):
    """Kelp on side d of (x, y)."""
    m.set_edge(m.idx(x, y), d, 2, -1)


def put(m, x, y, team=0, is_head=1, did=4, seen=NOW):
    """A dragon segment on (x, y) seen in round `seen`, as Map.update writes it: an
    enemy's is listed in m.enemy_view, an ally head in m.ally_heads."""
    i = m.idx(x, y)
    m.occ[i] = pack_occ(team, is_head, 0, did)
    m.last_seen[i] = seen
    if team != m.my_team:
        m.enemy_view.append(i)
    elif is_head:
        m.ally_heads.append(i)
    return i


def ours(m, xys):
    """Our body at the start of the turn, tail first: written to the self layer, returned as tiles."""
    body = tiles(m, xys)
    stamp_self(m, body)
    return body


def check(m, xy, body, now=NOW, pol=NORMAL):
    """friendly_check from a clean cache (tests edit the board between calls)."""
    safety.clear_cache()
    return safety.friendly_check(m, m.idx(*xy), now, body, pol=pol)


def cornered(m, did=4):
    """Ally head on (5, 5), its body on (5, 4), kelp on its east and west: (5, 6) is its last way out."""
    put(m, 5, 5, did=did)
    put(m, 5, 4, is_head=0, did=did)
    kelp(m, 5, 5, E)
    kelp(m, 5, 5, W)


SOUTH = [(5, 10), (5, 9), (5, 8), (5, 7)]        # our body straight south of (5, 6), head (5, 7)


# --- the rule ---

def test_taking_the_last_free_neighbour_boxes_the_ally_in():
    m = board()
    cornered(m)
    body = ours(m, SOUTH)
    assert check(m, (5, 6), body)


def test_a_second_free_neighbour_is_no_box():
    m = board()
    put(m, 5, 5)
    put(m, 5, 4, is_head=0)
    kelp(m, 5, 5, W)                                         # east (6, 5) stays free
    body = ours(m, SOUTH)
    assert not check(m, (5, 6), body)


def test_ally_already_boxed_in_before_the_move_is_not_flagged():
    m = board()
    cornered(m)
    body = ours(m, [(5, 7), (5, 6), (6, 6)])                 # (5, 6) is our body now: H has 0 free neighbours
    assert not check(m, (7, 6), body)                        # it stays ours after the move: not our doing
    assert not check(m, (6, 7), body)


def test_our_tail_leaving_the_allys_other_neighbour_keeps_a_way_out():
    m = board()
    put(m, 5, 5)
    put(m, 5, 4, is_head=0)
    kelp(m, 5, 5, W)
    body = ours(m, [(6, 5), (6, 6), (6, 7), (5, 7)])         # tail on (6, 5), H's east
    assert not check(m, (5, 6), body)                        # the tail moves off (6, 5): it is free after


def test_eating_on_the_move_keeps_the_tail_and_closes_the_ally_in():
    m = board()
    put(m, 5, 5)
    put(m, 5, 4, is_head=0)
    kelp(m, 5, 5, W)
    body = ours(m, [(6, 5), (6, 6), (6, 7), (5, 7)])
    m.pearl[m.idx(5, 6)] = 1                                 # we eat on (5, 6): the tail stays on (6, 5)
    assert check(m, (5, 6), body)


def test_before_is_the_turn_start_not_the_body_passed_in():
    # a sprint's last step: body_tiles is the simulated body after earlier steps, which
    # already stand on H's last free neighbour; at the turn start that tile was free
    m = board()
    cornered(m)
    ours(m, [(4, 8), (4, 7), (5, 7)])                        # real body at the turn start, head (5, 7)
    sim = tiles(m, [(4, 7), (5, 7), (5, 6)])                 # after step 1 (onto (5, 6)); step 2 goes east
    assert check(m, (6, 6), sim)


def test_another_dragon_seen_this_round_blocks_one_seen_earlier_does_not():
    m = board()
    put(m, 5, 5)
    put(m, 5, 4, is_head=0)
    kelp(m, 5, 5, W)
    put(m, 6, 5, team=1, is_head=0, did=9)                   # an enemy segment on H's east, seen now
    body = ours(m, SOUTH)
    assert check(m, (5, 6), body)
    m.last_seen[m.idx(6, 5)] = NOW - 1                       # seen last round: may have moved
    assert not check(m, (5, 6), body)


def test_ring_tile_blocks_a_normal_ally_but_not_our_queen():
    m = board()
    put(m, 5, 5)
    put(m, 5, 4, is_head=0)
    kelp(m, 5, 5, W)
    m.reserved = {m.idx(6, 5)}                               # H's east is on our queen's ring
    body = ours(m, SOUTH)
    assert check(m, (5, 6), body)                            # a normal ally refuses the ring
    m = board()
    put(m, 5, 5, did=0)                                      # H is our queen (id 0, our team)
    put(m, 5, 4, is_head=0, did=0)
    kelp(m, 5, 5, W)
    m.reserved = {m.idx(6, 5)}
    body = ours(m, SOUTH)
    assert not check(m, (5, 6), body)                        # she may use her own ring


def test_unseen_neighbour_counts_as_free():
    m = board()
    put(m, 5, 5)
    put(m, 5, 4, is_head=0)
    kelp(m, 5, 5, W)
    m.last_seen[m.idx(6, 5)] = NOW - 3                       # H's east not seen this round
    body = ours(m, SOUTH)
    assert not check(m, (5, 6), body)


def test_unlinked_portal_neighbour_counts_as_free():
    m = board()
    put(m, 5, 5)
    put(m, 5, 4, is_head=0)
    kelp(m, 5, 5, W)
    m.set_edge(m.idx(5, 5), E, 3, 11)                        # a portal whose exit we've never seen
    assert m.nbr[m.idx(5, 5) * 4 + E] == -2
    body = ours(m, SOUTH)
    assert not check(m, (5, 6), body)


def test_unbuilt_lazy_row_counts_as_blocked():
    m = board()
    cornered(m)
    m.nbr[m.idx(5, 5) * 4 + E] = -1                          # as an unbuilt row reads: blocked
    body = ours(m, SOUTH)
    assert check(m, (5, 6), body)


def test_several_allies_flagged_if_any_one_is_boxed_in():
    m = board()
    put(m, 9, 9, did=5)                                      # a free ally far away
    cornered(m)
    body = ours(m, SOUTH)
    assert check(m, (5, 6), body)


def test_queen_policy_and_switch_off_are_always_false(monkeypatch):
    m = board()
    cornered(m)
    body = ours(m, SOUTH)
    assert not check(m, (5, 6), body, pol=QUEEN)
    monkeypatch.setattr(hyperparameters, "FRIENDLY_CHECK", False)
    assert not check(m, (5, 6), body)


def test_boxing_in_an_enemy_is_never_flagged():
    m = board()
    put(m, 5, 5, team=1, did=9)                              # an enemy head where the ally was
    put(m, 5, 4, team=1, is_head=0, did=9)
    kelp(m, 5, 5, E)
    kelp(m, 5, 5, W)
    body = ours(m, SOUTH)
    assert m.ally_heads == []
    assert not check(m, (5, 6), body)
    m.ally_heads.append(m.idx(5, 5))                         # even listed by mistake: its team bit says enemy
    assert not check(m, (5, 6), body)


def test_unknown_tile_and_empty_body():
    m = board()
    cornered(m)
    ours(m, SOUTH)
    safety.clear_cache()
    assert not safety.friendly_check(m, -1, NOW, tiles(m, SOUTH), pol=NORMAL)
    assert check(m, (5, 6), [])                              # our body after the move is just (5, 6)


def test_unknown_body_tiles_are_ignored():
    m = board()
    cornered(m)
    ours(m, SOUTH)
    body = [-1] + tiles(m, SOUTH[1:])
    assert check(m, (5, 6), body)


def test_cache_holds_for_the_turn_and_resets_on_a_new_round():
    m = board()
    cornered(m)
    body = ours(m, SOUTH)
    safety.clear_cache()
    assert safety.friendly_check(m, m.idx(5, 6), NOW, body, pol=NORMAL)
    m.set_edge(m.idx(5, 5), E, 1, -1)                        # H's east opens up mid-turn
    assert safety.friendly_check(m, m.idx(5, 6), NOW, body, pol=NORMAL)    # same turn: cached
    m.last_seen = [NOW + 1] * m.n                            # next round, everything seen again
    assert not safety.friendly_check(m, m.idx(5, 6), NOW + 1, body, pol=NORMAL)
    safety.clear_cache()
    assert safety._friendly_cache == {} and safety._friendly_heads == []


def test_no_ally_in_view_never_touches_the_cache():
    m = board()
    body = ours(m, SOUTH)
    safety.clear_cache()
    assert not safety.friendly_check(m, m.idx(5, 6), NOW, body, pol=NORMAL)
    assert safety._friendly_m is None and safety._friendly_cache == {}


@pytest.mark.parametrize("debug", [False, True])
def test_debug_log_only_under_debug(monkeypatch, debug):
    import config
    monkeypatch.setattr(config, "DEBUG", debug)
    safety.friendly_log.clear()
    m = board()
    cornered(m)
    body = ours(m, SOUTH)
    assert check(m, (5, 6), body)
    assert safety.friendly_log == ([("FRIENDLY", NOW, m.idx(5, 6), "5,5")] if debug else [])
    safety.friendly_log.clear()


# --- callers: pearls and routes leave flagged first steps out of the search ---

def pearl(m, x, y):
    i = m.idx(x, y)
    m.pearl[i] = 1
    m.pearl_tiles.add(i)
    return i


def first_dir(got):
    return None if got is None else (got[0], got[2][0])


def test_pearl_search_takes_another_first_step(monkeypatch):
    m = board()
    cornered(m)
    body = ours(m, SOUTH)
    p = pearl(m, 4, 6)                                       # N then W, or W then N
    head = m.idx(5, 7)
    assert first_dir(pearls.find_nearest_pearl(m, head, NOW, body, pol=NORMAL)) == (p, W)
    monkeypatch.setattr(hyperparameters, "FRIENDLY_CHECK", False)
    pathfinding.clear_cache()
    safety.clear_cache()
    assert first_dir(pearls.find_nearest_pearl(m, head, NOW, body, pol=NORMAL)) == (p, N)


def test_pearl_search_takes_another_pearl_when_eating_next_to_us_boxes_the_ally_in(monkeypatch):
    m = board()
    cornered(m)
    body = ours(m, SOUTH)
    near = pearl(m, 5, 6)                                    # H's last way out, one step N of us
    other = pearl(m, 7, 7)                                   # 2 east
    head = m.idx(5, 7)
    got = pearls.find_nearest_pearl(m, head, NOW, body, pol=NORMAL)
    assert first_dir(got) == (other, E)
    monkeypatch.setattr(hyperparameters, "FRIENDLY_CHECK", False)
    pathfinding.clear_cache()
    safety.clear_cache()
    assert first_dir(pearls.find_nearest_pearl(m, head, NOW, body, pol=NORMAL)) == (near, N)


def test_queen_pearl_search_ignores_the_flag():
    m = board()
    cornered(m)
    body = ours(m, SOUTH)
    p = pearl(m, 4, 6)
    assert first_dir(pearls.find_nearest_pearl(m, m.idx(5, 7), NOW, body, pol=QUEEN)) == (p, N)


def test_remembered_pearl_search_takes_another_first_step(monkeypatch):
    m = board()
    cornered(m)
    body = ours(m, SOUTH)
    p = pearl(m, 11, 5)                                      # 8 steps: beyond PEARL_RADIUS
    head = m.idx(5, 7)
    assert first_dir(pearls.find_remembered_pearl(m, head, NOW, body, pol=NORMAL)) == (p, E)
    monkeypatch.setattr(hyperparameters, "FRIENDLY_CHECK", False)
    pathfinding.clear_cache()
    safety.clear_cache()
    assert first_dir(pearls.find_remembered_pearl(m, head, NOW, body, pol=NORMAL)) == (p, N)


def test_route_candidates_leave_the_flagged_first_step_out_unless_told_not_to():
    m = board()
    cornered(m)
    body = ours(m, SOUTH)
    p = pearl(m, 5, 6)
    head = m.idx(5, 7)
    s, cands = routes.candidates(m, head, NOW, body, pol=NORMAL)
    assert cands == [p] and s.dist[p] == 3 and s.first[p] != N   # round by (6, 7) or (4, 7)
    s, cands = routes.candidates(m, head, NOW, body, pol=NORMAL, friendly=False)
    assert cands == [p] and s.dist[p] == 1 and s.first[p] == N


def test_route_plan_ignores_the_flag_in_a_pocket_only():
    m = board()
    cornered(m)
    body = ours(m, SOUTH)
    pearl(m, 5, 6)
    head = m.idx(5, 7)
    r = routes.plan(m, head, NOW, body, False, False, pol=NORMAL)
    assert r is not None and r.first_dir != N and r.steps == 3
    pathfinding.clear_cache()
    safety.clear_cache()
    r = routes.plan(m, head, NOW, body, True, False, pol=NORMAL)     # tagged: the check does not matter
    assert r is not None and r.first_dir == N and r.steps == 1


# --- callers: the explorer rejects a flagged first step ---

def test_explore_rejects_a_flagged_direction(monkeypatch):
    m = board()
    cornered(m)
    body = ours(m, SOUTH)
    m.last_seen[m.idx(4, 5)] = -1                            # 3 steps: N, W, N (or W, N, N)
    m.last_seen[m.idx(8, 7)] = -1                            # 3 steps east
    head = m.idx(5, 7)
    pol = NORMAL._replace(explore_ally_penalty=0)            # the ally is closer to (4, 5): its penalty alone would pick E
    path = explorer.explore_dir(m, body, head, NOW, N, pol=pol)
    assert path is not None and path[0] == E                 # N (onto (5, 6)) boxes the ally in
    monkeypatch.setattr(hyperparameters, "FRIENDLY_CHECK", False)
    pathfinding.clear_cache()
    safety.clear_cache()
    assert explorer.explore_dir(m, body, head, NOW, N, pol=pol)[0] == N


def test_explore_gives_up_when_every_candidate_is_flagged():
    m = board()
    cornered(m)
    body = ours(m, SOUTH)
    m.last_seen[m.idx(5, 6)] = -1                            # the only candidate: H's last way out (unseen: still free)
    assert explorer.explore_dir(m, body, m.idx(5, 7), NOW, N, pol=NORMAL) is None   # the turn goes to the fallback


# --- callers: a sprint whose end boxes in an ally is cut shorter (movement._end_ok) ---

SOUTH5 = [(5, 11), (5, 10), (5, 9), (5, 8), (5, 7)]     # length 5: 2 free steps, head (5, 7)


def east_ally(m):
    """Ally head on (6, 5), its body on (6, 4), kelp east and west: (6, 6) is its last way out."""
    put(m, 6, 5)
    put(m, 6, 4, is_head=0)
    kelp(m, 6, 5, E)
    kelp(m, 6, 5, W)


def test_sprint_end_that_boxes_in_an_ally_is_cut_shorter():
    m = board()
    east_ally(m)
    body = ours(m, SOUTH5)
    head = m.idx(5, 7)
    assert movement.sprint_steps(m, body, head, [N, E], NOW, pol=NORMAL) == [N]      # (6, 6) is its last way out
    assert movement.sprint_steps(m, body, head, [N, E], NOW, pol=NORMAL, friendly=False) == [N, E]
    assert movement.sprint_steps(m, body, head, [N, E], NOW, pol=QUEEN) == [N, E]    # the queen never checks


def test_sprint_with_every_end_flagged_sends_nothing_here():
    m = board()
    cornered(m)
    body = ours(m, SOUTH5)
    assert movement.sprint_steps(m, body, m.idx(5, 7), [N], NOW, pol=NORMAL) == []   # sprint's one-step net decides


def test_end_ok_checks_the_body_from_before_the_last_step():
    m = board()
    east_ally(m)
    body = ours(m, SOUTH5)
    bodies = [tiles(m, SOUTH5[1:] + [(5, 6)]), tiles(m, SOUTH5[2:] + [(5, 6), (6, 6)])]
    assert movement._end_ok(m, body, bodies, 1, NOW, (), False, NORMAL)
    assert not movement._end_ok(m, body, bodies, 2, NOW, (), False, NORMAL)
    assert movement._end_ok(m, body, bodies, 2, NOW, (), False, NORMAL, (), False)


# --- callers: the fallback prefers an unflagged ROOM / UNKNOWN_NO_PATH step, survival first ---

def fb(m, body, avoid_heads=True, pol=NORMAL):
    safety.clear_cache()
    return fallback.fallback_dir(m, body, m.idx(5, 7), NOW, N, avoid_heads, pol=pol)


def test_fallback_prefers_an_unflagged_step(monkeypatch):
    m = board()
    cornered(m)
    body = ours(m, SOUTH)
    assert fb(m, body) == E                                  # N (first in order) boxes the ally in
    assert fb(m, body, avoid_heads=False) == E
    assert fb(m, body, pol=QUEEN) == N                       # the queen: today's answer
    monkeypatch.setattr(hyperparameters, "FRIENDLY_CHECK", False)
    assert fb(m, body) == N


def test_fallback_takes_the_flagged_step_when_it_is_the_only_legal_one():
    m = board()
    cornered(m)
    kelp(m, 5, 7, E)
    kelp(m, 5, 7, W)
    body = ours(m, SOUTH)
    assert fb(m, body) == N


def test_fallback_takes_a_flagged_room_step_over_unflagged_dead_ends():
    m = board()
    cornered(m)
    for x, sides in ((6, (N, E, S)), (4, (N, W, S))):        # (6, 7) and (4, 7): 1-tile dead ends
        for d in sides:
            kelp(m, x, 7, d)
    body = ours(m, SOUTH)
    assert safety.safe_check(m, body, [m.idx(6, 7)], NOW, eat=False, pol=NORMAL) == safety.NO_WAY_BACK
    assert fb(m, body) == N


def test_fallback_never_turns_a_room_step_into_a_split_because_of_the_flag():
    m = board()
    cornered(m)
    put(m, 7, 7, team=1, did=9)                              # enemy heads next to our E and W steps,
    put(m, 3, 7, team=1, did=10)                             # 2 long: they see us as longer
    enemy_length.enemies.table[9] = (NOW, True, 2)
    enemy_length.enemies.table[10] = (NOW, True, 2)
    body = ours(m, SOUTH)
    assert fb(m, body) == N                                  # unflagged E, W are both in reach: not SPLIT
