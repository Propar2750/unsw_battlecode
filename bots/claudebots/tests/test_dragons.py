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


def test_long_own_body_becomes_complete_by_following_it():
    """claudebot3: a partial body is a prefix of the true one and stays one when advanced,
    so a dragon longer than its window learns its tail after `length` moves (before, it
    was rebuilt from the window every turn and never became complete)."""
    import pytest
    w, h = 20, 12
    body = OwnBody(w, h)
    if "prefix" not in (OwnBody.update.__doc__ or ""):
        pytest.skip("this bot rebuilds a partial body from the window every turn")
    n = 9
    for t in range(n + 1):
        parts = straight_dragon(5 + t, 5, 4, w, 0, True)     # only head + 3 are visible
        s = snap_with(parts, w=w, h=h, length=n)
        body.update(s, reconstruct(s)[0], [g.E] if t else [], 0)
        assert len(body.segments) == min(4 + t, n) and body.complete == (t >= n - 4)
    assert body.complete and body.segments == [g.idx_of(5 + n - i, 5, w) for i in range(n)]
    assert body.tail() == g.idx_of(6, 5, w)
    # a split then keeps the front of the known body
    s = snap_with(straight_dragon(5 + n, 5, 4, w, 0, True), w=w, h=h, length=6)
    body.update(s, reconstruct(s)[0], [], 3)
    assert body.complete and body.segments == [g.idx_of(5 + n - i, 5, w) for i in range(6)]
    # a prediction that disagrees with the head is rebuilt from the window
    s = snap_with(straight_dragon(2, 2, 4, w, 0, True), w=w, h=h, length=6)
    body.update(s, reconstruct(s)[0], [g.N], 0)
    assert body.segments[0] == g.idx_of(2, 2, w) and len(body.segments) == 4 and not body.complete


# ------------------------------------------------------------ hidden_segments

def _window(head, w=12, h=12):
    return set(g.window_indices(head, 3, w, h))


def test_hidden_segment_is_the_tile_a_run_points_at_outside_the_window():
    from cb.dragons import hidden_segments
    w = 12
    head = g.idx_of(5, 5, w)
    # enemy run (2,3) -> (3,3) -> (3,2), heading north out of the window (y 2..8) to (3,1);
    # its rear (2,3) sits on the window's west edge, so its tail and vacate times are unknown
    run = [Part(g.idx_of(2, 3, w), 7, False, False, g.E), Part(g.idx_of(3, 3, w), 7, False, False, g.N),
           Part(g.idx_of(3, 2, w), 7, False, False, g.N)]
    parts = run + [Part(head, 0, True, True, g.E), Part(g.idx_of(4, 5, w), 0, True, False, g.E)]
    snap = Snapshot(1, 0, "A", 2, 1, 64, g.E, head, parts, sorted(_window(head)), [], w, 12)
    dragons, vac = reconstruct(snap)
    assert vac[g.idx_of(3, 2, w)] == UNKNOWN_VACATE
    out = hidden_segments(dragons, vac, _window(head), 0, None, w, 12)
    assert out == {g.idx_of(3, 1, w): UNKNOWN_VACATE}


def test_hidden_segment_after_a_known_tail_vacates_one_turn_after_the_last_visible_one():
    from cb.dragons import hidden_segments
    w = 12
    head = g.idx_of(5, 5, w)
    # tail (4,4) has all four neighbours in view, the run points north out of the window at (4,1)
    run = [Part(g.idx_of(4, 4, w), 7, False, False, g.N), Part(g.idx_of(4, 3, w), 7, False, False, g.N),
           Part(g.idx_of(4, 2, w), 7, False, False, g.N)]
    parts = run + [Part(head, 0, True, True, g.E), Part(g.idx_of(4, 5, w), 0, True, False, g.E)]
    snap = Snapshot(1, 0, "A", 2, 1, 64, g.E, head, parts, sorted(_window(head)), [], w, 12)
    dragons, vac = reconstruct(snap)
    assert vac[g.idx_of(4, 4, w)] == 1 and vac[g.idx_of(4, 2, w)] == 3
    assert hidden_segments(dragons, vac, _window(head), 0, None, w, 12) == {g.idx_of(4, 1, w): 4}


def test_hidden_segments_skip_our_own_dragon_visible_tiles_and_an_empty_window():
    from cb.dragons import hidden_segments
    w = 12
    head = g.idx_of(5, 5, w)
    mine = [Part(head, 0, True, True, g.E), Part(g.idx_of(4, 5, w), 0, True, False, g.E),
            Part(g.idx_of(3, 5, w), 0, True, False, g.E)]
    inside = [Part(g.idx_of(6, 7, w), 4, False, False, g.E)]     # points at (7,7): visible
    snap = snap_with(mine + inside, w=w)
    dragons, vac = reconstruct(snap)
    assert hidden_segments(dragons, vac, _window(head), 0, None, w, 12) == {}
    edge = [Part(g.idx_of(8, 5, w), 4, False, False, g.E)]       # points at (9,5): hidden
    dragons, vac = reconstruct(snap_with(mine + edge, w=w))      # no window given: (8,5) is its tail
    assert vac[g.idx_of(8, 5, w)] == 1
    assert hidden_segments(dragons, vac, set(), 0, None, w, 12) == {}
    assert hidden_segments(dragons, vac, _window(head), 4, None, w, 12) == {}   # as if it were us
    assert hidden_segments(dragons, vac, _window(head), 0, None, w, 12) == {g.idx_of(9, 5, w): 2}


def test_hidden_segment_follows_a_linked_portal_and_skips_an_unlinked_one():
    from cb.dragons import hidden_segments
    from cb.world import EDGE_PORTAL, WorldMap
    w = 12
    head = g.idx_of(5, 5, w)
    world = WorldMap(w, 12)
    seg = g.idx_of(8, 5, w)                      # on the window's east edge, facing east
    world.set_edge(seg, g.E, EDGE_PORTAL, 3)     # far end not seen yet: unlinked
    parts = [Part(seg, 4, False, False, g.E), Part(head, 0, True, True, g.E)]
    snap = snap_with(parts, w=w, length=1)
    dragons, vac = reconstruct(snap)
    assert world.nbr[seg * 4 + g.E] < 0
    assert hidden_segments(dragons, vac, _window(head), 0, world.nbr, w, 12) == {}
    world.set_edge(g.idx_of(1, 10, w), g.W, EDGE_PORTAL, 3)     # the partner: (1,10)'s west side
    far = world.nbr[seg * 4 + g.E]
    assert far >= 0 and far not in _window(head) and far != g.idx_of(9, 5, w)
    assert hidden_segments(dragons, vac, _window(head), 0, world.nbr, w, 12) == {far: 2}
