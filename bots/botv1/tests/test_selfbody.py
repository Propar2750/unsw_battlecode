import actions
import config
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
    return m, body


def turn(ct, m, body, now, send, engine):
    """Finish this turn (send an action, predict), let the fake engine apply it,
    then run the next turn's update. `send(ct)` calls into actions; `engine(ct)`
    sets the new body/length on the FakeCt."""
    send(ct)
    body.predict(ct, m)
    engine(ct)
    m.update(ct, now + 1)
    body.update(ct, m)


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

def test_plain_moves_keep_last_length_tiles():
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


def test_body_beyond_window():
    """After many moves the tail is far outside the window and still known."""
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

def test_growth_keeps_old_tail():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.pearls.add((5, 4))
    m, body = start(ct)
    def engine(ct):
        ct.pearls.discard((5, 4))
        ct.set_body([(5, 4), (5, 5), (5, 6), (5, 7)])
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert body.tiles == idxs(m, [(5, 7), (5, 6), (5, 5), (5, 4)])
    assert body.eaten == [m.idx(5, 4)]
    assert ct.logs == []


def test_sprint_nne_no_pearls():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7), (5, 8), (5, 9)])
    m, body = start(ct)
    def engine(ct):
        ct.set_body([(6, 3), (5, 3), (5, 4)])
    turn(ct, m, body, 1, lambda ct: actions.moves(ct, [D.NORTH, D.NORTH, D.EAST]), engine)
    assert body.predicted is None and body.length == 3
    assert body.tiles == idxs(m, [(5, 4), (5, 3), (6, 3)])
    assert ct.logs == []
    for xy in [(5, 5), (5, 6), (5, 7), (5, 8), (5, 9)]:
        assert not m.is_self(m.idx(*xy))


def test_sprint_nne_with_one_pearl():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7), (5, 8), (5, 9)])
    ct.pearls.add((5, 3))
    m, body = start(ct)
    def engine(ct):
        ct.pearls.discard((5, 3))
        ct.set_body([(6, 3), (5, 3), (5, 4), (5, 5)])
    turn(ct, m, body, 1, lambda ct: actions.moves(ct, [D.NORTH, D.NORTH, D.EAST]), engine)
    assert body.tiles == idxs(m, [(5, 5), (5, 4), (5, 3), (6, 3)])
    assert ct.logs == []


def test_predict_sprint_step_order_and_drops():
    """Mid-sprint the body is right after every step, not just at the end."""
    ct = FakeCt(10, 10, head=(5, 5))
    # bent so the whole body is inside the 7x7 window at a fresh start
    ct.set_body([(5, 5), (5, 6), (5, 7), (5, 8), (6, 8)])
    m, body = start(ct)
    actions.moves(ct, [D.NORTH, D.NORTH, D.EAST])
    body.predict(ct, m)
    assert body.predicted == idxs(m, [(5, 4), (5, 3), (6, 3)])
    assert body.predicted_seq == body.head_seq + 3
    assert body._dropped == idxs(m, [(6, 8), (5, 8), (5, 7), (5, 6), (5, 5)])


def test_unaffordable_sprint_does_not_raise():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6)])
    m, body = start(ct)
    actions.moves(ct, [D.NORTH, D.NORTH, D.NORTH, D.NORTH])
    body.predict(ct, m)                          # engine kills us; we just must not crash
    assert len(body.predicted) >= 1


def test_split_parent_drops_k_without_clearing():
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
    turn(ct, m, body, 1, lambda ct: actions.split(ct, 2), engine)
    assert body.tiles == idxs(m, xys[:4][::-1])
    assert ct.logs == []
    for xy in xys[4:]:
        assert not m.is_self(m.idx(*xy))
    after = [m.self_seq[m.idx(*xy)] for xy in xys]
    assert after == before                            # nothing rewritten, nothing cleared
    assert m.is_friend(m.idx(7, 8), 2, 0)             # the child shows up in occ


def test_split_child_fresh_start_reversed():
    """The child's body is the parent's old rear, reversed. Parent: (5,5)..(5,0)
    head north; child of 3 gets head (5,0), then (5,9), (5,8), facing back
    towards the parent's remaining tail at (5,7)."""
    ct = FakeCt(10, 10, head=(5, 0), dragon_id=1)
    ct.set_body([(5, 0), (5, 9), (5, 8)])            # facings derived: body faces the head
    ct.place([(5, 5), (5, 6), (5, 7)], dragon_id=0, team=ct.team)
    m, body = start(ct)
    assert body.tiles == idxs(m, [(5, 8), (5, 9), (5, 0)])
    assert body.known() == 3
    assert m.is_friend(m.idx(5, 7), 1, 0) and not m.is_self(m.idx(5, 7))
