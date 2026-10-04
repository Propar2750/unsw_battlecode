import pytest

from tools.cppport import inventory as inv
from tools.cppport import pyref

if not pyref.present():          # lab data: the v22 Python bot (bots/ourbot is C++ since the cutover)
    pytest.skip(pyref.MISSING, allow_module_level=True)

ALLOWED = {frozenset(p) for p in [("intel", "merge"), ("movement", "intel"),
                                   ("movement", "portalprobe"), ("movement", "safety")]}


def test_inventory():
    rows = inv.build()
    assert len(rows) == 185
    by = {r["qualname"]: r for r in rows}
    assert by["mapping.Map.geo"]["stage"] == 1
    assert "pathfinding.bfs" in by["attacking.chase_path"]["callees"]
    assert {"normal_turn.execute_turn", "queen_turn.execute_turn"} <= set(by["main.main"]["callees"])
    assert by["merge.merging"]["stage"] == 5
    bad = [(a, b) for a, b in inv.back_edges(rows)
           if frozenset((a.split(".")[0], b.split(".")[0])) not in ALLOWED]
    assert not bad, bad
