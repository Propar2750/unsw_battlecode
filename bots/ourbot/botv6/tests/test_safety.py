from policy import NORMAL
import hyperparameters
import safety
from mapping import pack_occ
from safety import NO_WAY_BACK, ROOM, UNKNOWN_NO_PATH, final_body, safe_check
from trapboard import blank, carve, see_all, tiles

N, E, S, W = 0, 1, 2, 3


# --- final_body ---

def test_final_body_plain_step_keeps_length():
    assert final_body([1, 2, 3], [4], eat=False) == [2, 3, 4]


def test_final_body_eat_grows_by_one():
    assert final_body([1, 2, 3], [4, 5]) == [2, 3, 4, 5]


def test_final_body_path_longer_than_body():
    assert final_body([1, 2], [3, 4, 5, 6]) == [4, 5, 6]


def test_final_body_path_through_tiles_body_has_left():
    # tail 1 has left by the time we return to it
    assert final_body([1, 2, 3], [4, 5, 1]) == [3, 4, 5, 1]
    assert final_body([1, 2, 3], [4, 5, 1], eat=False) == [4, 5, 1]


def test_final_body_empty():
    assert final_body([], []) == [] and final_body([], [], eat=False) == []


# --- safe_check: kelp traps ---

def dead_end_board():
    """Corridor y=5 from x=2 to x=7, then a 3-deep dead end turning south at x=8."""
    m = blank()
    carve(m, [(x, 5) for x in range(2, 9)] + [(8, 6), (8, 7)])
    return m


def test_fully_seen_dead_end_is_no_way_back():
    m = dead_end_board()
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5), (7, 5)])
    assert m.nbr[m.idx(7, 5) * 4 + E] == m.idx(8, 5)       # a free tile right after eating
    assert safe_check(m, body, path, 1, pol=NORMAL) == NO_WAY_BACK


def test_dead_end_ending_in_an_unlinked_portal_is_unknown():
    m = dead_end_board()
    m.set_edge(m.idx(8, 7), S, 3, 4)                   # the far end: a portal we haven't seen the exit of
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5), (7, 5)])
    assert safe_check(m, body, path, 1, pol=NORMAL) == UNKNOWN_NO_PATH


def test_open_ground_is_room():
    m = see_all(blank())
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5)])
    assert safe_check(m, body, path, 1, pol=NORMAL) == ROOM


def ring(m, x0, y0, size):
    """Tiles on the border of a size x size square, clockwise from the top left."""
    top = [(x0 + i, y0) for i in range(size)]
    right = [(x0 + size - 1, y0 + i) for i in range(1, size)]
    bottom = [(x0 + i, y0 + size - 1) for i in range(size - 2, -1, -1)]
    left = [(x0, y0 + i) for i in range(size - 2, 0, -1)]
    return top + right + bottom + left


def test_tight_loop_is_room_by_following_the_trail():
    m = blank()
    r = ring(m, 2, 2, 4)                                     # 12-tile 1-wide loop
    carve(m, r)
    body = tiles(m, r[0:5])                                  # tail first, moving clockwise
    path = tiles(m, [r[5]])
    assert safe_check(m, body, path, 1, pol=NORMAL) == ROOM


def test_unknown_body_tile_blocks_trail_proof_beyond_it():
    m = blank()
    r = ring(m, 2, 2, 4)
    carve(m, r)
    body = tiles(m, r[0:4] + [None])                         # final segment 1 unknown
    path = tiles(m, [r[5]])
    assert safe_check(m, body, path, 1, pol=NORMAL) == NO_WAY_BACK


def test_dead_end_with_unseen_exit_is_unknown():
    m = blank()
    # dead-end board, but the edge out of the far end is unseen
    carve(m, [(x, 5) for x in range(2, 9)] + [(8, 6), (8, 7)], unseen=[(8, 7, S)])
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5), (7, 5)])
    assert safe_check(m, body, path, 1, pol=NORMAL) == UNKNOWN_NO_PATH


def test_room_wins_over_unseen_edges():
    # 6 x 12 seen room (72 tiles) with one unseen edge out of its corner:
    # room is proved before the unseen edge matters
    m = blank()
    carve(m, [(x, y) for x in range(6) for y in range(12)], unseen=[(5, 11, E)])
    body = tiles(m, [(0, 5), (1, 5), (2, 5)])
    safety.clear_cache()
    assert safe_check(m, body, [], 1, eat=False, pol=NORMAL) == ROOM


def test_empty_body_or_unknown_head_is_no_way_back():
    m = see_all(blank())
    assert safe_check(m, [], tiles(m, [(1, 1)]), 1, pol=NORMAL) == NO_WAY_BACK
    assert safe_check(m, tiles(m, [(1, 1), None]), [], 1, pol=NORMAL) == NO_WAY_BACK


# --- safe_check: traps made of other dragons ---

LINE = [(1, 1), (2, 1), (3, 1)]
AROUND = [(0, 1), (4, 1), (1, 0), (2, 0), (3, 0), (1, 2), (2, 2), (3, 2)]


def dragon_box(m, now, walls, team=1, seen=None):
    seen = now if seen is None else seen
    for x, y in walls:
        i = m.idx(x, y)
        m.occ[i] = pack_occ(team, 0, 0, 9)
        m.last_seen[i] = seen


def test_open_ground_closed_off_by_enemies_is_no_way_back():
    m = see_all(blank(now=5))
    dragon_box(m, 5, AROUND)
    body = tiles(m, LINE[:2])
    path = tiles(m, LINE[2:])
    assert safe_check(m, body, path, 5, pol=NORMAL) == NO_WAY_BACK


