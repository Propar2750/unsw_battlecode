"""Per-turn CPU budget.

On the judge, time advances with CPU points spent (documentation/official/timeouts.md:
"the clock advances with points spent, so ... timing your own code measures points"),
so time.perf_counter_ns() read at two moments is the points spent in between. A turn
over 100M points kills the dragon; the M616673 leader died that way at 35 long.

main starts the clock after reading each round; a fresh process (round 0 or a split
child's first turn) keeps the clock from this module's import instead, since its
imports are charged to that first turn. Optional searches (safety checks of pearl
candidates, exploring) ask ok() before each search and stop once the turn has spent
hyperparameters.CPU_SOFT; fallback_dir asks hard_ok() and past CPU_HARD takes a legal
step without searching.

Locally (no sandbox) the clock is wall time, and CPython runs ~50-100x faster than the
judge charges, so the budget practically never binds there: local games play as if
uncapped, and the cap only changes the rare judge turns that would have gone over.
"""
import time

import hyperparameters

_perf = time.perf_counter_ns
_t0 = _perf()   # a fresh process: its imports count against its first turn


def start() -> None:
    """Start this turn's clock (call right after reading the round)."""
    global _t0
    _t0 = _perf()


def spent() -> int:
    """Points (ns locally) spent since the clock started."""
    return _perf() - _t0


def ok() -> bool:
    """True while optional searches still fit this turn (spent < CPU_SOFT)."""
    return _perf() - _t0 < hyperparameters.CPU_SOFT


def hard_ok() -> bool:
    """True while even fallback's safety checks fit (spent < CPU_HARD)."""
    return _perf() - _t0 < hyperparameters.CPU_HARD
