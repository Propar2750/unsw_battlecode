import decisions
import hyperparameters
import pathfinding
from decisions import fallback_dir, find_nearest_pearl
from mapping import Map, pack_occ
from trapboard import blank, carve, put_pearl, put_spawn, see_all, stamp_self, tiles

N, E, S, W = 0, 1, 2, 3


def make(w=10, h=10):
    m = Map(w, h)
    m.last_seen = [1] * m.n          # whole board seen at round 1, no spawns known
    m.next_spawn = [-1] * m.n
    return see_all(m)                # every edge seen open, as around a real head


def body_at(m, xys_tail_first):
    b = tiles(m, xys_tail_first)
    stamp_self(m, b)
    return b


SOUTH_TAIL = [(5, 7), (5, 6), (5, 5)]      # head (5, 5) facing north


# --- nearest pearl (unchanged behaviour on open boards) ---

def test_no_pearl_returns_none():
    m = make()
    assert find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL)) is None


def test_bad_head_or_no_body_returns_none():
    m = make()
    put_pearl(m, 5, 3)
    assert find_nearest_pearl(m, -1, 1, body_at(m, SOUTH_TAIL)) is None
    assert find_nearest_pearl(m, m.idx(5, 5), 1, []) is None


def test_existing_pearl_nearest_wins():
    m = make()
    put_pearl(m, 5, 2)               # 3 north
    put_pearl(m, 7, 5)               # 2 east
    assert find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL)) == (m.idx(7, 5), 2, E)


def test_future_spawn_counts_if_due_when_we_arrive():
    m = make()
    put_spawn(m, 5, 2, 3)            # 3 steps: our 3rd step is in round 1 + 2 = 3
    assert find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL)) == (m.idx(5, 2), 3, N)


def test_future_spawn_too_late_is_skipped():
    m = make()
    put_spawn(m, 5, 2, 4)            # spawns one round after we'd step on it
    put_pearl(m, 9, 5)
    assert find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL)) == (m.idx(9, 5), 4, E)


def test_kelp_is_not_crossed():
    m = make()
    put_pearl(m, 6, 5)
    m.set_edge(m.idx(5, 5), E, 2, -1)            # kelp on our east side
    _, dist, _ = find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL))
    assert dist == 3                             # around the kelp


def test_other_dragon_seen_now_blocks():
    m = make()
    put_pearl(m, 5, 3)
    m.occ[m.idx(5, 4)] = pack_occ(1, 0, 0, 9)
    _, dist, fd = find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL))
    assert dist == 4 and fd in (E, W)


def test_own_neck_blocks_but_tail_frees():
    m = make()
    body = body_at(m, SOUTH_TAIL)
    put_pearl(m, 5, 6)                           # under our neck: not reachable at t=1
    put_pearl(m, 2, 2)                           # farther (6 steps), still within PEARL_RADIUS
    idx, dist, _ = find_nearest_pearl(m, m.idx(5, 5), 1, body)
    assert idx == m.idx(5, 6) and dist == 3      # loop round and come back once it's free


# --- search radius and known pearl tiles ---

def test_pearl_exactly_radius_steps_away_is_found():
    m = make(20, 20)
    put_pearl(m, 5 + hyperparameters.PEARL_RADIUS, 5)
    got = find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL))
    assert got == (m.idx(12, 5), 7, E)


def test_pearl_one_step_past_radius_is_none():
    m = make(20, 20)
    put_pearl(m, 5 + hyperparameters.PEARL_RADIUS + 1, 5)
    assert find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL)) is None


def test_radius_is_walking_distance_not_board_distance():
    m = make(20, 20)
    for y in range(3, 8):
        m.set_edge(m.idx(6, y), E, 2, -1)          # kelp wall between x=6 and x=7, y 3..7
    put_pearl(m, 8, 5)                             # 3 tiles east, 9 steps round the wall
    pathfinding.clear_cache()
    assert find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL)) is None
    assert pathfinding.bfs(m, m.idx(5, 5), 1).dist_to(m.idx(8, 5)) == 9


def test_no_pearl_tiles_returns_none_without_searching():
    m = make()
    head = m.idx(5, 5)
    pathfinding.clear_cache()
    assert find_nearest_pearl(m, head, 1, body_at(m, SOUTH_TAIL)) is None
    assert pathfinding.bfs(m, head, 1, max_dist=0).order == [head]   # only the start tile


# --- trap avoidance ---

POCKET = [(6, 1), (6, 2), (6, 3)]                 # 1-wide dead end, mouth at (6, 4)
UP_TO_POCKET = [(6, 8), (6, 7), (6, 6)]           # head (6, 6) facing north


