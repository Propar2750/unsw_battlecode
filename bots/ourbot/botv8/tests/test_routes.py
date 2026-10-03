from policy import NORMAL
import pytest

import hyperparameters
import pathfinding
import routes
import safety
from trapboard import blank, carve, put_pearl, put_spawn, see_all, stamp_self, tiles

N, E, S, W = 0, 1, 2, 3
NORTH3 = [(5, 7), (5, 6), (5, 5)]          # length 3, head (5,5) facing N (tail first)


@pytest.fixture(autouse=True)
def fresh_caches():
    pathfinding.clear_cache()
    safety.clear_cache()
    yield
    pathfinding.clear_cache()
    safety.clear_cache()


def make():
    return see_all(blank(12, 12))


def body_at(m, xys_tail_first):
    b = tiles(m, xys_tail_first)
    stamp_self(m, b)
    return b


def pocket(pearls=((5, 4), (5, 3), (5, 2)), body=((5, 6), (5, 5))):
    """Open rows 5-11 plus a 1-wide dead end north of (5,5): (5,4), (5,3), (5,2)."""
    m = blank(12, 12)
    carve(m, [(x, y) for x in range(12) for y in range(5, 12)] + [(5, 4), (5, 3), (5, 2)])
    b = body_at(m, list(body))
    for xy in pearls:
        put_pearl(m, *xy)
    return m, b


# --- candidates and ranking ---

def test_candidates_in_bfs_order_up_to_the_cap(monkeypatch):
    m = make()
    body = body_at(m, NORTH3)
    for xy in [(5, 3), (7, 5), (8, 5)]:
        put_pearl(m, *xy)
    assert routes.candidates(m, m.idx(5, 5), 1, body, pol=NORMAL)[1] == tiles(m, [(5, 3), (7, 5), (8, 5)])
    monkeypatch.setattr(hyperparameters, "ROUTE_CANDIDATES", 2)
    pathfinding.clear_cache()
    assert routes.candidates(m, m.idx(5, 5), 1, body, pol=NORMAL)[1] == tiles(m, [(5, 3), (7, 5)])


def test_ranked_scores_pearls_per_estimated_step():
    m = make()
    body = body_at(m, NORTH3)
    for xy in [(5, 3), (7, 5), (8, 5)]:
        put_pearl(m, *xy)
    s, cands = routes.candidates(m, m.idx(5, 5), 1, body, pol=NORMAL)
    ranked = routes.ranked(m, s, cands)
    est, k, _, seq = ranked[0]
    assert seq == tuple(tiles(m, [(7, 5), (8, 5)])) and k == 2 and est == pytest.approx(2 / 3)
    assert len(ranked) == 3 + 6 + 6              # every ordering of 1, 2 and 3 of the 3


# --- the body walk ---

def test_walk_tail_stays_on_each_eat():
    m = make()
    body = body_at(m, NORTH3)
    put_pearl(m, 7, 5)
    put_pearl(m, 8, 5)
    s, _ = routes.candidates(m, m.idx(5, 5), 1, body, pol=NORMAL)
    k, steps, final, _ = routes.walk(m, s, tuple(tiles(m, [(7, 5), (8, 5)])), body, 1, {})
    assert (k, steps) == (2, 3)
    assert final == tiles(m, [(5, 6), (5, 5), (6, 5), (7, 5), (8, 5)])


def test_walk_counts_a_pearl_passed_over():
    m = make()
    body = body_at(m, NORTH3)
    put_pearl(m, 6, 5)
    put_pearl(m, 7, 5)
    s, _ = routes.candidates(m, m.idx(5, 5), 1, body, pol=NORMAL)
    k, steps, final, _ = routes.walk(m, s, (m.idx(7, 5),), body, 1, {})
    assert (k, steps) == (2, 2)
    assert final == tiles(m, NORTH3 + [(6, 5), (7, 5)])


@pytest.mark.parametrize("due, eaten", [(5, 2), (6, 1)])
def test_walk_eats_a_spawn_only_if_due_by_then(due, eaten):
    m = make()                                   # every tile last seen in round 1
    body = body_at(m, NORTH3)
    put_spawn(m, 6, 5, due)                      # passed over on step 1, in round 5
    put_pearl(m, 7, 5)
    s, _ = routes.candidates(m, m.idx(5, 5), 5, body, pol=NORMAL)
    assert routes.walk(m, s, (m.idx(7, 5),), body, 5, {})[0] == eaten


