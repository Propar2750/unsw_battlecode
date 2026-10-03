"""explorer: the ally penalty, prefer fog no ally head in view is closer to (issue #16 phase 2).

Spec docs/specs/2026-10-02-explore-ally-penalty.md §1-4, tests §6. Board as in
test_explore: 21x21, every tile seen except the ones a test marks, our head
(8, 10) facing north with the body straight south; we are team 0, id 7, round 1.
"""
import pytest

import config
import explorer
import intel
import pathfinding
import safety
from mapping import pack_occ
from policy import NORMAL, QUEEN
from test_explore import HEAD, body_at, fake_safety, make, unseen

N, E, S, W = 0, 1, 2, 3
NOW = 1
PORTAL = 3
OFF = NORMAL._replace(explore_ally_penalty=0)


@pytest.fixture(autouse=True)
def fresh_caches():
    pathfinding.clear_cache()
    safety.clear_cache()
    yield
    pathfinding.clear_cache()
    safety.clear_cache()


def start(unknown=()):
    m = make()
    m.my_team = 0
    m.my_id = 7
    unseen(m, unknown)
    return m, body_at(m, [(8, 12), (8, 11), HEAD]), m.idx(*HEAD)


def ally(m, x, y, did=4, team=0):
    """A dragon head on (x, y) seen this round, listed as Map.update would: an ally's in
    m.ally_heads, an enemy's in m.enemy_view."""
    i = m.idx(x, y)
    m.occ[i] = pack_occ(team, 1, 0, did)
    m.last_seen[i] = NOW
    (m.ally_heads if team == m.my_team else m.enemy_view).append(i)
    return i


def first(m, body, head, heading=N, pol=NORMAL):
    """explore_dir's first direction, -1 for None, from clean caches."""
    pathfinding.clear_cache()
    safety.clear_cache()
    p = explorer.explore_dir(m, body, head, NOW, heading, pol=pol)
    return -1 if p is None else p[0]


def today(cands, heading):
    return sorted(cands, key=lambda c: (c[0], c[1] != heading))


# --- penalised vs unpenalised, by distance ---

@pytest.mark.parametrize("k", [1, 2])
def test_penalised_loses_to_unpenalised_up_to_3_farther(k):
    # A: (8, 7) north at 3, the ally on (8, 5) is 2 from it: 3 + 3 = 6. B: east at 3 + k, ally not closer
    m, body, head = start([(8, 7), (11 + k, 10)])
    assert first(m, body, head) == N                           # without the ally: A
    ally(m, 8, 5)
    assert first(m, body, head) == E


def test_exactly_3_farther_is_a_tie_broken_by_the_heading():
    m, body, head = start([(8, 7), (14, 10)])                   # A 3 + 3 = 6, B 6
    ally(m, 8, 5)
    assert first(m, body, head, heading=N) == N
    assert first(m, body, head, heading=E) == E


def test_penalised_beats_one_4_or_more_farther():
    m, body, head = start([(8, 7), (15, 10)])                   # A 3 + 3 = 6, B 7
    ally(m, 8, 5)
    assert first(m, body, head, heading=E) == N                # even with the heading on B's side


def test_unlinked_portal_target_is_the_portal_tile():
    # portal on (8, 7)'s north side counts 4; the ally on (8, 5) is 2 from (8, 7), we are 3: 7
    m, body, head = start([(13, 10)])                           # B east at 5
    m.set_edge(m.idx(8, 7), N, PORTAL, 7)
    assert first(m, body, head) == N
    ally(m, 8, 5)
    assert first(m, body, head) == E


# --- who counts ---

def test_a_tie_is_not_penalised():
    m, body, head = start([(8, 7), (12, 10)])                   # A 3, B 4
    ally(m, 8, 4)                                              # 3 from A, as we are
    assert first(m, body, head) == N


@pytest.mark.parametrize("did", [0, 1])
def test_our_queen_as_the_only_ally_head_gives_no_penalty(did, monkeypatch):
    m, body, head = start([(8, 7), (12, 10)])
    ally(m, 8, 5, did=did)
    monkeypatch.setattr(intel, "_cheb", lambda *a: pytest.fail("no distance with only the queen"))
    assert first(m, body, head) == N
    ally(m, 7, 5, did=2)                                       # a normal ally beside her does count
    monkeypatch.undo()
    assert first(m, body, head) == E


def test_an_enemy_head_closer_is_not_penalised():
    m, body, head = start([(8, 7), (12, 10)])
    ally(m, 8, 5, did=9, team=1)
    assert m.ally_heads == []
    assert first(m, body, head) == N


def test_several_allies_closer_add_the_penalty_once():
    # A: (8, 7) at 3, allies (8, 5) and (7, 6) both closer: 6 once (9 if twice). B: (15, 10) at 7
    m, body, head = start([(8, 7), (15, 10)])
    ally(m, 8, 5)
    ally(m, 7, 6)
    assert first(m, body, head) == N


