"""The CPU-cost rewrites (judge pricing) must not change a single decision.

The hot functions were rewritten for the judge's per-bytecode pricing: build_step_table
from list slices, bfs and flood with Occupancy.blocked_at and pearl_at inlined, and
score_targets with fewer operations per tile. This file keeps the previous, plainly
written versions as references and checks the rewrites against them on random worlds.
"""
import random

import pytest

from cb import geometry as g
from cb.config import Config
from cb.geometry import DIRS, build_step_table, manhattan, step
from cb.movement import Occupancy, flood, pearl_at
from cb.pathing import BfsResult, bfs
from cb.targets import score_targets
from cb.vision import Snapshot
from cb.targets import KIND_EXPLORE, KIND_PREDICTED, KIND_REMEMBERED, KIND_VISIBLE
from cb.world import EDGE_KELP, EDGE_PORTAL, SPAWN_NEVER, WorldMap


# ---------------------------------------------------------------- references (pre-rewrite)

def ref_bfs(world: WorldMap, occ: Occupancy, start: int, max_nodes: int, allowed_first=None,
        t0: int = 0) -> BfsResult:
    if max_nodes <= 0:
        return BfsResult(start, {start: t0}, {}, [], True)
    nbr = world.nbr
    now = occ.now
    blocked_at = occ.blocked_at
    dist = {start: t0}
    eaten = {start: pearl_at(world, start, now + t0 - 1) if t0 >= 1 else 0}
    first = {}
    order = []
    queue = []
    base = start * 4
    e0 = eaten[start]
    allowed = DIRS if allowed_first is None else tuple(allowed_first)
    for d in allowed:
        nxt = nbr[base + d]
        if nxt < 0 or nxt in dist or blocked_at(nxt, t0 + 1, e0):
            continue
        dist[nxt] = t0 + 1
        eaten[nxt] = e0 + pearl_at(world, nxt, now + t0)
        first[nxt] = d
        queue.append(nxt)
        order.append(nxt)
    qi = 0
    expanded = 0
    while qi < len(queue):
        if expanded >= max_nodes:
            return BfsResult(start, dist, first, order, True)
        cur = queue[qi]
        qi += 1
        expanded += 1
        t = dist[cur] + 1
        e = eaten[cur]
        f = first[cur]
        base = cur * 4
        for d in DIRS:
            nxt = nbr[base + d]
            if nxt < 0 or nxt in dist or blocked_at(nxt, t, e):
                continue
            dist[nxt] = t
            eaten[nxt] = e + pearl_at(world, nxt, now + t - 1)
            first[nxt] = f
            queue.append(nxt)
            order.append(nxt)
    return BfsResult(start, dist, first, order, False)


def ref_flood(world: WorldMap, occ: Occupancy, start: int, t0: int, need: int, cap: int,
          want: int | None = None) -> tuple[int, int, int]:
    nbr = world.nbr
    blocked_at = occ.blocked_at
    own = occ.own
    risky = occ.risky_tiles | occ.remembered if occ.remembered else occ.risky_tiles
    now = occ.now
    dist = {start: t0}
    e0 = pearl_at(world, start, now + t0 - 1) if t0 >= 1 else 0
    eaten = {start: e0}
    queue = [start]
    qi = 0
    count = 1
    room = 1 - e0
    want_slack = 0 if start == want else -1
    limit = max(need, 1)
    while qi < len(queue) and room < limit and qi < cap:
        cur = queue[qi]
        qi += 1
        t = dist[cur] + 1
        e = eaten[cur]
        base = cur * 4
        for d in DIRS:
            nxt = nbr[base + d]
            if nxt < 0 or nxt in dist or nxt in risky or blocked_at(nxt, t, e):
                continue
            dist[nxt] = t
            p = pearl_at(world, nxt, now + t - 1)
            eaten[nxt] = e + p
            queue.append(nxt)
            count += 1
            room += 1 - p
            if nxt == want:
                v = own.get(want)
                want_slack = max(want_slack, (t - (v + e) - 1) if v is not None else t)
            if room >= limit:
                break
    return count, room, want_slack


def ref_score_targets(world: WorldMap, snap, res, cfg: Config, enemy_heads: list[int],
                  first_status: dict[int, int]) -> list[tuple]:
    now = snap.round
    w, h = world.w, world.h
    visible = set(snap.visible)
    pearl, next_spawn, last_seen, spawns = world.pearl, world.next_spawn, world.last_seen, world.spawns
    v_vis, v_rem, v_pred, v_exp = (cfg.value_visible_pearl, cfg.value_remembered_pearl,
                                   cfg.value_predicted_spawn, cfg.value_explore)
    stale_after = cfg.explore_stale_rounds
    out = []
    dist_map, first_map = res.dist, res.first
    for idx in res.order:
        d = dist_map[idx]
        f = first_map[idx]
        value, kind, eff = 0.0, -1, d
        if pearl[idx]:
            if idx in visible:
                value, kind = v_vis, KIND_VISIBLE
            else:
                value, kind = v_rem, KIND_REMEMBERED
        else:
            ns = next_spawn[idx]
            if ns > 0 and spawns[idx] != SPAWN_NEVER:
                arrival = now + d - 1           # the round in which step d happens
                if ns <= arrival:
                    if idx in visible and ns <= now:
                        value = 0.0            # we are looking at it and it is empty
                    elif last_seen[idx] < ns:
                        value, kind = v_pred, KIND_PREDICTED
                else:
                    wait = ns - arrival
                    if wait <= 8:
                        value, kind, eff = v_pred, KIND_PREDICTED, d + wait
            if value == 0.0 and spawns[idx] != SPAWN_NEVER:
                seen = last_seen[idx]
                stale = 10_000 if seen < 0 else now - seen
                if stale >= stale_after:
                    value, kind = v_exp * min(1.0, stale / 60.0 + 0.3), KIND_EXPLORE
        if value <= 0.0:
            continue
        if kind != KIND_EXPLORE and enemy_heads:
            for eh in enemy_heads:
                if manhattan(eh, idx, w, h) <= d:
                    value *= cfg.contested_penalty
                    break
        status = first_status.get(f, 2)
        if status == 1:
            value *= cfg.head_on_penalty
        score = value / (eff + 1.0)
        if f == snap.facing:
            score += cfg.straight_bonus
        out.append((score, idx, kind, d, f))
    out.sort(key=lambda t: -t[0])
    return out


