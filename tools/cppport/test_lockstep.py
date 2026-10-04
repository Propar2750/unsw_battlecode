"""lockstep.py: normaliser on captured log snippets, the diff report, and two small real engine checks (Task 11)."""
import subprocess
import sys
from pathlib import Path

import pytest

from tools.cppport import lockstep as ls

ROOT = Path(__file__).resolve().parents[2]
PYREF = ROOT / "lab" / "cppport" / "pyref"
BOTV7 = ROOT / "lab" / "opp" / "botv7"
MAP = ROOT / "maps" / "default_small.map"
US, VS = "lab/cppport/pyref", "lab/opp/botv7"


def norm(text, us=US, vs=VS):
    return ls.normalise(text, us, vs)


def test_progress_timing_is_stripped_but_dragon_counts_kept():
    t = "running round 99/500 --  last: 36ms  eta: 5.3s  dragons: 15 vs 11"
    assert norm(t) == ["running round 99/500 --  last: <T> eta: <T>  dragons: 15 vs 11"]
    assert norm("running round 2/500 --  last: 933ms  eta: 7m45s  dragons: 2 vs 2") == \
        ["running round 2/500 --  last: <T> eta: <T>  dragons: 2 vs 2"]


def test_result_wall_time_is_stripped_but_result_kept():
    assert norm("team A wins after 265 rounds (by elimination) (4.9s)") == \
        ["team A wins after 265 rounds (by elimination) (<T>)"]
    assert norm("draw after 500 rounds (1m2s)") == ["draw after 500 rounds (<T>)"]
    assert norm("team B wins after 265 rounds (by elimination) (4.9s)") != norm("team A wins after 265 rounds (by elimination) (4.9s)")


def test_sandbox_points_and_memory_are_stripped():
    assert norm("round 4: bot 2 (team A) points 32288158 memory 22085632") == \
        ["round 4: bot 2 (team A) points <N> memory <N>"]


def test_sandbox_points_per_turn_summary_keeps_turn_count():
    t = "team A points per turn: p50 18.4M  p99 64.0M  mean 20.3M  max 65.3M  (5305 turns)"
    assert norm(t) == ["team A points per turn: <N> (5305 turns)"]


def test_native_vs_sandbox_drops_runtime_only_lines():
    nat = "seed 0x1\nwithout --sandbox the seed repeats the pearls but not the bots' own random numbers\nMOVE N"
    sb = ("seed 0x1\nround 0: bot 0 (team A) points 32288158 memory 22085632\nMOVE N\n"
          "team A points per turn: p50 4.7M  p99 5.6M  mean 4.6M  max 6.5M  (5305 turns)")
    assert ls.drop_runtime_only(norm(nat)) == ls.drop_runtime_only(norm(sb)) == ["seed 0x1", "MOVE N"]
    # game lines that merely mention points are kept
    assert ls.drop_runtime_only(["round 3: bot 7 (team B) died: points", "MOVE N"]) == \
        ["round 3: bot 7 (team B) died: points", "MOVE N"]


def test_loaded_line_kinds_are_stripped():
    assert norm("loaded python vs python in the judge's sandbox") == ["loaded <kinds>"]
    assert norm("loaded cpp vs python") == norm("loaded python vs python")


def test_bot_paths_and_names_become_tokens():
    t = "loading /x/y\nbot lab/cppport/pyref crashed; lab/opp/botv7 ok; see /abs/lab/opp/botv7/main.py"
    a = ls.normalise(t, "lab/cppport/pyref", "lab/opp/botv7")
    assert a[1] == "bot <US> crashed; <VS> ok; see /abs/lab/opp/botv7/main.py"
    # the resolved folder name alone is also replaced, whole-word only
    assert ls.normalise("pyref and pyrefs", "lab/cppport/pyref", "z") == ["<US> and pyrefs"]


def test_us_and_vs_tokens_are_by_role_not_by_folder():
    # same game, bot X in two different folders: both logs normalise to the same text
    assert ls.normalise("hello pyref", "a/pyref", "v") == ls.normalise("hello cppbot", "b/cppbot", "v")


