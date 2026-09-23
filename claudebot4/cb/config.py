"""Every tunable number in one place.

Nothing outside this file hard-codes a strategy constant. Versions differ by
editing this file and the modules; the harness decides which one is better.

A plain class rather than a dataclass: in the judge's sandbox `import dataclasses`
costs ~11M points and applying `@dataclass` (it exec()s generated source) another
~12M, a quarter of the whole first-turn budget. Instances still carry their own copy
of every field, so `cfg.x = ...` on one Config never leaks into another.
"""


class Config:
    version: str = "claudebot4"

    # --- output / debugging (every byte printed costs judge points) ---
    debug_log: bool = False        # LOG lines with decisions
    indicator: bool = False        # INDICATOR text on the dragon

    # --- budget (points in the judge, 1 point = 1 ns of perf_counter) ---
    # The judge kills a dragon at 100M points per turn, first turn included. Our
    # targets are < 35M on a steady turn and < 45M on the first. The clock runs from
    # just after the helper's round parse; the parse and the end_turn flush add ~5M
    # outside it. Python in the judge costs ~1.5k points per loop iteration, so a BFS
    # node costs ~20-30k points: these limits, not bfs_max_nodes, bound the search on
    # big maps. Locally the clock is wall time and they never trip.
    budget_search_ns: int = 16_000_000  # BFS stops expanding after this much
    budget_soft_ns: int = 24_000_000    # skip target scoring, take a safe local move
    budget_hard_ns: int = 30_000_000    # emit the fallback immediately
    # The first turn's clock starts at process start (imports and setup are charged to
    # it), with this much extra allowed on top of every threshold.
    budget_first_turn_credit_ns: int = 10_000_000

    # --- search sizes ---
    bfs_max_nodes: int = 900           # nodes expanded by the target BFS (the budget usually stops it first)
    bfs_min_nodes: int = 48            # nodes the BFS always expands, even over budget
    trap_fill_margin: int = 8          # reachable area must be >= length + margin
    trap_fill_ratio: float = 0.0       # ... + int(length * ratio)
    trap_fill_cap: int = 140           # never flood more nodes than this per candidate
    trap_tail_slack: int = 1           # "tail reachable" needs this many spare steps (pearls we could still eat)
    occupancy_stale_turns: int = 3     # remembered (unseen) segments older than this are ignored
    flood_seen_only: bool = True       # survival flood counts never-seen tiles but does not expand them
                                       # (tiles mirror-filled from a seen one count as seen)
    # --- symmetry inference and mirror fill (cb/symmetry.py; claudebot4/VERSION.md) ---
    mirror_fill: bool = True           # infer the map's symmetry and mirror static data into the world
    mirror_timing: bool = False        # ... and pending spawn rounds, once timing confirms the symmetry
                                       # (off: 58 of 72 dev games with it, 60 without; VERSION.md)
    sym_timing_matches: int = 6        # distinct equal-countdown tile pairs timing needs to decide
    mirror_fill_per_turn: int = 30     # tiles seen before the symmetry resolved, mirrored per turn
    # Split instead of dying when every step is fatal (split.emergency_split). Off in
    # claudebot2 (it won 62 of 72 test games instead of 39 with a cap of 8); on from
    # claudebot3. See claudebot3/VERSION.md for the cap sweep.
    emergency_split: bool = True
    emergency_split_max_units: int = 8  # ... and only while the team has fewer dragons than this

    # --- voluntary splits (split.choose_split; values from the sweeps in claudebot3/VERSION.md) ---
    split_voluntary: bool = True
    split_min_length: int = 4          # a dragon at least this long may split ...
    split_max_length: int = 24         # ... and no longer than this (a longer one keeps growing for the tiebreak)
    split_child_length: int = 2        # segments the child takes ...
    split_child_ratio: float = 0.0     # ... or int(length * ratio) if larger (capped at length // 2)
    split_max_units: int = 16          # only while the team has fewer dragons than this
    split_stop_round: int = 400        # no voluntary split from this round on (length tiebreak)
    split_cooldown: int = 5            # rounds between two splits of one dragon (a new child waits too)
    split_child_margin: int = 4        # the child's first step needs room for k + this
    split_child_exits: int = 1         # safe, survivable first steps the child must have
    target_checks: int = 3             # best targets whose path end is trap-checked (movement.after_path); 0 = off

    # --- target values ---
    value_visible_pearl: float = 1.0
    value_remembered_pearl: float = 0.6
    value_predicted_spawn: float = 0.55
    value_explore: float = 0.25
    explore_stale_rounds: int = 12     # tiles unseen for this long count as explore targets
    contested_penalty: float = 0.5     # multiplier when an enemy head is at least as close

    # --- risk ---
    head_on_penalty: float = 0.35      # multiplier for a step an enemy head could also take
    straight_bonus: float = 0.02       # tiny preference to keep facing (fewer wiggles)

    _FIELDS = tuple(k for k, v in list(locals().items())
                    if not k.startswith("_") and not callable(v))

    def __init__(self, **overrides):
        cls = type(self)
        for name in cls._FIELDS:
            setattr(self, name, getattr(cls, name))
        for name, value in overrides.items():
            if name not in cls._FIELDS:
                raise TypeError(f"Config() got an unexpected keyword argument {name!r}")
            setattr(self, name, value)

    def __repr__(self) -> str:
        return "Config(" + ", ".join(f"{k}={getattr(self, k)!r}" for k in self._FIELDS) + ")"

    def __eq__(self, other) -> bool:
        if not isinstance(other, Config):
            return NotImplemented
        return all(getattr(self, k) == getattr(other, k) for k in self._FIELDS)
