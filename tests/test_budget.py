import pytest

import cb.budget as budget_module
from cb.budget import Budget


class FakeClock:
    """Stands in for the `time` module inside cb.budget so tests are deterministic."""

    def __init__(self):
        self.now = 0

    def perf_counter_ns(self):
        return self.now


@pytest.fixture
def clock(monkeypatch):
    c = FakeClock()
    monkeypatch.setattr(budget_module, "time", c)
    return c


def test_elapsed_grows_with_the_clock(clock):
    b = Budget(100, 200)
    assert b.elapsed_ns() == 0
    clock.now = 5
    assert b.elapsed_ns() == 5
    clock.now = 50
    assert b.elapsed_ns() == 50


def test_soft_and_hard_thresholds_are_inclusive(clock):
    b = Budget(100, 200)
    clock.now = 99
    assert not b.over_soft() and not b.over_hard()
    clock.now = 100
    assert b.over_soft() and not b.over_hard()
    clock.now = 199
    assert b.over_soft() and not b.over_hard()
    clock.now = 200
    assert b.over_soft() and b.over_hard()


def test_zero_limits_trip_immediately(clock):
    b = Budget(0, 0)
    assert b.over_soft() and b.over_hard()


def test_start_resets_the_origin(clock):
    b = Budget(100, 200)
    clock.now = 150
    assert b.over_soft()
    b.start()
    assert b.elapsed_ns() == 0
    assert not b.over_soft() and not b.over_hard()
    clock.now = 160
    assert b.elapsed_ns() == 10


def test_real_clock_is_monotonic_and_huge_limits_never_trip():
    b = Budget(10**15, 10**15)
    e1 = b.elapsed_ns()
    e2 = b.elapsed_ns()
    assert 0 <= e1 <= e2
    assert not b.over_soft() and not b.over_hard()
    assert Budget(0, 0).over_hard()