def test_enemies_seen_last_round_do_not_block():
    m = see_all(blank(now=5))
    dragon_box(m, 5, AROUND, seen=4)
    body = tiles(m, LINE[:2])
    path = tiles(m, LINE[2:])
    assert safe_check(m, body, path, 5, pol=NORMAL) == ROOM


def test_pocket_of_kelp_and_friendly_body_is_no_way_back():
    m = see_all(blank(now=5))
    m.my_team = 0
    dragon_box(m, 5, AROUND[:4], team=0)                    # friendly on the left and top
    for x, y in AROUND[4:]:                                  # kelp between the line and the rest
        for d in range(4):
            if m._geo_nbr[m.idx(x, y) * 4 + d] in {m.idx(*p) for p in LINE}:
                m.set_edge(m.idx(x, y), d, 2, -1)
    body = tiles(m, LINE[:2])
    path = tiles(m, LINE[2:])
    assert safe_check(m, body, path, 5, pol=NORMAL) == NO_WAY_BACK


def test_dead_end_under_room_tiles_is_no_way_back(monkeypatch):
    pol = NORMAL._replace(room_tiles=100)
    m = blank(20, 20)
    carve(m, [(x, 5) for x in range(2, 18)])               # 16-tile 1-wide dead end both ways
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5)])
    assert safe_check(m, body, path, 1, pol=pol) == NO_WAY_BACK


def test_two_wide_pocket_is_room_by_trail():
    m = blank(20, 20)
    pocket = [(x, y) for x in range(2, 12) for y in (5, 6)]
    carve(m, pocket)
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5)])
    assert safe_check(m, body, path, 1, pol=NORMAL) == ROOM


def test_small_loop_is_not_enough_for_a_long_snake():
    m = blank(20, 20)
    box = [(x, y) for x in range(2, 5) for y in (5, 6)]      # 3 x 2: loop of 6
    carve(m, box)
    body = tiles(m, [(2, 6), (2, 5), (3, 5)])                # eats -> 4: tail frees in time
    assert safe_check(m, body, tiles(m, [(4, 5)]), 1, pol=NORMAL) == ROOM
    long_body = tiles(m, [(3, 6), (2, 6), (2, 5), (3, 5)])  # eats -> 5: no spare step
    assert safe_check(m, long_body, tiles(m, [(4, 5)]), 1, pol=NORMAL) == NO_WAY_BACK


# --- per-turn cache ---

import pathfinding  # noqa: E402


def count_searches(monkeypatch):
    """Patch pathfinding.Search to count constructions; returns the running count list."""
    made = []
    real = pathfinding.Search

    def counting(*args, **kwargs):
        made.append(args)
        return real(*args, **kwargs)

    monkeypatch.setattr(pathfinding, "Search", counting)
    return made


def test_same_state_twice_runs_one_search(monkeypatch):
    m = see_all(blank())
    safety.clear_cache()
    made = count_searches(monkeypatch)
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5)])
    first = safety._safety(m, body, path, 1, pol=NORMAL)
    assert safety._safety(m, body, path, 1, pol=NORMAL) == first
    assert safe_check(m, body, path, 1, pol=NORMAL) == first[0]
    assert len(made) == 1


def test_same_final_body_by_another_route_shares_the_result(monkeypatch):
    # the key is the final body, not the arguments that led to it
    m = see_all(blank())
    safety.clear_cache()
    made = count_searches(monkeypatch)
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    step = tiles(m, [(5, 5)])
    a = safety._safety(m, body, step, 1, eat=True, pol=NORMAL)                     # grows to 4
    b = safety._safety(m, tiles(m, [(1, 5)]) + body, step, 1, eat=False, pol=NORMAL)
    assert a == b and len(made) == 1


def test_any_change_of_state_runs_a_new_search(monkeypatch):
    m = see_all(blank())
    safety.clear_cache()
    made = count_searches(monkeypatch)
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5)])
    safe_check(m, body, path, 1, pol=NORMAL)
    safe_check(m, body, path, 1, eat=False, pol=NORMAL)                            # other final body
    safe_check(m, body, tiles(m, [(4, 4)]), 1, pol=NORMAL)                         # other final body
    safe_check(m, body, path, 2, pol=NORMAL)                                       # now
    safe_check(m, body, path, 2, pol=NORMAL)                                       # (cached)
    safe_check(see_all(blank()), body, path, 2, pol=NORMAL)                        # Map
    assert len(made) == 5
    safety.clear_cache()
    safe_check(m, body, path, 1, pol=NORMAL)
    assert len(made) == 6


