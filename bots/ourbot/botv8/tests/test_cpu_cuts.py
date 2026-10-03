"""The exact CPU cuts never change an answer (spec docs/specs/2026-10-03-cpu-cuts.md).

Random boards: kelp, unseen edges, linked and unlinked portals, pearls seen
at various rounds, spawn timers, our body, enemy heads with known lengths,
ally heads, pearl claims and vetoes. Each skip must only happen where the
search it skips would have found nothing.
"""
import random

import pytest

import enemy_length
import intel
import pathfinding
import pearls
import routes
import safety
from mapping import Map, pack_occ
from policy import NORMAL, QUEEN
from trapboard import stamp_self

N, E, S, W = 0, 1, 2, 3


def random_board(rng, w, h, now, pearls_n=None, portals=True):
    """(m, head, body tail first) on a random but consistent board; caches cleared.

    pearls_n: how many seen pearls (default about n / 6); portals False: no portal edges."""
    m = Map(w, h)
    m.my_id, m.my_team = 5, 0
    for idx in range(m.n):
        m.last_seen[idx] = rng.choice([-1, now, now, now - 1, now - rng.randrange(1, 40)])
        m.next_spawn[idx] = rng.choice([-1, -1, 0, now + rng.randrange(-5, 10)])
    for idx in range(m.n):
        for d in (N, W):                                 # each physical edge once
            r = rng.random()
            if r < 0.15:
                m.set_edge(idx, d, 2, -1)
            elif r > 0.25:
                m.set_edge(idx, d, 1, -1)                # else: never seen (optimistic open)
    slots = rng.sample(range(m.n * 4), 6) if portals else []
    for pid, slot in enumerate(slots, 1):
        m.set_edge(slot >> 2, slot & 3, 3, pid // 2 + 1)  # pids 1, 2, 2, 3, 3, 4: 2 and 3 link, 1 and 4 stay unlinked
    for idx in rng.sample(range(m.n), m.n // 6 if pearls_n is None else pearls_n):
        if m.last_seen[idx] >= 0:
            m.pearl[idx] = 1
            m.pearl_tiles.add(idx)
    for idx in range(m.n):
        if m.next_spawn[idx] > 0:
            m.pearl_tiles.add(idx)
    # our body: a random self-avoiding walk, tail first
    L = rng.choice([2, 3, 3, 4, 6, 12, 30])
    cur = rng.randrange(m.n)
    body = [cur]
    for _ in range(L - 1):
        opts = [m.geo(cur * 4 + d) for d in range(4) if m.geo(cur * 4 + d) not in body]
        if not opts:
            break
        cur = rng.choice(opts)
        body.append(cur)
    head = body[-1]                                      # the walk went from the tail to the head
    stamp_self(m, body)
    for t in body:
        m.pearl[t] = 0
    enemy_length.enemies.table.clear()
    m.enemy_view, m.ally_heads = [], []
    for k in range(rng.randrange(0, 4)):                 # enemy heads near us, seen now
        t = (head + rng.randrange(-3, 4) + w * rng.randrange(-3, 4)) % m.n
        if t in body or m.occ[t]:
            continue
        did = 20 + k
        m.occ[t] = pack_occ(1, 1, rng.randrange(4), did)
        m.last_seen[t] = now
        m.enemy_view.append(t)
        enemy_length.enemies.table[did] = (now, rng.random() < 0.5, rng.randrange(2, 9))
    for k in range(rng.randrange(0, 3)):                 # ally heads near us, seen now
        t = (head + rng.randrange(-3, 4) + w * rng.randrange(-3, 4)) % m.n
        if t in body or m.occ[t]:
            continue
        m.occ[t] = pack_occ(0, 1, rng.randrange(4), 40 + k)
        m.last_seen[t] = now
        m.ally_heads.append(t)
    intel.claimed.clear()
    pearls.veto.clear()
    for t in rng.sample(sorted(m.pearl_tiles), min(3, len(m.pearl_tiles))):
        intel.claimed[t] = now + rng.randrange(-1, 2)
    for t in rng.sample(sorted(m.pearl_tiles), min(3, len(m.pearl_tiles))):
        pearls.veto[t] = now + rng.randrange(-1, 3)
    safety.clear_cache()
    pathfinding.clear_cache()
    return m, head, body


@pytest.fixture(autouse=True)
def _clean():
    yield
    intel.claimed.clear()
    pearls.veto.clear()
    enemy_length.enemies.table.clear()


@pytest.mark.parametrize("pol", [NORMAL, QUEEN])
def test_d2_no_pearl_means_find_nearest_pearl_finds_none(pol):
    rng = random.Random(11)
    seen = {True: 0, False: 0}
    for i in range(400):
        w, h = rng.choice([(9, 9), (14, 11), (20, 20)])
        now = rng.randrange(5, 400)
        m, head, body = random_board(rng, w, h, now)
        routes.plan(m, head, now, body, False, rng.random() < 0.5, pol=pol)
        seen[routes.no_pearl] += 1
        if routes.no_pearl:
            assert pearls.find_nearest_pearl(m, head, now, body, pol=pol) is None, i
    assert seen[True] > 20 and seen[False] > 20, seen   # both branches exercised


def test_d2_plan_sets_no_pearl_on_every_early_return():
    m = Map(9, 9)
    routes.no_pearl = False
    routes.plan(m, -1, 5, [1, 2], False, True, pol=NORMAL)       # no head
    assert routes.no_pearl
    routes.no_pearl = False
    routes.plan(m, 3, 5, [], False, True, pol=NORMAL)            # no body
    assert routes.no_pearl
    routes.no_pearl = False
    routes.plan(m, 3, 5, [1, 2, 3], False, True, pol=NORMAL)     # no pearl tiles
    assert routes.no_pearl


@pytest.mark.parametrize("pol", [NORMAL, QUEEN])
def test_d1_skip_only_when_the_search_finds_nothing(pol, monkeypatch):
    """find_remembered_pearl with its pre-check == without it: same answer, same veto writes."""
    rng = random.Random(23)
    skipped = ran = 0
    for i in range(500):
        w, h = rng.choice([(9, 9), (14, 11), (30, 30), (40, 12)])
        now = rng.randrange(5, 400)
        m, head, body = random_board(rng, w, h, now, pearls_n=rng.choice([0, 1, 2, 4, 8, None]),
                                     portals=rng.random() < 0.6)
        free = pathfinding.free_steps(len(body))
        skip = not pearls._remembered_in_reach(m, head, now, free)
        veto0 = dict(pearls.veto)
        got = pearls.find_remembered_pearl(m, head, now, body, pol=pol)
        veto1 = dict(pearls.veto)
        pearls.veto.clear()
        pearls.veto.update(veto0)
        safety.clear_cache()
        pathfinding.clear_cache()
        with monkeypatch.context() as mp:
            mp.setattr(pearls, "_remembered_in_reach", lambda *a: True)
            ref = pearls.find_remembered_pearl(m, head, now, body, pol=pol)
        assert got == ref, i
        assert pearls.veto == veto1, i
        if skip:
            skipped += 1
            assert ref is None, i
        else:
            ran += 1
    assert skipped > 30 and ran > 30, (skipped, ran)


def test_d1_prime_portal_shortcut_keeps_the_search():
    """A pearl 20 steps away by torus distance but 3 steps through a linked portal next to us is still found."""
    w, h = 40, 40
    m = Map(w, h)
    m.my_id, m.my_team = 5, 0
    now = 50
    m.last_seen = [now] * m.n
    m.next_spawn = [-1] * m.n
    for idx in range(m.n):
        for d in (N, W):
            m.set_edge(idx, d, 1, -1)
    head = m.idx(5, 5)
    body = [m.idx(5, 7), m.idx(5, 6), head]
    stamp_self(m, body)
    m.set_edge(m.idx(5, 4), N, 3, 7)                     # portal 7: north edge of (5, 4) ...
    m.set_edge(m.idx(25, 25), N, 3, 7)                   # ... linked to the north edge of (25, 25)
    target = m.idx(25, 19)                               # (5,5)->(5,4)->cross->(25,24)->...->(25,19): 7 steps
    m.pearl[target] = 1
    m.pearl_tiles.add(target)
    assert pathfinding.torus_dist(m, head, target) > 12
    assert pearls._remembered_in_reach(m, head, now, 1)
    got = pearls.find_remembered_pearl(m, head, now, body, pol=NORMAL)
    assert got is not None and got[0] == target


def test_d1_prime_far_pearls_without_portals_skip():
    w, h = 40, 40
    m = Map(w, h)
    now = 50
    m.last_seen = [now] * m.n
    head = m.idx(5, 5)
    far = m.idx(25, 25)
    m.pearl[far] = 1
    m.pearl_tiles.add(far)
    assert not pearls._remembered_in_reach(m, head, now, 1)
    near = m.idx(5, 13)                                  # 8 away: a candidate
    m.pearl[near] = 1
    m.pearl_tiles.add(near)
    assert pearls._remembered_in_reach(m, head, now, 1)


def _fresh(code, stdin=""):
    import os
    import subprocess
    import sys
    tests = os.path.dirname(os.path.abspath(__file__))
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    out = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {tests!r}); import conftest\n" + code],
                         input=stdin, capture_output=True, text=True, env=env, cwd=tests, timeout=60)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip().endswith("OK"), out.stdout


