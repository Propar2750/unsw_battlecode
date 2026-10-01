from policy import NORMAL
from mapping import Map, pack_occ
from pathfinding import FOUND, TOO_COSTLY, UNREACHABLE, astar, astar_toward, bfs, can_enter, torus_dist

N, E, S, W = 0, 1, 2, 3


def make(w=10, h=10):
    m = Map(w, h)
    m.last_seen = [1] * m.n
    return m


def walk(m, start, dirs):
    idx = start
    for d in dirs:
        idx = m.nbr[idx * 4 + d]
    return idx


def set_body(m, tiles):
    """tiles head first."""
    L = len(tiles)
    for k, (x, y) in enumerate(tiles):
        m.self_seq[m.idx(x, y)] = L - 1 - k
    m.head_seq, m.my_length = L - 1, L


# --- can_enter ---

def test_own_tail_blocks_on_the_turn_it_leaves():
    m = make()
    set_body(m, [(5, 5), (5, 6), (5, 7)])
    tail = m.idx(5, 7)
    assert not can_enter(m, tail, 1, 1)       # engine: moving into own tail kills
    assert can_enter(m, tail, 2, 1)


def test_neck_blocks_first_step():
    m = make()
    set_body(m, [(5, 5), (5, 6), (5, 7)])
    assert not can_enter(m, m.idx(5, 6), 1, 1)
    assert not can_enter(m, m.idx(5, 6), 2, 1)
    assert can_enter(m, m.idx(5, 6), 3, 1)


def test_other_dragon_respects_max_age():
    m = make()
    i = m.idx(3, 3)
    m.occ[i] = pack_occ(1, 0, 0, 9)
    m.last_seen[i] = 5
    assert not can_enter(m, i, 1, 5)
    assert can_enter(m, i, 1, 7, max_age=1)
    assert not can_enter(m, i, 1, 7, max_age=2)


# --- bfs ---

def test_bfs_unknown_start_is_empty():
    res = bfs(make(), -1, 1)
    assert res.found == -1 and res.dist == {-1: 0}


def test_bfs_wraps_around_board():
    m = make()
    res = bfs(m, m.idx(0, 5), 1)
    assert res.dist[m.idx(9, 5)] == 1
    assert res.path(m.idx(9, 5)) == [W]


def test_bfs_goal_stops_and_path_matches_first():
    m = make()
    target = m.idx(7, 3)
    res = bfs(m, m.idx(5, 5), 1, goal=lambda i, t: i == target)
    assert res.found == target and res.dist[target] == 4
    p = res.path(target)
    assert len(p) == 4 and p[0] == res.first[target]
    assert walk(m, m.idx(5, 5), p) == target


def test_bfs_goal_never_matches_start():
    m = make()
    res = bfs(m, m.idx(5, 5), 1, goal=lambda i, t: True)
    assert res.found != m.idx(5, 5) and res.dist[res.found] == 1


def test_bfs_max_dist():
    m = make()
    res = bfs(m, m.idx(5, 5), 1, max_dist=2)
    assert max(res.dist.values()) == 2
    assert len(res.dist) == 1 + 4 + 8


def test_bfs_kelp_and_unknown_portal_not_crossed():
    m = make()
    s = m.idx(5, 5)
    m.set_edge(s, E, 2, -1)                   # kelp
    m.set_edge(s, N, 3, 7)                    # portal, exit unknown
    res = bfs(m, s, 1, max_dist=1)
    assert not res.reached(m.idx(6, 5)) and not res.reached(m.idx(5, 4))
    assert res.reached(m.idx(4, 5)) and res.reached(m.idx(5, 6))


def test_bfs_goes_through_linked_portal():
    m = make(20, 20)
    a, b = m.idx(2, 2), m.idx(15, 15)
    m.set_edge(a, E, 3, 1)                    # portal on (2,2)'s east side
    m.set_edge(b, E, 3, 1)                    # partner on (15,15)'s east side
    res = bfs(m, a, 1)
    assert res.dist[m.idx(16, 15)] == 1       # east across A comes out east of B
    assert walk(m, a, res.path(m.idx(16, 15))) == m.idx(16, 15)


