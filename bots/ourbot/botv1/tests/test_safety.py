import decisions
import hyperparameters
from decisions import final_body, goal_is_safe
from mapping import pack_occ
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


# --- goal_is_safe: kelp traps ---

def dead_end_board():
    """Corridor y=5 from x=2 to x=7, then a 3-deep dead end turning south at x=8."""
    m = blank()
    carve(m, [(x, 5) for x in range(2, 9)] + [(8, 6), (8, 7)])
    return m


def test_dead_end_fails_even_with_free_neighbours_at_arrival():
    m = dead_end_board()
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5), (7, 5)])
    assert m.nbr[m.idx(7, 5) * 4 + E] == m.idx(8, 5)       # a free tile right after eating
    for known_only in (True, False):
        assert not goal_is_safe(m, body, path, 1, known_only)


def test_open_ground_passes_by_loop():
    m = see_all(blank())
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5)])
    assert goal_is_safe(m, body, path, 1, True)


def ring(m, x0, y0, size):
    """Tiles on the border of a size x size square, clockwise from the top left."""
    top = [(x0 + i, y0) for i in range(size)]
    right = [(x0 + size - 1, y0 + i) for i in range(1, size)]
    bottom = [(x0 + i, y0 + size - 1) for i in range(size - 2, -1, -1)]
    left = [(x0, y0 + i) for i in range(size - 2, 0, -1)]
    return top + right + bottom + left


def test_tight_loop_passes_by_following_the_trail(monkeypatch):
    monkeypatch.setattr(decisions, "CYCLE_SLACK", 100)      # the loop proof alone can't pass it
    m = blank()
    r = ring(m, 2, 2, 4)                                     # 12-tile 1-wide loop
    carve(m, r)
    body = tiles(m, r[0:5])                                  # tail first, moving clockwise
    path = tiles(m, [r[5]])
    assert goal_is_safe(m, body, path, 1, True)


def test_unknown_body_tile_blocks_trail_proof_beyond_it(monkeypatch):
    monkeypatch.setattr(decisions, "CYCLE_SLACK", 100)
    m = blank()
    r = ring(m, 2, 2, 4)
    carve(m, r)
    body = tiles(m, r[0:4] + [None])                         # final segment 1 unknown
    path = tiles(m, [r[5]])
    assert not goal_is_safe(m, body, path, 1, True)


def test_unseen_corridor_fails_known_passes_optimistic():
    m = blank()
    # dead-end board, but the edge out of the far end is unseen and leads to unseen space
    carve(m, [(x, 5) for x in range(2, 9)] + [(8, 6), (8, 7)], unseen=[(8, 7, S)])
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5), (7, 5)])
    assert not goal_is_safe(m, body, path, 1, True)
    assert goal_is_safe(m, body, path, 1, False)


def test_empty_body_or_unknown_head_is_unsafe():
    m = see_all(blank())
    assert not goal_is_safe(m, [], tiles(m, [(1, 1)]), 1, False)
    assert not goal_is_safe(m, tiles(m, [(1, 1), None]), [], 1, False)


# --- goal_is_safe: traps made of other dragons ---

LINE = [(1, 1), (2, 1), (3, 1)]
AROUND = [(0, 1), (4, 1), (1, 0), (2, 0), (3, 0), (1, 2), (2, 2), (3, 2)]


def dragon_box(m, now, walls, team=1, seen=None):
    seen = now if seen is None else seen
    for x, y in walls:
        i = m.idx(x, y)
        m.occ[i] = pack_occ(team, 0, 0, 9)
        m.last_seen[i] = seen


def test_open_ground_closed_off_by_enemies_fails():
    m = see_all(blank(now=5))
    dragon_box(m, 5, AROUND)
    body = tiles(m, LINE[:2])
    path = tiles(m, LINE[2:])
    assert not goal_is_safe(m, body, path, 5, True)
    assert not goal_is_safe(m, body, path, 5, False)


def test_enemies_seen_last_round_do_not_block():
    m = see_all(blank(now=5))
    dragon_box(m, 5, AROUND, seen=4)
    body = tiles(m, LINE[:2])
    path = tiles(m, LINE[2:])
    assert goal_is_safe(m, body, path, 5, True)


def test_pocket_of_kelp_and_friendly_body_fails():
    m = see_all(blank(now=5))
    m.my_team = 0
    dragon_box(m, 5, AROUND[:4], team=0)                    # friendly on the left and top
    for x, y in AROUND[4:]:                                  # kelp between the line and the rest
        for d in range(4):
            if m._geo_nbr[m.idx(x, y) * 4 + d] in {m.idx(*p) for p in LINE}:
                m.set_edge(m.idx(x, y), d, 2, -1)
    body = tiles(m, LINE[:2])
    path = tiles(m, LINE[2:])
    assert not goal_is_safe(m, body, path, 5, True)


def test_long_dead_end_fails_however_many_tiles():
    m = blank(20, 20)
    carve(m, [(x, 5) for x in range(2, 18)])               # 16-tile 1-wide dead end both ways
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5)])
    assert not goal_is_safe(m, body, path, 1, True)


