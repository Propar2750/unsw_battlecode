"""Regression tests for lab/robust: Brain.decide and blind portal steps.

Bug (claudebot6, cb/strategy.py Brain.decide): a step through a portal whose far side is
outside the window (movement.blind_step, RISKY) was taken whenever no SAFE step passed
the trap check. The room behind such a portal is counted from memory without the bodies
that stand there, so it passes the trap check easily; on the portal maps of
arena/genmaps 39-58% of these steps died on the spot (hit another dragon), against 0.3%
of the other target steps and 1-2% of "all-trapped" steps. Now a blind step is only
taken when it is the only open step (Config.avoid_blind_portals).

Skipped for the frozen claudebot1-6 (run with CB_BOT=lab/robust).
"""
import re

import pytest

from tests.conftest import BOT_DIR

from cb.config import Config as _Config  # noqa: E402

# Bots without the `avoid_blind_portals` knob (claudebot1-6, labs without the fix) skip.
pytestmark = pytest.mark.skipif(not hasattr(_Config, "avoid_blind_portals"),
                                reason="bug fixed after claudebot6 (lab/robust)")

from cb import geometry as g  # noqa: E402
from cb.budget import Budget  # noqa: E402
from cb.config import Config  # noqa: E402
from cb.movement import RISKY  # noqa: E402
from cb.strategy import Brain  # noqa: E402
from cb.vision import observe  # noqa: E402
from cb.world import EDGE_PORTAL, WorldMap  # noqa: E402
from tests.fakes import Board, FakeController, MapData, make_game  # noqa: E402

W = H = 14
BODY = [(6, 6), (5, 6), (4, 6), (3, 6), (2, 6), (1, 6), (1, 7), (2, 7), (3, 7), (4, 7), (5, 7)]


def _board(portal: bool = True, extra_exit: bool = False) -> Board:
    """Our dragon (length 11) with its head at (6,6) facing east. East of it a sealed
    pocket of two tiles, (7,6) and (8,6); south is kelp; north is a portal to the far
    side of the board (the north side of (12,12): stepping north lands on (12,11),
    outside the window, in open water), or kelp without it."""
    m = MapData(W, H)
    m.set_edge(6, 6, g.S, 1)
    for x in (7, 8):
        m.set_edge(x, 6, g.N, 1)
        m.set_edge(x, 6, g.S, 1)
    m.set_edge(8, 6, g.E, 1)
    if portal:
        m.set_edge(6, 6, g.N, 2, 5)
        m.set_edge(12, 12, g.N, 2, 5)
    elif not extra_exit:
        m.set_edge(6, 6, g.N, 1)
    m.dragons.append((0, list(BODY)))
    m.dragons.append((1, [(12, 2), (12, 1)]))
    return Board(m)


def _decide(board: Board, cfg: Config | None = None):
    world = WorldMap(W, H)
    # memory from an earlier visit: the far end of the portal (so it is linked) and the
    # empty water around it
    world.set_edge(g.idx_of(12, 12, W), g.N, EDGE_PORTAL, 5)
    far = g.window_indices(g.idx_of(12, 11, W), 3, W, H)
    world.observe_tiles(far, 10, [0] * len(far), [-1] * len(far), {})
    brain = Brain(cfg or Config(), world)
    snap = observe(FakeController(board, 0), make_game(board, 20), world)
    return brain.decide(snap, Budget(10**15, 10**15)), world


def test_a_pocket_step_beats_a_blind_portal_step():
    dec, world = _decide(_board())
    by_dir = {d: (s, dest) for s, d, dest in dec.steps}
    assert by_dir[g.N] == (RISKY, g.idx_of(12, 11, W))          # the blind portal step
    assert dec.action.dirs == [g.E] and dec.reason == "all-trapped"


def test_the_old_behaviour_took_the_blind_step():
    """With the knob off (claudebot6's rule) the blind step passes the trap check and wins."""
    dec, _ = _decide(_board(), Config(avoid_blind_portals=False))
    assert dec.action.dirs == [g.N]


def test_a_blind_step_is_still_taken_when_it_is_the_only_open_step():
    board = _board()
    team, coords = board.dragons[1]
    board.dragons[1] = (team, [(7, 6), (8, 6)])                   # an enemy fills the pocket
    dec, _ = _decide(board)
    assert dec.action.dirs == [g.N]


def test_without_portals_nothing_changes():
    dec, _ = _decide(_board(portal=False, extra_exit=True))
    assert dec.action.dirs == [g.N] and dec.reason != "all-trapped"