def test_everything_else_is_untouched():
    t = "round 3: bot 7 (team B) died: lost a head-to-head\nMOVE N\nSONAR N 2344686555999764484"
    assert norm(t) == t.split("\n")
    assert norm("a\n\n\n") == ["a"]            # trailing blank lines do not count


def test_first_diff_and_report():
    a = ["l%d" % i for i in range(20)]
    b = list(a)
    b[10] = "CHANGED"
    assert ls.first_diff(a, a) is None
    assert ls.first_diff(a, b) == 10
    assert ls.first_diff(a, a[:15]) == 15                   # one log ends early
    rep = ls.show_diff(a, b, 10)
    assert "normalised line 11" in rep and "CHANGED" in rep and "l5" in rep and "l15" in rep and "l16" not in rep
    assert "<end of log>" in ls.show_diff(a, a[:15], 15)


def test_build_cmd_colours_and_sandbox():
    c = ls.build_cmd("X", "V", "A", "m.map", 3, False)
    assert c[-3:] == ["m.map", "X", "V"] and "--sandbox" not in c and "--no-replay" in c and c[3] == "unswbc"
    c = ls.build_cmd("X", "V", "B", "m.map", 3, True)
    assert c[-3:] == ["m.map", "V", "X"] and "--sandbox" in c and c[c.index("--seed") + 1] == "3"


def test_failed_run_is_an_error_not_identical():
    fake = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, stdout="boom\n")
    ok, rep = ls.compare_game("a", "b", "v", "A", "m.map", 1, runner=fake, min_free_gb=0)
    assert not ok and "ERROR" in rep and "boom" in rep


def test_differing_fake_runs_report_first_line():
    outs = iter(["x\nteam A wins after 5 rounds (1s)\n", "x\nteam B wins after 5 rounds (1s)\n"])
    fake = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, stdout=next(outs))
    ok, rep = ls.compare_game("a", "b", "v", "A", "m.map", 1, runner=fake, min_free_gb=0)
    assert not ok and "DIFFERENT" in rep and "team B wins" in rep


def test_sandbox_b_runs_compare_without_runtime_only_lines():
    nat = "without --sandbox the seed repeats the pearls\nMOVE N\nteam A wins after 5 rounds (1s)\n"
    sb = "round 0: bot 0 (team A) points 5 memory 6\nMOVE N\nteam A wins after 5 rounds (1s)\n" \
         "team A points per turn: p50 1M  (1 turns)\n"
    fake = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, stdout=sb if "--sandbox" in cmd else nat)
    ok, rep = ls.compare_game("a", "b", "v", "A", "m.map", 1, sandbox_b=True, runner=fake, min_free_gb=0)
    assert ok, rep
    # without --sandbox-b the same lines still count (both runs are native there)
    outs = iter([nat, sb])
    fake2 = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, stdout=next(outs))
    ok, rep = ls.compare_game("a", "b", "v", "A", "m.map", 1, runner=fake2, min_free_gb=0)
    assert not ok


needs_real = pytest.mark.skipif(not (PYREF.is_dir() and BOTV7.is_dir() and MAP.is_file()),
                                reason="needs lab/cppport/pyref and lab/opp/botv7 (tools/getbot.sh)")


def _cli(*args):
    return subprocess.run([sys.executable, "-m", "tools.cppport.lockstep", *args], cwd=ROOT,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


@needs_real
def test_real_pyref_against_itself_is_identical_both_colours():
    p = _cli("--a", str(PYREF), "--b", str(PYREF), "--vs", str(PYREF), "--maps", str(MAP), "--seeds", "1")
    assert p.returncode == 0, p.stdout
    assert "identical games: 2/2" in p.stdout


@needs_real
def test_real_pyref_against_botv7_differs_with_readable_first_difference():
    p = _cli("--a", str(PYREF), "--b", str(BOTV7), "--vs", str(PYREF), "--maps", str(MAP), "--seeds", "1")
    assert p.returncode == 1, p.stdout
    assert "DIFFERENT" in p.stdout and "first difference at normalised line" in p.stdout
    assert "identical games: 0/2" in p.stdout