def test_walk_rejects_hitting_our_grown_body():
    m = make()
    body = body_at(m, [(5, 6), (5, 5)])          # length 2: the tail is right behind the head
    for xy in [(6, 5), (6, 6), (5, 6)]:
        put_pearl(m, *xy)
    s, _ = routes.candidates(m, m.idx(5, 5), 1, body, pol=NORMAL)
    # E, S, W round onto the old tail: two pearls on the way grow us, so the tail hasn't left
    assert s.path_tiles(m.idx(5, 6)) == tiles(m, [(6, 5), (6, 6), (5, 6)])
    assert routes.walk(m, s, (m.idx(5, 6),), body, 1, {}) is None


def test_walk_goes_round_our_body_when_the_direct_leg_hits_it():
    m = make()
    body = body_at(m, NORTH3)
    put_pearl(m, 6, 6)
    put_pearl(m, 4, 6)
    s, _ = routes.candidates(m, m.idx(5, 5), 1, body, pol=NORMAL)
    k, steps, final, _ = routes.walk(m, s, tuple(tiles(m, [(6, 6), (4, 6)])), body, 1, {})
    # the straight leg (6,6)->(5,6)->(4,6) crosses our old neck; round the south side is 4 steps
    assert (k, steps) == (2, 6) and final[-1] == m.idx(4, 6) and len(final) == 5


# --- plan: kinds and scores ---

def test_plan_bad_head_or_no_body_or_no_pearls():
    m, body = pocket()
    assert routes.plan(m, -1, 1, body, False, True, pol=NORMAL) is None
    assert routes.plan(m, m.idx(5, 5), 1, [], False, True, pol=NORMAL) is None
    m2, body2 = pocket(())
    assert routes.plan(m2, m2.idx(5, 5), 1, body2, False, True, pol=NORMAL) is None


def test_plan_takes_a_pocket_worth_three_pearls():
    m, body = pocket()
    r = routes.plan(m, m.idx(5, 5), 1, body, False, True, pol=NORMAL)
    assert (r.kind, r.pearls, r.steps, r.first_dir) == (routes.POCKET, 3, 3, N)
    assert r.score == pytest.approx(1 / 4)       # (3 - 2) / (3 + 1)
    assert r.final == tiles(m, [(5, 6), (5, 5), (5, 4), (5, 3), (5, 2)])


def test_plan_skips_a_pocket_of_two_unless_already_in_one():
    m, body = pocket(((5, 4), (5, 3)))
    assert routes.plan(m, m.idx(5, 5), 1, body, False, True, pol=NORMAL) is None
    r = routes.plan(m, m.idx(5, 5), 1, body, True, True, pol=NORMAL)
    assert (r.kind, r.pearls) == (routes.POCKET, 2)


def test_plan_in_a_pocket_takes_the_last_pearl():
    m, body = pocket(((5, 2),), ((5, 6), (5, 5), (5, 4), (5, 3)))
    r = routes.plan(m, m.idx(5, 3), 1, body, True, True, pol=NORMAL)
    assert (r.kind, r.pearls, r.steps) == (routes.POCKET, 1, 1)
    assert r.score == pytest.approx(-0.5)        # still beats splitting now


def test_plan_no_pocket_at_the_unit_limit():
    m, body = pocket()
    assert routes.plan(m, m.idx(5, 5), 1, body, False, False, pol=NORMAL) is None
    assert routes.escape_fails == 0


def test_plan_counts_a_pocket_lost_only_to_the_escape_check():
    m, body = pocket()
    for d in (E, S, W):                          # kelp round our old tail (5,6): the child has no first step
        m.set_edge(m.idx(5, 6), d, 2, -1)
    assert routes.plan(m, m.idx(5, 5), 1, body, False, True, pol=NORMAL) is None
    assert routes.escape_fails == 1


