"""Per-turn decision pipeline. `Brain.decide` is the only entry point.

    observe (done by caller) -> reconstruct dragons -> occupancy -> legal first steps
    -> trap check per step -> BFS -> score targets -> trap check at the end of the path
    to each of the best cfg.target_checks targets -> pick -> Action

A target is taken only if we would still be safe where its path ends, with the body and
length we would have then (movement.after_path); if none of the checked targets passes,
the most survivable safe step is taken ("targets-trap"). When the budget is past soft,
the best target is taken unchecked.

A voluntary split (split.choose_split) is considered once the trap check has run: it
needs a survivable step for the parent and a viable child, and replaces the move.

When every first step is fatal, a split (split.emergency_split) keeps the head where it
is for a turn instead ("emergency-split", while cfg.emergency_split and the team has
fewer than cfg.emergency_split_max_units dragons); otherwise the least bad step is
taken ("all-blocked"). When every step is open but a pocket ("all-trapped"), the step
with the most turns left is taken (_best_local).

Every phase has a fallback so a turn always ends with a legal action, and the budget
is checked between phases so an expensive search degrades to a safe local move.
"""
from .actions import Move, Split
from .budget import Budget
from .config import Config
from .dragons import OwnBody, reconstruct
from .geometry import DIRS, opposite
from .movement import (BLOCKED, RISKY, SAFE, after_path, build_occupancy, fallback_direction,
                       first_steps, trap_rank)
