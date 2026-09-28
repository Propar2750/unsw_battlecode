import decisions
import hyperparameters
import pathfinding
from decisions import Explorer
from mapping import Map, pack_occ
from pathfinding import FOUND, TOO_COSTLY, UNREACHABLE
from trapboard import see_all, stamp_self, tiles

N, E, S, W = 0, 1, 2, 3


def make(w=21, h=21):
    """Every edge seen open (so safety checks find room), no tile seen yet."""
    m = Map(w, h)
    m.next_spawn = [-1] * m.n
    return see_all(m)


def see(m, xys, now=0):
    for x, y in xys:
        m.last_seen[m.idx(x, y)] = now


def body_at(m, xys_tail_first):
    b = tiles(m, xys_tail_first)
    stamp_self(m, b)
    return b


# 21x21: sector centres at x, y in (3, 10, 17). Head (8, 10) facing north, (10, 10) seen.
HEAD = (8, 10)
BODY = [(8, 12), (8, 11), (8, 10)]


def start(m=None):
    m = m or make()
    see(m, [(10, 10)])
    return m, Explorer(m), body_at(m, BODY), m.idx(*HEAD)


def count_astar(monkeypatch, codes=None, default=FOUND):
    """Wrap pathfinding.astar: record targets, and fake the code for targets in codes."""
    real = pathfinding.astar
    calls = []
    codes = codes or {}

    def fake(m, s, t, now, max_age=0, max_nodes=-1):
        calls.append(t)
        code = codes.get(t, default)
        return real(m, s, t, now, max_age, max_nodes) if code == FOUND else (code, None)

    monkeypatch.setattr(pathfinding, "astar", fake)
    return calls


# --- sectors ---

def test_sectors_11x11_are_7_and_4_wide():
    m = Map(11, 11)
    assert sorted(Explorer(m).centres) == sorted(m.idx(x, y) for y in (3, 9) for x in (3, 9))


def test_sectors_64x64_nine_7_wide_and_one_1_wide():
    m = Map(64, 64)
    xs = [3, 10, 17, 24, 31, 38, 45, 52, 59, 63]
    assert sorted(Explorer(m).centres) == sorted(m.idx(x, y) for y in xs for x in xs)


# --- goal choice ---

def test_heads_for_nearest_unseen_centre():
    m, ex, body, head = start()
    assert ex.explore_dir(m, body, head, 1, N) == W
    assert ex.goal == m.idx(3, 10)


def test_equal_distance_goes_to_the_centre_ahead():
    # 13x7: blocks x 0..6 (centre 3) and 7..12 (centre 10); from x=0 both are 3 away
    for heading, tail, want in ((E, [(11, 3), (12, 3)], (3, 3)), (W, [(2, 3), (1, 3)], (10, 3))):
        m = make(13, 7)
        ex = Explorer(m)
        body = body_at(m, tail + [(0, 3)])
        assert ex.explore_dir(m, body, m.idx(0, 3), 1, heading) == heading
        assert ex.goal == m.idx(*want)


def test_seen_centre_is_dropped_and_skipped():
    m, ex, body, head = start()
    ex.explore_dir(m, body, head, 1, N)
    goal = ex.goal
    m.last_seen[goal] = 1
    ex.explore_dir(m, body, head, 2, N)
    assert ex.goal != goal and goal in ex.seen
    ex.goal = None
    ex.explore_dir(m, body, head, 3, N)
    assert ex.goal != goal


# --- ranking C: portals ---

def test_unlinked_portal_within_radius_beats_nearer_sector():
    m, ex, body, head = start()
    m.set_edge(m.idx(8, 4), N, 3, 7)                 # 6 away; sector (3, 10) is 5
    assert ex.explore_dir(m, body, head, 1, N) == N
    assert ex.goal == ("portal", m.idx(8, 4), N)


