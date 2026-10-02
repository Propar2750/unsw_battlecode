from policy import NORMAL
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
    assert movement.why_not(m, m.idx(5, 5), N, 1, pol=NORMAL) == ""


def test_kelp_is_bad():
    m = make()
    m.set_edge(m.idx(5, 5), E, 2, -1)
    assert movement.why_not(m, m.idx(5, 5), E, 1, pol=NORMAL) == "kelp"


def test_unknown_portal_exit_is_allowed():
    m = make()
    m.set_edge(m.idx(5, 5), E, 3, 4)
    assert movement.can_move(m, m.idx(5, 5), E, 1, pol=NORMAL)


def test_neck_and_tail_are_bad():
    m = make()
    set_body(m, [(5, 5), (5, 6), (6, 6), (6, 5)])    # tail is east of the head
    assert movement.why_not(m, m.idx(5, 5), S, 1, pol=NORMAL) == "self"
    assert movement.why_not(m, m.idx(5, 5), E, 1, pol=NORMAL) == "self"
    assert movement.can_move(m, m.idx(5, 5), N, 1, pol=NORMAL)


def test_other_dragon_seen_now_is_bad_but_old_sighting_is_not():
    m = make()
    m.occ[m.idx(5, 4)] = pack_occ(1, 0, 0, 9)
    assert movement.why_not(m, m.idx(5, 5), N, 1, pol=NORMAL) == "dragon"
    assert movement.can_move(m, m.idx(5, 5), N, 2, pol=NORMAL)