@pytest.mark.parametrize("did,planner", [(5, "normal_turn"), (0, "queen_turn")])
def test_g2_main_imports_with_gc_off_then_freezes_and_enables(did, planner):
    """spec cpu-cuts §G2: GC is off while main.py imports, on (startup frozen) once main() set up."""
    _fresh(f"""
import gc
import main
assert not gc.isenabled()
main.main()                                   # the init block, then ENDGAME: no turn played
assert gc.isenabled() and gc.get_freeze_count() > 0
assert "{planner}" in sys.modules
print("OK")
""", stdin=f"ID {did}\nTEAM A\nMAP 20 20\nLIMIT 10\nENDGAME\n")


@pytest.mark.parametrize("planner", ["normal_turn", "queen_turn"])
def test_g2_load_rest_leaves_gc_on_and_freezes_the_modules(planner):
    _fresh(f"""
import gc
import {planner} as p
n = gc.get_freeze_count()
p._load_rest()
assert gc.isenabled() and gc.get_freeze_count() > n and "pearls" in sys.modules
p._load_rest()                                # second call: nothing to do
assert gc.isenabled()
print("OK")
""")


def _open_board_with_pearls(n_pearls):
    m = Map(15, 15)
    m.my_id, m.my_team = 5, 0
    now = 10
    m.last_seen = [now] * m.n
    m.next_spawn = [-1] * m.n
    for idx in range(m.n):
        for d in (N, W):
            m.set_edge(idx, d, 1, -1)
    head = m.idx(7, 7)
    body = [m.idx(7, 9), m.idx(7, 8), head]
    stamp_self(m, body)
    ring = [m.idx(7 + dx, 7 + dy) for dy in range(-4, 1) for dx in range(-4, 5)
            if (dx, dy) != (0, 0) and abs(dx) + abs(dy) <= 5]
    for t in ring[:n_pearls]:
        m.pearl[t] = 1
        m.pearl_tiles.add(t)
    safety.clear_cache()
    pathfinding.clear_cache()
    return m, head, body, now


