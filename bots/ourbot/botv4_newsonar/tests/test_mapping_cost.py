"""Map cost optimizations must not change the map (spec 2026-09-26-map-cost)."""
import pytest

import mapping
from conftest import DIRS, FakeCt
from mapping import Map, N, E, S, W


def reference_geo(w, h):
    """The old per-tile loop that built _geo_nbr, kept as the reference."""
    n = w * h
    geo = [0] * (4 * n)
    for idx in range(n):
        x = idx % w
        y = idx // w
        base = idx * 4
        geo[base + N] = ((y - 1) % h) * w + x       # north
        geo[base + E] = y * w + ((x + 1) % w)       # east
        geo[base + S] = ((y + 1) % h) * w + x       # south
        geo[base + W] = y * w + ((x - 1) % w)       # west
    return geo


@pytest.mark.parametrize("w,h", [(32, 32), (54, 18), (25, 35), (1, 1), (1, 5),
                                 (5, 1), (2, 2), (3, 7)])
def test_geo_nbr_matches_old_loop(w, h):
    m = Map(w, h)
    assert m._geo_nbr == reference_geo(w, h)
    # a fresh map's nbr is the geometric table
    assert m.nbr == m._geo_nbr


# ---------------------------------------------------------------------------
# Map.update skips the edge pass for tiles whose four edges are known
# ---------------------------------------------------------------------------


def old_edge_pass(m, ct):
    """What update's edge pass did before the skip: set_edge on every edge of every tile."""
    mapping._build_enum_maps()
    for tile in ct.get_tiles():
        pos = tile.get_position()
        idx = pos.y * m.w + pos.x
        for d in range(4):
            e = tile.get_edge(DIRS[d])
            m.set_edge(idx, d, mapping._EDGE_MAP[e.get_edge_type()], e.get_portal_id())


def static_state(m):
    return m.edge, m.portal_id, m.nbr, m._portals


def count_set_edge(monkeypatch):
    """Wrap Map.set_edge so every call is recorded as (idx, d); returns the list."""
    calls = []
    orig = Map.set_edge

    def wrapper(self, idx, d, edge_type, pid, **kwargs):
        if kwargs.get("source",2) == 2:
            calls.append((idx, d))
        orig(self, idx, d, edge_type, pid, **kwargs)

    monkeypatch.setattr(Map, "set_edge", wrapper)
    return calls


def busy_view():
    """20x20, head at (10,10): kelp, a portal pair both in view, a portal with one end in view."""
    ct = FakeCt(20, 20, (10, 10))
    ct.kelp.add((10, 9, N))
    ct.portals[(8, 8, W)] = 1
    ct.portals[(12, 12, W)] = 1
    ct.portals[(9, 11, E)] = 2
    ct.portals[(2, 2, W)] = 2        # out of view
    return ct


def test_second_update_over_known_view_calls_set_edge_zero_times(monkeypatch):
    ct = busy_view()
    m = Map(20, 20)
    calls = count_set_edge(monkeypatch)
    m.update(ct, 1)
    assert len(calls) > 0
    calls.clear()
    m.update(ct, 2)
    assert calls == []


def test_skipped_update_leaves_same_map_as_old_path():
    ct = busy_view()
    m = Map(20, 20)
    m.update(ct, 1)
    m.update(ct, 2)

    ref = Map(20, 20)
    # Isolate edge-pass optimization from symmetry backfill of the full update.
    m.sym.sym_candidates = ref.sym.sym_candidates = 0
    m = Map(20, 20)
    m.sym.sym_candidates = 0
    m.update(ct, 1)
    m.update(ct, 2)
    old_edge_pass(ref, ct)
    old_edge_pass(ref, ct)
    assert static_state(m) == static_state(ref)
    # sanity: the pair is linked, the lone end still waits for its exit
    assert ref.nbr[ref.idx(8, 8) * 4 + W] >= 0
    assert ref.nbr[ref.idx(9, 11) * 4 + E] == -2


def test_tile_with_one_unknown_edge_is_still_processed(monkeypatch):
    ct = FakeCt(20, 20, (10, 10))
    m = Map(20, 20)
    # bottom-right corner of the view: its east edge faces out of view, so no
    # neighbour processed earlier in the pass can fill it in
    t = m.idx(13, 13)
    for d in (N, S, W):
        m.set_edge(t, d, 1, -1)
    calls = count_set_edge(monkeypatch)
    m.update(ct, 1)
    assert (t, E) in calls
    assert m.edge[t * 4 + E] == 1


def test_portal_second_end_seen_later_links_after_first_end_skipped(monkeypatch):
    ct = FakeCt(20, 20, (10, 10))
    ct.portals[(11, 10, E)] = 3
    ct.portals[(5, 7, W)] = 3        # out of the first view (x 7..13)
    m = Map(20, 20)
    m.update(ct, 1)
    m.update(ct, 2)
    a = m.idx(11, 10)
    assert m.nbr[a * 4 + E] == -2

    # move so both ends are in view; the first end's tile is fully known and skipped
    ct.head_xy = (8, 9)
    calls = count_set_edge(monkeypatch)
    m.update(ct, 3)
    assert not any(idx == a for idx, _ in calls)
    # east across the portal at (11,10) comes out east of the partner edge: (5,7)
    assert m.nbr[a * 4 + E] == m.idx(5, 7)
    assert m.nbr[m.idx(5, 7) * 4 + W] == m.idx(11, 10)

    # and the map matches one built the old way over the same two views
    ref = Map(20, 20)
    first = FakeCt(20, 20, (10, 10))
    first.portals = ct.portals
    old_edge_pass(ref, first)
    old_edge_pass(ref, first)
    old_edge_pass(ref, ct)
    assert static_state(m) == static_state(ref)
