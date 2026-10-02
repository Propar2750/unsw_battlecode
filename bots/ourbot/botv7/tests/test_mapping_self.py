from conftest import FakeCt
from helper import Direction, Team
from mapping import Map, unpack_occ


def make(ct, now=1):
    m = Map(ct.w, ct.h)
    m.update(ct, now)
    return m


def test_update_sets_identity():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7, team=Team.B)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m = make(ct)
    assert m.my_id == 7
    assert m.my_team == 1


def test_own_parts_never_in_occ_but_in_self_view():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m = make(ct)
    for xy in [(5, 5), (5, 6), (5, 7)]:
        assert m.occ[m.idx(*xy)] == 0
    assert m.self_view == {m.idx(5, 5): 0, m.idx(5, 6): 0, m.idx(5, 7): 0}   # all face north


def test_self_view_is_rebuilt_each_update():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m = make(ct)
    ct.set_body([(5, 4), (5, 5), (5, 6)])
    m.update(ct, 2)
    assert m.idx(5, 7) not in m.self_view
    assert m.idx(5, 4) in m.self_view


def test_friend_and_enemy_land_in_occ_with_team():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7, team=Team.A)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.place([(2, 2), (3, 2)], dragon_id=3, team=Team.A)
    ct.place([(8, 8), (8, 7)], dragon_id=9, team=Team.B)
    m = make(ct, now=4)
    team, is_head, d, did = unpack_occ(m.occ[m.idx(2, 2)])
    assert (team, is_head, did) == (0, 1, 3)
    team, is_head, d, did = unpack_occ(m.occ[m.idx(8, 7)])
    assert (team, is_head, did) == (1, 0, 9)
    assert m.is_friend(m.idx(2, 2), 4, 0) and not m.is_enemy(m.idx(2, 2), 4, 0)
    assert m.is_enemy(m.idx(8, 7), 4, 0) and not m.is_friend(m.idx(8, 7), 4, 0)


def test_friend_enemy_respect_max_age():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7, team=Team.A)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.place([(2, 2), (3, 2)], dragon_id=3, team=Team.A)
    ct.place([(8, 8), (8, 7)], dragon_id=9, team=Team.B)
    m = make(ct, now=3)
    assert m.is_friend(m.idx(2, 2), now=5, max_age=1) is False
    assert m.is_friend(m.idx(2, 2), now=5, max_age=2) is True
    assert m.is_enemy(m.idx(8, 8), now=5, max_age=1) is False
    assert m.is_enemy(m.idx(8, 8), now=5, max_age=2) is True


def test_is_self_uses_sequence_window():
    m = Map(10, 10)
    m.head_seq, m.my_length = 10, 3
    t = m.idx(1, 1)
    m.self_seq[t] = 8
    assert m.is_self(t) and m.self_index(t) == 2
    m.self_seq[t] = 7
    assert not m.is_self(t)
    m.self_seq[t] = -1
    assert not m.is_self(t)
    m.self_seq[t] = 10
    assert m.is_self(t) and m.self_index(t) == 0


def test_blocked_by_dragon_any_of_the_three():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7, team=Team.A)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.place([(2, 2), (3, 2)], dragon_id=3, team=Team.A)
    ct.place([(8, 8), (8, 7)], dragon_id=9, team=Team.B)
    m = make(ct, now=3)
    m.head_seq, m.my_length = 5, 3
    m.self_seq[m.idx(5, 5)] = 5
    assert m.blocked_by_dragon(m.idx(5, 5), 3, 0)      # self
    assert m.blocked_by_dragon(m.idx(2, 2), 3, 0)      # friend
    assert m.blocked_by_dragon(m.idx(8, 8), 3, 0)      # enemy
    assert not m.blocked_by_dragon(m.idx(0, 0), 3, 0)  # empty
    assert not m.blocked_by_dragon(m.idx(2, 2), 9, 0)  # too old


def test_enemy_view_holds_only_enemy_segments():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7, team=Team.A)
    ct.set_body([(5, 5), (5, 6), (5, 7)])                 # own id: not listed
    ct.place([(2, 2), (3, 2)], dragon_id=3, team=Team.A)  # teammate: not listed
    ct.place([(8, 8), (8, 7)], dragon_id=9, team=Team.B)
    m = make(ct)
    assert sorted(m.enemy_view) == sorted([m.idx(8, 8), m.idx(8, 7)])


def test_enemy_view_is_rebuilt_each_update():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7, team=Team.A)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.place([(8, 8), (8, 7)], dragon_id=9, team=Team.B)
    m = make(ct)
    ct.parts = {k: v for k, v in ct.parts.items() if v[0] != 9}
    ct.place([(3, 3)], dragon_id=9, team=Team.B, heading=Direction.NORTH)
    m.update(ct, 2)
    assert m.enemy_view == [m.idx(3, 3)]
    ct.parts = {k: v for k, v in ct.parts.items() if v[0] != 9}
    m.update(ct, 3)
    assert m.enemy_view == []


# --- ally_heads (spec docs/specs/2026-10-02-friendly-check.md §3) ---

def test_ally_heads_lists_ally_heads_in_view_only():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7, team=Team.A)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.place([(2, 2), (3, 2)], dragon_id=3, team=Team.A)      # ally: head (2, 2), body (3, 2)
    ct.place([(8, 8), (8, 7)], dragon_id=9, team=Team.B)      # enemy head: not an ally
    m = make(ct, now=4)
    assert m.ally_heads == [m.idx(2, 2)]                       # not our head, not the ally's body
    assert m.enemy_view == [m.idx(8, 7), m.idx(8, 8)]


def test_ally_heads_is_rebuilt_each_update():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7, team=Team.B)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.place([(3, 3), (3, 4)], dragon_id=4, team=Team.B)
    m = make(ct)
    assert m.ally_heads == [m.idx(3, 3)]
    ct.parts = {k: v for k, v in ct.parts.items() if v[0] != 4}
    m.update(ct, 2)
    assert m.ally_heads == []
