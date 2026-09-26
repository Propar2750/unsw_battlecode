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