def kelp_pocket(m):
    for x, y in POCKET:
        m.set_edge(m.idx(x, y), E, 2, -1)
        m.set_edge(m.idx(x, y), W, 2, -1)
    m.set_edge(m.idx(6, 1), N, 2, -1)
    return m


def test_skips_nearer_trap_pearl_for_farther_safe_one():
    m = kelp_pocket(see_all(blank()))
    put_pearl(m, 6, 2)                            # 4 away, inside the pocket
    put_pearl(m, 1, 6)                            # 5 away, open ground
    got = find_nearest_pearl(m, m.idx(6, 6), 1, body_at(m, UP_TO_POCKET))
    assert got == (m.idx(1, 6), 5, W)


def test_trap_only_pearl_gives_none():
    m = kelp_pocket(see_all(blank()))
    put_pearl(m, 6, 2)
    assert find_nearest_pearl(m, m.idx(6, 6), 1, body_at(m, UP_TO_POCKET)) is None


def test_stops_after_max_candidates(monkeypatch):
    monkeypatch.setattr(decisions, "MAX_CANDIDATES", 1)
    m = kelp_pocket(see_all(blank()))
    put_pearl(m, 6, 2)
    put_pearl(m, 1, 6)
    assert find_nearest_pearl(m, m.idx(6, 6), 1, body_at(m, UP_TO_POCKET)) is None


def test_enemy_pocket_pearl_is_skipped():
    m = see_all(blank())
    for x, y in [(5, 1), (5, 2), (5, 3), (7, 1), (7, 2), (7, 3), (6, 0)]:
        m.occ[m.idx(x, y)] = pack_occ(1, 0, 0, 9)
    put_pearl(m, 6, 2)
    put_pearl(m, 1, 6)
    got = find_nearest_pearl(m, m.idx(6, 6), 1, body_at(m, UP_TO_POCKET))
    assert got[0] == m.idx(1, 6)


def room_and_corridor():
    """A seen room x 0..5 plus a corridor y=5 x 6..9 whose far end leads into unseen space."""
    m = blank()
    room = [(x, y) for x in range(6) for y in range(12)]
    corridor = [(x, 5) for x in range(6, 10)]
    carve(m, room + corridor, unseen=[(9, 5, E)])
    return m


def test_prefers_farther_tier1_over_nearer_tier2():
    m = room_and_corridor()
    put_pearl(m, 8, 5)                            # 3 away, only exit is unseen
    put_pearl(m, 5, 9)                            # 4 away, in the seen room
    got = find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, [(3, 5), (4, 5), (5, 5)]))
    assert got == (m.idx(5, 9), 4, S)


def test_takes_tier2_when_first_step_stays_known_safe():
    m = room_and_corridor()
    put_pearl(m, 8, 5)
    got = find_nearest_pearl(m, m.idx(2, 5), 1, body_at(m, [(0, 5), (1, 5), (2, 5)]))
    assert got == (m.idx(8, 5), 6, E)


def test_tier2_refused_when_first_step_enters_unseen_corridor():
    m = room_and_corridor()
    put_pearl(m, 8, 5)
    # one step east puts the head in the corridor: the only way on is unseen
    assert find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, [(3, 5), (4, 5), (5, 5)])) is None


def test_dilemma_style_corridor_end_just_out_of_view():
    """1-wide corridor north from (6, 7) to (6, 0); (6, 0)'s sides and top unseen."""
    m = blank()
    room = [(x, y) for x in range(12) for y in range(7, 11)]   # y=11 would wrap onto (6, 0)
    corridor = [(6, y) for y in range(0, 7)]
    carve(m, room + corridor, unseen=[(6, 0, N), (6, 0, E), (6, 0, W)])
    put_pearl(m, 6, 2)
    body = body_at(m, [(6, 9), (6, 8), (6, 7)])       # heading north into the corridor
    assert find_nearest_pearl(m, m.idx(6, 7), 1, body) is None


# --- fallback_dir ---

MOUTH = [(6, 6), (6, 5), (6, 4)]                  # head at the pocket mouth, facing north


def test_fallback_keeps_heading_in_open_ground():
    m = see_all(blank())
    assert fallback_dir(m, body_at(m, UP_TO_POCKET), m.idx(6, 6), 1, N) == N


def test_fallback_turns_away_from_kelp_pocket():
    m = kelp_pocket(see_all(blank()))
    assert fallback_dir(m, body_at(m, MOUTH), m.idx(6, 4), 1, N) in (E, W)


