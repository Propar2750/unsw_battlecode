"""Per-turn compute budget guard.

In the judge, time.perf_counter advances one nanosecond per CPU point spent, so
elapsed_ns() is the number of points this turn has cost so far. Locally it is wall
time, which is far below the judge's pricing, so local runs never trip it.
"""
import time


class Budget:
    __slots__ = ("soft_ns", "hard_ns", "_start")

    def __init__(self, soft_ns: int, hard_ns: int):
        self.soft_ns = soft_ns
        self.hard_ns = hard_ns
        self._start = time.perf_counter_ns()

    def start(self) -> None:
        self._start = time.perf_counter_ns()

    def elapsed_ns(self) -> int:
        return time.perf_counter_ns() - self._start

    def over_soft(self) -> bool:
        return self.elapsed_ns() >= self.soft_ns

    def over_hard(self) -> bool:
        return self.elapsed_ns() >= self.hard_ns
