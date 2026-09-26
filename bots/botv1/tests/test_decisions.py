from decisions import find_nearest_pearl
from mapping import Map, pack_occ


def make(w=10, h=10):
    m = Map(w, h)
    m.last_seen = [1] * m.n          # whole board seen at round 1, no spawns known
    m.next_spawn = [-1] * m.n
    return m


def test_no_pearl_returns_none():
    m = make()
    assert find_nearest_pearl(m, m.idx(5, 5), 1) is None


def test_bad_head_returns_none():
    assert find_nearest_pearl(make(), -1, 1) is None


def test_existing_pearl_nearest_wins():
    m = make()
    m.pearl[m.idx(5, 2)] = 1         # 3 north
    m.pearl[m.idx(7, 5)] = 1         # 2 east
    assert find_nearest_pearl(m, m.idx(5, 5), 1) == (m.idx(7, 5), 2, 1)


def test_future_spawn_counts_if_due_when_we_arrive():
    m = make()
    m.next_spawn[m.idx(5, 2)] = 3    # 3 steps: our 3rd step is in round 1 + 2 = 3
    assert find_nearest_pearl(m, m.idx(5, 5), 1) == (m.idx(5, 2), 3, 0)


def test_future_spawn_too_late_is_skipped():
    m = make()
    m.next_spawn[m.idx(5, 2)] = 4    # spawns one round after we'd step on it
    m.pearl[m.idx(9, 5)] = 1
    assert find_nearest_pearl(m, m.idx(5, 5), 1) == (m.idx(9, 5), 4, 1)


def test_kelp_is_not_crossed():
    m = make()
    m.pearl[m.idx(6, 5)] = 1
    m.set_edge(m.idx(5, 5), 1, 2, -1)            # kelp on our east side
    _, dist, _ = find_nearest_pearl(m, m.idx(5, 5), 1)
    assert dist == 3                             # around the kelp


def test_other_dragon_seen_now_blocks():
    m = make()
    m.pearl[m.idx(5, 3)] = 1
    m.occ[m.idx(5, 4)] = pack_occ(1, 0, 0, 9)
    _, dist, fd = find_nearest_pearl(m, m.idx(5, 5), 1)
    assert dist == 4 and fd in (1, 3)


def test_own_neck_blocks_but_tail_frees():
    m = make()
    # body: head (5,5), neck (5,6), tail (5,7); pearl just past the tail
    for k, y in enumerate((5, 6, 7)):
        m.self_seq[m.idx(5, y)] = 2 - k
    m.head_seq, m.my_length = 2, 3
    m.pearl[m.idx(5, 6)] = 1                     # under our neck: not reachable at t=1
    m.pearl[m.idx(0, 0)] = 1                     # far away
    idx, dist, _ = find_nearest_pearl(m, m.idx(5, 5), 1)
    assert idx == m.idx(5, 6) and dist == 3      # loop round and come back once it's free
