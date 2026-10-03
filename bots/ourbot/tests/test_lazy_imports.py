"""A fresh process's first turn doesn't import the planning modules (spec 2026-10-02-first-turn-cpu §4).

Each case runs in a fresh interpreter: in this test process the other tests
have imported every module already.
"""
import os
import subprocess
import sys
import textwrap

import pytest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))

SCRIPT = textwrap.dedent("""
    import sys
    sys.path.insert(0, {tests!r})
    import conftest                     # puts the bot directory on sys.path
    import enemy_length
    import intel
    import {planner} as planner
    from conftest import FakeCt
    from mapping import Map
    from selfbody import SelfBody

    LAZY = {lazy!r}

    def loaded():
        return [name for name in LAZY if name in sys.modules]

    assert loaded() == [], ("at import", loaded())
    ct = FakeCt(20, 20, head=(10, 10), pearl_time=-1, dragon_id={did})
    ct.set_body([(10, 10), (10, 11), (10, 12)])
    m = Map(20, 20, lazy=True)
    body = SelfBody()

    def turn(now):
        m.build_rows(ct.head_xy[1], 5) if now == 0 else m.build_all()
        m.update(ct, now)
        body.update(ct, m)
        enemy_length.enemies.update(ct, m)
        return planner.execute_turn(ct, m, body, now)

    assert turn(0) == "first"
    assert loaded() == [], ("after the first turn", loaded())
    {second}
    assert loaded() == LAZY, ("after the second turn", loaded())
    print("OK")
""")

NORMAL_LAZY = ["attacking", "defendqueen", "explorer", "fallback", "pearls", "routes", "splitting"]
QUEEN_LAZY = ["defense", "explorer", "fallback", "patrol", "pearls", "routes", "splitting"]


def run(planner, lazy, did, second):
    code = SCRIPT.format(tests=TESTS_DIR, planner=planner, lazy=lazy, did=did, second=second)
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env,
                         cwd=TESTS_DIR, timeout=60)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip().endswith("OK")


@pytest.mark.parametrize("planner,lazy,did", [("normal_turn", NORMAL_LAZY, 5), ("queen_turn", QUEEN_LAZY, 0)])
def test_first_turn_skips_the_planning_imports_and_the_second_turn_loads_them(planner, lazy, did):
    run(planner, lazy, did, "turn(1)")


def test_a_second_turn_that_dies_by_distress_still_loads_them():
    second = 'intel.board.doomed = True\nassert planner.execute_turn(ct, m, body, 1) == "distress-die"'
    run("normal_turn", NORMAL_LAZY, 5, second)
