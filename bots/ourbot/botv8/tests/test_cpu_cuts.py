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


def random_board(rng, w, h, now):
    """(m, head, body tail first) on a random but consistent board; caches cleared."""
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
    slots = rng.sample(range(m.n * 4), 6)
    for pid, slot in enumerate(slots, 1):
        m.set_edge(slot >> 2, slot & 3, 3, pid // 2 + 1)  # pids 1, 2, 2, 3, 3, 4: 2 and 3 link, 1 and 4 stay unlinked
    for idx in rng.sample(range(m.n), m.n // 6):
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
