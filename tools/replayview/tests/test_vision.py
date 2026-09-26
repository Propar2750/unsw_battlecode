"""vision.visible and the geom helpers it stands on."""

from pathlib import Path

import pytest

from tools.replayview.decode import decode
from tools.replayview.geom import (canon_edge, crossed_edge, is_kelp, neighbour, step, wrap,
                                   wrap_range)
from tools.replayview.model import Edge, MapInfo, Portal
from tools.replayview.vision import visible, vision_axes

GOLDEN = Path(__file__).parent / "golden"


def _map(w=13, h=9, kelp=(), portals=()):
    return MapInfo(width=w, height=h, name=None, symmetry=None, unit_limit=None, pearl_respawn=(),
                   kelp_edges=tuple(kelp), portals=tuple(portals), dragons=(), text="")


def _square(xs, ys):
    return {(x, y) for x in xs for y in ys}


# --- geom ---------------------------------------------------------------------------------------

def test_wrap_and_neighbour():
    assert wrap((-1, -1), 13, 9) == (12, 8)
    assert wrap((13, 9), 13, 9) == (0, 0)
    assert wrap((-27, 20), 13, 9) == (12, 2)
    assert neighbour((0, 0), "N", 13, 9) == (0, 8)
    assert neighbour((0, 0), "W", 13, 9) == (12, 0)
    assert neighbour((12, 8), "E", 13, 9) == (0, 8)
    assert neighbour((12, 8), "S", 13, 9) == (12, 0)
    with pytest.raises(KeyError):
        neighbour((0, 0), "X", 13, 9)


def test_wrap_range():
    assert wrap_range(0, 2, 10) == [8, 9, 0, 1, 2]
    assert wrap_range(9, 1, 10) == [8, 9, 0]
    assert wrap_range(4, 6, 10) == list(range(10))   # covers the axis: each coordinate once
    assert wrap_range(4, 0, 10) == [4]
    assert wrap_range(4, -1, 10) == []


def test_edges_fold_far_boundary():
    assert canon_edge(Edge(3, 9, "N"), 13, 9) == Edge(3, 0, "N")
    assert canon_edge(Edge(13, 4, "W"), 13, 9) == Edge(0, 4, "W")
    assert crossed_edge((3, 8), "S", 13, 9) == Edge(3, 0, "N")
    assert crossed_edge((12, 4), "E", 13, 9) == Edge(0, 4, "W")
    assert crossed_edge((3, 4), "N", 13, 9) == Edge(3, 4, "N")
    assert crossed_edge((3, 4), "W", 13, 9) == Edge(3, 4, "W")


def test_kelp_on_far_boundary_blocks_both_ways():
    m = _map(kelp=[Edge(13, 2, "W")])        # written on the east boundary
    assert is_kelp((12, 2), "E", m)
    assert is_kelp((0, 2), "W", m)
    assert not is_kelp((0, 2), "E", m)


def test_step_through_portals_keeps_direction():
    # Vertical portal pair: W side of (3,7) <-> W side of (10,2).
    m = _map(portals=[Portal(0, 0, (Edge(3, 7, "W"), Edge(10, 2, "W")))])
    assert step((2, 7), "E", m) == (10, 2)     # enter from the left, come out on the right
    assert step((3, 7), "W", m) == (9, 2)
    assert step((9, 2), "E", m) == (3, 7)
    assert step((10, 2), "W", m) == (2, 7)
    assert step((3, 7), "E", m) == (4, 7)      # other edges of the tile are ordinary
    # Horizontal pair, one end written on the far boundary (y == height).
    m = _map(portals=[Portal(0, 0, (Edge(5, 9, "N"), Edge(1, 4, "N")))])
    assert step((5, 8), "S", m) == (1, 4)
    assert step((5, 0), "N", m) == (1, 3)
    assert step((1, 3), "S", m) == (5, 0)
    assert step((1, 4), "N", m) == (5, 8)


@pytest.mark.parametrize("name", ["arena", "colosseum"])
def test_step_matches_recorded_moves(name):
    m = decode((GOLDEN / f"{name}.replay").read_bytes())
    heads = {d.id: d.head for d in m.initial_state.dragons}
    pending: dict[int, list[str]] = {}
    checked = 0
    for r in m.rounds:
        for e in r.events:
            if e.type == "dragon_action" and e.action and e.action.kind == "move":
                pending[e.id] = list(e.action.steps)
            elif e.type == "dragon_split":
                heads[e.parent_id], heads[e.child_id] = e.parent_body[0], e.child_body[0]
            elif e.type == "dragon_update":
                assert step(heads[e.id], pending[e.id].pop(0), m.map) == e.head
                heads[e.id] = e.head
                checked += 1
    assert checked > 30


# --- vision -------------------------------------------------------------------------------------

def test_middle_is_7x7():
    v = visible(_map(), (6, 4))
    assert len(v) == 49
    assert v == _square(range(3, 10), range(1, 8))


@pytest.mark.parametrize("head,xs,ys", [
    ((0, 0), [10, 11, 12, 0, 1, 2, 3], [6, 7, 8, 0, 1, 2, 3]),
    ((12, 0), [9, 10, 11, 12, 0, 1, 2], [6, 7, 8, 0, 1, 2, 3]),
    ((0, 8), [10, 11, 12, 0, 1, 2, 3], [5, 6, 7, 8, 0, 1, 2]),
    ((12, 8), [9, 10, 11, 12, 0, 1, 2], [5, 6, 7, 8, 0, 1, 2]),
    ((6, 0), list(range(3, 10)), [6, 7, 8, 0, 1, 2, 3]),
    ((6, 8), list(range(3, 10)), [5, 6, 7, 8, 0, 1, 2]),
    ((0, 4), [10, 11, 12, 0, 1, 2, 3], list(range(1, 8))),
    ((12, 4), [9, 10, 11, 12, 0, 1, 2], list(range(1, 8))),
])
def test_wraps_at_corners_and_edges(head, xs, ys):
    m = _map()
    assert visible(m, head) == _square(xs, ys)
    assert vision_axes(m, head) == (xs, ys)


def test_unwrapped_head_is_folded():
    m = _map()
    assert visible(m, (-1, 9)) == visible(m, (12, 0))


def test_portals_do_not_extend_vision():
    # A portal right next to the head leads to a far-away tile; that tile stays unseen.
    m = _map(portals=[Portal(0, 0, (Edge(7, 4, "W"), Edge(1, 1, "W")))])
    v = visible(m, (6, 4))
    assert step((6, 4), "E", m) == (1, 1)
    assert (1, 1) not in v
    assert v == visible(_map(), (6, 4))


def test_small_board_has_no_duplicates():
    m = _map(w=5, h=4)
    assert visible(m, (2, 2)) == _square(range(5), range(4))