def test_all_candidates_penalised_keep_todays_order():
    # A (8, 7) at 3, B (12, 10) at 4; (8, 5) is closer to A, (13, 9) closer to B
    m, body, head = start([(8, 7), (12, 10)])
    ally(m, 8, 5)
    ally(m, 13, 9)
    with_allies = explorer.explore_dir(m, body, head, NOW, E, pol=NORMAL)
    assert with_allies == explorer.explore_dir(m, body, head, NOW, E, pol=OFF)
    assert with_allies[0] == N


def test_crossing_from_our_head_tile_is_never_penalised():
    # the crossing E from the head counts 1; (8, 7) north counts 3; the ally right next to us
    m, body, head = start([(8, 7)])
    m.set_edge(head, E, PORTAL, 7)
    ally(m, 9, 9)
    assert first(m, body, head) == E
    # even an ally head listed on our own tile (impossible in a game) leaves it alone
    cands = [(1, E, head, E), (3, N, m.idx(8, 7), -1)]
    m.ally_heads[:] = [head]
    m.occ[head] = pack_occ(0, 1, 0, 4)
    explorer._sort(m, cands, head, NOW, N, pol=NORMAL)
    assert cands[0] == (1, E, head, E)


# --- the queen and a penalty of 0: today's order, byte for byte ---

def _many(m, head):
    """9 candidates: ties, every first step, a portal side, the head crossing, BFS order mixed."""
    i = m.idx
    return [(1, E, head, E), (3, N, i(8, 7), -1), (3, W, i(5, 10), -1), (4, N, i(8, 7), N),
            (4, E, i(12, 10), -1), (4, S, i(8, 14), -1), (3, E, i(11, 10), -1), (5, W, i(3, 10), -1),
            (2, N, i(9, 9), -1)]


@pytest.mark.parametrize("pol", [QUEEN, OFF])
def test_queen_and_penalty_0_sort_exactly_as_today(pol, monkeypatch):
    m, body, head = start()
    for xy in [(8, 5), (7, 6), (12, 9), (4, 10), (8, 15)]:      # allies closer to most targets
        ally(m, *xy)
    monkeypatch.setattr(intel, "_cheb", lambda *a: pytest.fail("no distance with penalty 0"))
    for heading in range(4):
        cands = _many(m, head)
        explorer._sort(m, cands, head, NOW, heading, pol=pol)
        assert cands == today(_many(m, head), heading)


def test_queen_explore_dir_is_unchanged_by_allies():
    m, body, head = start([(8, 7), (12, 10)])
    before = explorer.explore_dir(m, body, head, NOW, N, pol=QUEEN)
    ally(m, 8, 5)
    pathfinding.clear_cache()
    safety.clear_cache()
    assert explorer.explore_dir(m, body, head, NOW, N, pol=QUEEN) == before


def test_no_ally_head_sorts_as_today_without_distances(monkeypatch):
    m, body, head = start()
    monkeypatch.setattr(intel, "_cheb", lambda *a: pytest.fail("no distance without allies"))
    cands = _many(m, head)
    explorer._sort(m, cands, head, NOW, N, pol=NORMAL)
    assert cands == today(_many(m, head), N)


# --- only the order changes ---

def test_same_first_steps_rejected_either_way(monkeypatch):
    # A (8, 7) north at 3, B (12, 10) east at 4, C (4, 10) west at 4
    m, body, head = start([(8, 7), (12, 10), (4, 10)])
    calls = fake_safety(monkeypatch, bad=set(range(m.n)))      # every first step rejected
    assert first(m, body, head) == -1
    plain = list(calls)
    calls.clear()
    ally(m, 8, 5)                                              # penalises A: the order changes
    assert first(m, body, head) == -1                          # still None: the turn goes to the fallback
    assert calls != plain and sorted(calls) == sorted(plain)


def test_a_penalised_candidate_is_still_taken_when_the_others_are_rejected(monkeypatch):
    m, body, head = start([(8, 7), (12, 10)])
    ally(m, 8, 5)
    fake_safety(monkeypatch, bad={m.idx(9, 10)})               # B's first step east rejected
    assert first(m, body, head) == N


# --- DEBUG log (spec §5) ---

@pytest.mark.parametrize("debug", [False, True])
def test_debug_logs_when_the_penalty_changes_the_first_candidate(debug, monkeypatch):
    monkeypatch.setattr(config, "DEBUG", debug)
    explorer.ally_log.clear()
    m, body, head = start([(8, 7), (12, 10)])                   # A 3 + 3 = 6, B 4
    ally(m, 8, 5)
    assert first(m, body, head) == E
    assert explorer.ally_log == ([("EXPLORE ally", NOW, "8,7", "->", "12,10")] if debug else [])
    explorer.ally_log.clear()


def test_debug_no_log_when_the_first_candidate_is_unchanged(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    explorer.ally_log.clear()
    m, body, head = start([(8, 7), (12, 10)])
    ally(m, 13, 9)                                             # penalises B only: A stays first
    assert first(m, body, head) == N
    ally(m, 8, 4)                                              # a tie on A: still nothing
    assert first(m, body, head) == N
    assert explorer.ally_log == []
