from cb import geometry as g


def test_direction_algebra():
    assert [g.opposite(d) for d in g.DIRS] == [g.S, g.W, g.N, g.E]
    assert [g.left(d) for d in g.DIRS] == [g.W, g.N, g.E, g.S]
    assert [g.right(d) for d in g.DIRS] == [g.E, g.S, g.W, g.N]
    assert g.opposite(7) == 1  # only low bits matter


def test_idx_roundtrip_and_wrap():
    w, h = 5, 3
    for y in range(h):
        for x in range(w):
            assert g.xy_of(g.idx_of(x, y, w), w) == (x, y)
    assert g.wrap_xy(-1, -1, w, h) == (4, 2)
    assert g.wrap_xy(5, 3, w, h) == (0, 0)


def test_step_wraps_on_every_border():
    w, h = 4, 3
    top_left = 0
    assert g.step(top_left, g.N, w, h) == g.idx_of(0, 2, w)
    assert g.step(top_left, g.W, w, h) == g.idx_of(3, 0, w)
    bottom_right = g.idx_of(3, 2, w)
    assert g.step(bottom_right, g.S, w, h) == g.idx_of(3, 0, w)
    assert g.step(bottom_right, g.E, w, h) == g.idx_of(0, 2, w)
    assert g.step(g.step(5, g.E, w, h), g.W, w, h) == 5


def test_step_table_matches_step():
    w, h = 6, 4
    t = g.build_step_table(w, h)
    assert len(t) == 4 * w * h
    for idx in range(w * h):
        for d in g.DIRS:
            assert t[idx * 4 + d] == g.step(idx, d, w, h)


def test_bad_sizes_rejected():
    import pytest
    for w, h in [(0, 3), (3, 0), (-1, 2)]:
        with pytest.raises(ValueError):
            g.build_step_table(w, h)


def test_signed_delta_and_manhattan():
    assert g.signed_delta(0, 1, 10) == 1
    assert g.signed_delta(0, 9, 10) == -1
    assert g.signed_delta(0, 5, 10) == 5      # exact half: positive
    assert g.signed_delta(0, 6, 11) == -5
    w, h = 10, 10
    assert g.manhattan(g.idx_of(0, 0, w), g.idx_of(9, 9, w), w, h) == 2
    assert g.manhattan(g.idx_of(2, 2, w), g.idx_of(5, 6, w), w, h) == 7
    assert g.manhattan(3, 3, w, h) == 0


def test_direction_towards():
    w, h = 5, 5
    a = g.idx_of(0, 0, w)
    assert g.direction_towards(a, g.idx_of(4, 0, w), w, h) == g.W
    assert g.direction_towards(a, g.idx_of(0, 4, w), w, h) == g.N
    assert g.direction_towards(a, g.idx_of(1, 0, w), w, h) == g.E
    assert g.direction_towards(a, g.idx_of(2, 2, w), w, h) is None
    assert g.direction_towards(a, a, w, h) is None


def test_mirrors():
    w, h = 6, 4
    idx = g.idx_of(1, 0, w)
    assert g.xy_of(g.mirror_idx(g.SYM_X, idx, w, h), w) == (4, 0)
    assert g.xy_of(g.mirror_idx(g.SYM_Y, idx, w, h), w) == (1, 3)
    assert g.xy_of(g.mirror_idx(g.SYM_ROT, idx, w, h), w) == (4, 3)
    for sym in (g.SYM_X, g.SYM_Y, g.SYM_ROT):
        for i in range(w * h):
            assert g.mirror_idx(sym, g.mirror_idx(sym, i, w, h), w, h) == i   # involution
        for d in g.DIRS:
            assert g.mirror_dir(sym, g.mirror_dir(sym, d)) == d
    assert g.mirror_dir(g.SYM_X, g.E) == g.W and g.mirror_dir(g.SYM_X, g.N) == g.N
    assert g.mirror_dir(g.SYM_Y, g.N) == g.S and g.mirror_dir(g.SYM_Y, g.E) == g.E
    assert g.mirror_dir(g.SYM_ROT, g.N) == g.S and g.mirror_dir(g.SYM_ROT, g.E) == g.W


def test_window_indices_shape_and_wrap():
    w, h = 10, 10
    win = g.window_indices(g.idx_of(0, 0, w), 3, w, h)
    assert len(win) == 49
    assert win[0] == g.idx_of(7, 7, w)         # top-left of the window wraps
    assert win[24] == g.idx_of(0, 0, w)        # centre is the head
    assert win[48] == g.idx_of(3, 3, w)
    small = g.window_indices(0, 3, 5, 5)       # window bigger than the map repeats tiles
    assert len(small) == 49 and len(set(small)) == 25
