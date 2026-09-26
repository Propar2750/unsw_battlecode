"""What a dragon can see: the 7x7 square around its head (``documentation/official/vision.md``)."""

from __future__ import annotations

from .geom import wrap_range
from .model import MapInfo, Point

VISION_RADIUS = 3


def visible(info: MapInfo, head: Point) -> set[Point]:
    """Tiles within Chebyshev distance 3 of ``head``, wrapped on the torus.

    Portals do not extend vision: the far side of a portal is only visible if it is itself within 3
    tiles of the head by ordinary (wrapped) distance, so this is just the square. On a board narrower
    than 7 the square covers each column once (no duplicates); real maps are at least 10x10.
    ``head`` may be given unwrapped.
    """
    xs = wrap_range(head[0] % info.width, VISION_RADIUS, info.width)
    ys = wrap_range(head[1] % info.height, VISION_RADIUS, info.height)
    return {(x, y) for x in xs for y in ys}


def vision_axes(info: MapInfo, head: Point) -> tuple[list[int], list[int]]:
    """The visible columns and rows around ``head`` (each wrapped, in order from west / north)."""
    return (wrap_range(head[0] % info.width, VISION_RADIUS, info.width),
            wrap_range(head[1] % info.height, VISION_RADIUS, info.height))
