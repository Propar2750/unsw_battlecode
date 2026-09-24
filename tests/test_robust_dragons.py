"""Regression tests for lab/robust: dragon reconstruction next to portals.

Bug (claudebot6, cb/dragons.py reconstruct): the rearmost visible segment of a dragon was
a "confirmed tail" when its four *geometric* neighbours were in the window. A segment
that has just come out of a portal has its predecessor on the far side, outside the
window, so it was taken for the tail (vacate 1) and the rest of the visible body was
counted as clearing one tile per turn while it was still streaming out of the portal.

These tests need the fix; they are skipped for the frozen claudebot1-6
(run them with CB_BOT=lab/robust ./run_tests.sh tests/test_robust_dragons.py).
"""
import re

import pytest

from tests.conftest import BOT_DIR

import inspect  # noqa: E402

from cb import dragons as _dragons  # noqa: E402

# The fix gives reconstruct a portal-aware neighbour table (`nbr`); bots without it skip.
pytestmark = pytest.mark.skipif("nbr" not in inspect.signature(_dragons.reconstruct).parameters,
                                reason="bug fixed after claudebot6 (lab/robust)")

from cb import geometry as g  # noqa: E402
from cb.dragons import UNKNOWN_VACATE, OwnBody, reconstruct  # noqa: E402
from cb.vision import Part, Snapshot  # noqa: E402
from cb.world import EDGE_KELP, EDGE_PORTAL, WorldMap  # noqa: E402

W = H = 12


def _window(head):
    return g.window_indices(head, 3, W, H)


def _snap(parts, head, length=3, my_id=0):
    return Snapshot(5, my_id, "A", length, 2, 64, g.E, head, parts, _window(head), [], W, H)


def _portal_world():
    """Portal 7: the west side of (4,3) (inside the window of a head at (5,5)) and the
    west side of (10,9) (outside it). Stepping east out of (9,9) lands on (4,3)."""
    world = WorldMap(W, H)
    world.set_edge(g.idx_of(4, 3, W), g.W, EDGE_PORTAL, 7)
    world.set_edge(g.idx_of(10, 9, W), g.W, EDGE_PORTAL, 7)
    assert world.nbr[g.idx_of(9, 9, W) * 4 + g.E] == g.idx_of(4, 3, W)
    assert world.nbr[g.idx_of(4, 3, W) * 4 + g.W] == g.idx_of(9, 9, W)
    return world


def _emerging_enemy():
    """Enemy 4 heading east: head (6,3), then (5,3), (4,3); the rest of its body is still
    behind the portal at (9,9), (8,9), ... outside our window."""
    return [Part(g.idx_of(6, 3, W), 4, False, True, g.E),
            Part(g.idx_of(5, 3, W), 4, False, False, g.E),
            Part(g.idx_of(4, 3, W), 4, False, False, g.E)]


def test_segment_that_just_left_a_portal_is_not_a_tail():
    head = g.idx_of(5, 5, W)
    world = _portal_world()
    parts = _emerging_enemy() + [Part(head, 0, True, True, g.E), Part(g.idx_of(4, 5, W), 0, True, False, g.E)]
    dragons, vac = reconstruct(_snap(parts, head, length=2), world.nbr)
    assert dragons[4].tail is None
    for x in (4, 5, 6):
        assert vac[g.idx_of(x, 3, W)] == UNKNOWN_VACATE
    # our own dragon, well inside the window, is still reconstructed exactly
    assert vac[g.idx_of(4, 5, W)] == 1 and vac[head] == 2


def test_without_portals_the_same_run_keeps_its_exact_times():
    head = g.idx_of(5, 5, W)
    world = WorldMap(W, H)
    parts = _emerging_enemy() + [Part(head, 0, True, True, g.E)]
    dragons, vac = reconstruct(_snap(parts, head, length=1), world.nbr)
    assert dragons[4].tail == g.idx_of(4, 3, W)
    assert [vac[g.idx_of(x, 3, W)] for x in (4, 5, 6)] == [1, 2, 3]


def test_kelp_behind_a_tail_on_the_window_edge_confirms_it():
    """Nothing can come from across kelp, so a tail on the window's edge whose outward
    side is kelp is a real tail (the portal-aware check only looks where steps lead)."""
    head = g.idx_of(5, 5, W)
    world = WorldMap(W, H)
    tail = g.idx_of(2, 3, W)                       # west column of the window
    world.set_edge(tail, g.W, EDGE_KELP)
    parts = [Part(g.idx_of(3, 3, W), 4, False, True, g.E), Part(tail, 4, False, False, g.E),
             Part(head, 0, True, True, g.E)]
    dragons, vac = reconstruct(_snap(parts, head, length=1), world.nbr)
    assert dragons[4].tail == tail and vac[tail] == 1 and vac[g.idx_of(3, 3, W)] == 2
    dragons, vac = reconstruct(_snap(parts, head, length=1))   # geometric: unknown, as before
    assert vac[tail] == UNKNOWN_VACATE


def test_a_chain_through_a_linked_portal_inside_the_window_is_followed():
    """Both ends of the portal in view: the facing of the segment before it points at
    the far side, so the run is one chain from the real tail to the head."""
    head = g.idx_of(5, 5, W)
    world = WorldMap(W, H)
    world.set_edge(g.idx_of(4, 3, W), g.W, EDGE_PORTAL, 7)     # (3,3) | (4,3)
    world.set_edge(g.idx_of(7, 7, W), g.W, EDGE_PORTAL, 7)     # (6,7) | (7,7)
    # enemy heading east: tail (5,7), (6,7) -> portal -> (4,3), head (5,3)
    parts = [Part(g.idx_of(5, 3, W), 4, False, True, g.E), Part(g.idx_of(4, 3, W), 4, False, False, g.E),
             Part(g.idx_of(6, 7, W), 4, False, False, g.E), Part(g.idx_of(5, 7, W), 4, False, False, g.E),
             Part(head, 0, True, True, g.E)]
    dragons, vac = reconstruct(_snap(parts, head, length=1), world.nbr)
    dv = dragons[4]
    assert dv.complete and dv.tail == g.idx_of(5, 7, W)
    assert [vac[i] for i in (g.idx_of(5, 7, W), g.idx_of(6, 7, W), g.idx_of(4, 3, W), g.idx_of(5, 3, W))] == [1, 2, 3, 4]


def test_own_body_rebuild_follows_a_portal():
    """A split child or a restarted process rebuilds its body from the window; with the
    portal linked the whole body is found, so it is complete at once."""
    head = g.idx_of(5, 3, W)
    world = WorldMap(W, H)
    world.set_edge(g.idx_of(4, 3, W), g.W, EDGE_PORTAL, 7)
    world.set_edge(g.idx_of(7, 7, W), g.W, EDGE_PORTAL, 7)
    parts = [Part(head, 0, True, True, g.E), Part(g.idx_of(4, 3, W), 0, True, False, g.E),
             Part(g.idx_of(6, 7, W), 0, True, False, g.E), Part(g.idx_of(5, 7, W), 0, True, False, g.E)]
    snap = Snapshot(5, 0, "A", 4, 1, 64, g.E, head, parts, _window(head), [], W, H)
    body = OwnBody(W, H, world.nbr)
    body.update(snap, reconstruct(snap, world.nbr)[0], [], 0)
    assert body.complete
    assert body.segments == [head, g.idx_of(4, 3, W), g.idx_of(6, 7, W), g.idx_of(5, 7, W)]