def test_two_wide_pocket_is_survivable_if_long_enough():
    m = blank(20, 20)
    pocket = [(x, y) for x in range(2, 12) for y in (5, 6)]  # 10 x 2: a 20-tile loop round it
    carve(m, pocket)
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5)])
    assert goal_is_safe(m, body, path, 1, True)


def test_small_loop_is_not_enough_for_a_long_snake():
    m = blank(20, 20)
    box = [(x, y) for x in range(2, 5) for y in (5, 6)]      # 3 x 2: loop of 6
    carve(m, box)
    body = tiles(m, [(2, 6), (2, 5), (3, 5)])                # L = 3, eats -> 4, needs a loop of 6
    assert goal_is_safe(m, body, tiles(m, [(4, 5)]), 1, True)
    carve(m, box)
    long_body = tiles(m, [(3, 6), (2, 6), (2, 5), (3, 5)])  # L = 4, eats -> 5, needs 7 > 6
    assert not goal_is_safe(m, long_body, tiles(m, [(4, 5)]), 1, True)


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
    decisions.clear_cache()
    made = count_searches(monkeypatch)
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5)])
    first = decisions._safety(m, body, path, 1, True)
    assert decisions._safety(m, body, path, 1, True) == first
    assert goal_is_safe(m, body, path, 1, True) == first[0]
    assert len(made) == 1


def test_same_final_body_by_another_route_shares_the_result(monkeypatch):
    # the key is the final body, not the arguments that led to it
    m = see_all(blank())
    decisions.clear_cache()
    made = count_searches(monkeypatch)
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    step = tiles(m, [(5, 5)])
    a = decisions._safety(m, body, step, 1, True, eat=True)                     # grows to 4
    b = decisions._safety(m, tiles(m, [(1, 5)]) + body, step, 1, True, eat=False)
    assert a == b and len(made) == 1


def test_any_change_of_state_runs_a_new_search(monkeypatch):
    m = see_all(blank())
    decisions.clear_cache()
    made = count_searches(monkeypatch)
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5)])
    goal_is_safe(m, body, path, 1, True)
    goal_is_safe(m, body, path, 1, True, eat=False)                    # other final body
    goal_is_safe(m, body, tiles(m, [(4, 4)]), 1, True)                 # other final body
    goal_is_safe(m, body, path, 1, False)                              # known_only
    goal_is_safe(m, body, path, 2, True)                               # now
    goal_is_safe(m, body, path, 2, True)                               # (cached)
    goal_is_safe(see_all(blank()), body, path, 2, True)                # Map
    assert len(made) == 6
    decisions.clear_cache()
    goal_is_safe(m, body, path, 1, True)
    assert len(made) == 7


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
            queries.append((path, rng.random() < 0.5, rng.random() < 0.5))
        queries += queries                                   # every state asked twice
        rng.shuffle(queries)
        decisions.clear_cache()
        cached = [decisions._safety(m, body, p, 1, k, e) for p, k, e in queries]
        fresh = []
        for p, k, e in queries:
            decisions.clear_cache()
            fresh.append(decisions._safety(m, body, p, 1, k, e))
        assert cached == fresh


# --- the 100-tile rule (c) ---

def snake_board(length=210, w=40, h=40):
    """Open, fully seen board with a snake laid in rows from (0, 0), tail first, head last.

    Returns (m, body). The loop proof needs length + CYCLE_SLACK tiles, and the
    tail is rows away from the head, so neither trail nor loop can close
    within ROOM_TILES tiles.
    """
    m = see_all(blank(w, h))
    xys = []
    for i in range(length):
        y, x = divmod(i, w)
        xys.append((x if y % 2 == 0 else w - 1 - x, y))
    return m, tiles(m, xys)


def test_big_open_region_passes_by_room_and_stops_at_room_tiles(monkeypatch):
    m, body = snake_board()
    head = body[-1]
    step = m.nbr[head * 4 + S]
    decisions.clear_cache()
    safe, count = decisions._safety(m, body, [step], 1, True, eat=False)
    assert safe and count == hyperparameters.ROOM_TILES
    # without the rule the same state needs many more tiles before trail or loop proves it
    monkeypatch.setattr(hyperparameters, "ROOM_TILES", 10 ** 9)
    decisions.clear_cache()
    safe, count = decisions._safety(m, body, [step], 1, True, eat=False)
    assert count > 2 * 100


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


def test_pocket_under_room_tiles_still_fails():
    m, body = corridor_board(90)
    for known_only in (True, False):
        decisions.clear_cache()
        safe, count = decisions._safety(m, body, [], 1, known_only, eat=False)
        assert not safe and count < hyperparameters.ROOM_TILES


def test_room_through_unseen_edges_fails_known_only_passes_optimistic():
    m, body = corridor_board(120, seen=False)
    decisions.clear_cache()
    safe, count = decisions._safety(m, body, [], 1, True, eat=False)
    assert not safe and count < 10                           # only the seen stub counts
    assert goal_is_safe(m, body, [], 1, False, eat=False)    # unseen edges open: 120 tiles


