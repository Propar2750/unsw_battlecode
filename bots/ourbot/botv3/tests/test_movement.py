import config
import movement
from conftest import FakeCt
from mapping import Map, pack_occ

N, E, S, W = 0, 1, 2, 3


def make(w=10, h=10):
    m = Map(w, h)
    m.last_seen = [1] * m.n
    return m


def set_body(m, tiles):
    """tiles head first."""
    L = len(tiles)
    for k, (x, y) in enumerate(tiles):
        m.self_seq[m.idx(x, y)] = L - 1 - k
    m.head_seq, m.my_length = L - 1, L


def test_open_move_is_fine():
    m = make()
    assert movement.why_not(m, m.idx(5, 5), N, 1) == ""


def test_kelp_is_bad():
    m = make()
    m.set_edge(m.idx(5, 5), E, 2, -1)
    assert movement.why_not(m, m.idx(5, 5), E, 1) == "kelp"


def test_unknown_portal_exit_is_allowed():
    m = make()
    m.set_edge(m.idx(5, 5), E, 3, 4)
    assert movement.can_move(m, m.idx(5, 5), E, 1)


def test_neck_and_tail_are_bad():
    m = make()
    set_body(m, [(5, 5), (5, 6), (6, 6), (6, 5)])    # tail is east of the head
    assert movement.why_not(m, m.idx(5, 5), S, 1) == "self"
    assert movement.why_not(m, m.idx(5, 5), E, 1) == "self"
    assert movement.can_move(m, m.idx(5, 5), N, 1)


def test_other_dragon_seen_now_is_bad_but_old_sighting_is_not():
    m = make()
    m.occ[m.idx(5, 4)] = pack_occ(1, 0, 0, 9)
    assert movement.why_not(m, m.idx(5, 5), N, 1) == "dragon"
    assert movement.can_move(m, m.idx(5, 5), N, 2)


def test_step_sends_planned_direction_quietly(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    m, ct = make(), FakeCt(10, 10, head=(5, 5))
    assert movement.step(ct, m, m.idx(5, 5), E, 1) == E
    assert ct.sent == ["MOVE E"] and ct.logs == []


def test_step_replaces_bad_move_and_logs(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    m, ct = make(), FakeCt(10, 10, head=(5, 5))
    set_body(m, [(5, 5), (5, 6), (5, 7)])
    assert movement.step(ct, m, m.idx(5, 5), S, 1) == W   # right of S is W
    assert ct.sent == ["MOVE W"]
    assert ct.logs == ["MOVE bad 1 dir 2 self"]


def test_step_no_log_without_debug(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", False)
    m, ct = make(), FakeCt(10, 10, head=(5, 5))
    m.set_edge(m.idx(5, 5), N, 2, -1)
    assert movement.step(ct, m, m.idx(5, 5), N, 1) == E
    assert ct.logs == []


def test_step_trapped_sends_nothing(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    m, ct = make(), FakeCt(10, 10, head=(5, 5))
    for d in range(4):
        m.set_edge(m.idx(5, 5), d, 2, -1)
    assert movement.step(ct, m, m.idx(5, 5), N, 1) == -1
    assert ct.sent == []
    assert ct.logs == ["MOVE bad 1 dir 0 kelp", "MOVE trapped 1 last resort -1"]


def _boxed_with_head(team):
    """Kelp on E/S/W of (5, 5); a head of `team` (we are 0) on (5, 4), seen this round."""
    m = make()
    m.my_team = 0
    h = m.idx(5, 5)
    for d in (E, S, W):
        m.set_edge(h, d, 2, -1)
    i = m.idx(5, 4)
    m.occ[i] = pack_occ(team, 1, 2, 9)
    return m, h


def test_last_resort_enemy_head_only():
    m, h = _boxed_with_head(1)
    assert movement.last_resort(m, h, 1) == N
    m, h = _boxed_with_head(0)
    assert movement.last_resort(m, h, 1) == -1       # teammate's head: never
    m, h = _boxed_with_head(1)
    m.last_seen[m.idx(5, 4)] = 0
    assert movement.last_resort(m, h, 1) == -1       # not seen this round
    assert movement.last_resort(m, -1, 1) == -1


def test_step_trapped_trades_into_enemy_head_not_teammate():
    m, h = _boxed_with_head(1)
    ct = FakeCt(10, 10, head=(5, 5))
    assert movement.step(ct, m, h, E, 1) == N
    assert ct.sent == ["MOVE N"]
    m, h = _boxed_with_head(0)
    ct = FakeCt(10, 10, head=(5, 5))
    assert movement.step(ct, m, h, N, 1) == -1
    assert ct.sent == []


def test_first_safe_order_and_none():
    m = make()
    h = m.idx(5, 5)
    assert movement.first_safe(m, h, N, 1) == N
    m.set_edge(h, N, 2, -1)
    assert movement.first_safe(m, h, N, 1) == E
    m.set_edge(h, E, 2, -1)
    assert movement.first_safe(m, h, N, 1) == W
    m.set_edge(h, W, 2, -1)
    assert movement.first_safe(m, h, N, 1) == S
    m.set_edge(h, S, 2, -1)
    assert movement.first_safe(m, h, N, 1) == -1