def test_e_find_nearest_pearl_judges_at_most_8_candidates(monkeypatch):
    m, head, body, now = _open_board_with_pearls(12)
    calls = []

    def fake(m_, body_, path, now_, eat=True, *, pol):
        calls.append(tuple(path))
        return safety.NO_WAY_BACK
    monkeypatch.setattr(safety, "safe_check", fake)
    assert pearls.find_nearest_pearl(m, head, now, body, pol=NORMAL) is None
    assert len(calls) == 8                                # 12 candidates, 8 judged
    assert len(pearls.veto) == 8                          # only judged ones vetoed


def test_e_unknown_fallback_still_uses_the_first_unknown_within_the_cap(monkeypatch):
    m, head, body, now = _open_board_with_pearls(12)
    calls = []

    def fake(m_, body_, path, now_, eat=True, *, pol):
        calls.append(len(path))
        if len(calls) <= 8:
            return safety.UNKNOWN_NO_PATH if len(calls) == 3 else safety.NO_WAY_BACK
        return safety.ROOM                                # the first-step check of the unknown one
    monkeypatch.setattr(safety, "safe_check", fake)
    got = pearls.find_nearest_pearl(m, head, now, body, pol=NORMAL)
    assert got is not None and len(calls) == 9 and calls[-1] == 1


def test_e_fewer_candidates_than_the_cap_are_all_judged(monkeypatch):
    m, head, body, now = _open_board_with_pearls(5)
    calls = []
    monkeypatch.setattr(safety, "safe_check", lambda *a, **k: calls.append(1) or safety.NO_WAY_BACK)
    assert pearls.find_nearest_pearl(m, head, now, body, pol=NORMAL) is None
    assert len(calls) == 5


def _reference_in_reach(m, head, now, free):
    """The plain form of the D1/D1' test: list every qualifying pearl, then decide."""
    import hyperparameters as hp
    lo = -(-(hp.PEARL_RADIUS + 1) // free) + now - hp.MEMORY_PEARL_BUDGET
    listed = [i for i in m.pearl_tiles if m.pearl[i] and m.last_seen[i] >= lo
              and pearls.veto.get(i, -1) < now and pearls.claimed.get(i, -1) < now]
    if not listed:
        return False
    R = hp.MEMORY_PEARL_RADIUS
    td = pathfinding.torus_dist
    if any(td(m, head, c >> 2) < R or td(m, head, m.geo(c)) < R
           for ends in m._portals.values() if len(ends) == 2 for c in ends):
        return True
    return any(td(m, head, i) <= R for i in listed)


def test_d1_single_pass_matches_the_plain_form():
    rng = random.Random(31)
    for i in range(500):
        w, h = rng.choice([(9, 9), (14, 11), (30, 30), (40, 12)])
        now = rng.randrange(5, 400)
        m, head, body = random_board(rng, w, h, now, pearls_n=rng.choice([0, 1, 2, 4, 8, None]),
                                     portals=rng.random() < 0.6)
        free = pathfinding.free_steps(len(body))
        assert pearls._remembered_in_reach(m, head, now, free) == _reference_in_reach(m, head, now, free), i
