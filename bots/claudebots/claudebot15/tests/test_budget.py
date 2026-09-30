import budget
import hyperparameters


def test_clock_counts_from_start(monkeypatch):
    t = [1000]
    monkeypatch.setattr(budget, "_perf", lambda: t[0])
    budget.start()
    t[0] += 5
    assert budget.spent() == 5
    monkeypatch.setattr(hyperparameters, "CPU_SOFT", 10)
    monkeypatch.setattr(hyperparameters, "CPU_HARD", 20)
    assert budget.ok() and budget.hard_ok()
    t[0] += 10
    assert not budget.ok() and budget.hard_ok()
    t[0] += 10
    assert not budget.ok() and not budget.hard_ok()