# ---------------------------------------------------------------- random worlds

def random_world(rng: random.Random, w: int, h: int, now: int) -> WorldMap:
    world = WorldMap(w, h)
    n = w * h
    for idx in range(n):
        r = rng.random()
        if r < 0.55:
            seen = rng.randint(max(0, now - 80), now)
            pin = rng.choice([-1, -1, 0, 3, 8, 20, 40])
            world.observe_tile(idx, seen, rng.random() < 0.12, pin, 0)
    for _ in range(n // 6):
        world.set_edge(rng.randrange(n), rng.randrange(4), EDGE_KELP)
    for pid in range(3):
        a, b = rng.randrange(n), rng.randrange(n)
        d = rng.choice([g.N, g.W])
        world.set_edge(a, d, EDGE_PORTAL, 100 + pid)
        if rng.random() < 0.7:
            world.set_edge(b, d, EDGE_PORTAL, 100 + pid)
    return world


def random_occupancy(rng: random.Random, world: WorldMap, now: int) -> Occupancy:
    n = world.n
    vacate = {rng.randrange(n): rng.choice([1, 2, 3, 5, 9, 1 << 20]) for _ in range(n // 8)}
    own = {idx: v for idx, v in vacate.items() if rng.random() < 0.4}
    heads = {rng.randrange(n) for _ in range(2)}
    risky = {rng.randrange(n) for _ in range(6)}
    remembered = {rng.randrange(n) for _ in range(4)}
    return Occupancy(vacate, heads, risky, own, now, remembered)


SEEDS = range(40)


@pytest.mark.parametrize("w,h", [(1, 1), (1, 7), (7, 1), (10, 10), (13, 9), (64, 64), (17, 64)])
def test_step_table_matches_step(w, h):
    assert build_step_table(w, h) == [step(i, d, w, h) for i in range(w * h) for d in DIRS]


@pytest.mark.parametrize("seed", SEEDS)
def test_bfs_matches_reference(seed):
    rng = random.Random(seed)
    w, h = rng.choice([(10, 10), (12, 17), (32, 32)])
    now = rng.randint(1, 300)
    world = random_world(rng, w, h, now)
    occ = random_occupancy(rng, world, now)
    for _ in range(4):
        start = rng.randrange(world.n)
        max_nodes = rng.choice([0, 1, 5, 60, 10_000])
        allowed = rng.choice([None, [g.N, g.E], [g.S], []])
        t0 = rng.choice([0, 0, 1, 3])
        a = bfs(world, occ, start, max_nodes, allowed_first=allowed, t0=t0)
        b = ref_bfs(world, occ, start, max_nodes, allowed_first=allowed, t0=t0)
        assert (a.dist, a.first, a.order, a.exhausted) == (b.dist, b.first, b.order, b.exhausted)
        assert list(a.dist.items()) == list(b.dist.items())


@pytest.mark.parametrize("seed", SEEDS)
def test_flood_matches_reference(seed):
    rng = random.Random(1000 + seed)
    w, h = rng.choice([(10, 10), (12, 17), (32, 32)])
    now = rng.randint(1, 300)
    world = random_world(rng, w, h, now)
    occ = random_occupancy(rng, world, now)
    for _ in range(6):
        start = rng.randrange(world.n)
        t0 = rng.choice([0, 1, 2])
        need = rng.choice([0, 2, 7, 30, 500])
        cap = rng.choice([1, 20, 140, 10_000])
        want = rng.choice([None, rng.randrange(world.n)] + list(occ.own)[:2])
        assert flood(world, occ, start, t0, need, cap, want) == ref_flood(world, occ, start, t0, need, cap, want)


@pytest.mark.parametrize("seed", SEEDS)
def test_score_targets_matches_reference(seed):
    rng = random.Random(2000 + seed)
    w, h = rng.choice([(10, 10), (12, 17), (32, 32)])
    now = rng.randint(30, 300)
    world = random_world(rng, w, h, now)
    occ = random_occupancy(rng, world, now)
    head = rng.randrange(world.n)
    snap = Snapshot(now, 0, "A", 5, 1, 64, rng.randrange(4), head, [], g.window_indices(head, 3, w, h), [], w, h)
    res = bfs(world, occ, head, rng.choice([30, 10_000]))
    cfg = Config()
    if seed % 3 == 0:
        cfg.value_predicted_spawn = 0.0      # exercises the predicted -> explore fall-through
    enemies = [rng.randrange(world.n) for _ in range(rng.randint(0, 2))]
    status = {d: rng.choice([1, 2]) for d in DIRS if rng.random() < 0.8}
    full = [(t.score, t.idx, t.kind, t.dist, t.first)
            for t in score_targets(world, snap, res, cfg, enemies, status)]
    ref = ref_score_targets(world, snap, res, cfg, enemies, status)
    assert full == ref
    for limit in (0, 1, 3):
        top = [(t.score, t.idx, t.kind, t.dist, t.first)
               for t in score_targets(world, snap, res, cfg, enemies, status, limit=limit)]
        assert top == ref[:limit]
