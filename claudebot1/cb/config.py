"""Every tunable number in one place.

Nothing outside this file hard-codes a strategy constant. Versions differ by
editing this file and the modules; the harness decides which one is better.

A plain class rather than a dataclass: in the judge's sandbox `import dataclasses`
costs ~11M points and applying `@dataclass` (it exec()s generated source) another
~12M, a quarter of the whole first-turn budget. Instances still carry their own copy
of every field, so `cfg.x = ...` on one Config never leaks into another.
"""


class Config:
    version: str = "claudebot1"

    # --- output / debugging (every byte printed costs judge points) ---
    debug_log: bool = False        # LOG lines with decisions
    indicator: bool = False        # INDICATOR text on the dragon

    # --- budget (points in the judge, 1 point = 1 ns of perf_counter) ---
    # The helper's parse costs ~5M points and the first turn ~17M; the judge
    # kills a dragon at 100M. These are soft limits checked between phases.
    budget_soft_ns: int = 45_000_000   # stop searching after this much
    budget_hard_ns: int = 70_000_000   # emit the fallback immediately

    # --- search sizes ---
    bfs_max_nodes: int = 900           # nodes expanded by the target BFS
    trap_fill_margin: int = 4          # reachable area must be >= length + margin
    trap_fill_cap: int = 140           # never flood more nodes than this per candidate
    trap_tail_slack: int = 1           # "tail reachable" needs this many spare steps (pearls we could still eat)
    occupancy_stale_turns: int = 3     # remembered (unseen) segments older than this are ignored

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
