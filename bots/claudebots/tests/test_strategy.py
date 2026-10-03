"""Brain.decide end to end on maps/arena.map through the fake helper controller.

The arena is 11x11 with its wrap boundary sealed by kelp; dragon 0 (ours) starts at
(3,5),(2,5),(1,5) facing east and dragon 1 (enemy) at (7,5),(8,5),(9,5) facing west.
"""
import random

from cb import geometry as g
from cb.actions import Move
from cb.budget import Budget
from cb.config import Config
from cb.movement import BLOCKED
from cb.strategy import Brain
from cb.vision import observe
from cb.world import WorldMap
from tests.conftest import ROOT
from tests.fakes import Board, FakeController, make_game, parse_map

ARENA = str(ROOT / "maps" / "arena.map")


def big_budget():
    return Budget(10**15, 10**15)


def arena_board():
    return Board(parse_map(ARENA))


def I(board, x, y):
    return g.idx_of(x, y, board.w)


class Harness:
    """Owns one bot's world and brain across turns on a mutable board."""

    def __init__(self, board, dragon_id=0, round_num=1):
        self.board = board
        self.ct = FakeController(board, dragon_id)
        self.game = make_game(board, round_num)
        self.world = WorldMap(board.w, board.h)
        self.brain = Brain(Config(), self.world)

    def decide(self, budget=None):
        snap = observe(self.ct, self.game, self.world)
        return self.brain.decide(snap, budget or big_budget())

    def apply_move(self, d, ate=False):
        """Moves our dragon the way the engine would (no sprint): head steps, tail follows unless it ate."""
        dragon_id = self.ct.dragon_id
        team, coords = self.board.dragons[dragon_id]
        hx, hy = coords[0]
        nx, ny = (hx + g.DX[d]) % self.board.w, (hy + g.DY[d]) % self.board.h
        if (nx, ny) in self.board.pearls:
            self.board.pearls.discard((nx, ny))
            ate = True
        new = [(nx, ny)] + (coords if ate else coords[:-1])
        self.board.dragons[dragon_id] = (team, new)
        self.game.round_num += 1


def chosen_status(decision):
    d = decision.action.dirs[0]
    return next(s for s, dd, _ in decision.steps if dd == d)


def test_goes_towards_a_visible_pearl():
    board = arena_board()
    board.pearls.add((3, 3))                      # two tiles north of our head
    h = Harness(board)
    dec = h.decide()
    assert isinstance(dec.action, Move) and dec.action.dirs == [g.N]
    assert dec.reason == "target" and dec.target.idx == I(board, 3, 3) and dec.target.dist == 2
    assert dec.action.to_line() == "MOVE N"

    board = arena_board()
    board.pearls.add((5, 5))                      # two tiles ahead
    dec = Harness(board).decide()
    assert dec.action.dirs == [g.E] and dec.reason == "target"


def test_never_returns_a_blocked_direction():
    rng = random.Random(7)
    seen_reasons = set()
    for _ in range(25):
        m = parse_map(ARENA)
        for _ in range(rng.randrange(0, 14)):
            m.set_edge(rng.randrange(0, m.w), rng.randrange(0, m.h), rng.randrange(4), 1)
        board = Board(m)
        for _ in range(rng.randrange(0, 4)):
            board.pearls.add((rng.randrange(1, 10), rng.randrange(1, 10)))
        # sometimes bring the enemy right up to us
        if rng.random() < 0.5:
            board.dragons[1] = (1, [(5, 5), (6, 5), (7, 5)])
        dec = Harness(board).decide()
        seen_reasons.add(dec.reason)
        assert isinstance(dec.action, Move) and len(dec.action.dirs) == 1
        if dec.reason != "all-blocked":
            assert chosen_status(dec) != BLOCKED, dec.reason
        else:
            assert all(s == BLOCKED for s, _, _ in dec.steps)
    assert "target" in seen_reasons


def test_three_sides_blocked_picks_the_only_open_one():
    board = arena_board()
    # head in the top-left corner: kelp north and west, our own neck east
    board.dragons[0] = (0, [(0, 0), (1, 0), (2, 0)])
    dec = Harness(board).decide()
    assert dec.action.dirs == [g.S]
    assert dec.reason != "all-blocked"
    statuses = {d: s for s, d, _ in dec.steps}
    assert statuses[g.N] == BLOCKED and statuses[g.W] == BLOCKED and statuses[g.E] == BLOCKED
    assert statuses[g.S] != BLOCKED