def test_portal_beyond_radius_ranks_by_distance(monkeypatch):
    monkeypatch.setattr(hyperparameters, "PORTAL_RADIUS", 3)
    m, ex, body, head = start()
    m.set_edge(m.idx(8, 4), N, 3, 7)                 # 6 away: the sector at 5 wins
    assert ex.explore_dir(m, body, head, 1, N) == W
    assert ex.goal == m.idx(3, 10)
    m, ex, body, head = start()
    m.set_edge(m.idx(8, 6), N, 3, 7)                 # 4 away: nearer than the sector
    ex.explore_dir(m, body, head, 1, N)
    assert ex.goal == ("portal", m.idx(8, 6), N)


def test_on_the_portal_tile_crosses_even_in_a_pocket(monkeypatch):
    m = make()
    ex = Explorer(m)
    body = body_at(m, [(8, 6), (8, 5), (8, 4)])
    head = m.idx(8, 4)
    m.set_edge(head, N, 3, 7)
    see(m, [(3, 3), (10, 3), (3, 10), (10, 10)])
    calls = count_astar(monkeypatch)
    assert ex.explore_dir(m, body, head, 1, N) == N
    assert ex.goal == ("portal", head, N) and calls == []   # no A* while standing on it
    monkeypatch.setattr(decisions, "safe_check", lambda *a, **k: decisions.NO_WAY_BACK)
    assert ex.explore_dir(m, body, head, 2, N) == N          # no room here: crossing is the way on


def test_portal_goal_done_once_linked():
    m, ex, body, head = start()
    m.set_edge(m.idx(8, 4), N, 3, 7)
    ex.explore_dir(m, body, head, 1, N)
    assert ex.goal == ("portal", m.idx(8, 4), N)
    m.set_edge(m.idx(15, 17), N, 3, 7)               # the other end seen elsewhere
    ex.explore_dir(m, body, head, 2, N)
    assert ex.goal == m.idx(3, 10)


# --- blacklist ---

def test_too_costly_is_blacklisted_and_next_goal_tried_same_turn(monkeypatch):
    monkeypatch.setattr(hyperparameters, "MAX_GOAL_TRIES", 2)
    m, ex, body, head = start()
    calls = count_astar(monkeypatch, {m.idx(3, 10): TOO_COSTLY})
    d = ex.explore_dir(m, body, head, 1, N)
    assert calls == [m.idx(3, 10), m.idx(10, 3)]     # three at 9; (10, 3) is nearest the tile ahead
    assert ex.goal == m.idx(10, 3) and d in (N, E)
    assert ex.blacklist[m.idx(3, 10)] == 1 + hyperparameters.RETRY_COOLDOWN


def test_unreachable_keeps_the_goal(monkeypatch):
    monkeypatch.setattr(hyperparameters, "MAX_GOAL_TRIES", 2)
    m, ex, body, head = start()
    calls = count_astar(monkeypatch, {m.idx(3, 10): UNREACHABLE})
    assert ex.explore_dir(m, body, head, 1, N) == -1  # boxed in for now: wait, don't try another
    assert calls == [m.idx(3, 10)] and ex.goal == m.idx(3, 10) and not ex.blacklist


def test_at_most_max_goal_tries_astar_calls_per_turn(monkeypatch):
    monkeypatch.setattr(hyperparameters, "MAX_GOAL_TRIES", 2)
    m, ex, body, head = start()
    calls = count_astar(monkeypatch, default=TOO_COSTLY)
    assert ex.explore_dir(m, body, head, 1, N) == -1
    assert len(calls) == 2
    ex.explore_dir(m, body, head, 1, N)
    assert len(calls) == 4 and len(set(calls)) == 4  # untried ones wait for the next call


def only_one_unseen(m):
    see(m, [(x, y) for y in (3, 10, 17) for x in (3, 10, 17) if (x, y) != (3, 10)])


def test_too_costly_returns_after_cooldown(monkeypatch):
    m, ex, body, head = start()
    only_one_unseen(m)
    calls = count_astar(monkeypatch, {m.idx(3, 10): TOO_COSTLY})
    assert ex.explore_dir(m, body, head, 1, N) == -1
    assert ex.blacklist[m.idx(3, 10)] == 1 + hyperparameters.RETRY_COOLDOWN
    ex.explore_dir(m, body, head, 100, N)
    assert len(calls) == 1
    ex.explore_dir(m, body, head, 101, N)
    assert len(calls) == 2