def test_plan_room_route_beats_a_poorer_pocket():
    m, body = pocket()
    put_pearl(m, 7, 5)
    put_pearl(m, 8, 5)
    r = routes.plan(m, m.idx(5, 5), 1, body, False, True, pol=NORMAL)
    # room 2/3 per step beats the pocket's (3-2)/(3+1); the pocket's orderings don't use up the checks
    assert (r.kind, r.pearls, r.first_dir) == (routes.ROOM, 2, E)
    assert routes.checks <= hyperparameters.ROUTE_CHECKS


def test_plan_pocket_orderings_do_not_crowd_out_a_farther_room_route():
    # final review #1: the room pair one tile further out ranks below many orderings of the pocket's pearls
    m, body = pocket()
    put_pearl(m, 8, 5)
    put_pearl(m, 9, 5)
    r = routes.plan(m, m.idx(5, 5), 1, body, False, True, pol=NORMAL)
    assert (r.kind, r.pearls, r.first_dir) == (routes.ROOM, 2, E)     # 2 in 4 steps: 0.5 beats the pocket's 0.25


def test_walk_does_not_search_round_our_body_when_the_pearl_is_out_of_reach(monkeypatch):
    # CPU fix A: a leg that ignores our body and still finds nothing can't do better round it
    m = make()
    body = body_at(m, NORTH3)
    put_pearl(m, 7, 5)
    put_pearl(m, 9, 9)
    for d in range(4):                           # (9,9) is walled in by kelp: no leg reaches it
        m.set_edge(m.idx(9, 9), d, 2, -1)
    s, _ = routes.candidates(m, m.idx(5, 5), 1, body, pol=NORMAL)
    real_leg, round_body = routes._leg, []

    def leg(m, a, b, now, legs, body_tiles=None, **kw):
        if body_tiles is not None:
            round_body.append(b)
        return real_leg(m, a, b, now, legs, body_tiles, **kw)

    monkeypatch.setattr(routes, "_leg", leg)
    assert routes.walk(m, s, tuple(tiles(m, [(7, 5), (9, 9)])), body, 1, {}) is None
    assert round_body == []


@pytest.mark.parametrize("cap, reachable", [(5, False), (40, True)])
def test_leg_search_stops_after_its_tile_cap(monkeypatch, cap, reachable):
    # CPU fix B: (7,5) -> (9,5) is 2 steps; its BFS reaches 7 tiles before (9,5)
    monkeypatch.setattr(hyperparameters, "ROUTE_LEG_MAX_TILES", cap)
    m = make()
    assert (routes._leg(m, m.idx(7, 5), m.idx(9, 5), 1, {}) is not None) == reachable


def test_route_carries_the_whole_path_and_its_pearls():
    m = make()
    body = body_at(m, NORTH3)
    put_pearl(m, 7, 5)
    put_pearl(m, 9, 5)
    r = routes.plan(m, m.idx(5, 5), 1, body, False, True, pol=NORMAL)
    assert r.targets == (m.idx(7, 5), m.idx(9, 5))
    assert len(r.path) == r.steps and r.path[0] == r.first_dir
    t = m.idx(5, 5)
    for d in r.path:
        t = m.nbr[t * 4 + d]
    assert t == m.idx(9, 5)                         # the walk ends on the last pearl


# --- portal probe avoid (spec 2026-10-03-portal-probe §5.2)
def _portal_pocket_world():
    """Head (5,5) facing N with a pearl row only through a portal on its north edge."""
    import portalprobe
    m = see_all(blank(12, 12)); m.my_team = 0
    b = body_at(m, [(5, 7), (5, 6), (5, 5)])
    h = m.idx(5, 5)
    m.set_edge(h, N, 3, 9); m.set_edge(m.idx(9, 9), S, 3, 9)
    return m, b, h, portalprobe


def test_plan_in_pocket_ignores_avoid_but_friendly_plan_skips_it():
    m, b, h, pp = _portal_pocket_world()
    ex = m.nbr[h * 4 + N]
    put_pearl(m, *m.xy(ex))
    pp.probe.avoid_dirs = {N}
    try:
        r = routes.plan(m, h, 1, b, True, True, pol=NORMAL)       # in a pocket: ignores avoid
        assert r is not None and r.first_dir == N
        pathfinding.clear_cache(); safety.clear_cache()
        r = routes.plan(m, h, 1, b, False, True, pol=NORMAL)      # friendly: skips the portal first step
        assert r is None or r.first_dir != N
    finally:
        pp.probe.avoid_dirs = set()