def test_all_four_fatal_still_returns_a_move():
    board = arena_board()
    board.dragons[0] = (0, [(0, 0), (0, 1), (0, 2)])      # facing north into kelp, west kelp, south neck
    board.dragons[1] = (1, [(1, 0), (2, 0), (3, 0)])      # enemy head fills the east
    dec = Harness(board).decide()
    assert dec.reason == "all-blocked"
    assert isinstance(dec.action, Move) and len(dec.action.dirs) == 1 and dec.action.dirs[0] in g.DIRS
    assert all(s == BLOCKED for s, _, _ in dec.steps)
    assert dec.action.to_line().startswith("MOVE ")


def test_budget_over_hard_limit_returns_a_local_move():
    board = arena_board()
    board.pearls.add((3, 3))
    dec = Harness(board).decide(Budget(0, 0))
    assert dec.reason == "budget-hard"
    assert isinstance(dec.action, Move) and len(dec.action.dirs) == 1
    assert chosen_status(dec) != BLOCKED
    assert dec.target is None


def test_budget_over_soft_limit_skips_target_selection():
    board = arena_board()
    board.pearls.add((3, 3))
    dec = Harness(board).decide(Budget(0, 10**15))
    assert dec.reason == "budget-soft"
    assert chosen_status(dec) != BLOCKED and dec.target is None


def test_last_moves_feed_own_body_tracking_across_turns():
    board = arena_board()
    board.pearls.add((5, 5))
    h = Harness(board)
    assert h.brain.last_moves == []

    first = h.decide()
    assert first.action.dirs == [g.E]
    assert h.brain.last_moves == [g.E]
    assert h.brain.body.complete
    assert h.brain.body.segments == [I(board, 3, 5), I(board, 2, 5), I(board, 1, 5)]

    h.apply_move(g.E)                             # (4,5): no pearl, tail drops
    second = h.decide()
    assert h.brain.body.complete
    assert h.brain.body.segments == [I(board, 4, 5), I(board, 3, 5), I(board, 2, 5)]
    assert h.brain.body.vacate_table() == {I(board, 4, 5): 3, I(board, 3, 5): 2, I(board, 2, 5): 1}
    assert second.action.dirs == [g.E]           # the pearl is now adjacent
    assert h.brain.last_moves == [g.E]

    h.apply_move(g.E)                             # eats at (5,5): length 4, tail stays
    third = h.decide()
    assert h.ct.get_length() == 4
    assert h.brain.body.complete
    assert h.brain.body.segments == [I(board, x, 5) for x in (5, 4, 3, 2)]
    assert h.brain.last_moves == third.action.dirs
    # the tracked neck is the only blocked first step (west): the rest of the arena is open
    statuses = {d: s for s, d, _ in third.steps}
    assert statuses[g.W] == BLOCKED and statuses[g.N] != BLOCKED and statuses[g.S] != BLOCKED


# ------------------------------------------------------------------ _best_local

def test_best_local_ranks_tail_then_capped_count_then_status_then_pearls():
    from cb.movement import RISKY, SAFE
    brain = Brain(Config(), WorldMap(11, 11))
    pick = brain._best_local
    N, E, S, W = g.N, g.E, g.S, g.W
    steps = [(SAFE, N, 1), (RISKY, E, 2), (SAFE, S, 3)]
    # reaching the tail beats any count
    assert pick(steps, {N: (0, 5, 40), E: (1, 1, 2), S: (0, 0, 0)}, N, need=20) == E
    # a bigger pocket beats SAFE status and pearl-free room (pearls or not, tiles are turns)
    assert pick(steps, {N: (0, 1, 1), E: (0, 0, 12), S: (0, 1, 1)}, N, need=20) == E
    # counts capped at need tie: SAFE beats RISKY
    assert pick(steps, {N: (0, 20, 30), E: (0, 20, 90), S: (0, 20, 25)}, E, need=20) == S
    # room full everywhere: the fewest pearls passed wins (count - room), then facing
    assert pick(steps, {N: (0, 20, 30), E: (0, 20, 21), S: (0, 20, 25)}, E, need=20) == S
    assert pick(steps, {N: (0, 20, 25), E: (0, 20, 21), S: (0, 20, 25)}, S, need=20) == S
    # room short of need: the larger count, then facing
    assert pick([(SAFE, N, 1), (SAFE, S, 3)], {N: (0, 9, 30), S: (0, 9, 25)}, S, need=20) == N
    # missing areas count as nothing; no steps keeps facing
    assert pick([(SAFE, N, 1), (SAFE, S, 3)], {S: (0, 1, 1)}, N, need=20) == S
    assert pick([], {}, W, need=20) == W