from .pathing import bfs, path_to
from .split import choose_split, emergency_split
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
        self.split_round = None     # round of our last split (see decide); None before the first turn
        # symmetry inference and mirror fill (symmetry.py), attached from this process's
        # second turn on: the first turn already pays for start-up and imports (every child
        # starts one), and world.fresh keeps what the first turn saw until the tracker reads it
        self.sym_wanted = cfg.mirror_fill and world.sym is None
        self.turns = 0

    def decide(self, snap, budget: Budget) -> Decision:
        cfg, world = self.cfg, self.world
        self.turns += 1
        if self.sym_wanted and self.turns >= 2:
            self._attach_symmetry()
        dragons, vacate = reconstruct(snap)
        self.body.update(snap, dragons, self.last_moves, self.last_split)
        self.last_moves, self.last_split = [], 0
        occ = build_occupancy(world, snap, dragons, vacate, self.body.vacate_table(), cfg.occupancy_stale_turns,
                              cfg.flood_seen_only)
        steps = first_steps(world, occ, snap.head)
        open_steps = [(s, d, dest) for s, d, dest in steps if s != BLOCKED]

        if not open_steps:
            k = 0
            if cfg.emergency_split and snap.unit_count < cfg.emergency_split_max_units:
                k = emergency_split(snap, self.body.segments, [dest for _, _, dest in steps])
            if k:
                self.last_split = k
                self.split_round = snap.round
                return Decision(Split(k), "emergency-split", steps=steps)
            return self._commit(Decision(Move([fallback_direction(steps, snap.facing, occ.head_tiles, occ.team_heads)]), "all-blocked", steps=steps))

        # trap check per open step
        areas = {}
        safe_dirs = []
        own_tail = self.body.tail() if self.body.complete else None
        margin = cfg.trap_fill_margin + int(snap.length * cfg.trap_fill_ratio)
        need = max(2, snap.length + margin)
        for s, d, dest in open_steps:
            ok, slack, room, count = trap_rank(world, occ, dest, snap.length, margin,
                                               cfg.trap_fill_cap, own_tail, cfg.trap_tail_slack, budget)
            areas[d] = (1 if slack >= 0 else 0, room, count)
            if ok:
                safe_dirs.append(d)
        if budget.over_hard():
            return self._commit(Decision(Move([self._best_local(open_steps, areas, snap.facing, need)]), "budget-hard", steps=steps, areas=areas))
        if self.split_round is None:
            # a dragon of the opening may split at once; a new process (a split child, or a
            # restart) waits cfg.split_cooldown rounds first
            self.split_round = snap.round - (cfg.split_cooldown if snap.round == 0 else 0)
        split = choose_split(world, occ, snap, self.body.segments, cfg, snap.round - self.split_round,
                             bool(safe_dirs), budget)
        if split:
            self.last_split = split
            self.split_round = snap.round
            return Decision(Split(split), "split", steps=steps, areas=areas)
        if not safe_dirs:
            # every direction is a pocket: take the roomiest and hope it opens
            return self._commit(Decision(Move([self._best_local(open_steps, areas, snap.facing, need)]), "all-trapped", steps=steps, areas=areas))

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
            return self._commit(Decision(Move([self._best_local([x for x in open_steps if x[1] in safe_dirs], areas, snap.facing, need)]), "budget-soft", steps=steps, areas=areas))
        targets = score_targets(world, snap, res, cfg, enemy_heads, status_by_dir,
                                limit=max(1, cfg.target_checks))
        for best in targets:
            if cfg.target_checks <= 0 or budget.over_soft():
                return self._commit(Decision(Move([best.first]), "target", target=best, steps=steps, areas=areas))
            path = path_to(world, res, best.idx)
            if path is None:
                continue
            ok = after_path(world, occ, self.body.segments, snap.length, path, margin,
                            cfg.trap_fill_cap, cfg.trap_tail_slack, budget)[0]
            if ok:
                return self._commit(Decision(Move([best.first]), "target", target=best, steps=steps, areas=areas))
        safe_open = [x for x in open_steps if x[1] in safe_dirs]
        reason = "wander" if not targets else "targets-trap"
        return self._commit(Decision(Move([self._best_local(safe_open, areas, snap.facing, need)]), reason, steps=steps, areas=areas))

    def _attach_symmetry(self) -> None:
        """Gives the world its symmetry.SymmetryTracker, which vision updates from the next
        observation on. Imported here, not at the top: the import is charged to the turn
        that runs it, and this keeps it off a process's first turn."""
        from .symmetry import SymmetryTracker
        cfg = self.cfg
        self.world.sym = SymmetryTracker(self.world, cfg.sym_timing_matches, cfg.mirror_timing,
                                         cfg.mirror_fill_per_turn)
        self.sym_wanted = False

    def _best_local(self, open_steps, areas, facing, need: int = 0) -> int:
        """The most survivable of open_steps, from areas[d] = (tail reached, pearl-free
        room, reachable tiles) as trap_rank reports them (missing: (0, 0, 0)).

        Order: reaching our tail first (following it is sustainable); then the reachable
        tile count capped at `need` (length + margin: roughly how many more turns we can
        move before the pocket runs out, pearls or not); then SAFE over RISKY; then the
        pearl-free room capped at `need`; then, when that room is full, fewer pearls on
        the way (count - room: the flood stops once room reaches need, so a higher count
        only means more pearls passed, i.e. a region that will grow us), else the larger
        count; then keeping facing.
        Count comes before status: a RISKY step dies only if an enemy head picks the same
        tile, a pocket of 1 dies for sure. Count comes before room: a pocket of 23 pearl
        tiles has room 0 but is 23 turns alive, a room of 1 is one turn (schooltime vs
        hunter round 180 took the room of 1 and died the next turn). Fewer pearls when
        room is full: schooltime vs hunter round 72 wandered east, count 30 against 23,
        into a kelp classroom carpeted with pearls and ate itself to death there.
        Empty open_steps returns `facing`.
        """
        best, key = None, None
        for s, d, _ in open_steps:
            tail, room, count = areas.get(d, (0, 0, 0))
            last = room - count if room >= need else count
            k = (tail, min(count, need), s, min(room, need), last, 1 if d == facing else 0)
            if key is None or k > key:
                best, key = d, k
        return best if best is not None else facing

    def _commit(self, decision: Decision) -> Decision:
        if isinstance(decision.action, Move):
            self.last_moves = list(decision.action.dirs)
        return decision
