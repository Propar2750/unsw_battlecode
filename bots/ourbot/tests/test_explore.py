from policy import NORMAL
import enemy_length
import explorer
import hyperparameters
import pathfinding
import pearls
import safety
from mapping import Map, pack_occ
from trapboard import put_spawn, see_all, stamp_self, tiles

N, E, S, W = 0, 1, 2, 3
KELP, PORTAL = 2, 3


def make(w=21, h=21):
    """Every edge seen open (so safety checks find room), every tile seen except those unseen() marks."""
    m = Map(w, h)
    m.next_spawn = [-1] * m.n
    m.last_seen = [0] * m.n
    return see_all(m)


def unseen(m, xys):
    for x, y in xys:
        m.last_seen[m.idx(x, y)] = -1


def explore_first(m, body, head, now, heading):
    """The first direction of explore_dir's path, or -1 for None, after
    checking the path: it starts with that direction, walks over m.nbr, and
    either ends on a tile never seen or its last step crosses an unlinked
    portal. Most tests here only care where it starts."""
    path = explorer.explore_dir(m, body, head, now, heading, pol=NORMAL)
    if path is None:
        return -1
    assert path
    t = head
    for i, d in enumerate(path):
        nxt = m.nbr[t * 4 + d]
        if nxt == -2:
            assert i == len(path) - 1                    # only the last step crosses into the unknown
            return path[0]
        t = nxt
    assert m.last_seen[t] == -1
    return path[0]


def body_at(m, xys_tail_first):
    b = tiles(m, xys_tail_first)
    stamp_self(m, b)
    return b


# 21x21, head (8, 10) facing north, body straight south.
HEAD = (8, 10)
BODY = [(8, 12), (8, 11), (8, 10)]


def start(unknown=(), body=BODY):
    m = make()
    unseen(m, unknown)
    return m, body_at(m, body), m.idx(*body[-1])


def fake_safety(monkeypatch, bad=(), code=safety.NO_WAY_BACK):
    """safe_check gives `code` for a one-step check onto a tile in bad, ROOM otherwise. Returns the calls."""
    calls = []

    def fake(m, body_tiles, path_tiles, now, eat=True, *, pol):
        calls.append(list(path_tiles))
        return code if path_tiles and path_tiles[-1] in bad else safety.ROOM

    monkeypatch.setattr(safety, "safe_check", fake)
    return calls


# --- choosing by walking distance ---

def test_nearest_unknown_by_walking_distance_wins():
    # (8, 8) is 2 away in a straight line but walled on its S, E and W sides:
    # the walk round to its north side is 6. (11, 10) is a 3-step walk east.
    m, body, head = start([(8, 8), (11, 10)])
    for d in (S, E, W):
        m.set_edge(m.idx(8, 8), d, KELP, -1)
    assert explore_first(m, body, head, 1, N) == E


def test_unlinked_portal_counts_one_more_than_its_tile():
    # portal tile (8, 7) is 3 away, so the portal counts as 4; the unknown (11, 10) is 3
    m, body, head = start([(11, 10)])
    m.set_edge(m.idx(8, 7), N, PORTAL, 7)
    assert explore_first(m, body, head, 1, N) == E
    # an unknown tile 5 away loses to the portal at 4
    m, body, head = start([(13, 10)])
    m.set_edge(m.idx(8, 7), N, PORTAL, 7)
    assert explore_first(m, body, head, 1, N) == N


def test_portal_found_first_in_bfs_order_still_sorts_after_a_nearer_unknown():
    # BFS reaches portal tile (8, 8) (counts 3) before unknown tile (10, 10) (2), both at depth 2
    m, body, head = start([(10, 10)])
    m.set_edge(m.idx(8, 8), N, PORTAL, 7)
    assert explore_first(m, body, head, 1, N) == E