def test_bfs_body_tile_reached_later_by_longer_path():
    m = make()
    set_body(m, [(5, 5), (5, 6), (5, 7)])
    res = bfs(m, m.idx(5, 5), 1)
    assert res.dist[m.idx(5, 6)] == 3         # blocked at t=1, free by t=3


# --- astar ---

def test_astar_trivial_cases():
    m = make()
    assert astar(m, m.idx(1, 1), m.idx(1, 1), 1) == (FOUND, [])
    assert astar(m, -1, 3, 1) == (UNREACHABLE, None)
    assert astar(m, 3, -1, 1) == (UNREACHABLE, None)


def test_astar_found_gives_a_path():
    m = make()
    s, t = m.idx(2, 2), m.idx(5, 4)
    code, p = astar(m, s, t, 1)
    assert code == FOUND and len(p) == 5 and walk(m, s, p) == t


def test_astar_too_costly_when_max_nodes_too_small():
    m = make()
    s, t = m.idx(0, 0), m.idx(5, 5)
    assert astar(m, s, t, 1, max_nodes=3) == (TOO_COSTLY, None)
    code, p = astar(m, s, t, 1, max_nodes=-1)     # no limit
    assert code == FOUND and len(p) == 10


def test_astar_unreachable_beats_too_costly_when_the_open_set_empties_first():
    m = make()
    t = m.idx(5, 5)
    for d in range(4):
        m.set_edge(t, d, 2, -1)
    s = m.idx(0, 0)
    for d in range(4):
        m.set_edge(s, d, 2, -1)                   # start boxed in too: 1 node expanded
    assert astar(m, s, t, 1, max_nodes=5) == (UNREACHABLE, None)


def test_astar_max_age_minus_one_ignores_dragon_past_the_first_step():
    m = make()
    s, t = m.idx(5, 5), m.idx(5, 2)
    block = m.idx(5, 3)                            # two steps ahead: it will have moved
    m.occ[block] = pack_occ(1, 0, 0, 9)
    m.last_seen[block] = 1
    assert len(astar(m, s, t, 1)[1]) == 5         # round the dragon
    assert astar(m, s, t, 1, max_age=-1) == (FOUND, [N, N, N])


def test_astar_dragon_next_to_the_head_blocks_the_first_step():
    m = make()
    s, t = m.idx(5, 5), m.idx(5, 3)
    block = m.idx(5, 4)                            # right in front, seen this round
    m.occ[block] = pack_occ(1, 0, 0, 9)
    m.last_seen[block] = 1
    code, p = astar(m, s, t, 1, max_age=-1)
    assert code == FOUND and p[0] != N and len(p) == 4


def test_astar_matches_bfs_length_around_walls():
    m = make()
    s, t = m.idx(2, 5), m.idx(7, 5)
    for y in range(10):
        if y != 0:
            m.set_edge(m.idx(4, y), E, 2, -1)  # kelp wall with a gap at y=0
    code, p = astar(m, s, t, 1)
    assert code == FOUND and walk(m, s, p) == t
    assert len(p) == bfs(m, s, 1).dist[t]


def test_astar_uses_portal_shortcut():
    m = make(30, 30)
    s, t = m.idx(0, 0), m.idx(15, 15)
    m.set_edge(m.idx(1, 0), E, 3, 4)
    m.set_edge(m.idx(14, 15), E, 3, 4)        # east across lands on (15,15)
    code, p = astar(m, s, t, 1)
    assert code == FOUND and walk(m, s, p) == t
    assert len(p) == 2 == bfs(m, s, 1).dist[t]
    assert torus_dist(m, s, t) == 30          # the plain heuristic would overestimate