def test_step_sends_planned_direction_quietly(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    m, ct = make(), FakeCt(10, 10, head=(5, 5))
    assert movement.step(ct, m, m.idx(5, 5), E, 1, pol=NORMAL) == E
    assert ct.sent == ["MOVE E"] and ct.logs == []


def test_step_replaces_bad_move_and_logs(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    m, ct = make(), FakeCt(10, 10, head=(5, 5))
    set_body(m, [(5, 5), (5, 6), (5, 7)])
    assert movement.step(ct, m, m.idx(5, 5), S, 1, pol=NORMAL) == W   # right of S is W
    assert ct.sent == ["MOVE W"]
    assert ct.logs == ["MOVE bad 1 dir 2 self NORMAL"]


def test_step_no_log_without_debug(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", False)
    m, ct = make(), FakeCt(10, 10, head=(5, 5))
    m.set_edge(m.idx(5, 5), N, 2, -1)
    assert movement.step(ct, m, m.idx(5, 5), N, 1, pol=NORMAL) == E
    assert ct.logs == []


def test_step_trapped_sends_nothing(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    m, ct = make(), FakeCt(10, 10, head=(5, 5))
    for d in range(4):
        m.set_edge(m.idx(5, 5), d, 2, -1)
    assert movement.step(ct, m, m.idx(5, 5), N, 1, pol=NORMAL) == -1
    assert ct.sent == []
    assert ct.logs == ["MOVE bad 1 dir 0 kelp NORMAL", "MOVE trapped 1 none -1"]


def test_step_trapped_splits_first_when_it_can(monkeypatch):
    # boxed in on all four sides, length 5: split off all but 2 instead of dying
    monkeypatch.setattr(config, "DEBUG", True)
    m, ct = make(), FakeCt(10, 10, head=(5, 5), length=5, dragon_id=5)
    for d in range(4):
        m.set_edge(m.idx(5, 5), d, 2, -1)
    assert movement.step(ct, m, m.idx(5, 5), N, 1, pol=NORMAL) == -1
    assert ct.sent == ["SPLIT 3"]
    assert ct.logs[-1] == "MOVE trapped 1 split -1"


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
    assert movement.last_resort(m, h, 1, pol=NORMAL) == N
    m, h = _boxed_with_head(0)
    assert movement.last_resort(m, h, 1, pol=NORMAL) == -1       # teammate's head: never
    m, h = _boxed_with_head(1)
    m.last_seen[m.idx(5, 4)] = 0
    assert movement.last_resort(m, h, 1, pol=NORMAL) == -1       # not seen this round
    assert movement.last_resort(m, -1, 1, pol=NORMAL) == -1


def test_step_trapped_trades_into_enemy_head_not_teammate():
    m, h = _boxed_with_head(1)
    ct = FakeCt(10, 10, head=(5, 5))
    assert movement.step(ct, m, h, E, 1, pol=NORMAL) == N
    assert ct.sent == ["MOVE N"]
    m, h = _boxed_with_head(0)
    ct = FakeCt(10, 10, head=(5, 5))
    assert movement.step(ct, m, h, N, 1, pol=NORMAL) == -1
    assert ct.sent == []


# --- trapped: split, else trade into an enemy head, else nothing ---------------

from policy import QUEEN  # noqa: E402


def test_trapped_splits_before_trading():
    m, h = _boxed_with_head(1)
    ct = FakeCt(10, 10, head=(5, 5), length=6, dragon_id=5)
    assert movement.trapped(ct, m, h, 1, pol=NORMAL) == "split"
    assert ct.sent == ["SPLIT 4"]


def test_trapped_trades_when_it_cannot_split():
    m, h = _boxed_with_head(1)
    ct = FakeCt(10, 10, head=(5, 5), length=3, dragon_id=5)       # child 1: no split
    assert movement.trapped(ct, m, h, 1, pol=NORMAL) == "trapped"
    assert ct.sent == ["MOVE N"]
    ct = FakeCt(10, 10, head=(5, 5), length=6, dragon_id=5)
    ct.unit_count = ct.unit_limit                                  # team full: no split either
    assert movement.trapped(ct, m, h, 1, pol=NORMAL) == "trapped"
    assert ct.sent == ["MOVE N"]


def test_trapped_never_moves_into_a_friendly():
    m, h = _boxed_with_head(0)
    ct = FakeCt(10, 10, head=(5, 5), length=3, dragon_id=5)
    assert movement.trapped(ct, m, h, 1, pol=NORMAL) == "none"
    assert ct.sent == []


def test_queen_trapped_splits_her_fallback_split_and_never_trades():
    m, h = _boxed_with_head(1)
    ct = FakeCt(10, 10, head=(5, 5), length=6, dragon_id=0)
    assert movement.trapped(ct, m, h, 1, pol=QUEEN) == "split"
    assert ct.sent == ["SPLIT 2"]                                  # QUEEN_FALLBACK_SPLIT, not all but 2
    ct = FakeCt(10, 10, head=(5, 5), length=3, dragon_id=0)
    assert movement.trapped(ct, m, h, 1, pol=QUEEN) == "none"     # can't split: dies, even next to an enemy head
    assert ct.sent == []


def test_trapped_with_head_unknown_still_splits():
    m = make()
    ct = FakeCt(10, 10, head=(5, 5), length=4, dragon_id=5)
    assert movement.trapped(ct, m, -1, 1, pol=NORMAL) == "split"
    assert ct.sent == ["SPLIT 2"]
    ct = FakeCt(10, 10, head=(5, 5), length=3, dragon_id=5)
    assert movement.trapped(ct, m, -1, 1, pol=NORMAL) == "none"
    assert ct.sent == []


def test_first_safe_order_and_none():
    m = make()
    h = m.idx(5, 5)
    assert movement.first_safe(m, h, N, 1, pol=NORMAL) == N
    m.set_edge(h, N, 2, -1)
    assert movement.first_safe(m, h, N, 1, pol=NORMAL) == E
    m.set_edge(h, E, 2, -1)
    assert movement.first_safe(m, h, N, 1, pol=NORMAL) == W
    m.set_edge(h, W, 2, -1)
    assert movement.first_safe(m, h, N, 1, pol=NORMAL) == S
    m.set_edge(h, S, 2, -1)
    assert movement.first_safe(m, h, N, 1, pol=NORMAL) == -1


# --- sprint_steps / sprint: free-step sprints along a planned path ----------

import actions  # noqa: E402
import enemy_length  # noqa: E402
import hyperparameters  # noqa: E402
import safety  # noqa: E402
from trapboard import blank, put_pearl, see_all, tiles  # noqa: E402

NOW = 5


def open_board(w=20, h=20):
    m = see_all(blank(w, h, now=NOW))
    m.my_team = 0
    safety.clear_cache()
    enemy_length.enemies.table.clear()
    return m


def column(m, n, head=(5, 7)):
    """Our body, n long, straight south of head (facing north): tail first."""
    x, y = head
    return tiles(m, [(x, y + n - 1 - i) for i in range(n)])


def steps(m, body, dirs, **kw):
    return movement.sprint_steps(m, body, body[-1], dirs, NOW, **kw, pol=NORMAL)


def test_sprint_takes_only_the_free_steps():
    m = open_board()
    assert steps(m, column(m, 4), [N] * 5) == [N]              # ceil(4/4) = 1
    assert steps(m, column(m, 5), [N] * 5) == [N, N]           # 2
    assert steps(m, column(m, 9), [N] * 5) == [N, N, N]        # 3


def test_sprint_never_adds_steps_past_the_path():
    m = open_board()
    assert steps(m, column(m, 9), [N]) == [N]
    assert steps(m, column(m, 9), []) == []
    assert movement.sprint_steps(m, column(m, 9), -1, [N], NOW, pol=NORMAL) == []


def test_sprint_stops_before_kelp():
    m = open_board()
    m.set_edge(m.idx(5, 6), N, 2, -1)                          # kelp on the 2nd step
    assert steps(m, column(m, 9), [N] * 3) == [N]


def test_sprint_stops_before_our_own_body():
    m = open_board()
    # length 9 heading north from (5, 7): E, S, then W into (5, 8), still our neck
    assert steps(m, column(m, 9), [E, S, W]) == [E, S]


def test_sprint_tail_stays_after_a_pearl():
    # tail (6,5), (6,6), (6,7), (5,7), head (5,6): N then E into the old tail tile
    def body(m):
        return tiles(m, [(6, 5), (6, 6), (6, 7), (5, 7), (5, 6)])
    m = open_board()
    assert steps(m, body(m), [N, E]) == [N, E]                 # the tail left (6, 5) on step 1
    m = open_board()
    put_pearl(m, 5, 5)                                         # eaten on step 1: the tail stays
    assert steps(m, body(m), [N, E]) == [N]


def test_sprint_stops_before_a_dragon_seen_this_round():
    m = open_board()
    i = m.idx(5, 5)
    m.occ[i] = pack_occ(0, 0, 0, 7)                            # a teammate's body segment
    m.last_seen[i] = NOW
    assert steps(m, column(m, 9), [N] * 3) == [N]


def test_sprint_stays_inside_this_turns_view():
    # a tile not seen this round (out of the 7x7 view) may hold a dragon we can't see
    m = open_board()
    m.last_seen[m.idx(5, 5)] = NOW - 1                         # the 2nd step's tile, seen last round
    assert steps(m, column(m, 9), [N] * 3) == [N]
    m = open_board()
    m.last_seen[m.idx(5, 4)] = NOW - 1                         # the 3rd step's tile
    assert steps(m, column(m, 9), [N] * 3) == [N, N]


def test_sprint_stops_before_an_unseen_edge_after_the_first_step():
    m = open_board()
    m.edge[m.idx(5, 6) * 4 + N] = 0                            # the 2nd step's edge, unseen
    assert steps(m, column(m, 9), [N] * 3) == [N]
    m = open_board()
    m.edge[m.idx(5, 7) * 4 + N] = 0                            # the 1st step's edge: one-step rules
    assert steps(m, column(m, 9), [N] * 3) == [N] * 3


def test_sprint_unlinked_portal_first_step_only():
    m = open_board()
    m.set_edge(m.idx(5, 7), N, 3, 4)                           # first step: exit unknown
    assert steps(m, column(m, 9), [N] * 3) == [N]
    m = open_board()
    m.set_edge(m.idx(5, 6), N, 3, 4)                           # second step: stop before it
    assert steps(m, column(m, 9), [N] * 3) == [N]


def test_sprint_paces_onto_a_target_that_has_not_spawned():
    m = open_board()
    target = m.idx(5, 5)                                       # 2 steps ahead, no pearl yet
    assert steps(m, column(m, 9), [N, N], targets={target}) == [N]
    put_pearl(m, 5, 5)
    assert steps(m, column(m, 9), [N, N], targets={target}) == [N, N]


def test_sprint_shortened_by_an_enemy_head_in_reach_of_the_end():
    m = open_board()
    h = m.idx(6, 5)                                            # enemy head next to (5, 5), length 2
    m.occ[h] = pack_occ(1, 1, 0, 9)
    m.last_seen[h] = NOW
    m.enemy_view.append(h)
    enemy_length.enemies.table[9] = (NOW, True, 2)
    # 2 steps would end on (5, 5), next to its head; 1 step ends on (5, 6), out of its reach
    assert steps(m, column(m, 5), [N, N]) == [N]


def test_sprint_room_check_shortens(monkeypatch):
    m = open_board()
    bad = m.idx(5, 5)
    monkeypatch.setattr(safety, "safe_check",
                        lambda m_, body, path, now, eat=True, *, pol: safety.NO_WAY_BACK if body[-1] == bad else safety.ROOM)
    assert steps(m, column(m, 9), [N] * 2, room_check=True) == [N]
    assert steps(m, column(m, 9), [N] * 2) == [N, N]           # no room check asked for


def test_sprint_checks_at_most_sprint_max_checks_then_one(monkeypatch):
    m = open_board(30, 30)
    tried = []

    def enemy(m_, idx, now, body, *, pol, ignore_heads=()):
        tried.append(idx)
        return idx != m.idx(5, 9)                              # only the 1-step end is safe

    monkeypatch.setattr(safety, "enemy_check", enemy)
    monkeypatch.setattr(hyperparameters, "SPRINT_MAX_CHECKS", 3)
    body = column(m, 17, head=(5, 10))                         # 5 free steps
    assert movement.sprint_steps(m, body, body[-1], [N] * 5, NOW, pol=NORMAL) == [N]
    assert tried == [m.idx(5, y) for y in (5, 6, 7, 9)]        # k = 5, 4, 3, then 1


def test_sprint_sends_a_sprint_or_one_step():
    m = open_board()
    ct = FakeCt(20, 20, head=(5, 7))
    actions.take()
    body = column(m, 9)
    assert movement.sprint(ct, m, body, body[-1], [N] * 3, NOW, pol=NORMAL) == [N] * 3
    kind, sent = actions.take()
    assert kind == "move" and len(sent) == 3
    body = column(m, 4)
    assert movement.sprint(ct, m, body, body[-1], [N] * 3, NOW, pol=NORMAL) == [N]
    assert actions.take()[0] == "move"


def test_sprint_with_no_passing_prefix_falls_back_to_step():
    m = open_board()
    ct = FakeCt(20, 20, head=(5, 7))
    actions.take()
    body = column(m, 9)
    m.set_edge(m.idx(5, 7), N, 2, -1)                          # first step is kelp
    sent = movement.sprint(ct, m, body, body[-1], [N, N], NOW, pol=NORMAL)
    assert sent and sent[0] != N                               # step() picked a safe replacement
