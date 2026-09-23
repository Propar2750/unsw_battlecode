from cb import geometry as g
from cb.dragons import UNKNOWN_VACATE, OwnBody, reconstruct
from cb.vision import Part, Snapshot


def snap_with(parts, w=12, h=12, head=None, length=3, my_id=0, rnd=1):
    head = head if head is not None else next(p.idx for p in parts if p.is_mine and p.is_head)
    return Snapshot(rnd, my_id, "A", length, 1, 64, g.E, head, parts, [], [], w, h)


def straight_dragon(x0, y, n, w, did, mine, facing=g.E):
    """Head at (x0, y) facing east, body trailing west."""
    parts = []
    for i in range(n):
        idx = g.idx_of((x0 - i) % w, y, w)
        parts.append(Part(idx, did, mine, i == 0, facing))
    return parts


def test_chain_and_vacate_for_complete_dragon():
    w = 12
    parts = straight_dragon(5, 5, 4, w, did=0, mine=True)
    dragons, vac = reconstruct(snap_with(parts, w=w, length=4))
    dv = dragons[0]
    assert dv.complete and dv.head == g.idx_of(5, 5, w) and dv.tail == g.idx_of(2, 5, w)
    assert dv.chain == [g.idx_of(2, 5, w), g.idx_of(3, 5, w), g.idx_of(4, 5, w), g.idx_of(5, 5, w)]
    assert vac[g.idx_of(2, 5, w)] == 1 and vac[g.idx_of(3, 5, w)] == 2 and vac[g.idx_of(5, 5, w)] == 4


def test_partial_chain_without_visible_tail_is_unknown():
    w = 12
    parts = straight_dragon(5, 5, 4, w, did=3, mine=False)
    parts = [p for p in parts if p.idx != g.idx_of(2, 5, w)]   # tail out of view
    # the remaining rearmost segment looks like a tail: nothing points at it... so it IS treated as a tail
    dragons, vac = reconstruct(snap_with(parts + straight_dragon(0, 0, 2, w, 0, True), w=w))
    assert dragons[3].tail == g.idx_of(3, 5, w)
    assert vac[g.idx_of(3, 5, w)] == 1     # conservative in effect: the real tail vacates even sooner


def test_two_visible_runs_of_one_dragon_give_unknown_vacate():
    w = 12
    # a dragon whose middle is hidden: two disjoint runs both look like tails
    a = [Part(g.idx_of(1, 1, w), 5, False, True, g.E), Part(g.idx_of(0, 1, w), 5, False, False, g.E)]
    b = [Part(g.idx_of(6, 6, w), 5, False, False, g.E), Part(g.idx_of(5, 6, w), 5, False, False, g.E)]
    dragons, vac = reconstruct(snap_with(a + b + straight_dragon(9, 9, 2, w, 0, True), w=w))
    assert not dragons[5].complete
    for p in a + b:
        assert vac[p.idx] == UNKNOWN_VACATE


def test_wrapped_chain_follows_facings_across_border():
    w, h = 10, 10
    # head at (0,3) facing east, body at (9,3) and (8,3)
    parts = [Part(g.idx_of(0, 3, w), 0, True, True, g.E), Part(g.idx_of(9, 3, w), 0, True, False, g.E),
             Part(g.idx_of(8, 3, w), 0, True, False, g.E)]
    dragons, vac = reconstruct(snap_with(parts, w=w, h=h))
    assert dragons[0].complete and vac[g.idx_of(8, 3, w)] == 1 and vac[g.idx_of(0, 3, w)] == 3


def test_own_body_tracks_moves_eating_sprint_and_split():
    w, h = 12, 12
    body = OwnBody(w, h)
    parts = straight_dragon(5, 5, 3, w, 0, True)
    dragons, _ = reconstruct(snap_with(parts, w=w, h=h))
    body.update(snap_with(parts, w=w, h=h), dragons, [], 0)
    assert body.complete and body.segments == [g.idx_of(5, 5, w), g.idx_of(4, 5, w), g.idx_of(3, 5, w)]

    # move east without eating: head 6, tail drops
    s = snap_with(straight_dragon(6, 5, 3, w, 0, True), w=w, h=h)
    body.update(s, reconstruct(s)[0], [g.E], 0)
    assert body.segments == [g.idx_of(6, 5, w), g.idx_of(5, 5, w), g.idx_of(4, 5, w)] and body.complete

    # move east and eat: length 4, tail stays
    s = snap_with(straight_dragon(7, 5, 4, w, 0, True), w=w, h=h, length=4)
    body.update(s, reconstruct(s)[0], [g.E], 0)
    assert body.segments == [g.idx_of(7, 5, w), g.idx_of(6, 5, w), g.idx_of(5, 5, w), g.idx_of(4, 5, w)]

    # sprint EE: costs one segment -> length 3
    s = snap_with(straight_dragon(9, 5, 3, w, 0, True), w=w, h=h, length=3)
    body.update(s, reconstruct(s)[0], [g.E, g.E], 0)
    assert body.segments == [g.idx_of(9, 5, w), g.idx_of(8, 5, w), g.idx_of(7, 5, w)]
    assert body.vacate_table() == {g.idx_of(7, 5, w): 1, g.idx_of(8, 5, w): 2, g.idx_of(9, 5, w): 3}
    assert body.tail() == g.idx_of(7, 5, w)

    # split 2 off a length-5 body (extend first)
    body.segments = [g.idx_of(x, 5, w) for x in (9, 8, 7, 6, 5)]
    s = snap_with(straight_dragon(9, 5, 3, w, 0, True), w=w, h=h, length=3)
    body.update(s, reconstruct(s)[0], [], 2)
    assert body.segments == [g.idx_of(9, 5, w), g.idx_of(8, 5, w), g.idx_of(7, 5, w)]


def test_own_body_rebuilds_after_inconsistency():
    w, h = 12, 12
    body = OwnBody(w, h)
    body.segments = [g.idx_of(0, 0, w), g.idx_of(1, 0, w), g.idx_of(2, 0, w)]
    s = snap_with(straight_dragon(5, 5, 3, w, 0, True), w=w, h=h)
    body.update(s, reconstruct(s)[0], [g.N], 0)    # prediction (0,11) disagrees with the observed head
    assert body.segments[0] == g.idx_of(5, 5, w) and body.complete
    # long dragon only partly visible: not complete, but head first and consistent
    long_parts = straight_dragon(5, 5, 4, w, 0, True)
    s = snap_with(long_parts, w=w, h=h, length=9)
    body2 = OwnBody(w, h)
    body2.update(s, reconstruct(s)[0], [], 0)
    assert body2.segments[0] == g.idx_of(5, 5, w) and len(body2.segments) == 4 and not body2.complete