def test_fallback_turns_away_from_enemy_pocket():
    m = see_all(blank())
    for x, y in [(5, 1), (5, 2), (5, 3), (7, 1), (7, 2), (7, 3), (6, 0)]:
        m.occ[m.idx(x, y)] = pack_occ(1, 0, 0, 9)
    assert fallback_dir(m, body_at(m, MOUTH), m.idx(6, 4), 1, N) in (E, W)


def test_fallback_no_safe_step():
    m = see_all(blank())
    h = m.idx(6, 6)
    for d in range(4):
        m.set_edge(h, d, 2, -1)
    assert fallback_dir(m, body_at(m, UP_TO_POCKET), h, 1, N) == -1
    assert fallback_dir(m, [], -1, 1, N) == -1


def test_fallback_without_body_takes_first_safe():
    m = see_all(blank())
    m.set_edge(m.idx(6, 6), N, 2, -1)
    assert fallback_dir(m, [], m.idx(6, 6), 1, N) == E


def test_fallback_all_unsafe_picks_most_room():
    m = blank()
    # head at (5, 5) facing north; west leads to a 2-tile pocket, east to a 4-tile pocket
    carve(m, [(3, 5), (4, 5), (5, 5), (6, 5), (7, 5), (8, 5), (9, 5), (5, 6), (5, 7)])
    body = body_at(m, [(5, 7), (5, 6), (5, 5)])
    assert fallback_dir(m, body, m.idx(5, 5), 1, N) == E


def test_fallback_nothing_passes_picks_roomiest_under_room_tiles():
    # 1-wide corridor y=1, x=0..130, head (90, 1) facing north into kelp, body from the south.
    # West: 90 tiles, east: 40; both dead ends under ROOM_TILES, so both fail.
    m = blank(150, 5)
    carve(m, [(x, 1) for x in range(131)] + [(90, 2), (90, 3)])
    body = body_at(m, [(90, 3), (90, 2), (90, 1)])
    h = m.idx(90, 1)
    decisions.clear_cache()
    for d in (E, W):
        safe, room = decisions._safety(m, body, [m.nbr[h * 4 + d]], 1, False, eat=False)
        assert not safe and room < hyperparameters.ROOM_TILES
    assert fallback_dir(m, body, h, 1, N) == W               # heading order would try E first


# --- the per-turn safety budget: fallback_dir keeps its reserve ---

def budget_corridor():
    """1-wide corridor y=1, x=30..120 (91 tiles, under ROOM_TILES, so every check fails),
    head (90, 1) facing north into kelp, body from the south. West: 60 tiles, east: 30.
    Four pearls around the head, so find_nearest_pearl runs many failing checks."""
    m = blank(150, 5)
    carve(m, [(x, 1) for x in range(30, 121)] + [(90, 2), (90, 3)])
    body = body_at(m, [(90, 3), (90, 2), (90, 1)])
    for x in (92, 88, 94, 86):
        put_pearl(m, x, 1)
    return m, body, m.idx(90, 1)


def small_budget(monkeypatch, reserve):
    # With the real numbers, four failing pearl checks here spend only ~170 tiles;
    # scale the budget down so they run out of their share.
    monkeypatch.setattr(decisions, "SAFETY_BUDGET", 150)
    monkeypatch.setattr(decisions, "FALLBACK_RESERVE", reserve)


def test_fallback_still_has_its_reserve_after_pearl_checks_used_their_share(monkeypatch):
    small_budget(monkeypatch, 100)
    m, body, h = budget_corridor()
    pathfinding.clear_cache()
    decisions.clear_cache()
    assert find_nearest_pearl(m, h, 1, body) is None
    assert decisions._safety_spent == 50                     # the pearl checks hit their share
    assert fallback_dir(m, body, h, 1, N) == W               # reserve: both sides measured
    assert decisions._safety_spent <= decisions.SAFETY_BUDGET


def test_without_the_reserve_fallback_could_not_measure_room(monkeypatch):
    small_budget(monkeypatch, 0)
    m, body, h = budget_corridor()
    pathfinding.clear_cache()
    decisions.clear_cache()
    assert find_nearest_pearl(m, h, 1, body) is None
    assert decisions._safety_spent == decisions.SAFETY_BUDGET
    assert fallback_dir(m, body, h, 1, N) == E               # nothing left: first direction


def test_no_budget_hit_means_same_decisions_as_unlimited(monkeypatch):
    m, body, h = budget_corridor()
    pathfinding.clear_cache()
    decisions.clear_cache()
    fallback = fallback_dir(m, body, h, 1, N)                # fallback alone stays within budget
    assert decisions._safety_spent < decisions.SAFETY_BUDGET
    monkeypatch.setattr(decisions, "SAFETY_BUDGET", 10 ** 9)
    decisions.clear_cache()
    assert fallback_dir(m, body, h, 1, N) == fallback == W