def test_equal_distance_prefers_the_heading():
    # unknown (8, 7) north and (11, 10) east, both 3 away; BFS alone would pick north
    m, body, head = start([(8, 7), (11, 10)], body=[(6, 10), (7, 10), (8, 10)])
    assert explore_first(m, body, head, 1, E) == E
    m, body, head = start([(8, 7), (11, 10)])
    assert explore_first(m, body, head, 1, N) == N


# --- trying candidates ---

def test_rejected_first_step_falls_through_to_another_direction(monkeypatch):
    # (8, 7) north at 3 and (8, 6) north at 4 both start N; (12, 10) east at 4 starts E
    m, body, head = start([(8, 7), (8, 6), (12, 10)])
    calls = fake_safety(monkeypatch, bad={m.idx(8, 9)})
    assert explore_first(m, body, head, 1, N) == E
    assert calls == [[m.idx(8, 9)], [m.idx(9, 10)]]   # N checked once, not again for (8, 6)


def test_unknown_no_path_is_accepted(monkeypatch):
    m, body, head = start([(8, 7)])
    fake_safety(monkeypatch, bad={m.idx(8, 9)}, code=safety.UNKNOWN_NO_PATH)
    assert explore_first(m, body, head, 1, N) == N


def test_first_step_movement_refuses_is_not_taken(monkeypatch):
    import movement
    m, body, head = start([(8, 7), (12, 10)])
    real = movement.can_move
    monkeypatch.setattr(movement, "can_move", lambda m_, h, d, now, *, pol: d != N and real(m_, h, d, now, pol=pol))
    assert explore_first(m, body, head, 1, N) == E


def test_all_rejected_gives_minus_one(monkeypatch):
    m, body, head = start([(8, 7), (11, 10)])
    monkeypatch.setattr(safety, "safe_check", lambda *a, **k: safety.NO_WAY_BACK)
    assert explore_first(m, body, head, 1, N) == -1


def test_tries_cap(monkeypatch):
    m, body, head = start([(8, 7), (12, 10)])
    fake_safety(monkeypatch, bad={m.idx(8, 9)})
    monkeypatch.setattr(hyperparameters, "EXPLORE_TRIES", 1)
    assert explore_first(m, body, head, 1, N) == -1       # only (8, 7) collected, and rejected
    monkeypatch.setattr(hyperparameters, "EXPLORE_TRIES", 2)
    assert explore_first(m, body, head, 2, N) == E


def test_search_stops_once_tries_candidates_are_found(monkeypatch):
    monkeypatch.setattr(hyperparameters, "EXPLORE_TRIES", 1)
    m, body, head = start([(8, 7)])                              # 3 away
    assert explore_first(m, body, head, 1, N) == N
    assert max(pathfinding.bfs(m, head, 1, max_dist=0).dist.values()) <= 4   # not EXPLORE_RADIUS deep


# --- enemy heads (safety.enemy_check) ---

LONG_BODY = [(8, 16 - i) for i in range(7)]      # 7 long, head (8, 10) facing north


def enemy_head(m, x, y, now=1, is_head=1, length=3):
    """An enemy segment on (x, y) seen in round `now`, listed in m.enemy_view as Map.update
    would, and its dragon's known minimum length (enemy_length.enemies) set to `length`."""
    m.my_team = 0
    i = m.idx(x, y)
    m.occ[i] = pack_occ(1, is_head, 0, 9)
    m.last_seen[i] = now
    m.enemy_view.append(i)
    enemy_length.enemies.table[9] = (now, False, length)


def test_step_next_to_an_enemy_head_is_rejected_for_the_next_candidate():
    # (8, 7) north at 3 starts N onto (8, 9), next to the enemy head (7, 9); (12, 10) east at 4
    m, body, head = start([(8, 7), (12, 10)], body=LONG_BODY)
    enemy_head(m, 7, 9)
    assert explore_first(m, body, head, 1, N) == E


def test_every_candidate_next_to_an_enemy_head_gives_minus_one():
    # (9, 9) is next to both first steps: (8, 9) north and (9, 10) east
    m, body, head = start([(8, 7), (12, 10)], body=LONG_BODY)
    enemy_head(m, 9, 9)
    assert explore_first(m, body, head, 1, N) == -1


