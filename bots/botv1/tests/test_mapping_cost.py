"""Map cost optimizations must not change the map (spec 2026-09-26-map-cost)."""
import pytest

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