def test_astar_unreachable():
    m = make()
    t = m.idx(5, 5)
    for d in range(4):
        m.set_edge(t, d, 2, -1)
    assert astar(m, m.idx(0, 0), t, 1) == (UNREACHABLE, None)


def test_astar_respects_own_body():
    m = make()
    set_body(m, [(5, 5), (5, 6), (5, 7)])
    code, p = astar(m, m.idx(5, 5), m.idx(5, 6), 1)
    assert code == FOUND and len(p) == 3 and p[0] != S


def test_astar_agrees_with_bfs_on_random_boards():
    import random
    rng = random.Random(0)
    for board in range(40):
        m = make(12, 9)
        for _ in range(40):
            m.set_edge(rng.randrange(m.n), rng.randrange(4), 2, -1)
        portals = board % 2 == 1       # the heuristic ignores portals: shortest only without them
        for pid in range(3 if portals else 0):
            m.set_edge(rng.randrange(m.n), rng.randrange(4), 3, pid)
            m.set_edge(rng.randrange(m.n), rng.randrange(4), 3, pid)
        s = rng.randrange(m.n)
        res = bfs(m, s, 1)
        for t in rng.sample(range(m.n), 10):
            code, p = astar(m, s, t, 1)
            if t == s:
                assert (code, p) == (FOUND, [])
            elif res.reached(t):
                assert code == FOUND and walk(m, s, p) == t
                assert len(p) >= res.dist[t] if portals else len(p) == res.dist[t]
            else:
                assert (code, p) == (UNREACHABLE, None)


def test_astar_ties_go_to_the_deeper_node():
    m = make(32, 32)
    s, t = m.idx(0, 0), m.idx(16, 16)               # far corner on the torus
    code, p = astar(m, s, t, 1, max_nodes=33)       # path length 32, +1 for the start
    assert code == FOUND and len(p) == 32 and walk(m, s, p) == t


# --- per-turn cache ---

import pathfinding  # noqa: E402


def fresh_full(m, start, now):
    pathfinding.clear_cache()
    return bfs(m, start, now)


def test_cache_reuses_same_search_in_a_turn():
    m = make()
    a = bfs(m, m.idx(5, 5), 1)
    b = bfs(m, m.idx(5, 5), 1)
    assert a is b and a.complete()


def test_cache_resets_on_new_round_or_new_map():
    m = make()
    a = bfs(m, m.idx(5, 5), 1)
    assert bfs(m, m.idx(5, 5), 2) is not a
    assert bfs(make(), m.idx(5, 5), 2) is not a


def test_cache_separate_per_start_and_max_age():
    m = make()
    a = bfs(m, m.idx(5, 5), 1)
    assert bfs(m, m.idx(4, 4), 1) is not a
    assert bfs(m, m.idx(5, 5), 1, max_age=3) is not a
    assert bfs(m, m.idx(5, 5), 1) is a


def test_early_stop_then_resume_matches_fresh_full_search():
    m = make()
    set_body(m, [(5, 5), (5, 6), (5, 7)])
    m.set_edge(m.idx(6, 5), E, 2, -1)
    s = m.idx(5, 5)
    target = m.idx(6, 5)
    pathfinding.clear_cache()
    res = bfs(m, s, 1, goal=lambda i, t: i == target)
    assert res.found == target and not res.complete()
    res = bfs(m, s, 1)                                # carries on from the frontier
    full = fresh_full(m, s, 1)
    assert res is not full
    assert res.dist == full.dist and res.first == full.first and res.parent == full.parent


def test_goal_answered_from_already_reached_tiles_without_expanding(monkeypatch):
    m = make()
    s = m.idx(5, 5)
    bfs(m, s, 1, max_dist=3)
    calls = []
    monkeypatch.setattr(pathfinding, "can_enter", lambda *a: calls.append(a) or True)
    res = bfs(m, s, 1, goal=lambda i, t: i == m.idx(7, 5))
    assert res.found == m.idx(7, 5) and res.dist[res.found] == 2
    assert calls == []                                # no new tiles were searched