def test_same_room_fully_seen_passes_known_only():
    m, body = corridor_board(120)
    decisions.clear_cache()
    assert goal_is_safe(m, body, [], 1, True, eat=False)     # known risk: a long dead end passes


# --- a failed known-only check answers the optimistic one ---

def test_failed_known_only_in_fully_seen_pocket_answers_optimistic(monkeypatch):
    m = dead_end_board()                                     # every edge of the pocket seen
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5), (7, 5)])
    decisions.clear_cache()
    fresh = decisions._safety(m, body, path, 1, False)       # optimistic, searched on its own
    decisions.clear_cache()
    made = count_searches(monkeypatch)
    known = decisions._safety(m, body, path, 1, True)
    assert not known[0]
    assert decisions._safety(m, body, path, 1, False) == fresh == known
    assert len(made) == 1                                    # the optimistic check was a cache hit


def test_pocket_with_unseen_edge_still_runs_optimistic_search(monkeypatch):
    m = blank()
    carve(m, [(x, 5) for x in range(2, 9)] + [(8, 6), (8, 7)], unseen=[(8, 7, S)])
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5), (7, 5)])
    decisions.clear_cache()
    made = count_searches(monkeypatch)
    assert not decisions._safety(m, body, path, 1, True)[0]
    assert decisions._safety(m, body, path, 1, False)[0]     # crosses the unseen edge
    assert len(made) == 2


def test_passed_known_only_check_is_not_copied(monkeypatch):
    m = see_all(blank())
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5)])
    decisions.clear_cache()
    made = count_searches(monkeypatch)
    assert decisions._safety(m, body, path, 1, True)[0]
    decisions._safety(m, body, path, 1, False)
    assert len(made) == 2


# --- the per-turn tile budget ---

def test_check_cut_short_at_the_limit_is_unsafe_and_not_cached(monkeypatch):
    m, body = corridor_board(120)                            # passes by room when run in full
    decisions.clear_cache()
    made = count_searches(monkeypatch)
    assert decisions._safety(m, body, [], 1, True, eat=False, limit=50) == (False, 50)
    assert decisions._safety_spent == 50
    assert not goal_is_safe(m, body, [], 1, True, eat=False, limit=60)   # 10 left: cut again
    assert decisions._safety_spent == 60
    assert len(made) == 2                                    # the cut result was not cached
    # a later caller with budget left runs it in full, and that result is cached
    assert decisions._safety(m, body, [], 1, True, eat=False) == (True, hyperparameters.ROOM_TILES)
    assert decisions._safety(m, body, [], 1, True, eat=False, limit=0) == (True, 100)
    assert len(made) == 3


def test_cut_short_known_only_is_not_copied_to_optimistic(monkeypatch):
    m, body = corridor_board(90)                             # fails in full, fully seen
    decisions.clear_cache()
    made = count_searches(monkeypatch)
    assert decisions._safety(m, body, [], 1, True, eat=False, limit=20) == (False, 20)
    safe, count = decisions._safety(m, body, [], 1, False, eat=False)
    assert not safe and count > 20 and len(made) == 2


def test_room_tiles_reached_within_budget_still_passes():
    m, body = corridor_board(120)
    decisions.clear_cache()
    assert decisions._safety(m, body, [], 1, True, eat=False, limit=100) == (True, 100)
    decisions.clear_cache()                                  # spend some first, then exactly enough
    assert decisions._safety(m, body, [], 1, False, eat=False, limit=30) == (False, 30)
    assert decisions._safety(m, body, [], 1, True, eat=False, limit=130) == (True, 100)
    assert decisions._safety_spent == 130


def test_nothing_left_returns_at_once(monkeypatch):
    m, body = corridor_board(120)
    decisions.clear_cache()
    made = count_searches(monkeypatch)
    decisions._safety(m, body, [], 1, True, eat=False, limit=40)
    assert decisions._safety(m, body, [], 1, False, eat=False, limit=40) == (False, 0)
    assert not goal_is_safe(m, body, [], 1, True, eat=False, limit=10)
    assert len(made) == 1 and decisions._safety_spent == 40


def test_spend_resets_on_new_round_or_map(monkeypatch):
    m, body = corridor_board(120)
    decisions.clear_cache()
    decisions._safety(m, body, [], 1, True, eat=False, limit=40)
    assert decisions._safety(m, body, [], 1, False, eat=False, limit=40) == (False, 0)
    assert decisions._safety(m, body, [], 2, False, eat=False, limit=40) == (False, 40)  # new round
    other, _ = corridor_board(120)
    assert decisions._safety(other, body, [], 2, False, eat=False, limit=40) == (False, 40)  # new Map
    decisions.clear_cache()
    assert decisions._safety_spent == 0


def test_default_limit_is_the_whole_budget(monkeypatch):
    monkeypatch.setattr(decisions, "SAFETY_BUDGET", 30)
    m, body = corridor_board(120)
    decisions.clear_cache()
    assert decisions._safety(m, body, [], 1, True, eat=False) == (False, 30)
    assert not goal_is_safe(m, body, [], 1, False, eat=False)
