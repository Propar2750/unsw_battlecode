import actions
import config
import pathfinding
from conftest import FakeCt
from helper import Direction as D
from mapping import Map
from selfbody import SelfBody


def setup_function():
    actions.take()


def start(ct, now=1):
    """First turn: map + body from a fresh process."""
    m = Map(ct.w, ct.h)
    body = SelfBody()
    m.update(ct, now)
    body.update(ct, m)
    ct.logs.clear()  # drop the DEBUG start line; tests assert on mismatch logs only
    return m, body


def turn(ct, m, body, now, send, engine):
    """Finish this turn (send an action, predict), let the fake engine apply it,
    then run the next turn's update. `send(ct)` calls into actions; `engine(ct)`
    sets the new body/length on the FakeCt. Returns a snapshot of the
    prediction taken right after `body.predict`, before the engine or the
    next `update` can touch it."""
    send(ct)
    body.predict(ct, m)
    pred = None if body.predicted is None else list(body.predicted)
    engine(ct)
    m.update(ct, now + 1)
    body.update(ct, m)
    return pred


def idxs(m, xys):
    return [m.idx(*xy) for xy in xys]


# --- fresh start -----------------------------------------------------------

def test_fresh_start_fills_body_from_window():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m, body = start(ct)
    assert body.tiles == idxs(m, [(5, 7), (5, 6), (5, 5)])
    assert body.known() == 3 and body.head() == m.idx(5, 5) and body.tail() == m.idx(5, 7)
    assert all(m.is_self(t) for t in body.tiles)
    assert m.self_index(m.idx(5, 5)) == 0 and m.self_index(m.idx(5, 7)) == 2
    assert not m.is_self(m.idx(5, 4))
    assert min(m.self_seq[t] for t in body.tiles) >= 0


def test_fresh_start_long_body_partly_out_of_view():
    ct = FakeCt(20, 20, head=(10, 10))
    xys = [(10, 10 + i) for i in range(6)]          # tail at (10,15): 5 south, out of view
    ct.set_body(xys)
    m, body = start(ct)
    assert body.length == 6 and len(body.tiles) == 6
    assert body.tiles[-4:] == idxs(m, [(10, 13), (10, 12), (10, 11), (10, 10)])
    assert body.tiles[:2] == [-1, -1]
    assert body.known() == 4


def test_fresh_start_turned_body():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (6, 6), (7, 6)])     # head N, then a bend east
    m, body = start(ct)
    assert body.tiles == idxs(m, [(7, 6), (6, 6), (5, 6), (5, 5)])


def test_fresh_start_head_facing_own_body():
    """Head faces N into its own tail segment (5,4) = S5; the window chain must
    not mistake the head itself for a body predecessor when the head's own
    heading happens to point at a segment further down the body."""
    ct = FakeCt(10, 10, head=(5, 5))
    xys = [(5, 5), (5, 6), (6, 6), (6, 5), (6, 4), (5, 4), (4, 4), (3, 4)]
    ct.set_body(xys, heading=D.NORTH)
    m, body = start(ct)
    assert body.tiles == idxs(m, [(3, 4), (4, 4), (5, 4), (6, 4), (6, 5), (6, 6), (5, 6), (5, 5)])
    assert body.known() == 8
    assert m.is_self(m.idx(3, 4))


# --- plain moves -----------------------------------------------------------

def test_plain_moves_keep_last_length_tiles(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m, body = start(ct)
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH),
         lambda ct: ct.set_body([(5, 4), (5, 5), (5, 6)]))
    assert body.tiles == idxs(m, [(5, 6), (5, 5), (5, 4)])
    turn(ct, m, body, 2, lambda ct: actions.move(ct, D.NORTH),
         lambda ct: ct.set_body([(5, 3), (5, 4), (5, 5)]))
    assert body.tiles == idxs(m, [(5, 5), (5, 4), (5, 3)])
    turn(ct, m, body, 3, lambda ct: actions.move(ct, D.EAST),
         lambda ct: ct.set_body([(6, 3), (5, 3), (5, 4)]))
    assert body.tiles == idxs(m, [(5, 4), (5, 3), (6, 3)])
    assert body.known() == 3 and ct.logs == []
    assert not m.is_self(m.idx(5, 5)) and not m.is_self(m.idx(5, 6))
    assert m.is_self(m.idx(5, 4)) and m.self_index(m.idx(5, 4)) == 2


