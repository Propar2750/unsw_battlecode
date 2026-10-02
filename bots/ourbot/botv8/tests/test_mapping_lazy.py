"""Lazy nbr rows (spec docs/specs/2026-10-02-first-turn-cpu.md §2, §6).

A lazy Map built with build_rows then build_all must end with the same static
layer as an eager Map given the same edges, whatever was written in between.
"""
import random

import pytest

from conftest import FakeCt
from mapping import Map, N, E, S, W
from test_mapping_cost import reference_geo

SIZES = [(32, 32), (54, 18), (25, 35), (1, 1), (1, 5), (5, 1), (2, 2), (3, 7), (64, 64)]


def static_state(m):
    return m.edge, m.portal_id, m.nbr, m._portals


def built_rows(m):
    """Rows the map has marked built."""
    return {y for y in range(m.h) if m._built[y]}


@pytest.mark.parametrize("w,h", SIZES)
def test_build_all_gives_the_eager_table(w, h):
    m = Map(w, h, lazy=True)
    assert not m.complete
    assert m.nbr == [-1] * (4 * w * h)
    m.build_all()
    assert m.complete
    assert m.nbr == reference_geo(w, h) == Map(w, h).nbr


def test_eager_map_is_complete_and_building_is_a_no_op():
    m = Map(10, 12)
    assert m.complete
    before = m.nbr[:]
    m.build_rows(3, 2)
    m.build_all()
    assert m.nbr == before


@pytest.mark.parametrize("y,r,rows", [
    (5, 2, {3, 4, 5, 6, 7}),
    (0, 2, {10, 11, 0, 1, 2}),         # wraps over the top
    (11, 1, {10, 11, 0}),              # wraps over the bottom
    (4, 0, {4}),
])
def test_build_rows_builds_exactly_the_wrapped_band(y, r, rows):
    m = Map(10, 12, lazy=True)
    m.build_rows(y, r)
    assert built_rows(m) == rows
    assert not m.complete
    ref = reference_geo(10, 12)
    for yy in range(12):
        band = slice(4 * yy * 10, 4 * (yy + 1) * 10)
        assert m.nbr[band] == (ref[band] if yy in rows else [-1] * 40)


@pytest.mark.parametrize("h,r", [(11, 5), (9, 5), (5, 2), (1, 0), (12, 6)])
def test_band_covering_the_board_builds_every_row(h, r):
    m = Map(7, h, lazy=True)
    m.build_rows(3 % h, r)
    assert m.complete
    assert m.nbr == reference_geo(7, h)


def test_band_one_short_of_the_board_is_not_complete_until_build_all():
    m = Map(7, 12, lazy=True)
    m.build_rows(6, 5)                 # 11 of 12 rows
    assert built_rows(m) == set(range(12)) - {0}
    assert not m.complete
    m.build_rows(0, 0)
    assert m.complete
    assert m.nbr == reference_geo(7, 12)


def test_built_rows_are_not_rebuilt_so_their_edges_stay():
    m = Map(10, 12, lazy=True)
    m.build_rows(5, 1)
    t = m.idx(3, 5)
    m.set_edge(t, E, 2, -1)            # kelp in a built row
    m.build_rows(5, 3)
    m.build_all()
    assert m.nbr[t * 4 + E] == -1
    assert m.nbr[m.idx(4, 5) * 4 + W] == -1


# ---------------------------------------------------------------------------
# lazy + edges == eager + edges
# ---------------------------------------------------------------------------


def write_edges(m, edges):
    for x, y, d, etype, pid in edges:
        m.set_edge(m.idx(x, y), d, etype, pid)


# 20x20, the band is rows 3..13 (build_rows(8, 5))
EDGES = [
    (8, 8, N, 2, -1),                  # kelp inside the band
    (9, 8, E, 1, -1),                  # open inside the band
    (2, 13, S, 2, -1),                 # kelp from the band's last row into an unbuilt row (14)
    (5, 17, W, 2, -1),                 # kelp entirely in an unbuilt row
    (19, 0, E, 1, -1),                 # open in an unbuilt row, wrapping east
    (4, 0, N, 2, -1),                  # kelp across the board's top/bottom wrap (rows 0 and 19)
    (6, 6, W, 3, 1),                   # a portal pair: one end in the band ...
    (11, 16, W, 3, 1),                 # ... the other in an unbuilt row (linking writes there)
    (7, 10, N, 3, 2),                  # a portal pair, both ends in the band
    (12, 4, N, 3, 2),
    (15, 18, E, 3, 3),                 # an unknown-exit portal in an unbuilt row
    (3, 9, S, 3, 4),                   # an unknown-exit portal in the band
]


