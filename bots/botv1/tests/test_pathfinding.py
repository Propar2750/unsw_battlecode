from mapping import Map, pack_occ
from pathfinding import astar, bfs, can_enter, torus_dist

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
    assert astar(m, m.idx(1, 1), m.idx(1, 1), 1) == []
    assert astar(m, -1, 3, 1) is None
    assert astar(m, 3, -1, 1) is None


def test_astar_matches_bfs_length_around_walls():
    m = make()
    s, t = m.idx(2, 5), m.idx(7, 5)
    for y in range(10):
        if y != 0:
            m.set_edge(m.idx(4, y), E, 2, -1)  # kelp wall with a gap at y=0
    p = astar(m, s, t, 1)
    assert walk(m, s, p) == t
    assert len(p) == bfs(m, s, 1).dist[t]


def test_astar_uses_portal_shortcut():
    m = make(30, 30)
    s, t = m.idx(0, 0), m.idx(15, 15)
    m.set_edge(m.idx(1, 0), E, 3, 4)
    m.set_edge(m.idx(14, 15), E, 3, 4)        # east across lands on (15,15)
    p = astar(m, s, t, 1)
    assert walk(m, s, p) == t
    assert len(p) == 2 == bfs(m, s, 1).dist[t]
    assert torus_dist(m, s, t) == 30          # the plain heuristic would overestimate


def test_astar_unreachable():
    m = make()
    t = m.idx(5, 5)
    for d in range(4):
        m.set_edge(t, d, 2, -1)
    assert astar(m, m.idx(0, 0), t, 1) is None


def test_astar_respects_own_body():
    m = make()
    set_body(m, [(5, 5), (5, 6), (5, 7)])
    p = astar(m, m.idx(5, 5), m.idx(5, 6), 1)
    assert len(p) == 3 and p[0] != S


def test_astar_agrees_with_bfs_on_random_boards():
    import random
    rng = random.Random(0)
    for _ in range(40):
        m = make(12, 9)
        for _ in range(40):
            m.set_edge(rng.randrange(m.n), rng.randrange(4), 2, -1)
        for pid in range(3):
            m.set_edge(rng.randrange(m.n), rng.randrange(4), 3, pid)
            m.set_edge(rng.randrange(m.n), rng.randrange(4), 3, pid)
        s = rng.randrange(m.n)
        res = bfs(m, s, 1)
        for t in rng.sample(range(m.n), 10):
            p = astar(m, s, t, 1)
            if t == s:
                assert p == []
            elif res.reached(t):
                assert p is not None and len(p) == res.dist[t] and walk(m, s, p) == t
            else:
                assert p is None