def test_body_beyond_window(monkeypatch):
    """After many moves the tail is far outside the window and still known."""
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(30, 30, head=(5, 15))
    xys = [(5, 15), (4, 15), (3, 15)]
    ct.set_body(xys)
    m, body = start(ct)
    # grow to 12 by eating on every step, walking east: body becomes a 12-long line
    body_xys = list(xys)
    now = 1
    for step in range(9):
        nh = (body_xys[0][0] + 1, 15)
        ct.pearls.add(nh)
        m.update(ct, now)                     # pearl now on the map
        def engine(ct, nh=nh):
            body_xys.insert(0, nh)
            ct.pearls.discard(nh)
            ct.set_body(body_xys)
        turn(ct, m, body, now, lambda ct: actions.move(ct, D.EAST), engine)
        now += 1
    assert body.length == 12 and body.known() == 12
    assert ct.logs == []
    tail = body_xys[-1]
    assert abs(tail[0] - ct.head_xy[0]) > 3          # outside the window
    assert m.is_self(m.idx(*tail)) and m.self_index(m.idx(*tail)) == 11


def test_revisit_after_tail_left():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m, body = start(ct)
    body_xys = [(5, 5), (5, 6), (5, 7)]
    now = 1
    for d, nh in [(D.NORTH, (5, 4)), (D.EAST, (6, 4)), (D.SOUTH, (6, 5)), (D.WEST, (5, 5))]:
        def engine(ct, nh=nh):
            body_xys.insert(0, nh); body_xys.pop()
            ct.set_body(body_xys)
        turn(ct, m, body, now, lambda ct, d=d: actions.move(ct, d), engine)
        now += 1
    assert body.tiles == idxs(m, [(6, 4), (6, 5), (5, 5)])
    assert m.is_self(m.idx(5, 5)) and m.self_index(m.idx(5, 5)) == 0
    assert not m.is_self(m.idx(5, 4))
    assert m.self_seq[m.idx(5, 5)] == m.head_seq


# --- growth, sprints, splits ----------------------------------------------

def test_growth_keeps_old_tail(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.pearls.add((5, 4))
    m, body = start(ct)
    def engine(ct):
        ct.pearls.discard((5, 4))
        ct.set_body([(5, 4), (5, 5), (5, 6), (5, 7)])
    pred = turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert body.tiles == idxs(m, [(5, 7), (5, 6), (5, 5), (5, 4)])
    assert pred == idxs(m, [(5, 7), (5, 6), (5, 5), (5, 4)])
    assert body.eaten == [m.idx(5, 4)]
    assert ct.logs == []


def test_sprint_nne_no_pearls(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7), (5, 8), (5, 9)])
    m, body = start(ct)
    def engine(ct):
        ct.set_body([(6, 3), (5, 3), (5, 4), (5, 5)])
    # length 5: ceil(5/4) = 2 free steps (N, N), E is paid -> length 4
    pred = turn(ct, m, body, 1, lambda ct: actions.moves(ct, [D.NORTH, D.NORTH, D.EAST]), engine)
    assert body.predicted is None and body.length == 4
    assert body.tiles == idxs(m, [(5, 5), (5, 4), (5, 3), (6, 3)])
    assert pred == idxs(m, [(5, 5), (5, 4), (5, 3), (6, 3)])
    assert ct.logs == []
    for xy in [(5, 6), (5, 7), (5, 8), (5, 9)]:
        assert not m.is_self(m.idx(*xy))


def test_sprint_nne_with_one_pearl(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7), (5, 8), (5, 9)])
    ct.pearls.add((5, 3))
    m, body = start(ct)
    def engine(ct):
        ct.pearls.discard((5, 3))
        ct.set_body([(6, 3), (5, 3), (5, 4), (5, 5), (5, 6)])
    # 2 free steps; the pearl on step 2 stops the tail; the paid E drops 2 -> length 5
    pred = turn(ct, m, body, 1, lambda ct: actions.moves(ct, [D.NORTH, D.NORTH, D.EAST]), engine)
    assert body.tiles == idxs(m, [(5, 6), (5, 5), (5, 4), (5, 3), (6, 3)])
    assert pred == idxs(m, [(5, 6), (5, 5), (5, 4), (5, 3), (6, 3)])
    assert ct.logs == []


