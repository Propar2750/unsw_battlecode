"""Per-turn compute budget guard.

In the judge, time.perf_counter advances one nanosecond per CPU point spent, so
elapsed_ns() is the number of points this turn has cost so far. Locally it is wall
time, which is far below the judge's pricing, so local runs never trip it.

Three thresholds, all measured from start():
    search  searches (BFS) stop growing once past it; defaults to soft
    soft    skip optional phases (target scoring) and take a safe local move
    hard    emit the fallback immediately
"""
import time


class Budget:
    __slots__ = ("soft_ns", "hard_ns", "search_ns", "_start")

    def __init__(self, soft_ns: int, hard_ns: int, search_ns: int | None = None):
        self.soft_ns = soft_ns
        self.hard_ns = hard_ns
        self.search_ns = soft_ns if search_ns is None else search_ns
        self._start = time.perf_counter_ns()

    def start(self, origin_ns: int | None = None, credit_ns: int = 0) -> None:
        """Starts the turn's clock now, or at `origin_ns` (a perf_counter_ns reading
        taken earlier, e.g. at process start on the first turn, whose imports and setup
        the judge charges to that turn). `credit_ns` extra points are allowed on top of
        every threshold for this turn."""
        base = time.perf_counter_ns() if origin_ns is None else origin_ns
        self._start = base + credit_ns

    def elapsed_ns(self) -> int:
        return time.perf_counter_ns() - self._start

    def over_search(self) -> bool:
        return self.elapsed_ns() >= self.search_ns

    def over_soft(self) -> bool:
        return self.elapsed_ns() >= self.soft_ns

    def over_hard(self) -> bool:
        return self.elapsed_ns() >= self.hard_ns