def test_goal_query_respects_max_dist_on_cached_tiles():
    m = make()
    s = m.idx(5, 5)
    bfs(m, s, 1)                                      # everything reached
    res = bfs(m, s, 1, goal=lambda i, t: i == m.idx(9, 9), max_dist=3)
    assert res.found == -1


def test_max_dist_then_deeper_query_extends():
    m = make()
    s = m.idx(5, 5)
    pathfinding.clear_cache()
    res = bfs(m, s, 1, max_dist=1)
    assert len(res.dist) == 5 and not res.complete()
    res = bfs(m, s, 1, max_dist=2)
    assert len(res.dist) == 13
    res = bfs(m, s, 1)
    assert res.dist == fresh_full(m, s, 1).dist


def test_found_is_per_query():
    m = make()
    s = m.idx(5, 5)
    res = bfs(m, s, 1, goal=lambda i, t: t == 2)
    assert res.found >= 0
    res = bfs(m, s, 1, goal=lambda i, t: False)
    assert res.found == -1


def test_find_nearest_pearl_uses_the_cache():
    from pearls import find_nearest_pearl
    from trapboard import put_pearl, see_all
    m = see_all(make())
    m.next_spawn = [-1] * m.n
    put_pearl(m, 8, 5)
    s = m.idx(5, 5)
    body = [m.idx(5, 7), m.idx(5, 6), s]
    pathfinding.clear_cache()
    assert find_nearest_pearl(m, s, 1, body, pol=NORMAL)[0] == m.idx(8, 5)
    search = bfs(m, s, 1, max_dist=0)
    assert search.reached(m.idx(8, 5))                # the pearl search's tiles are kept
    assert find_nearest_pearl(m, s, 1, body, pol=NORMAL)[0] == m.idx(8, 5)


def test_dist_to_uses_cached_value_without_searching(monkeypatch):
    m = make()
    s = m.idx(5, 5)
    pathfinding.clear_cache()
    search = bfs(m, s, 1, max_dist=3)
    calls = []
    monkeypatch.setattr(pathfinding, "can_enter", lambda *a: calls.append(a) or True)
    assert search.dist_to(m.idx(7, 4)) == 3
    assert calls == []


def test_dist_to_extends_only_as_far_as_needed():
    m = make()
    s = m.idx(5, 5)
    pathfinding.clear_cache()
    search = bfs(m, s, 1, max_dist=1)
    assert search.dist_to(m.idx(8, 5)) == 3
    assert not search.complete()                  # stopped once (8, 5) was reached
    assert search.dist == {i: d for i, d in fresh_full(m, s, 1).dist.items() if i in search.dist}


def test_dist_to_unreachable():
    m = make()
    t = m.idx(2, 2)
    for d in range(4):
        m.set_edge(t, d, 2, -1)
    pathfinding.clear_cache()
    search = bfs(m, m.idx(5, 5), 1, max_dist=0)
    assert search.dist_to(t) == -1 and search.complete()


# --- virtual bodies and known-only searches ---

from pathfinding import VirtualBody  # noqa: E402


def test_virtual_body_seg_and_known_prefix():
    vb = VirtualBody([7, -1, 3, 4, 5])            # tail first
    assert vb.length == 5
    assert vb.seg == {7: 4, 3: 2, 4: 1, 5: 0}
    assert vb.known_prefix == 3
    assert VirtualBody([1, 2, 3]).known_prefix == 3
    assert VirtualBody([1, 2, -1]).known_prefix == 0


def test_virtual_body_revisit_keeps_head_side_index():
    vb = VirtualBody([9, 8, 9])
    assert vb.seg[9] == 0


