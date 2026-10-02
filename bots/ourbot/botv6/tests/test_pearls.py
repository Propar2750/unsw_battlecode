from policy import NORMAL
import enemy_length
import hyperparameters
import pathfinding
from mapping import Map, pack_occ
import pearls
from trapboard import blank, carve, put_pearl, put_spawn, see_all, stamp_self, tiles

N, E, S, W = 0, 1, 2, 3


def _first(m, head, got):
    """(idx, dist, first direction), after checking the returned path walks
    from head to idx in exactly dist steps. The planners return the whole
    path; most tests here only care where it starts."""
    if got is None:
        return None
    idx, dist, path = got
    assert len(path) == dist
    t = head
    for d in path:
        t = m.nbr[t * 4 + d]
    assert t == idx
    return idx, dist, path[0]


def find_nearest_pearl(m, head, now, body):
    return _first(m, head, pearls.find_nearest_pearl(m, head, now, body, pol=NORMAL))


def find_remembered_pearl(m, head, now, body):
    return _first(m, head, pearls.find_remembered_pearl(m, head, now, body, pol=NORMAL))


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
    put_pearl(m, 2, 2)                           # 6 steps: outside PEARL_RADIUS, a distractor only
    idx, dist, _ = find_nearest_pearl(m, m.idx(5, 5), 1, body)
    assert idx == m.idx(5, 6) and dist == 3      # loop round and come back once it's free


# --- search radius and known pearl tiles ---

def test_pearl_exactly_radius_steps_away_is_found():
    m = make(20, 20)
    r = hyperparameters.PEARL_RADIUS
    put_pearl(m, 5 + r, 5)
    got = find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL))
    assert got == (m.idx(5 + r, 5), r, E)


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


def test_prefers_farther_room_pearl_over_nearer_unknown():
    m = room_and_corridor()
    put_pearl(m, 8, 5)                            # 3 away, only exit is unseen
    put_pearl(m, 5, 9)                            # 4 away, in the seen room
    got = find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, [(3, 5), (4, 5), (5, 5)]))
    assert got == (m.idx(5, 9), 4, S)


def test_takes_unknown_pearl_when_first_step_is_room():
    m = room_and_corridor()
    put_pearl(m, 8, 5)
    got = find_nearest_pearl(m, m.idx(3, 5), 1, body_at(m, [(1, 5), (2, 5), (3, 5)]))
    assert got == (m.idx(8, 5), 5, E)


def test_unknown_pearl_refused_when_first_step_enters_unseen_corridor():
    m = room_and_corridor()
    put_pearl(m, 8, 5)
    # one step east puts the head in the corridor: the only way on is unseen
    assert find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, [(3, 5), (4, 5), (5, 5)])) is None


def test_unknown_pearl_one_step_away_is_never_taken():
    m = room_and_corridor()
    put_pearl(m, 8, 5)
    # the only step is the eat itself, which leaves no known room
    assert find_nearest_pearl(m, m.idx(7, 5), 1, body_at(m, [(5, 5), (6, 5), (7, 5)])) is None


def test_dilemma_style_corridor_end_just_out_of_view():
    """1-wide corridor north from (6, 7) to (6, 0); (6, 0)'s sides and top unseen."""
    m = blank()
    room = [(x, y) for x in range(12) for y in range(7, 11)]   # y=11 would wrap onto (6, 0)
    corridor = [(6, y) for y in range(0, 7)]
    carve(m, room + corridor, unseen=[(6, 0, N), (6, 0, E), (6, 0, W)])
    put_pearl(m, 6, 2)
    body = body_at(m, [(6, 9), (6, 8), (6, 7)])       # heading north into the corridor
    assert find_nearest_pearl(m, m.idx(6, 7), 1, body) is None


# --- enemy heads: the first step never goes where one would sprint into us ---

def enemy_head(m, x, y, now=1, length=2):
    """An enemy head (team 1, id 9) on (x, y) seen in round `now`, listed in m.enemy_view as
    Map.update would, with its known minimum length (enemy_length.enemies) set to `length`."""
    i = m.idx(x, y)
    m.occ[i] = pack_occ(1, 1, 0, 9)      # team 1 head
    m.last_seen[i] = now
    m.enemy_view.append(i)
    enemy_length.enemies.table[9] = (now, False, length)
    return i


LONG_EAST_TAIL = [(0, 5), (1, 5), (2, 5), (3, 5), (4, 5), (5, 5), (5, 4), (5, 3)]  # head (5, 3), len 8


def long_body(m):
    m.my_team = 0
    m.my_length = len(LONG_EAST_TAIL)
    return body_at(m, LONG_EAST_TAIL)


def test_first_step_next_to_enemy_head_goes_round():
    # replay botv1-vs-claudebot13 big_empty round 142: S was next to the enemy head, W reaches the same pearl
    m = make()
    body = long_body(m)
    put_pearl(m, 4, 2)                   # W then N, or N then W
    enemy_head(m, 5, 1)                  # next to (5, 2), our N step; sees 3 of us, is 2 long
    assert find_nearest_pearl(m, m.idx(5, 3), 1, body) == (m.idx(4, 2), 2, W)


