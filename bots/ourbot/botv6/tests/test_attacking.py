import hyperparameters
from attacking import simulate, sprint_attack_viable
from mapping import pack_occ
from trapboard import blank, carve, put_pearl, see_all, stamp_self, tiles

N, E, S, W = 0, 1, 2, 3
NOW = 5


def board(body_xys_tail_first, w=12, h=12):
    m = see_all(blank(w, h, now=NOW))
    m.my_team = 0
    body = tiles(m, body_xys_tail_first)
    stamp_self(m, body)
    return m, body


def part(m, x, y, team=1, is_head=1, seen=NOW):
    i = m.idx(x, y)
    m.occ[i] = pack_occ(team, is_head, 0, 9)
    m.last_seen[i] = seen
    return i


LEN3 = [(5, 7), (5, 6), (5, 5)]            # head (5, 5) facing north
LEN4 = [(5, 8)] + LEN3


def viable(m, body, target):
    return sprint_attack_viable(m, body, body[-1], target, NOW)


def test_enemy_head_next_to_us_is_one_step():
    m, body = board(LEN3)
    assert viable(m, body, part(m, 5, 4)) == [N]


def test_length_pays_for_the_steps():
    m, body = board(LEN3)
    t = part(m, 5, 3)                        # 2 steps: length 3 pays for step 2
    assert viable(m, body, t) == [N, N]
    m, body = board(LEN3)
    t = part(m, 5, 2)                        # 3 steps: length 2 before step 3, can't pay
    assert viable(m, body, t) is None
    m, body = board(LEN4)
    t = part(m, 5, 2)
    assert viable(m, body, t) == [N, N, N]


def test_pearl_midway_pays_for_a_step():
    m, body = board(LEN3)
    put_pearl(m, 5, 3)                       # eaten on step 2: length stays 3
    t = part(m, 5, 2)
    assert viable(m, body, t) == [N, N, N]


def test_pearl_on_the_first_step_counts_too():
    m, body = board(LEN3)
    put_pearl(m, 5, 4)
    t = part(m, 5, 2)
    assert viable(m, body, t) == [N, N, N]


def test_cap_on_steps(monkeypatch):
    long_body = [(5, 11 - i) for i in range(7)]     # (5, 11) .. (5, 5), length 7
    m, body = board(long_body, h=20)
    t = part(m, 5, 0)                        # 5 steps north
    assert viable(m, body, t) == [N] * 5
    monkeypatch.setattr(hyperparameters, "SPRINT_ATTACK_MAX_STEPS", 4)
    assert viable(m, body, t) is None


def test_only_enemy_heads_seen_this_round():
    m, body = board(LEN3)
    assert viable(m, body, part(m, 5, 4, team=0)) is None          # teammate head
    m, body = board(LEN3)
    assert viable(m, body, part(m, 5, 4, is_head=0)) is None       # enemy body
    m, body = board(LEN3)
    assert viable(m, body, part(m, 5, 4, seen=NOW - 1)) is None    # old sighting
    m, body = board(LEN3)
    assert sprint_attack_viable(m, body, -1, part(m, 5, 4), NOW) is None
    assert sprint_attack_viable(m, body, body[-1], -1, NOW) is None


def test_other_dragons_block_the_path():
    m, body = board(LEN4)
    part(m, 5, 4, is_head=0)                 # enemy body straight ahead
    t = part(m, 5, 3)
    assert viable(m, body, t) is None        # round it is 4 steps: length 4 can't pay step 4
    m, body = board([(5, 9)] + LEN4)
    part(m, 5, 4, is_head=0)
    t = part(m, 5, 3)
    assert viable(m, body, t) in ([E, N, N, W], [W, N, N, E])


def test_unseen_edges_are_not_sprinted_over():
    m = blank(now=NOW)                       # nothing seen
    m.my_team = 0
    body = tiles(m, LEN4)
    stamp_self(m, body)
    carve(m, [(5, 5), (5, 4), (5, 6), (5, 7), (5, 8)], unseen=[(5, 4, N)])
    t = part(m, 5, 3)
    assert viable(m, body, t) is None


def test_simulate_own_body():
    m, body = board(LEN4)
    # a path back through our own neck dies on step 1
    assert not simulate(m, body, [m.idx(5, 6), m.idx(5, 7)])
    assert simulate(m, body, [m.idx(6, 5), m.idx(6, 6)])


# --- find_attack / attack ---

import enemy_length                                   # noqa: E402
from attacking import attack, find_attack             # noqa: E402
from conftest import FakeCt                           # noqa: E402
from helper import Direction as D                     # noqa: E402


def enemy_in_view(m, x, y, dragon_id, min_len):
    i = part(m, x, y)
    m.occ[i] = pack_occ(1, 1, 0, dragon_id)
    m.enemy_view.append(i)
    enemy_length.enemies.table[dragon_id] = (NOW, False, min_len)
    return i


def test_find_attack_only_definitely_longer_enemies():
    m, body = board(LEN3)
    enemy_in_view(m, 5, 3, 11, 3)            # same length: no
    assert find_attack(m, body, body[-1], NOW, 3) is None
    enemy_length.enemies.table[11] = (NOW, False, 4)
    assert find_attack(m, body, body[-1], NOW, 3) == [N, N]


def test_find_attack_needs_a_length_record():
    m, body = board(LEN3)
    i = enemy_in_view(m, 5, 3, 11, 9)
    del enemy_length.enemies.table[11]
    assert find_attack(m, body, body[-1], NOW, 3) is None
    assert i in m.enemy_view


def test_find_attack_prefers_the_longest_viable():
    m, body = board(LEN3)
    enemy_in_view(m, 5, 3, 11, 5)            # 2 steps north
    enemy_in_view(m, 7, 5, 12, 8)            # 2 steps east, longer
    assert find_attack(m, body, body[-1], NOW, 3) == [E, E]
    enemy_in_view(m, 5, 0, 13, 20)           # longest, but 5 steps: length 3 can't pay
    assert find_attack(m, body, body[-1], NOW, 3) == [E, E]


def test_attack_sends_move_or_sprint():
    ct = FakeCt(10, 10, head=(5, 5))
    attack(ct, [E])
    attack(ct, [N, N, W])
    assert ct.sent == ["MOVE E", "MOVE NNW"]


# --- sprint cost since unswbc 1.2.3: the first ceil(L/4) steps are free ------

def column(n):
    """A straight body of length n (n <= 5 fits the board), tail first, head (5, 7) facing north."""
    return [(5, 7 + n - 1 - i) for i in range(n)]


def test_length5_has_two_free_steps_and_reaches_5():
    # old rule (only step 1 free): length 2 before step 5, can't pay
    # new rule: steps 1-2 free, 3-5 paid: length 3 before step 5, pays
    m, body = board(column(5))
    t = part(m, 5, 2)
    assert viable(m, body, t) == [N] * 5


def test_length4_has_one_free_step_and_cannot_reach_5():
    m, body = board(column(4))
    t = part(m, 5, 2)
    assert viable(m, body, t) is None


def test_free_steps_fixed_by_the_length_at_the_start():
    # length 4 -> 1 free step; the pearl on step 1 makes us 5, but still 1 free step
    m, body = board(column(4))
    put_pearl(m, 5, 6)
    path = [m.idx(5, y) for y in (6, 5, 4, 3)]   # 4 -> 5 -> 4 -> 3, pays the last step
    assert simulate(m, body, path)
    assert not simulate(m, body, path + [m.idx(5, 2)])   # length 2 before step 5