@pytest.mark.parametrize("between", [0, 3, 7, len(EDGES)])
def test_lazy_then_build_all_matches_eager_with_edges(between):
    eager = Map(20, 20)
    write_edges(eager, EDGES)

    lazy = Map(20, 20, lazy=True)
    lazy.build_rows(8, 5)
    write_edges(lazy, EDGES[:between])  # some edges while rows are still unbuilt ...
    lazy.build_all()
    write_edges(lazy, EDGES[between:])  # ... the rest after
    assert static_state(lazy) == static_state(eager)


def test_set_edge_into_an_unbuilt_row_builds_both_rows():
    m = Map(20, 20, lazy=True)
    m.set_edge(m.idx(5, 17), S, 2, -1)  # rows 17 and 18
    assert built_rows(m) == {17, 18}
    ref = reference_geo(20, 20)
    t = m.idx(5, 17)
    assert m.nbr[t * 4 + S] == -1
    assert m.nbr[t * 4 + E] == ref[t * 4 + E]
    assert m.nbr[m.idx(5, 18) * 4 + N] == -1


def test_portal_link_builds_the_partner_rows():
    m = Map(20, 20, lazy=True)
    m.build_rows(8, 5)
    write_edges(m, [(6, 6, W, 3, 1), (11, 16, W, 3, 1)])
    assert {6, 16} <= built_rows(m)
    # west across (6,6) comes out west of the partner edge: (10, 16)
    assert m.nbr[m.idx(6, 6) * 4 + W] == m.idx(10, 16)
    assert m.nbr[m.idx(11, 16) * 4 + W] == m.idx(5, 6)


def test_random_edges_lazy_matches_eager():
    rng = random.Random(7)
    for _ in range(60):
        w, h = rng.randrange(1, 15), rng.randrange(1, 15)
        edges = []
        pids = 0
        for _ in range(rng.randrange(0, w * h)):
            x, y, d = rng.randrange(w), rng.randrange(h), rng.randrange(4)
            kind = rng.random()
            if kind < 0.1:                                  # an unknown-exit portal
                pids += 1
                edges.append((x, y, d, 3, 100 + pids))
            else:
                edges.append((x, y, d, 2 if kind < 0.6 else 1, -1))
        # skip edges that would rewrite an already written edge differently (edges never change)
        seen, clean = {}, []
        for x, y, d, t, p in edges:
            a = (x, y, d)
            b = ((x + (1 if d == E else -1 if d == W else 0)) % w,
                 (y + (1 if d == S else -1 if d == N else 0)) % h, (d + 2) & 3)
            if a in seen or b in seen:
                continue
            seen[a] = seen[b] = True
            clean.append((x, y, d, t, p))
        eager = Map(w, h)
        write_edges(eager, clean)
        lazy = Map(w, h, lazy=True)
        lazy.build_rows(rng.randrange(h), rng.randrange(0, 4))
        cut = rng.randrange(len(clean) + 1)
        write_edges(lazy, clean[:cut])
        lazy.build_all()
        write_edges(lazy, clean[cut:])
        assert static_state(lazy) == static_state(eager)


def test_first_turn_update_on_a_lazy_map_matches_eager():
    """main.py's first turn: build the band round the head, then Map.update; then build_all."""
    ct = FakeCt(20, 20, (10, 1))        # the view wraps over the top (rows 18..4)
    ct.kelp.add((10, 0, N))
    ct.portals[(8, 19, W)] = 1
    ct.portals[(12, 2, W)] = 1
    ct.portals[(9, 3, E)] = 2           # the other end is never seen
    eager = Map(20, 20)
    eager.update(ct, 0)
    lazy = Map(20, 20, lazy=True)
    lazy.build_rows(1, 5)
    lazy.update(ct, 0)
    assert built_rows(lazy) == {16, 17, 18, 19, 0, 1, 2, 3, 4, 5, 6}
    lazy.build_all()
    assert static_state(lazy) == static_state(eager)