def test_predict_sprint_step_order_and_drops():
    """Mid-sprint the body is right after every step, not just at the end."""
    ct = FakeCt(10, 10, head=(5, 5))
    # bent so the whole body is inside the 7x7 window at a fresh start
    ct.set_body([(5, 5), (5, 6), (5, 7), (5, 8), (6, 8)])
    m, body = start(ct)
    actions.moves(ct, [D.NORTH, D.NORTH, D.EAST])
    body.predict(ct, m)
    # length 5: steps 1-2 free (drop 1 each), step 3 paid (drops 2)
    assert body.predicted == idxs(m, [(5, 5), (5, 4), (5, 3), (6, 3)])
    assert body.predicted_seq == body.head_seq + 3
    assert body._dropped == idxs(m, [(6, 8), (5, 8), (5, 7), (5, 6)])


def test_unaffordable_sprint_does_not_raise():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6)])
    m, body = start(ct)
    actions.moves(ct, [D.NORTH, D.NORTH, D.NORTH, D.NORTH])
    body.predict(ct, m)                          # engine kills us; we just must not crash
    assert len(body.predicted) >= 1


def test_split_parent_drops_k_without_clearing(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(10, 10, head=(5, 5))
    # bent so the whole body is inside the 7x7 window at a fresh start
    xys = [(5, 5), (5, 6), (5, 7), (5, 8), (6, 8), (7, 8)]
    ct.set_body(xys)
    m, body = start(ct)
    before = [m.self_seq[m.idx(*xy)] for xy in xys]
    def engine(ct):
        ct.set_body(xys[:4])                          # parent keeps the front 4, doesn't move
        # the child appears where our tail was, with a new id, facing away from us
        ct.place([(7, 8), (6, 8)], dragon_id=1, team=ct.team)
    pred = turn(ct, m, body, 1, lambda ct: actions.split(ct, 2), engine)
    assert body.tiles == idxs(m, xys[:4][::-1])
    assert pred == idxs(m, xys[:4][::-1])
    assert ct.logs == []
    for xy in xys[4:]:
        assert not m.is_self(m.idx(*xy))
    after = [m.self_seq[m.idx(*xy)] for xy in xys]
    assert after == before                            # nothing rewritten, nothing cleared
    assert m.is_friend(m.idx(7, 8), 2, 0)             # the child shows up in occ


def test_split_child_fresh_start_reversed():
    """The child's body is the parent's old rear, reversed. Parent: (5,5)..(5,0)
    head north; child of 3 gets head (5,0), then (5,9), (5,8), facing south —
    away from the parent's remaining tail at (5,7), per the split rule."""
    ct = FakeCt(10, 10, head=(5, 0), dragon_id=1)
    ct.set_body([(5, 0), (5, 9), (5, 8)])            # facings derived: body faces the head
    ct.place([(5, 5), (5, 6), (5, 7)], dragon_id=0, team=ct.team)
    m, body = start(ct)
    assert body.tiles == idxs(m, [(5, 8), (5, 9), (5, 0)])
    assert body.known() == 3
    assert m.is_friend(m.idx(5, 7), 1, 0) and not m.is_self(m.idx(5, 7))


# --- checks, logs, portals, wrap ------------------------------------------

def test_length_mismatch_invisible_pearl(monkeypatch):
    """Engine says one longer than predicted: the dropped tail tile comes back."""
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m, body = start(ct)
    def engine(ct):
        ct.set_body([(5, 4), (5, 5), (5, 6), (5, 7)])   # a pearl spawned on (5,4) this round
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert body.tiles == idxs(m, [(5, 7), (5, 6), (5, 5), (5, 4)])
    assert body.known() == 4
    assert len(ct.logs) == 1 and ct.logs[0].startswith("BODY len 2")
    assert "predicted 3 got 4" in ct.logs[0]


def test_restore_dropped_tail_out_of_view(monkeypatch):
    """The engine reports one longer than predicted, and the restored tail
    tile is out of the new head's view, so only the `_dropped` restore (not
    the window) can know it."""
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(20, 20, head=(10, 10))
    ct.set_body([(10, 10), (10, 11), (10, 12), (10, 13)])
    m, body = start(ct)
    def engine(ct):
        ct.set_body([(10, 9), (10, 10), (10, 11), (10, 12), (10, 13)])   # unseen pearl on (10,9)
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert body.tiles == idxs(m, [(10, 13), (10, 12), (10, 11), (10, 10), (10, 9)])
    assert body.known() == 5
    assert m.is_self(m.idx(10, 13)) and m.self_index(m.idx(10, 13)) == 4
    assert len(ct.logs) == 1 and ct.logs[0].startswith("BODY len")


def test_restore_two_dropped_tiles_from_the_right_end(monkeypatch):
    """A sprint drops three tail tiles; the engine only pays for two, so the
    restore must take the LAST two dropped (closest to the tail that
    remains), not the first two."""
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(20, 20, head=(10, 10))
    ct.set_body([(10, 10), (10, 11), (10, 12), (10, 13)])
    m, body = start(ct)
    def engine(ct):
        # unseen pearls on (10,9) and (10,8): 4 + 2 - 1 = 5
        ct.set_body([(10, 8), (10, 9), (10, 10), (10, 11), (10, 12)])
    turn(ct, m, body, 1, lambda ct: actions.moves(ct, [D.NORTH, D.NORTH]), engine)
    assert body.tiles == idxs(m, [(10, 12), (10, 11), (10, 10), (10, 9), (10, 8)])
    assert m.is_self(m.idx(10, 12))
    assert not m.is_self(m.idx(10, 13))
    assert len(ct.logs) == 1 and ct.logs[0].startswith("BODY len")


def test_length_mismatch_stale_pearl(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.pearls.add((5, 4))                              # map believes a pearl is there
    m, body = start(ct)
    def engine(ct):
        ct.pearls.discard((5, 4))
        ct.set_body([(5, 4), (5, 5), (5, 6)])          # it wasn't
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert body.tiles == idxs(m, [(5, 6), (5, 5), (5, 4)])
    assert not m.is_self(m.idx(5, 7))
    assert len(ct.logs) == 1 and "eaten [" in ct.logs[0]


def test_no_logs_when_debug_off(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", False)
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m, body = start(ct)
    def engine(ct):
        ct.set_body([(5, 4), (5, 5), (5, 6), (5, 7)])
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert ct.logs == []
    assert body.length == 4 and body.known() == 4     # still corrected


def test_window_overrides_history(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(20, 20, head=(10, 10))
    xys = [(10, 10 + i) for i in range(6)]
    ct.set_body(xys)
    m, body = start(ct)
    # corrupt history: claim segment 1 is somewhere else, and make the far tail "known"
    body.predicted = list(body.tiles)
    body.predicted[-2] = m.idx(3, 3)
    m.self_seq[m.idx(3, 3)] = body.head_seq - 1        # stamp it as that segment first
    body.predicted[0] = m.idx(10, 15)                  # true tail, out of view
    body.predicted_seq = body.head_seq
    body._added = 0
    body._dropped = []
    m.update(ct, 2)
    body.update(ct, m)
    assert body.tiles[-2] == m.idx(10, 11)             # window won
    assert body.tiles[0] == m.idx(10, 15)              # history beyond view survived
    assert any(l.startswith("BODY window") for l in ct.logs)
    assert not m.is_self(m.idx(3, 3))                  # the stale stamp was cleared


def test_wrap_around(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(10, 10, head=(0, 0))
    ct.set_body([(0, 0), (0, 1), (0, 2)])
    m, body = start(ct)
    def engine(ct):
        ct.set_body([(0, 9), (0, 0), (0, 1)])
    pred = turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert body.tiles == idxs(m, [(0, 1), (0, 0), (0, 9)])
    assert pred == idxs(m, [(0, 1), (0, 0), (0, 9)])
    assert ct.logs == []


def _linked_portal(ct):
    """Portal 3: north edge of (4,5) <-> north edge of (7,3). Both in view of (4,5).
    Going north through (4,5)'s edge emerges north of (7,3), i.e. at (7,2)."""
    ct.portals[(4, 5, 0)] = 3
    ct.portals[(7, 3, 0)] = 3


def test_linked_portal_single_step(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(10, 10, head=(4, 5), heading=D.WEST)
    ct.set_body([(4, 5), (5, 5), (6, 5)], heading=D.WEST)
    _linked_portal(ct)
    m, body = start(ct)
    assert m.nbr[m.idx(4, 5) * 4 + 0] == m.idx(7, 2)
    def engine(ct):
        ct.set_body([(7, 2), (4, 5), (5, 5)], heading=D.NORTH, facings={(4, 5): D.NORTH})
    pred = turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert body.tiles == idxs(m, [(5, 5), (4, 5), (7, 2)])
    assert pred == idxs(m, [(5, 5), (4, 5), (7, 2)])
    assert ct.logs == []


def test_linked_portal_mid_sprint(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(10, 10, head=(4, 5), heading=D.WEST)
    ct.set_body([(4, 5), (5, 5), (6, 5), (7, 5)], heading=D.WEST)
    _linked_portal(ct)
    m, body = start(ct)
    def engine(ct):
        ct.set_body([(8, 2), (7, 2), (4, 5)], heading=D.EAST, facings={(4, 5): D.NORTH})
    pred = turn(ct, m, body, 1, lambda ct: actions.moves(ct, [D.NORTH, D.EAST]), engine)
    assert body.tiles == idxs(m, [(4, 5), (7, 2), (8, 2)])
    assert pred == idxs(m, [(4, 5), (7, 2), (8, 2)])
    assert ct.logs == []


def test_unknown_portal_mid_sprint(monkeypatch):
    """Portal exit far away and unseen; the sprint carries on 3 steps past it.
    Placeholders keep the indices right, the head check fixes the head, the
    window fills in the two body tiles behind it."""
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(30, 30, head=(4, 5), heading=D.WEST)
    ct.set_body([(4, 5) ] + [(5 + i, 5) for i in range(5)], heading=D.WEST)   # length 6
    ct.portals[(4, 5, 0)] = 3
    ct.portals[(20, 20, 0)] = 3                       # partner: north edge of (20,20)
    m, body = start(ct)
    assert m.nbr[m.idx(4, 5) * 4 + 0] == -2
    actions.moves(ct, [D.NORTH, D.EAST, D.EAST, D.EAST])
    body.predict(ct, m)
    assert body.predicted == [-1, -1, -1, -1]         # 6 + 4 - (1+1+2+2) = 4 (2 free steps), all unknown
    # engine: emerge at (20,19), then E,E,E -> head (23,19); length 4
    ct.set_body([(23, 19), (22, 19), (21, 19), (20, 19)], heading=D.EAST)
    m.update(ct, 2)
    body.update(ct, m)
    assert body.tiles == idxs(m, [(20, 19), (21, 19), (22, 19), (23, 19)])
    assert body.known() == 4
    assert [l.split()[1] for l in ct.logs] == ["head"]   # only the head check fired


def test_head_mismatch_marks_walked_tiles_unknown(monkeypatch):
    """The step-3 loop that marks walked-but-wrong tiles -1 is what stops step 5
    from stamping a wrong walk into self_seq. Sprint N N N N with no portals
    known walks (4,4),(4,3),(4,2),(4,1); the engine instead reports the head
    somewhere else entirely (an unseen portal), so every walked tile must be
    unmarked, not left pointing at tiles we never actually stood on."""
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(30, 30, head=(4, 5))
    ct.set_body([(4, 5), (5, 5), (6, 5), (7, 5), (8, 5)])   # heading W, length 5
    m, body = start(ct)

    def engine(ct):
        # stand-in for an unseen portal: the engine reports a head the geo
        # walk never predicted (no ct.portals registration needed here — the
        # (20,20)-(20,21) edge is itself a plain grid edge, so registering a
        # portal on it would corrupt nbr for the very adjacency step 4 needs)
        ct.set_body([(20, 20), (20, 21), (20, 22)], heading=D.NORTH)

    # length 5: 2 free steps, 2 paid -> 5 + 4 - (1+1+2+2) = 3
    pred = turn(ct, m, body, 1, lambda ct: actions.moves(ct, [D.NORTH, D.NORTH, D.NORTH, D.NORTH]), engine)
    assert pred == idxs(m, [(4, 3), (4, 2), (4, 1)])
    assert body.tiles == idxs(m, [(20, 22), (20, 21), (20, 20)])
    assert body.known() == 3
    assert not m.is_self(m.idx(4, 2))
    assert not m.is_self(m.idx(4, 1))
    assert not m.is_self(m.idx(4, 3))
    assert m.is_self(m.idx(20, 21))
    assert len(ct.logs) == 1 and ct.logs[0].startswith("BODY head")


def test_eaten_pearl_out_of_view_is_cleared(monkeypatch):
    """A pearl eaten mid-sprint sits on a tile that may be 4+ from the new
    head (out of view). Map.update never revisits it, so without the step-5
    clear it would stay marked eaten forever, even though the tile is (and
    stays) one of our own body segments."""
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(30, 30, head=(10, 10))
    ct.set_body([(10, 10 + i) for i in range(9)])           # length 9, heading N
    ct.pearls.add((10, 9))
    m, body = start(ct)

    def engine(ct):
        ct.pearls.discard((10, 9))
        # length 9: 3 free steps (the first eats), 2 paid -> 9 + 5 - (0+1+1+2+2) = 8
        ct.set_body([(10, 5 + i) for i in range(8)])

    turn(ct, m, body, 1, lambda ct: actions.moves(ct, [D.NORTH] * 5), engine)
    assert m.pearl[m.idx(10, 9)] == 0
    assert not m.probable_pearl(m.idx(10, 9), 2)
    assert m.is_self(m.idx(10, 9))
    assert ct.logs == []


def test_skipped_predict_does_not_revive_old_stamps():
    """If predict() is skipped mid-game, tiles the tail has already left must
    not come back as is_self just because update()'s fresh-start branch
    restarted seq low enough to catch their old stamps."""
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m, body = start(ct)
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH),
         lambda ct: ct.set_body([(5, 4), (5, 5), (5, 6)]))
    prev_head_seq = m.head_seq
    body.predicted = None                                   # simulate a skipped predict
    ct.set_body([(5, 3), (5, 4), (5, 5)])
    m.update(ct, 3)
    body.update(ct, m)
    assert not m.is_self(m.idx(5, 6))
    assert not m.is_self(m.idx(5, 7))
    assert m.is_self(m.idx(5, 5))
    assert body.known() == 3
    assert m.head_seq > prev_head_seq


def test_split_child_partly_out_of_view_then_moves(monkeypatch):
    """A child of 5 whose far segments are out of view learns them as it moves."""
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(20, 20, head=(10, 10), dragon_id=1)
    xys = [(10, 10 + i) for i in range(5)]           # (10,14) is 4 away: unseen
    ct.set_body(xys)
    m, body = start(ct)
    assert body.known() == 4 and body.tiles[0] == -1
    def engine(ct):
        ct.set_body([(10, 9)] + xys[:4])
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert body.known() == 5 and ct.logs == []


# --- own segments seen but not linked to the head ---------------------------

# A fresh child of 12: head (10,10) north, body runs south out of view, loops
# east and back north, and the tail (13,12) comes back into the 7x7 window.
# The chain from the head stops at (10,13): (10,14) is out of view.
_LOOP = [(10, 10), (10, 11), (10, 12), (10, 13), (10, 14), (11, 14), (12, 14),
         (13, 14), (14, 14), (14, 13), (14, 12), (13, 12)]


def _loop_child():
    ct = FakeCt(20, 20, head=(10, 10), dragon_id=1)
    ct.set_body(_LOOP)
    m, body = start(ct)
    return ct, m, body


def test_unlinked_own_segment_goes_in_occ():
    ct, m, body = _loop_child()
    tail = m.idx(13, 12)
    assert body.tiles[0] == -1                         # its place in the body is unknown
    assert not m.is_self(tail)
    assert m.occ[tail] != 0
    assert m.is_friend(tail, 1, 0)
    assert not pathfinding.can_enter(m, tail, 1, 1)
    assert not pathfinding.can_enter(m, tail, 20, 1)  # no segment index: blocked at any step


def test_linked_segments_and_head_stay_out_of_occ():
    ct, m, body = _loop_child()
    for xy in _LOOP[:4]:
        t = m.idx(*xy)
        assert m.is_self(t) and m.occ[t] == 0


def test_unlinked_occ_cleared_when_seen_empty():
    ct, m, body = _loop_child()
    def engine(ct):
        ct.set_body([(10, 9)] + _LOOP[:-1])            # tail leaves (13,12) for (14,12), out of view
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert m.occ[m.idx(13, 12)] == 0
    assert not m.is_self(m.idx(13, 12))


def test_known_unlinked_segment_stays_self_only():
    """A tail known from history, visible, but past where the chain breaks:
    it is already in the self layer, so it must not also go in occ."""
    ct, m, body = _loop_child()
    body.predicted = [m.idx(*xy) for xy in reversed(_LOOP)]
    body.predicted_seq = body.head_seq
    body._added = 0
    body._dropped = []
    m.update(ct, 2)
    body.update(ct, m)
    tail = m.idx(13, 12)
    assert body.tiles[0] == tail
    assert m.is_self(tail) and m.self_index(tail) == 11
    assert m.occ[tail] == 0