def test_too_costly_from_the_real_astar(monkeypatch):
    monkeypatch.setattr(hyperparameters, "ASTAR_MAX_NODES", 2)
    m, ex, body, head = start()
    only_one_unseen(m)
    assert ex.explore_dir(m, body, head, 1, N) == -1
    assert ex.blacklist[m.idx(3, 10)] == 1 + hyperparameters.RETRY_COOLDOWN


def test_unreachable_goal_times_out(monkeypatch):
    monkeypatch.setattr(hyperparameters, "GOAL_SLACK", 0)
    m, ex, body, head = start()
    only_one_unseen(m)
    goal = m.idx(3, 10)                              # torus distance 5: budget 10 calls
    count_astar(monkeypatch, {goal: UNREACHABLE})
    for now in range(1, 11):
        assert ex.explore_dir(m, body, head, now, N) == -1 and ex.goal == goal
    ex.explore_dir(m, body, head, 11, N)
    assert ex.goal is None and ex.blacklist[goal] == 11 + hyperparameters.RETRY_COOLDOWN


# --- timeout ---

def test_timeout_after_budget_of_explore_calls(monkeypatch):
    monkeypatch.setattr(hyperparameters, "GOAL_SLACK", 0)
    m, ex, body, head = start()
    goal = m.idx(3, 10)                              # 5 steps: budget 2 * 5 + 0 = 10 calls
    now = 1
    for _ in range(10):
        assert ex.explore_dir(m, body, head, now, N) == W and ex.goal == goal
        now += 3                                     # rounds without a call cost nothing
    ex.explore_dir(m, body, head, now, N)
    assert ex.goal != goal
    assert ex.blacklist[goal] == now + hyperparameters.RETRY_COOLDOWN


# --- safety ---

def test_dragon_in_front_is_walked_round():
    m, ex, body, head = start()
    blocker = m.idx(7, 10)
    m.occ[blocker] = pack_occ(1, 0, 0, 9)
    m.last_seen[blocker] = 1                         # seen this round, on the way west
    assert ex.explore_dir(m, body, head, 1, N) == N
    assert ex.goal == m.idx(3, 10)


def test_first_step_into_the_unknown_is_taken(monkeypatch):
    monkeypatch.setattr(decisions, "safe_check", lambda *a, **k: decisions.UNKNOWN_NO_PATH)
    m, ex, body, head = start()
    assert ex.explore_dir(m, body, head, 1, N) == W   # no proven room yet: the fog may open up


def test_first_step_into_a_known_trap_gives_minus_one_and_keeps_goal(monkeypatch):
    monkeypatch.setattr(decisions, "safe_check", lambda *a, **k: decisions.NO_WAY_BACK)
    m, ex, body, head = start()
    assert ex.explore_dir(m, body, head, 1, N) == -1
    assert ex.goal == m.idx(3, 10)


# --- nothing to do ---

def test_unknown_head_or_empty_body():
    m, ex, body, head = start()
    assert ex.explore_dir(m, body, -1, 1, N) == -1
    assert ex.explore_dir(m, [], head, 1, N) == -1
    assert ex.goal is None


def test_everything_seen():
    m, ex, body, head = start()
    m.last_seen = [0] * m.n
    assert ex.explore_dir(m, body, head, 1, N) == -1


def test_everything_blacklisted(monkeypatch):
    monkeypatch.setattr(hyperparameters, "MAX_GOAL_TRIES", 2)
    m, ex, body, head = start()
    calls = count_astar(monkeypatch, default=TOO_COSTLY)
    for _ in range(4):                               # 8 unseen centres, 2 per call
        assert ex.explore_dir(m, body, head, 1, N) == -1
    assert len(calls) == 8
    assert ex.explore_dir(m, body, head, 1, N) == -1
    assert len(calls) == 8