def test_same_board_without_enemy_takes_bfs_order():
    m = make()
    body = long_body(m)
    put_pearl(m, 4, 2)
    assert find_nearest_pearl(m, m.idx(5, 3), 1, body) == (m.idx(4, 2), 2, N)


def test_pearl_on_the_dangerous_tile_is_not_a_first_step():
    m = make()
    body = long_body(m)
    put_pearl(m, 5, 2)                   # one step N, next to the enemy head
    enemy_head(m, 5, 1)
    assert find_nearest_pearl(m, m.idx(5, 3), 1, body) == (m.idx(5, 2), 3, E)   # round by E, N, W


def test_enemy_head_not_shorter_than_what_it_sees_is_ignored():
    m = make()
    body = body_at(m, SOUTH_TAIL)        # length 3: all of it in the head's view after N
    m.my_team = 0
    put_pearl(m, 5, 3)                   # 2 north, via (5, 4) next to the enemy head
    enemy_head(m, 6, 4, length=3)
    assert find_nearest_pearl(m, m.idx(5, 5), 1, body) == (m.idx(5, 3), 2, N)


def test_short_dragon_is_checked_too():
    m = make()
    body = body_at(m, SOUTH_TAIL)        # length 3: no length gate
    m.my_team = 0
    put_pearl(m, 5, 3)
    enemy_head(m, 6, 4, length=2)
    got = find_nearest_pearl(m, m.idx(5, 5), 1, body)
    assert got is not None and got[0] == m.idx(5, 3) and got[2] != N


# --- remembered pearls (find_remembered_pearl) ---



def big(now=10):
    """30x30 open board, all seen in round `now`, head (5, 5) facing north (len 3)."""
    m = see_all(blank(30, 30, now=now))
    return m, body_at(m, SOUTH_TAIL)


def test_remembered_pearl_beyond_pearl_radius():
    m, body = big()
    put_pearl(m, 13, 5)                  # 8 east
    assert find_nearest_pearl(m, m.idx(5, 5), 10, body) is None
    assert find_remembered_pearl(m, m.idx(5, 5), 10, body) == (m.idx(13, 5), 8, E)


def test_remembered_pearl_budget_counts_age():
    m, body = big(now=10)
    i = put_pearl(m, 13, 5)              # 8 steps
    m.last_seen[i] = 10 - 17             # 8 + 17 = 25: still counts
    assert find_remembered_pearl(m, m.idx(5, 5), 10, body) == (i, 8, E)
    m.last_seen[i] = 10 - 18             # 26: too old
    assert find_remembered_pearl(m, m.idx(5, 5), 10, body) is None


def test_remembered_pearl_radius():
    m, body = big()
    put_pearl(m, 5, 17)                  # 12 south, but our body is south: 14 steps round it
    put_pearl(m, 17, 5)                  # 12 east
    assert find_remembered_pearl(m, m.idx(5, 5), 10, body) == (m.idx(17, 5), 12, E)
    m.pearl[m.idx(17, 5)] = 0
    put_pearl(m, 18, 5)                  # 13 east: out of radius
    assert find_remembered_pearl(m, m.idx(5, 5), 10, body) is None


def test_remembered_pearl_skips_near_pearls_and_spawn_guesses():
    m, body = big()
    put_pearl(m, 8, 5)                   # 3 east: find_nearest_pearl's job
    put_spawn(m, 13, 5, 3)               # spawn due round 3 after we looked: a guess, not seen
    m.last_seen[m.idx(13, 5)] = 1
    assert find_remembered_pearl(m, m.idx(5, 5), 10, body) is None


def test_remembered_pearl_first_step_not_next_to_enemy_head():
    m, body = big()
    m.my_team = 0
    put_pearl(m, 5, 0)                   # 5 north: pearl search's job, so use 8 north
    m.pearl[m.idx(5, 0)] = 0
    put_pearl(m, 5, 27)                  # 8 north (wraps)
    enemy_head(m, 5, 3, now=10)          # 2 north: next to our N step (5, 4); sees all 3 of us
    got = find_remembered_pearl(m, m.idx(5, 5), 10, body)
    assert got is not None and got[0] == m.idx(5, 27) and got[2] != N


# --- whole paths, and the remembered budget in turns (free-step sprints) ---

def test_nearest_pearl_returns_the_whole_path():
    m = make()
    put_pearl(m, 7, 3)                   # 2 east, 2 north of the head
    idx, dist, path = pearls.find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL), pol=NORMAL)
    assert idx == m.idx(7, 3) and dist == 4 and len(path) == 4
    assert sorted(path) == [N, N, E, E]


LONG5 = [(5, 9), (5, 8), (5, 7), (5, 6), (5, 5)]    # head (5, 5) facing north, length 5: 2 free steps


def test_remembered_pearl_budget_counts_turns_not_steps():
    m = see_all(blank(30, 30, now=10))
    body = body_at(m, LONG5)
    i = put_pearl(m, 13, 5)              # 8 steps east = 4 turns at 2 free steps
    m.last_seen[i] = 10 - 21             # 4 + 21 = 25: still counts (8 + 21 = 29 would not)
    assert find_remembered_pearl(m, m.idx(5, 5), 10, body) == (i, 8, E)
    m.last_seen[i] = 10 - 22             # 4 + 22 = 26: too old
    assert find_remembered_pearl(m, m.idx(5, 5), 10, body) is None
