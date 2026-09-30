"""Cooperative reserve for the judge's virtual clock (one nanosecond per CPU point).

Normal native runs use a wall clock, so the reserve is disabled there. Tests also
leave it inactive unless explicitly started. Work stops at safe query boundaries;
this never turns an unfinished safety search into proof of room.
"""
from time import monotonic_ns
import hyperparameters

_virtual = monotonic_ns() < 1_000_000_000
_started = None


def begin():
    global _started
    _started = monotonic_ns() if _virtual else None


def exhausted(limit=None):
    if _started is None:
        return False
    if limit is None:
        limit = hyperparameters.SONAR_SEARCH_POINTS
    return monotonic_ns() - _started >= limit
