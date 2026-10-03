"""Pearl claims (issue #16, spec docs/specs/2026-10-02-pearl-claims.md): a tile in
pearls.claimed is no candidate for find_nearest_pearl, find_remembered_pearl and
routes.candidates while now <= its round; the in-pocket re-plan ignores it; the map
and paths are unchanged. conftest's autouse fixture empties pearls.claimed around
every test."""
import pytest

import intel
import pathfinding
import pearls
import routes
import safety
from policy import NORMAL
from trapboard import blank, carve, put_pearl, see_all, stamp_self, tiles

N, E, S, W = 0, 1, 2, 3
SOUTH_TAIL = [(5, 7), (5, 6), (5, 5)]      # head (5, 5) facing north (tail first)


@pytest.fixture(autouse=True)
def fresh_caches():
    pathfinding.clear_cache()
    safety.clear_cache()
    yield
    pathfinding.clear_cache()
    safety.clear_cache()


def body_at(m, xys_tail_first):
    b = tiles(m, xys_tail_first)
    stamp_self(m, b)
    return b


def big(now=10):
    """30x30 open board, all seen in round `now`, head (5, 5) facing north (len 3)."""
    m = see_all(blank(30, 30, now=now))
    return m, body_at(m, SOUTH_TAIL)


def near(m, now, body, head=(5, 5)):
    pathfinding.clear_cache()
    return pearls.find_nearest_pearl(m, m.idx(*head), now, body, pol=NORMAL)


def remembered(m, now, body):
    pathfinding.clear_cache()
    return pearls.find_remembered_pearl(m, m.idx(5, 5), now, body, pol=NORMAL)


def cands(m, now, body, **kw):
    pathfinding.clear_cache()
    return routes.candidates(m, m.idx(5, 5), now, body, pol=NORMAL, **kw)[1]


def test_pearls_claimed_is_the_dict_intel_writes():
    assert pearls.claimed is intel.claimed


# --- find_nearest_pearl ---

def test_near_skips_a_claimed_pearl_through_its_round_then_takes_it():
    m, body = big()
    a = put_pearl(m, 7, 5)                        # 2 east
    b = put_pearl(m, 5, 2)                        # 3 north
    assert near(m, 10, body)[0] == a
    pearls.claimed[a] = 11                        # heard in round 10: rounds 10 and 11
    assert near(m, 10, body)[0] == b
    assert near(m, 11, body)[0] == b
    assert near(m, 12, body)[0] == a              # the window is over


def test_near_with_every_pearl_claimed_is_none():
    m, body = big()
    a = put_pearl(m, 7, 5)
    pearls.claimed[a] = 10
    assert near(m, 10, body) is None


def test_near_path_still_crosses_a_claimed_pearl():
    """The map is unchanged: the walk to the next pearl eats the claimed one on the way."""
    m, body = big()
    a = put_pearl(m, 7, 5)                        # 2 east, claimed
    b = put_pearl(m, 9, 5)                        # 4 east, straight through a
    pearls.claimed[a] = 10
    assert near(m, 10, body) == (b, 4, [E, E, E, E])
    assert m.pearl[a]                             # still a pearl on the map


def test_a_claimed_candidate_is_never_vetoed():
    m, body = big()
    a = put_pearl(m, 7, 5)
    pearls.claimed[a] = 10
    near(m, 10, body)
    assert pearls.veto == {}


# --- find_remembered_pearl ---

def test_remembered_skips_a_claimed_pearl_through_its_round():
    m, body = big()
    i = put_pearl(m, 13, 5)                       # 8 east
    pearls.claimed[i] = 11
    assert remembered(m, 11, body) is None
    got = remembered(m, 12, body)
    assert got is not None and got[0] == i and got[1] == 8


def test_remembered_takes_the_next_pearl_past_a_claimed_one():
    m, body = big()
    claimed = put_pearl(m, 13, 5)                 # 8 east
    farther = put_pearl(m, 16, 5)                 # 11 east, path through the claimed one
    pearls.claimed[claimed] = 10
    got = remembered(m, 10, body)
    assert got is not None and got[0] == farther and got[1] == 11 and got[2] == [E] * 11


# --- routes ---

def test_candidates_skip_a_claimed_pearl_through_its_round():
    m, body = big()
    a, b, c = put_pearl(m, 5, 3), put_pearl(m, 7, 5), put_pearl(m, 8, 5)
    assert cands(m, 10, body) == [a, b, c]
    pearls.claimed[b] = 11
    assert cands(m, 10, body) == [a, c]
    assert cands(m, 11, body) == [a, c]
    assert cands(m, 12, body) == [a, b, c]


def test_candidates_claims_false_ignores_the_claims():
    m, body = big()
    a, b = put_pearl(m, 5, 3), put_pearl(m, 7, 5)
    pearls.claimed[b] = 10
    assert cands(m, 10, body, claims=False) == [a, b]


def test_a_claimed_pearl_does_not_use_up_a_candidate_slot(monkeypatch):
    import hyperparameters
    monkeypatch.setattr(hyperparameters, "ROUTE_CANDIDATES", 2)
    m, body = big()
    a, b, c = put_pearl(m, 5, 3), put_pearl(m, 7, 5), put_pearl(m, 8, 5)
    pearls.claimed[a] = 10
    assert cands(m, 10, body) == [b, c]


def pocket(pearl_xys, body):
    """Open rows 5-11 plus a 1-wide dead end north of (5,5): (5,4), (5,3), (5,2) (as test_routes)."""
    m = blank(12, 12)
    carve(m, [(x, y) for x in range(12) for y in range(5, 12)] + [(5, 4), (5, 3), (5, 2)])
    b = body_at(m, list(body))
    for xy in pearl_xys:
        put_pearl(m, *xy)
    return m, b


def test_in_pocket_replan_ignores_the_claims():
    m, body = pocket([(5, 2)], [(5, 6), (5, 5), (5, 4), (5, 3)])
    last = m.idx(5, 2)
    pearls.claimed[last] = 1
    pathfinding.clear_cache()
    assert routes.candidates(m, m.idx(5, 3), 1, body, pol=NORMAL)[1] == []
    pathfinding.clear_cache()
    r = routes.plan(m, m.idx(5, 3), 1, body, True, True, pol=NORMAL)     # tagged: claims don't count
    assert r is not None and r.targets == (last,) and r.kind == routes.POCKET


def test_plan_untagged_leaves_a_claimed_pearl_out_but_eats_it_on_the_way():
    m, body = pocket([(5, 4), (5, 3), (5, 2)], [(5, 6), (5, 5)])
    first = m.idx(5, 4)
    pearls.claimed[first] = 1
    r = routes.plan(m, m.idx(5, 5), 1, body, False, True, pol=NORMAL)
    assert r is not None and first not in r.targets
    assert r.pearls == 3 and r.first_dir == N     # the claimed pearl is passed over, and eaten