def test_can_enter_virtual_matches_self_layer():
    m = make()
    xs = [(5, 5), (5, 6), (5, 7), (6, 7)]         # head first
    set_body(m, xs)
    vb = VirtualBody([m.idx(x, y) for x, y in reversed(xs)])
    fresh = make()                                # no self layer at all
    for idx in range(m.n):
        for t in range(1, 6):
            assert can_enter(m, idx, t, 1) == can_enter(fresh, idx, t, 1, body=vb)


def test_virtual_body_ignores_real_self_layer():
    m = make()
    set_body(m, [(5, 5), (5, 6), (5, 7)])
    vb = VirtualBody([m.idx(0, 1), m.idx(0, 0)])
    assert can_enter(m, m.idx(5, 6), 1, 1, body=vb)
    assert not can_enter(m, m.idx(0, 1), 1, 1, body=vb)


def test_known_only_skips_unseen_edges():
    m = make()
    s = m.idx(5, 5)
    m.set_edge(s, N, 1, -1)                       # seen open
    res = bfs(m, s, 1, known_only=True)
    assert set(res.dist) == {s, m.idx(5, 4)}


def test_known_only_crosses_linked_portal():
    m = make(20, 20)
    a, b = m.idx(2, 2), m.idx(15, 15)
    m.set_edge(a, E, 3, 1)
    m.set_edge(b, E, 3, 1)
    res = bfs(m, a, 1, known_only=True)
    assert res.reached(m.idx(16, 15))


def test_virtual_and_known_only_searches_bypass_cache():
    m = make()
    s = m.idx(5, 5)
    pathfinding.clear_cache()
    real = bfs(m, s, 1)
    vb = VirtualBody([m.idx(5, 6), s])
    v = bfs(m, s, 1, body=vb)
    k = bfs(m, s, 1, known_only=True)
    assert v is not real and k is not real
    assert bfs(m, s, 1, body=vb) is not v
    assert bfs(m, s, 1) is real
    assert not v.reached(m.idx(5, 6)) or v.dist[m.idx(5, 6)] >= 2


def test_path_tiles():
    m = make()
    s = m.idx(5, 5)
    target = m.idx(7, 4)
    res = bfs(m, s, 1, goal=lambda i, t: i == target)
    tiles = res.path_tiles(target)
    assert len(tiles) == 3 and tiles[-1] == target and s not in tiles
    assert walk(m, s, res.path(target)) == target
    assert res.path_tiles(s) == []
    assert res.path_tiles(m.idx(0, 0) if not res.reached(m.idx(0, 0)) else -99) is None


# --- Search.run inlines can_enter: it must agree with the rule exactly ---

from collections import deque  # noqa: E402


def reference_search(m, start, now, max_age, body, known_only):
    """The old Search.run loop: a plain BFS that asks can_enter about every new tile.

    Returns (dist, parent, first, order, crosses), crosses being every (cur, nxt)
    step onto an already reached tile, in the order the loop meets them.
    """
    dist, parent, first = {start: 0}, {start: (-1, -1)}, {start: -1}
    order, crosses = [start], []
    q = deque([start])
    while q:
        cur = q.popleft()
        t = dist[cur] + 1
        for d in range(4):
            nxt = m.nbr[cur * 4 + d]
            if nxt < 0 or (known_only and m.edge[cur * 4 + d] == 0):
                continue
            if nxt in dist:
                crosses.append((cur, nxt))
                continue
            if not can_enter(m, nxt, t, now, max_age, body):
                continue
            dist[nxt] = t
            parent[nxt] = (cur, d)
            first[nxt] = d if first[cur] < 0 else first[cur]
            order.append(nxt)
            q.append(nxt)
    return dist, parent, first, order, crosses