def test_cached_results_match_uncached_on_random_states():
    import random
    rng = random.Random(2)
    for _ in range(100):
        m = blank(rng.randrange(6, 14), rng.randrange(6, 14))
        if rng.random() < 0.5:
            see_all(m)
        for _ in range(rng.randrange(m.n // 2)):
            m.set_edge(rng.randrange(m.n), rng.randrange(4), 2, -1)
        for _ in range(rng.randrange(m.n // 6)):
            i = rng.randrange(m.n)
            m.occ[i] = pack_occ(1, 0, 0, 9)
            m.last_seen[i] = 1
        body = [rng.randrange(m.n)]
        for _ in range(rng.randrange(1, 8)):
            body.insert(0, m._geo_nbr[body[0] * 4 + rng.randrange(4)])
        queries = []
        for _ in range(12):
            path = [m._geo_nbr[body[-1] * 4 + rng.randrange(4)]]
            queries.append((path, rng.random() < 0.5))
        queries += queries                                   # every state asked twice
        rng.shuffle(queries)
        safety.clear_cache()
        cached = [safety._safety(m, body, p, 1, e, pol=NORMAL) for p, e in queries]
        fresh = []
        for p, e in queries:
            safety.clear_cache()
            fresh.append(safety._safety(m, body, p, 1, e, pol=NORMAL))
        assert cached == fresh


# --- the ROOM_TILES rule ---

def snake_board(length=210, w=40, h=40):
    """Open, fully seen board with a snake laid in rows from (0, 0), tail first, head last.

    Returns (m, body). The tail is rows away from the head, so the trail proof
    can't close within ROOM_TILES tiles.
    """
    m = see_all(blank(w, h))
    xys = []
    for i in range(length):
        y, x = divmod(i, w)
        xys.append((x if y % 2 == 0 else w - 1 - x, y))
    return m, tiles(m, xys)


def test_big_open_region_is_room_and_stops_at_room_tiles(monkeypatch):
    m, body = snake_board()
    head = body[-1]
    step = m.nbr[head * 4 + S]
    safety.clear_cache()
    code, count = safety._safety(m, body, [step], 1, eat=False, pol=NORMAL)
    assert code == ROOM and count == hyperparameters.ROOM_TILES
    # without the rule the same state needs many more tiles before the trail proves it
    pol = NORMAL._replace(room_tiles=10 ** 9)
    safety.clear_cache()
    code, count = safety._safety(m, body, [step], 1, eat=False, pol=pol)
    assert count > 200


def corridor_board(free, w=150, seen=True):
    """1-wide dead-end corridor on y=1 from x=0: a 3-tile body at x=0..2 (head at 2, facing
    east) then `free` tiles. Kelp on every side of the corridor. seen=False leaves the
    edges between the free tiles beyond x=5 unseen. Returns (m, body)."""
    m = blank(w, 3)
    xs = range(0, 3 + free)
    open_idx = {m.idx(x, 1) for x in xs}
    for x in xs:
        idx = m.idx(x, 1)
        for d in range(4):
            nb = m._geo_nbr[idx * 4 + d]
            if nb in open_idx:
                beyond = (d == E and x >= 5) or (d == W and x >= 6)   # one physical edge
                if seen or not beyond:
                    m.set_edge(idx, d, 1, -1)
            else:
                m.set_edge(idx, d, 2, -1)
    return m, tiles(m, [(0, 1), (1, 1), (2, 1)])


def test_pocket_under_room_tiles_is_no_way_back(monkeypatch):
    pol = NORMAL._replace(room_tiles=100)
    m, body = corridor_board(90)
    safety.clear_cache()
    code, count = safety._safety(m, body, [], 1, eat=False, pol=pol)
    assert code == NO_WAY_BACK and count == 90


def test_room_exactly_at_room_tiles(monkeypatch):
    m, body = corridor_board(90)                             # exactly 90 tiles reachable
    pol = NORMAL._replace(room_tiles=90)
    safety.clear_cache()
    assert safety._safety(m, body, [], 1, eat=False, pol=pol) == (ROOM, 90)
    pol = NORMAL._replace(room_tiles=91)
    safety.clear_cache()
    assert safety._safety(m, body, [], 1, eat=False, pol=pol) == (NO_WAY_BACK, 90)


def test_room_behind_unseen_edges_is_unknown():
    m, body = corridor_board(120, seen=False)
    safety.clear_cache()
    code, count = safety._safety(m, body, [], 1, eat=False, pol=NORMAL)
    assert code == UNKNOWN_NO_PATH and count < 10            # only the seen stub counts


def test_same_room_fully_seen_is_room():
    m, body = corridor_board(120)
    safety.clear_cache()
    assert safe_check(m, body, [], 1, eat=False, pol=NORMAL) == ROOM     # known risk: a long dead end passes


# --- _seen_length: what an enemy head sees of us ---

def test_seen_length_counts_tiles_in_the_7x7_window():
    m = blank()
    body = set(tiles(m, [(5, 2), (5, 3), (5, 4), (5, 5), (5, 6), (5, 7), (5, 8), (5, 9)]))
    assert safety._seen_length(m, body, m.idx(5, 5)) == 7       # y 2..8; (5, 9) is 4 away
    assert safety._seen_length(m, body, m.idx(8, 5)) == 7       # dx 3 still in view
    assert safety._seen_length(m, body, m.idx(9, 5)) == 0       # dx 4: out of view
    assert safety._seen_length(m, body, m.idx(2, 1)) == 3       # rows 10, 11, 0..4: only y 2..4
    assert safety._seen_length(m, set(), m.idx(5, 5)) == 0


def test_seen_length_wraps_round_the_board():
    m = blank()                                                  # 12 x 12
    body = set(tiles(m, [(0, 0), (11, 0), (11, 11), (0, 11), (2, 2), (3, 3)]))
    assert safety._seen_length(m, body, m.idx(10, 10)) == 4     # (2, 2) and (3, 3) are 4+ away
    assert safety._seen_length(m, body, m.idx(1, 1)) == 6


def test_seen_length_on_a_board_narrower_than_the_window_counts_each_tile_once():
    m = blank(5, 20)
    body = set(tiles(m, [(x, 10) for x in range(5)] + [(0, 14)]))
    assert safety._seen_length(m, body, m.idx(2, 10)) == 5      # the window repeats columns
    assert safety._seen_length(m, body, m.idx(2, 11)) == 6


# --- _can_reach: can an enemy head sprint to a tile ---

def reach(m, h_xy, idx_xy, length, post=(), now=1):
    return safety._can_reach(m, m.idx(*h_xy), m.idx(*idx_xy), length, set(tiles(m, post)), now)


def test_can_reach_one_step_is_always_affordable():
    m = see_all(blank())
    assert reach(m, (5, 4), (5, 5), 0)                           # even a nonsense length: never 0 free steps
    assert reach(m, (5, 4), (5, 5), 1)
    assert reach(m, (5, 4), (5, 5), 2)


def test_can_reach_pays_for_each_step_after_the_first():
    # lengths 2-4 have ceil(L/4) = 1 free step, so every step after the first is paid
    m = see_all(blank())
    # 2 steps: pay once, at length 3 or more
    assert not reach(m, (5, 3), (5, 5), 2)
    assert reach(m, (5, 3), (5, 5), 3)
    assert reach(m, (6, 4), (5, 5), 3)                           # diagonal: round a corner
    # 3 steps: pay twice; at 3 the length is 2 before the last step
    assert not reach(m, (5, 2), (5, 5), 3)
    assert reach(m, (5, 2), (5, 5), 4)


def test_can_reach_longer_dragons_get_more_free_steps():
    # unswbc 1.2.3: the first ceil(L/4) steps are free
    m = see_all(blank())
    assert reach(m, (5, 0), (5, 5), 5)                           # 2 free, 3 paid: 5 -> 4 -> 3, pays step 5
    assert not reach(m, (5, 0), (5, 5), 4)                       # 1 free: length 2 before step 4
    assert reach(m, (5, 1), (5, 5), 9)                           # 3 free, 1 paid
    assert reach(m, (5, 2), (5, 5), 9)                           # 3 steps, all free


def test_can_reach_a_pearl_on_the_way_pays_for_a_step():
    for px, py in [(5, 3), (5, 4)]:
        m = see_all(blank())
        assert not reach(m, (5, 2), (5, 5), 3)
        m.pearl[m.idx(px, py)] = 1
        assert reach(m, (5, 2), (5, 5), 3)


def test_can_reach_a_pearl_on_the_target_does_not_pay():
    m = see_all(blank())
    m.pearl[m.idx(5, 5)] = 1
    assert not reach(m, (5, 2), (5, 5), 3)


def test_can_reach_at_most_sprint_attack_max_steps(monkeypatch):
    m = see_all(blank(20, 20))
    assert reach(m, (5, 0), (5, 5), 10)                          # 5 steps
    assert not reach(m, (5, 19), (5, 5), 10)                     # 6 steps
    monkeypatch.setattr(hyperparameters, "SPRINT_ATTACK_MAX_STEPS", 6)
    assert reach(m, (5, 19), (5, 5), 10)
    monkeypatch.setattr(hyperparameters, "SPRINT_ATTACK_MAX_STEPS", 2)
    assert not reach(m, (5, 2), (5, 5), 10)


CORRIDOR = [(5, y) for y in range(1, 7)]                          # 1-wide, north-south


def test_can_reach_blocked_by_our_body():
    m = carve(blank(), CORRIDOR)
    assert reach(m, (5, 2), (5, 5), 5)
    assert not reach(m, (5, 2), (5, 5), 5, post=[(5, 3)])
    assert not reach(m, (5, 2), (5, 5), 5, post=[(5, 4)])
    assert reach(m, (5, 2), (5, 5), 5, post=[(5, 6), (5, 5)])   # the target itself isn't tested


def test_can_reach_blocked_by_dragons_seen_this_round_only():
    m = carve(blank(now=5), CORRIDOR)
    i = m.idx(5, 4)
    m.occ[i] = pack_occ(1, 0, 0, 3)
    assert not reach(m, (5, 2), (5, 5), 5, now=5)
    m.last_seen[i] = 4
    assert reach(m, (5, 2), (5, 5), 5, now=5)


def test_can_reach_goes_round_a_blocked_tile_if_it_can_pay():
    m = see_all(blank())
    post = [(5, 3)]
    assert not reach(m, (5, 2), (5, 5), 4, post=post)            # 5 steps round: pays 4
    assert reach(m, (5, 2), (5, 5), 6, post=post)


def test_can_reach_kelp_and_unlinked_portals_are_not_usable():
    m = carve(blank(), CORRIDOR)
    m.set_edge(m.idx(5, 3), S, 2, -1)                            # kelp between (5, 3) and (5, 4)
    assert not reach(m, (5, 2), (5, 5), 5)
    m = carve(blank(), CORRIDOR)
    m.set_edge(m.idx(5, 3), S, 3, 4)                             # a portal we haven't seen the exit of
    assert m.nbr[m.idx(5, 3) * 4 + S] == -2
    assert not reach(m, (5, 2), (5, 5), 5)


def test_can_reach_unseen_edges_are_usable():
    # the enemy sees its own surroundings: an edge we haven't seen may well be open
    m = carve(blank(), CORRIDOR, unseen=[(5, 3, S), (5, 4, N)])
    assert m.edge[m.idx(5, 3) * 4 + S] == 0
    assert reach(m, (5, 2), (5, 5), 5)
    assert reach(blank(), (5, 2), (5, 5), 5)                     # a board we know nothing of


def test_can_reach_through_a_linked_portal():
    m = see_all(blank())
    m.set_edge(m.idx(5, 5), E, 3, 1)
    m.set_edge(m.idx(9, 9), E, 3, 1)
    far = m.nbr[m.idx(5, 5) * 4 + E]
    fx, fy = m.xy(far)
    assert (fx, fy) == (10, 9)
    assert reach(m, (fx, fy), (5, 5), 1)
    assert reach(m, (fx, fy + 1), (5, 5), 3)


def test_can_reach_across_the_board_edge():
    m = see_all(blank())
    assert reach(m, (5, 11), (5, 1), 3)                          # (5, 0) then (5, 1)
    assert not reach(m, (5, 11), (5, 1), 2)


def test_can_reach_own_tile_is_not_a_sprint():
    m = see_all(blank())
    assert not reach(m, (5, 5), (5, 5), 10)


# --- enemy_check ---

import enemy_length  # noqa: E402


def head_board(now=5, w=16, h=16, unseen=()):
    """Open w x h board seen this round, we are team 0. Tile (5, 5) is the one checked.

    unseen: (x, y, d) edges left unwritten (edge 0, nbr still the geometric neighbour)."""
    m = blank(w, h, now=now)
    carve(m, [(x, y) for x in range(w) for y in range(h)], unseen=unseen)
    m.my_team = 0
    return m, m.idx(5, 5)


def south(m, n=7):
    """Our body, n long, straight south of (5, 5) with the head on (5, 6): tail first."""
    return tiles(m, [(5, 5 + n - k) for k in range(n)])


ROW6 = [(x, 6) for x in range(6)]        # our body along y=6, tail (0, 6), head (5, 6) below (5, 5)


def put_part(m, x, y, team=1, is_head=1, seen=5, did=9):
    """A dragon segment on (x, y), seen in round `seen`. An enemy's is listed in
    m.enemy_view, as Map.update lists this turn's enemy segments."""
    i = m.idx(x, y)
    m.occ[i] = pack_occ(team, is_head, 0, did)
    m.last_seen[i] = seen
    if team != m.my_team:
        m.enemy_view.append(i)
    return i


def known_length(est_min, sure=False, did=9, now=5):
    """Record an enemy length in the shared table, as enemy_length.update would (put_part uses id 9)."""
    enemy_length.enemies.table[did] = (now, sure, est_min)


def check(m, idx, body, now=5):
    """enemy_check from a clean cache (tests edit the board between calls)."""
    safety.clear_cache()
    return safety.enemy_check(m, idx, now, body, pol=NORMAL)


def seen_of(m, body, idx, x, y):
    """How much of our body after stepping onto idx an enemy head on (x, y) sees."""
    post = safety.final_body(body, [idx], eat=bool(m.pearl[idx]))
    return safety._seen_length(m, {t for t in post if t >= 0}, m.idx(x, y))


# adjacent enemy heads

def test_adjacent_enemy_head_that_sees_us_longer_attacks():
    for x, y, seen in [(5, 4, 3), (6, 5, 4), (4, 5, 4)]:
        m, idx = head_board()
        body = south(m)
        put_part(m, x, y)
        known_length(2)
        assert seen_of(m, body, idx, x, y) == seen
        assert check(m, idx, body)


def test_adjacent_enemy_head_longer_than_what_it_sees_is_no_threat():
    for x, y in [(5, 4), (6, 5), (4, 5)]:
        m, idx = head_board()
        body = south(m)
        put_part(m, x, y)
        known_length(5)
        assert not check(m, idx, body)


def test_adjacent_enemy_head_equal_to_what_it_sees_is_no_threat():
    m, idx = head_board()
    body = south(m)
    put_part(m, 5, 4)                                        # sees (5, 5), (5, 6), (5, 7)
    known_length(3)
    assert not check(m, idx, body)
    known_length(2)
    assert check(m, idx, body)
    m, idx = head_board()
    put_part(m, 6, 5)                                        # sees (5, 5) .. (5, 8)
    known_length(4)
    assert not check(m, idx, body)
    known_length(3)
    assert check(m, idx, body)


def test_most_of_our_body_out_of_its_window_does_not_count():
    # 10 long, but a head north of the tile sees only 3 of it: not longer than 3
    m, idx = head_board()
    body = south(m, 10)
    put_part(m, 5, 4)
    known_length(3)
    assert seen_of(m, body, idx, 5, 4) == 3
    assert not check(m, idx, body)
    m, idx = head_board()
    put_part(m, 4, 5)                                        # from the side it sees 4
    known_length(3)
    assert check(m, idx, body)


def test_short_dragon_is_checked_too():
    # no length gate: at length 3 a length-2 head next to the tile still attacks
    m, idx = head_board()
    body = south(m, 3)
    put_part(m, 4, 5)
    known_length(2)
    assert check(m, idx, body)


def test_teammate_head_does_not_count():
    m, idx = head_board()
    put_part(m, 5, 4, team=0)
    known_length(1)
    assert not check(m, idx, south(m))


def test_enemy_body_segment_does_not_count():
    m, idx = head_board()
    put_part(m, 5, 4, is_head=0)
    known_length(1)
    assert not check(m, idx, south(m))


def test_enemy_head_seen_last_round_does_not_count():
    # (a stale enemy_view entry; Map.update only lists this round's)
    m, idx = head_board()
    put_part(m, 5, 4, seen=4)
    known_length(1)
    assert not check(m, idx, south(m))


def test_enemy_head_without_a_length_record_does_not_count():
    m, idx = head_board()
    body = south(m)
    put_part(m, 5, 4)
    assert not check(m, idx, body)
    known_length(1, did=8)                                   # another dragon's record
    assert not check(m, idx, body)


def test_enemy_head_on_the_tile_itself_does_not_count():
    m, idx = head_board()
    put_part(m, 5, 5)
    known_length(1)
    assert not check(m, idx, south(m))


def test_enemy_check_unknown_tile():
    m, idx = head_board()
    put_part(m, 5, 4)
    known_length(1)
    assert not check(m, -1, south(m))
    assert not check(m, -2, south(m))


def test_enemy_check_empty_body_is_just_the_new_head():
    m, idx = head_board()
    put_part(m, 5, 4)
    known_length(1)
    assert not check(m, idx, [])                             # sees 1, not longer than 1
    known_length(0)
    assert check(m, idx, [])


def test_unknown_body_tiles_are_left_out():
    m, idx = head_board()
    body = south(m)
    body[-2] = -1                                            # (5, 7) unknown
    put_part(m, 5, 4)
    known_length(2)
    assert seen_of(m, body, idx, 5, 4) == 2
    assert not check(m, idx, body)


def test_enemy_head_through_a_linked_portal():
    m, idx = head_board()
    m.set_edge(idx, E, 3, 1)
    m.set_edge(m.idx(7, 7), E, 3, 1)
    far = m.nbr[idx * 4 + E]
    assert far == m.idx(8, 7)                                # the portal's exit, not (6, 5)
    body = south(m)
    put_part(m, 8, 7)
    known_length(2)
    assert seen_of(m, body, idx, 8, 7) == 6
    assert check(m, idx, body)


def test_enemy_head_behind_kelp_or_unlinked_portal_does_not_count():
    m, idx = head_board()
    m.set_edge(idx, N, 2, -1)
    m.set_edge(idx, E, 3, 1)
    put_part(m, 5, 4)
    put_part(m, 6, 5, did=8)
    known_length(2)
    known_length(2, did=8)
    assert not check(m, idx, south(m))                       # and too short to go round


# sprints of more than one step

def test_three_step_sprint_counts_when_it_can_pay():
    m, idx = head_board()
    body = tiles(m, ROW6)
    put_part(m, 2, 5)                                        # (3, 5), (4, 5), then (5, 5)
    known_length(4)
    assert seen_of(m, body, idx, 2, 5) == 6
    assert check(m, idx, body)
    known_length(3)                                          # still sees us as longer, can't pay
    assert not check(m, idx, body)


def test_pearl_on_the_enemys_way_pays_for_a_step():
    m, idx = head_board()
    body = tiles(m, ROW6)
    put_part(m, 2, 5)
    known_length(3)
    assert not check(m, idx, body)
    m.pearl[m.idx(3, 5)] = 1
    assert check(m, idx, body)


def test_diagonal_head_needs_one_open_route():
    blockers = [
        lambda m: m.set_edge(m.idx(5, 5), N, 2, -1),         # kelp into (5, 4)
        lambda m: put_part(m, 5, 4, is_head=0, did=3),       # another dragon's body on (5, 4)
    ]
    for block in blockers:
        m, idx = head_board()
        body = tiles(m, ROW6)
        put_part(m, 6, 4)
        known_length(3)
        assert seen_of(m, body, idx, 6, 4) == 4
        block(m)
        assert check(m, idx, body)                           # still open via (6, 5)
        m.set_edge(m.idx(6, 5), N, 2, -1)                    # kelp between (6, 5) and the head
        assert not check(m, idx, body)


def test_other_dragon_on_the_middle_tile_blocks_this_round_only():
    m, idx = head_board()
    body = tiles(m, ROW6)
    put_part(m, 5, 3)
    known_length(3)
    assert check(m, idx, body)
    put_part(m, 5, 4, is_head=0, did=3)
    assert not check(m, idx, body)                           # round it is 4 steps
    m.last_seen[m.idx(5, 4)] = 4
    assert check(m, idx, body)


def test_our_body_after_the_move_blocks_the_route():
    m, idx = head_board()
    # our head at (6, 5), next to the checked tile; (5, 4) stays a body segment
    body = tiles(m, [(2, 4), (3, 4), (4, 4), (5, 4), (6, 4), (7, 4), (7, 5), (6, 5)])
    put_part(m, 5, 3)
    known_length(5)
    assert seen_of(m, body, idx, 5, 3) == 8
    assert not check(m, idx, body)


def test_our_tail_moving_away_opens_the_route():
    # the tail leaves (5, 4) as we step, so the head on (5, 3) sprints through it
    m, idx = head_board()
    body = tiles(m, [(5, 4), (6, 4), (7, 4), (8, 4), (8, 5), (7, 5), (6, 5)])
    put_part(m, 5, 3)
    known_length(3)
    assert seen_of(m, body, idx, 5, 3) == 7
    assert check(m, idx, body)
    m.pearl[idx] = 1                                         # we eat: the tail stays on (5, 4)
    assert not check(m, idx, body)


def test_kelp_or_unlinked_portal_on_the_route_blocks_it():
    m, idx = head_board()
    body = tiles(m, ROW6)
    put_part(m, 2, 5)
    known_length(4)
    m.set_edge(m.idx(3, 5), E, 2, -1)                        # kelp between (3, 5) and (4, 5)
    assert not check(m, idx, body)                           # round it is 5 steps
    m, idx = head_board()
    put_part(m, 2, 5)
    m.set_edge(m.idx(3, 5), E, 3, 4)                         # a portal we haven't seen the exit of
    assert not check(m, idx, body)


def test_unseen_edge_on_the_route_is_usable():
    m, idx = head_board(unseen=[(3, 5, E), (4, 5, W)])
    assert m.edge[m.idx(3, 5) * 4 + E] == 0
    body = tiles(m, ROW6)
    put_part(m, 2, 5)
    known_length(4)
    assert check(m, idx, body)


def test_two_step_sprint_through_a_linked_portal():
    m, idx = head_board()
    m.set_edge(idx, E, 3, 1)
    m.set_edge(m.idx(7, 7), E, 3, 1)
    body = south(m)
    put_part(m, 8, 8)                                        # (8, 7), the exit, then (5, 5)
    known_length(3)
    assert seen_of(m, body, idx, 8, 8) == 7
    assert check(m, idx, body)
    known_length(2)
    assert not check(m, idx, body)


def test_enemy_across_the_board_edge():
    m, idx = head_board()
    edge_idx = m.idx(0, 5)
    body = tiles(m, [(3, 5), (2, 5), (1, 5)])
    put_part(m, 15, 5)                                       # next to (0, 5) across the edge
    known_length(2)
    assert check(m, edge_idx, body)
    known_length(3)
    assert not check(m, edge_idx, body)
    # 2 steps across the top edge: (5, 14) -> (5, 15) -> (5, 0)
    m, idx = head_board()
    top = m.idx(5, 0)
    body = tiles(m, [(9, 0), (8, 0), (7, 0), (6, 0)])
    put_part(m, 5, 14)
    known_length(3)
    assert seen_of(m, body, top, 5, 14) == 4
    assert check(m, top, body)


# --- enemy_check: per-turn cache ---

def count_reaches(monkeypatch):
    made = []
    real = safety._can_reach

    def counting(*args):
        made.append(args)
        return real(*args)

    monkeypatch.setattr(safety, "_can_reach", counting)
    return made


def test_enemy_check_caches_per_turn(monkeypatch):
    m, idx = head_board()
    body = south(m)
    put_part(m, 5, 4)
    known_length(2)
    made = count_reaches(monkeypatch)
    safety.clear_cache()
    assert safety.enemy_check(m, idx, 5, body, pol=NORMAL)
    assert safety.enemy_check(m, idx, 5, body, pol=NORMAL)
    assert len(made) == 1
    assert safety.enemy_check(m, idx, 5, south(m, 6), pol=NORMAL)        # another body
    assert len(made) == 2
    safety.enemy_check(m, idx, 6, body, pol=NORMAL)                      # another round (no head seen then)
    safety.clear_cache()
    assert safety.enemy_check(m, idx, 5, body, pol=NORMAL)
    assert len(made) == 3


def test_enemy_check_cached_matches_uncached_on_random_states():
    import random
    rng = random.Random(3)
    for _ in range(60):
        m, _ = head_board(w=rng.randrange(6, 14), h=rng.randrange(6, 14))
        for _ in range(rng.randrange(m.n // 2)):
            m.set_edge(rng.randrange(m.n), rng.randrange(4), 2, -1)
        for k in range(rng.randrange(1, 4)):
            put_part(m, rng.randrange(m.w), rng.randrange(m.h), did=k)
            known_length(rng.randrange(1, 8), did=k)
        body = [rng.randrange(m.n)]
        for _ in range(rng.randrange(1, 8)):
            body.insert(0, m._geo_nbr[body[0] * 4 + rng.randrange(4)])
        queries = [m._geo_nbr[body[-1] * 4 + d] for d in range(4)] * 2
        rng.shuffle(queries)
        safety.clear_cache()
        cached = [safety.enemy_check(m, q, 5, body, pol=NORMAL) for q in queries]
        assert cached == [check(m, q, body) for q in queries]


# --- escape_check (spec 2026-09-30 §4): the tail half, split off after the last bite, walks out ---

EN, EE, ES, EW = 0, 1, 2, 3


def _open_board():
    return see_all(blank(12, 12))


def _line():
    """Final body (tail first) straight up from (5,5): the child's head is (5,5), facing S."""
    return [(5, 5), (5, 4), (5, 3), (5, 2)]


def test_escape_open_board_passes():
    m = _open_board()
    assert safety.escape_check(m, tiles(m, _line()), 1, pol=NORMAL) is True


def test_escape_needs_both_halves_at_least_two():
    m = _open_board()
    assert safety.escape_check(m, tiles(m, [(5, 5), (5, 4), (5, 3)]), 1, pol=NORMAL) is False


def test_escape_unknown_child_head_fails():
    m = _open_board()
    assert safety.escape_check(m, tiles(m, [None, (5, 4), (5, 3), (5, 2)]), 1, pol=NORMAL) is False


def test_escape_parent_tiles_block():
    # U shape: the child's head (5,5) touches the parent's head (6,5); past the parent is open water.
    m = blank(12, 12)
    carve(m, [(5, 5), (5, 6), (6, 6), (6, 5)] + [(x, y) for x in range(7, 12) for y in range(12)])
    assert safety.escape_check(m, tiles(m, [(5, 5), (5, 6), (6, 6), (6, 5)]), 1, pol=NORMAL) is False


def test_escape_models_first_turn_step_order():
    m = _open_board()
    F = tiles(m, _line())
    assert safety.escape_check(m, F, 1, pol=NORMAL) is True
    safety.clear_cache()
    for d in (EE, ES, EW):
        m.set_edge(m.idx(5, 6), d, 2, -1)      # (5,6), straight ahead of the child, is a 1-tile nook
    assert safety.escape_check(m, F, 1, pol=NORMAL) is False   # first_turn_dir would step into it


def test_escape_ignores_enemy_heads_that_could_reach_the_step(monkeypatch):
    # user 2026-09-30: other dragons will have moved by the split; they must not count
    m = _open_board()
    monkeypatch.setattr(safety, "enemy_check", lambda *a, **k: True)
    assert safety.escape_check(m, tiles(m, _line()), 1, pol=NORMAL) is True


def _only_step_south():
    """_line() on an open board, with kelp E and W of the child's head (5,5): its only first step is S to (5,6)."""
    m = _open_board()
    for d in (EE, EW):
        m.set_edge(m.idx(5, 5), d, 2, -1)
    return m


def test_escape_ignores_a_dragon_on_the_first_step():
    m = _only_step_south()
    m.occ[m.idx(5, 6)] = pack_occ(1, 0, 0, 9)      # seen this round; it will have moved by the split
    assert safety.escape_check(m, tiles(m, _line()), 1, pol=NORMAL) is True


def test_escape_ignores_dragons_round_the_first_step():
    # the #146 case: dragons next to the child's first step walled its whole room search in
    m = _only_step_south()
    for xy in [(4, 6), (6, 6), (5, 7)]:
        m.occ[m.idx(*xy)] = pack_occ(1, 0, 0, 9)
    assert safety.escape_check(m, tiles(m, _line()), 1, pol=NORMAL) is True


def _fog_strip(n):
    """Dead end x=3, y 4..7 (the final body), then a 1-wide strip east along y=7 from x=4 to x=3+n
    whose far end leads somewhere unseen. The child's head (3,7) faces S (kelp), then W (kelp),
    then steps E into the strip: its room search reaches n-1 tiles and meets fog."""
    m = blank(16, 12)
    open_xy = [(3, 4), (3, 5), (3, 6), (3, 7)] + [(x, 7) for x in range(4, 4 + n)]
    carve(m, open_xy, unseen=[(3 + n, 7, EE)])
    return m, tiles(m, [(3, 7), (3, 6), (3, 5), (3, 4)])


def test_escape_fog_counts_as_room_after_enough_tiles():
    m, F = _fog_strip(hyperparameters.ESCAPE_FOG_TILES + 1)      # reaches ESCAPE_FOG_TILES tiles
    assert safety.escape_check(m, F, 1, pol=NORMAL) is True


def test_escape_fog_before_enough_tiles_fails():
    m, F = _fog_strip(hyperparameters.ESCAPE_FOG_TILES)          # one tile short
    assert safety.escape_check(m, F, 1, pol=NORMAL) is False



# --- reported_danger: enemy heads reported by sonar (spec docs/specs/2026-10-02-sonar.md §6) ---

def _reported(m, xys):
    import intel
    intel.board.reported = [m.idx(x, y) for x, y in xys]


def test_reported_danger_within_vision_radius_only():
    from mapping import Map
    m = Map(20, 20)
    _reported(m, [(10, 10)])
    assert safety.reported_danger(m, m.idx(13, 13))          # Chebyshev 3: it could see her
    assert safety.reported_danger(m, m.idx(7, 12))
    assert not safety.reported_danger(m, m.idx(14, 10))      # 4
    assert not safety.reported_danger(m, m.idx(10, 6))


def test_reported_danger_wraps_round_the_map():
    from mapping import Map
    m = Map(20, 20)
    _reported(m, [(18, 1)])
    assert safety.reported_danger(m, m.idx(1, 18))           # dx = dy = 3 across the edges
    assert not safety.reported_danger(m, m.idx(2, 18))       # dx = 4 across the edge


def test_reported_danger_no_reports_or_unknown_tile():
    from mapping import Map
    m = Map(20, 20)
    assert not safety.reported_danger(m, m.idx(10, 10))
    _reported(m, [(10, 10)])
    assert not safety.reported_danger(m, -1)


def test_queen_enemy_check_flags_reported_danger_with_no_enemy_in_view():
    from mapping import Map
    from policy import QUEEN
    m = Map(20, 20)
    _reported(m, [(10, 10)])
    assert m.enemy_view == []
    assert safety.enemy_check(m, m.idx(12, 12), 1, [m.idx(12, 14), m.idx(12, 13)], pol=QUEEN) is True
    assert safety.enemy_check(m, m.idx(14, 12), 1, [m.idx(14, 14), m.idx(14, 13)], pol=QUEEN) is False
    assert safety.enemy_check_pre(m, m.idx(12, 12), 1, [], [], pol=QUEEN) is True
    assert safety.enemy_check_pre(m, m.idx(12, 12), 1, [], [], pol=QUEEN, reported=False) is False


def test_normal_enemy_check_ignores_reports():
    from mapping import Map
    m = Map(20, 20)
    _reported(m, [(10, 10)])
    assert safety.enemy_check(m, m.idx(12, 12), 1, [m.idx(12, 14), m.idx(12, 13)], pol=NORMAL) is False
    assert safety.enemy_check_pre(m, m.idx(12, 12), 1, [], [], pol=NORMAL) is False


def test_reported_danger_leaves_the_enemy_cache_alone():
    from mapping import Map
    from policy import QUEEN
    safety.clear_cache()
    m = Map(20, 20)
    m.enemy_view = [m.idx(0, 0)]                             # something in view, so the cache is used
    _reported(m, [(10, 10)])
    assert safety.enemy_check(m, m.idx(12, 12), 1, [], pol=QUEEN) is True
    assert safety._enemy_cache == {}
