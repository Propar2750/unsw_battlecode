"""Per-turn decision pipeline. `Brain.decide` is the only entry point.

    observe (done by caller) -> reconstruct dragons -> occupancy -> legal first steps
    -> trap check per step -> BFS -> score targets -> pick -> Action

Every phase has a fallback so a turn always ends with a legal action, and the budget
is checked between phases so an expensive search degrades to a safe local move.
"""
from .actions import Move, Split
from .budget import Budget
from .config import Config
from .dragons import OwnBody, reconstruct
from .geometry import DIRS, opposite
from .movement import (BLOCKED, RISKY, SAFE, build_occupancy, fallback_direction, first_steps,
                       trap_rank)
from .pathing import bfs
from .split import choose_split
from .targets import score_targets
from .world import WorldMap


class Decision:
    """The action plus what led to it, for logging and tests."""
    __slots__ = ("action", "reason", "target", "steps", "areas")

    def __init__(self, action, reason: str, target=None, steps=None, areas=None):
        self.action = action
        self.reason = reason
        self.target = target
        self.steps = steps
        self.areas = areas


class Brain:
    def __init__(self, cfg: Config, world: WorldMap):
        self.cfg = cfg
        self.world = world
        self.body = OwnBody(world.w, world.h, world.nbr)
        self.last_moves: list[int] = []
        self.last_split = 0

    def decide(self, snap, budget: Budget) -> Decision:
        cfg, world = self.cfg, self.world
        dragons, vacate = reconstruct(snap)
        self.body.update(snap, dragons, self.last_moves, self.last_split)
        self.last_moves, self.last_split = [], 0
        occ = build_occupancy(world, snap, dragons, vacate, self.body.vacate_table(), cfg.occupancy_stale_turns)
        steps = first_steps(world, occ, snap.head)
        open_steps = [(s, d, dest) for s, d, dest in steps if s != BLOCKED]

        if not open_steps:
            return self._commit(Decision(Move([fallback_direction(steps, snap.facing, occ.head_tiles)]), "all-blocked", steps=steps))

        split = choose_split(snap, cfg)
        if split:
            self.last_split = split
            return Decision(Split(split), "split")

        # trap check per open step
        areas = {}
        safe_dirs = []
        own_tail = self.body.tail() if self.body.complete else None
        for s, d, dest in open_steps:
            ok, slack, room, count = trap_rank(world, occ, dest, snap.length, cfg.trap_fill_margin,
                                               cfg.trap_fill_cap, own_tail, cfg.trap_tail_slack, budget)
            areas[d] = (1 if slack >= 0 else 0, room, count)
            if ok:
                safe_dirs.append(d)
        if budget.over_hard():
            return self._commit(Decision(Move([self._best_local(open_steps, areas, snap.facing)]), "budget-hard", steps=steps, areas=areas))
        if not safe_dirs:
            # every direction is a pocket: take the roomiest and hope it opens
            return self._commit(Decision(Move([self._best_local(open_steps, areas, snap.facing)]), "all-trapped", steps=steps, areas=areas))

        status_by_dir = {d: s for s, d, _ in steps}
        # A RISKY first step (a head could enter the tile too, or a portal whose far side
        # is unseen) is only taken when no SAFE step survives the trap check: a head-on
        # kills us, and a remembered pearl behind a blind portal may hide a teammate.
        # (queen_of_spades round 117: both of our dragons died on the far side of one.)
        first_dirs = [d for d in safe_dirs if status_by_dir[d] == SAFE] or safe_dirs
        enemy_heads = [dv.head for dv in dragons.values() if not dv.is_mine and dv.head is not None]
        res = bfs(world, occ, snap.head, cfg.bfs_max_nodes, allowed_first=first_dirs,
                  budget=budget, min_nodes=cfg.bfs_min_nodes)
        if budget.over_soft():
            return self._commit(Decision(Move([self._best_local([x for x in open_steps if x[1] in safe_dirs], areas, snap.facing)]), "budget-soft", steps=steps, areas=areas))
        targets = score_targets(world, snap, res, cfg, enemy_heads, status_by_dir, limit=1)
        if targets:
            best = targets[0]
            return self._commit(Decision(Move([best.first]), "target", target=best, steps=steps, areas=areas))
        safe_open = [x for x in open_steps if x[1] in safe_dirs]
        return self._commit(Decision(Move([self._best_local(safe_open, areas, snap.facing)]), "wander", steps=steps, areas=areas))

    def _best_local(self, open_steps, areas, facing) -> int:
        """SAFE over RISKY, then areas[d] = (tail reached, pearl-free room, reachable tiles)
        from trap_rank, then keep facing."""
        best, key = None, None
        for s, d, _ in open_steps:
            k = (s, areas.get(d, (0, 0, 0)), 1 if d == facing else 0)
            if key is None or k > key:
                best, key = d, k
        return best if best is not None else facing

    def _commit(self, decision: Decision) -> Decision:
        if isinstance(decision.action, Move):
            self.last_moves = list(decision.action.dirs)
        return decision