def test_enemy_body_segment_or_old_sighting_is_not_a_head_threat():
    m, body, head = start([(8, 7), (12, 10)], body=LONG_BODY)
    enemy_head(m, 9, 9, is_head=0)
    assert explore_first(m, body, head, 1, N) == N
    m, body, head = start([(8, 7), (12, 10)], body=LONG_BODY)
    enemy_head(m, 9, 9, now=0)
    assert explore_first(m, body, head, 1, N) == N


def test_enemy_head_not_shorter_than_what_it_sees_is_ignored():
    m, body, head = start([(8, 7), (12, 10)], body=LONG_BODY)
    enemy_head(m, 9, 9, length=4)                # sees 4 of us after either step
    assert explore_first(m, body, head, 1, N) == N


def test_short_snake_is_checked_too():
    m, body, head = start([(8, 7), (12, 10)], body=LONG_BODY[4:])   # 3 long: no length gate
    enemy_head(m, 9, 9, length=2)
    assert explore_first(m, body, head, 1, N) == -1


# --- unlinked portal under the head ---

def test_on_an_unlinked_portal_tile_crosses(monkeypatch):
    m, body, head = start()
    m.set_edge(head, N, PORTAL, 7)
    monkeypatch.setattr(safety, "safe_check", lambda *a, **k: safety.NO_WAY_BACK)
    assert explore_first(m, body, head, 1, N) == N         # no safety check on a crossing


def test_head_portal_counts_as_one_step_and_ties_go_to_the_heading():
    # crossing E from the head is 1 step; the unknown tile north is 1 step too
    m, body, head = start([(8, 9)])
    m.set_edge(head, E, PORTAL, 7)
    assert explore_first(m, body, head, 1, N) == N
    m, body, head = start([(8, 7)])
    m.set_edge(head, E, PORTAL, 7)
    assert explore_first(m, body, head, 1, N) == E


# --- nothing to do ---

def test_nothing_within_radius(monkeypatch):
    m, body, head = start([(8, 7)])
    monkeypatch.setattr(hyperparameters, "EXPLORE_RADIUS", 2)
    assert explore_first(m, body, head, 1, N) == -1
    monkeypatch.setattr(hyperparameters, "EXPLORE_RADIUS", 3)
    assert explore_first(m, body, head, 2, N) == N


def test_everything_seen_no_portals():
    m, body, head = start()
    assert explore_first(m, body, head, 1, N) == -1


def test_unknown_head_or_empty_body():
    m, body, head = start([(8, 7)])
    assert explore_first(m, body, -1, 1, N) == -1
    assert explore_first(m, [], head, 1, N) == -1


# --- shared per-turn search ---

def test_after_the_pearl_search_in_the_same_turn():
    # the pearl search stops at PEARL_RADIUS; the explorer carries the cached search on
    m, body, head = start([(8, 2), (14, 10)])                    # 8 north, 6 east
    put_spawn(m, 0, 0, 1000)                                     # a pearl tile, so the pearl BFS runs
    assert pearls.find_nearest_pearl(m, head, 1, body, pol=NORMAL) is None
    s = pathfinding.bfs(m, head, 1, max_dist=0)
    assert max(s.dist.values()) <= hyperparameters.PEARL_RADIUS + 1
    assert explore_first(m, body, head, 1, N) == E


def test_returns_the_whole_path_to_the_unseen_tile():
    m, body, head = start([(8, 7)])
    path = explorer.explore_dir(m, body, head, 1, N, pol=NORMAL)
    assert len(path) == pathfinding.bfs(m, head, 1).dist[m.idx(8, 7)]
    t = head
    for d in path:
        t = m.nbr[t * 4 + d]
    assert t == m.idx(8, 7)


def test_nothing_to_explore_is_none():
    m, body, head = start([])
    assert explorer.explore_dir(m, body, head, 1, N, pol=NORMAL) is None