def random_board(rng):
    """A small board with kelp, some seen edges, other dragons of mixed ages and our body."""
    m = Map(rng.randrange(5, 13), rng.randrange(5, 13))
    now = rng.randrange(3, 30)
    m.last_seen = [now] * m.n
    for _ in range(rng.randrange(m.n // 2)):
        m.set_edge(rng.randrange(m.n), rng.randrange(4), 2, -1)
    for _ in range(rng.randrange(m.n)):
        m.set_edge(rng.randrange(m.n), rng.randrange(4), 1, -1)
    for _ in range(rng.randrange(m.n // 4)):
        i = rng.randrange(m.n)
        m.occ[i] = pack_occ(rng.randrange(2), 0, 0, 5)
        m.last_seen[i] = now - rng.randrange(4)
    # our body: a random walk (it may cross itself, like a stale self layer can)
    tiles = [rng.randrange(m.n)]
    for _ in range(rng.randrange(1, 12)):
        tiles.append(m._geo_nbr[tiles[-1] * 4 + rng.randrange(4)])
    L = len(tiles)
    for k, idx in enumerate(tiles):                # head first
        m.self_seq[idx] = L - 1 - k + 3
    m.head_seq, m.my_length = L - 1 + 3, L - rng.randrange(2)
    return m, now, tiles


def test_search_matches_can_enter_on_random_boards():
    import random
    rng = random.Random(1)
    for _ in range(300):
        m, now, tiles = random_board(rng)
        start = tiles[0]
        vt = [rng.randrange(m.n) if rng.random() < 0.9 else -1
              for _ in range(rng.randrange(1, 10))]
        for body in (None, VirtualBody(vt)):
            s0 = start if body is None else (vt[-1] if vt[-1] >= 0 else start)
            for known_only in (False, True):
                max_age = rng.randrange(3)
                crosses = []
                s = pathfinding.Search(m, s0, now, max_age, body, known_only)
                s.run(cross=lambda a, b: crosses.append((a, b)) and False)
                dist, parent, first, order, ref_cross = reference_search(
                    m, s0, now, max_age, body, known_only)
                assert s.dist == dist and s.parent == parent
                assert s.first == first and s.order == order
                assert crosses == ref_cross


def test_bfs_without_max_dist_reaches_every_tile_of_a_big_board():
    # the safety check's ROOM_TILES limit must not leak into pathfinding
    m = make(15, 15)
    for idx in range(m.n):
        for d in range(4):
            m.set_edge(idx, d, 1, -1)
    assert m.n > 100
    assert len(bfs(m, 0, 1).dist) == m.n
    s = bfs(m, 7, 1, goal=lambda i, t: False, known_only=True)
    assert len(s.dist) == m.n


def test_unseen_skipped_set_only_when_known_only_leaves_out_an_unseen_edge():
    m = make()
    s = m.idx(5, 5)
    m.set_edge(s, N, 1, -1)                       # seen open; the other three unseen
    assert pathfinding.Search(m, s, 1, known_only=True).run().unseen_skipped
    assert not pathfinding.Search(m, s, 1).run().unseen_skipped
    for idx in range(m.n):
        for d in range(4):
            m.set_edge(idx, d, 1, -1)
    assert not pathfinding.Search(m, s, 1, known_only=True).run().unseen_skipped


def reference_virtual_body(tiles):
    """The old VirtualBody loops: (seg, known_prefix)."""
    L = len(tiles)
    seg = {}
    for i, idx in enumerate(tiles):
        if idx >= 0:
            seg[idx] = L - 1 - i
    kp = 0
    for idx in reversed(tiles):
        if idx < 0:
            break
        kp += 1
    return seg, kp


def test_virtual_body_matches_the_old_loops_on_random_bodies():
    import random
    rng = random.Random(4)
    for _ in range(2000):
        n = rng.randrange(0, 30)
        tiles = [-1 if rng.random() < 0.15 else rng.randrange(12) for _ in range(n)]
        for t in (tiles, tuple(tiles)):
            vb = VirtualBody(t)
            assert (vb.seg, vb.known_prefix) == reference_virtual_body(t)
            assert vb.length == n and vb.tiles is t


def test_avoid_first_only_blocks_the_first_step():
    from trapboard import blank, see_all
    m = see_all(blank(now=1))
    start = m.idx(5, 5)
    north = m.idx(5, 4)
    s = pathfinding.bfs(m, start, 1, avoid_first={north})
    assert s.dist[m.idx(6, 5)] == 1
    assert s.dist[north] == 3            # round by E, N, W
    assert s.first[m.idx(5, 2)] != 0
    assert pathfinding.bfs(m, start, 1, avoid_first={north}) is not s   # uncached


# --- astar_toward ---

def test_astar_toward_reaches_goal_on_open_board():
    m = make(20, 20)
    s, t = m.idx(2, 5), m.idx(10, 5)           # 8 east, 12 west
    assert astar_toward(m, s, t, 1, lambda i: i == t, 1000) == E
    assert astar_toward(m, -1, t, 1, lambda i: i == t, 1000) == -1
    assert astar_toward(m, s, -1, 1, lambda i: False, 1000) == -1


def test_astar_toward_tiny_cap_still_steps_closer():
    m = make(20, 20)
    s, t = m.idx(2, 2), m.idx(12, 9)
    for cap in (2, 3, 5):
        d = astar_toward(m, s, t, 1, lambda i: i == t, cap)
        assert d >= 0 and torus_dist(m, m.nbr[s * 4 + d], t) < torus_dist(m, s, t)
    assert astar_toward(m, s, t, 1, lambda i: i == t, 1) == -1      # only the start expanded


def test_astar_toward_respects_avoid_first():
    m = make(20, 20)
    s, t = m.idx(2, 5), m.idx(10, 5)           # 8 east, 12 west
    east = m.nbr[s * 4 + E]
    d = astar_toward(m, s, t, 1, lambda i: i == t, 1000, avoid_first={east})
    assert d in (N, S)


def test_astar_toward_walled_off_target_gives_partial_step():
    m = make(20, 20)
    t = m.idx(10, 5)
    for d in range(4):
        m.set_edge(t, d, 2, -1)
    s = m.idx(2, 5)
    assert astar_toward(m, s, t, 1, lambda i: i == t, 50) == E      # cap hit: closest so far
    assert astar_toward(m, s, t, 1, lambda i: i == t, 10 ** 6) == E  # open set empties: same


def test_astar_toward_boxed_in_start_is_minus_one():
    m = make()
    s, t = m.idx(0, 0), m.idx(5, 5)
    for d in range(4):
        m.set_edge(s, d, 2, -1)
    assert astar_toward(m, s, t, 1, lambda i: i == t, 100) == -1


# --- free_steps / tiles_to_dirs ----------------------------------------------

from pathfinding import free_steps, tiles_to_dirs  # noqa: E402


def test_free_steps_is_ceil_quarter_at_least_one():
    assert [free_steps(n) for n in (0, 1, 2, 3, 4, 5, 8, 9, 12, 13)] == [1, 1, 1, 1, 1, 2, 2, 3, 3, 4]


def test_tiles_to_dirs_follows_neighbours_and_wraps():
    m = make()
    start = m.idx(0, 0)
    tiles = [m.idx(9, 0), m.idx(9, 9), m.idx(0, 9)]           # W across the edge, then N, then E
    assert tiles_to_dirs(m, start, tiles) == [3, 0, 1]
    assert tiles_to_dirs(m, start, []) == []


def test_tiles_to_dirs_through_a_portal():
    m = make()
    m.set_edge(m.idx(2, 2), 1, 3, 7)                           # portal 7 on (2,2)'s east side
    m.set_edge(m.idx(6, 6), 1, 3, 7)                           # and on (6,6)'s east side
    assert tiles_to_dirs(m, m.idx(2, 2), [m.nbr[m.idx(2, 2) * 4 + 1]]) == [1]


def test_tiles_to_dirs_rejects_a_jump():
    m = make()
    assert tiles_to_dirs(m, m.idx(0, 0), [m.idx(2, 0)]) is None
