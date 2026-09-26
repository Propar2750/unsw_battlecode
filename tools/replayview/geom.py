"""Torus geometry: the one place that knows how coordinates wrap and how a step crosses an edge.

Conventions (see ``documentation/official/map-info.md``): (0, 0) is the top-left tile, x grows east,
y grows south, and both axes wrap. An edge is ``Edge(x, y, side)`` with ``side`` ``"N"`` (the top of
tile (x, y)) or ``"W"`` (its left side). Map text may write far-boundary edges as ``y == height`` /
``x == width``; ``canon_edge`` folds those onto ``y == 0`` / ``x == 0`` so edges compare equal.
"""

from __future__ import annotations

from functools import lru_cache

from .model import Edge, MapInfo, Point

DIRS: dict[str, tuple[int, int]] = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}


def wrap(p: Point, width: int, height: int) -> Point:
    """``p`` folded onto the board. Works for any integers, including negatives far off the board."""
    return (p[0] % width, p[1] % height)


def neighbour(p: Point, d: str, width: int, height: int) -> Point:
    """The tile next to ``p`` in direction ``d``, wrapped, ignoring portals. Raises KeyError on a bad ``d``."""
    dx, dy = DIRS[d]
    return wrap((p[0] + dx, p[1] + dy), width, height)


def wrap_range(center: int, radius: int, size: int) -> list[int]:
    """Coordinates ``center-radius .. center+radius`` wrapped onto ``0..size-1``, in order.

    When the window would cover the whole axis (``2*radius+1 >= size``) every coordinate is returned
    exactly once, starting at 0, so a small board is never shown with repeated rows or columns.
    A negative radius gives an empty list.
    """
    if radius < 0:
        return []
    if 2 * radius + 1 >= size:
        return list(range(size))
    return [(center + k) % size for k in range(-radius, radius + 1)]


def canon_edge(e: Edge, width: int, height: int) -> Edge:
    """``e`` with the far boundary folded: ``(x, height, N)`` -> ``(x, 0, N)``, ``(width, y, W)`` -> ``(0, y, W)``.

    Coordinates are wrapped too, so any in-range or out-of-range spelling of an edge maps to one value.
    """
    return Edge(e.x % width, e.y % height, e.side)


def crossed_edge(p: Point, d: str, width: int, height: int) -> Edge:
    """The canonical edge a step from ``p`` in direction ``d`` crosses.

    N crosses the top of ``p``, S the top of the tile below, W the left of ``p``, E the left of the tile
    to the right (all wrapped).
    """
    x, y = p
    if d == "N":
        return canon_edge(Edge(x, y, "N"), width, height)
    if d == "S":
        return canon_edge(Edge(x, y + 1, "N"), width, height)
    if d == "W":
        return canon_edge(Edge(x, y, "W"), width, height)
    if d == "E":
        return canon_edge(Edge(x + 1, y, "W"), width, height)
    raise KeyError(d)


@lru_cache(maxsize=32)
def kelp_set(info: MapInfo) -> frozenset[Edge]:
    """All kelp edges of the map, canonical."""
    return frozenset(canon_edge(e, info.width, info.height) for e in info.kelp_edges)


@lru_cache(maxsize=32)
def portal_partners(info: MapInfo) -> dict[Edge, Edge]:
    """Canonical portal edge -> the canonical edge it leads to. Both directions are present.

    A portal whose two ends are the same edge maps to itself (harmless: the step then just continues
    in a straight line).
    """
    out: dict[Edge, Edge] = {}
    for p in info.portals:
        a, b = (canon_edge(e, info.width, info.height) for e in p.ends)
        out[a] = b
        out[b] = a
    return out


@lru_cache(maxsize=32)
def portal_labels(info: MapInfo) -> dict[Edge, int]:
    """Canonical portal edge -> its display label (``Portal.label``)."""
    out: dict[Edge, int] = {}
    for p in info.portals:
        for e in p.ends:
            out[canon_edge(e, info.width, info.height)] = p.label
    return out


def step(p: Point, d: str, info: MapInfo) -> Point:
    """Where a head at ``p`` lands after one step in direction ``d``, following portals.

    Portals keep the direction of travel (``kelp-and-portals.md``): crossing a portal edge puts the
    head on the far side of the partner edge, as if the step had crossed the partner instead. Kelp is
    not checked here: a step into kelp returns the tile behind the kelp (the tile the dragon tried to
    enter).
    """
    w, h = info.width, info.height
    partner = portal_partners(info).get(crossed_edge(p, d, w, h))
    if partner is None:
        return neighbour(p, d, w, h)
    if d in ("S", "E"):
        return (partner.x, partner.y)
    return neighbour((partner.x, partner.y), d, w, h)


def is_kelp(p: Point, d: str, info: MapInfo) -> bool:
    """True when a step from ``p`` in direction ``d`` would cross kelp."""
    return crossed_edge(p, d, info.width, info.height) in kelp_set(info)
