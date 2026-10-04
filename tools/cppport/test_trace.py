"""Tracer and golden-case recorder tests (Task 8; spec §7.1, task-8-brief.md, task-8-addendum.md).

Two kinds:
  - subprocess runs of the bot's pytest files with `-p tools.cppport.pytest_trace` into a temporary
    CPPPORT_OUT (the brief's step 1: free_steps cases, blobs decode, no case from a monkeypatching
    test; plus the determinism check);
  - in-process checks of trace.py's rules (caps, dedup, callable args, exceptions, stdout capture,
    implicit Maps, constructors), each with install() / uninstall() around it.
"""
import gzip
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
from tools.cppport import pyref  # noqa: E402

if not pyref.present():          # lab data: the v22 Python bot (bots/ourbot is C++ since the cutover)
    pytest.skip(pyref.MISSING, allow_module_level=True)
BOT = pyref.PYREF
for p in (str(BOT), str(BOT / "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

from tools.cppport import pytest_trace, trace  # noqa: E402
from tools.cppport.pyval import PyObj, Ref, decode  # noqa: E402


# --- helpers ------------------------------------------------------------------------------------

def read_cases(out, cdir=None):
    """[(qualname, source, before, args, result, after_world, after_args, stdout)] from every case file."""
    cases = []
    cdir = Path(cdir) if cdir else Path(out) / "cases"
    for f in sorted(cdir.glob("*.cases")):
        lines = f.read_text().split("\n")
        assert lines[-1] == ""
        lines = lines[:-1]
        assert len(lines) % 6 == 0, f
        for i in range(0, len(lines), 6):
            c, b, a, r, af, so = lines[i:i + 6]
            tag, qn, src = c.split(" ", 2)
            assert tag == "CASE" and qn == f.name[:-len(".cases")]
            assert b.startswith("BEFORE ") and a.startswith("ARGS ") and r.startswith("RESULT ")
            assert af.startswith("AFTER ") and so.startswith("STDOUT ")
            aw, aa = af[6:].split(" ")
            cases.append((qn, src, b[7:], a[5:], r[7:], aw, aa, so[7:]))
    return cases


def blob(out, sha):
    return gzip.decompress((Path(out) / "blobs" / sha[:2] / f"{sha}.gz").read_bytes()).decode()


def run_traced(out, *paths, hashseed=None):
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", CPPPORT_OUT=str(out))
    if hashseed is not None:
        env["PYTHONHASHSEED"] = str(hashseed)
    return subprocess.run([sys.executable, "-m", "pytest", *map(str, paths), "-q", "-p", "tools.cppport.pytest_trace",
                           "-p", "no:cacheprovider"], cwd=ROOT, env=env, capture_output=True, text=True)


TINY = '''
import pathfinding
import safety
from mapping import Map


def test_patched(monkeypatch):
    monkeypatch.setattr(safety, "enemy_check", lambda *a, **k: False)
    m = Map(8, 8)
    assert m.idx(1, 2) == 17 and pathfinding.free_steps(5) == 2


def test_control():
    m = Map(8, 8)
    assert m.idx(1, 2) == 17 and pathfinding.free_steps(5) == 2
'''


@pytest.fixture(scope="module")
def pathfinding_runs(tmp_path_factory):
    """test_pathfinding.py traced twice into two fresh outputs."""
    outs = []
    for k in range(2):
        out = tmp_path_factory.mktemp(f"pf{k}")
        r = run_traced(out, BOT / "tests" / "test_pathfinding.py")
        assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
        outs.append(out)
    return outs


# --- the brief's step 1 -------------------------------------------------------------------------

def test_pathfinding_file_records_free_steps_and_every_blob_decodes(pathfinding_runs):
    out = pathfinding_runs[0]
    cases = read_cases(out)
    assert any(c[0] == "pathfinding.free_steps" for c in cases)
    assert (out / "cases" / "pathfinding.free_steps.cases").exists()
    for qn, src, b, a, r, aw, aa, so in cases:
        assert src.startswith("pytest:lab/cppport/pyref/tests/test_pathfinding.py::")
        assert isinstance(decode(blob(out, b)), PyObj) and isinstance(decode(blob(out, aw)), PyObj)
        args, after = decode(blob(out, a)), decode(blob(out, aa))
        for x in (args, after):                       # ((positional...), {kw}, [implicit maps])
            assert isinstance(x, tuple) and len(x) == 3
            assert isinstance(x[0], tuple) and isinstance(x[1], dict) and isinstance(x[2], list)
        assert len(after[0]) == len(args[0]) and len(after[2]) == len(args[2])
        decode(r) if not r.startswith("!raise ") else None
        assert isinstance(decode(so), list)
    fs = [c for c in cases if c[0] == "pathfinding.free_steps"]
    assert [decode(blob(out, c[3]))[0] for c in fs[:3]] == [(0,), (1,), (2,)]
    assert decode(fs[0][4]) == 1


def test_summary_lists_every_inventory_function(pathfinding_runs):
    rows = (pathfinding_runs[0] / "cases" / "SUMMARY.tsv").read_text().splitlines()
    assert rows[0].split("\t") == ["qualname", "recorded", "skipped_cap", "skipped_dedup", "skipped_patched",
                                   "skipped_callable_arg", "skipped_encode_error", "skipped_nondeterministic",
                                   "skipped_test_double", "first_error"]
    assert len(rows) == 1 + 185
    by = {r.split("\t")[0]: r.split("\t") for r in rows[1:]}
    n = len([c for c in read_cases(pathfinding_runs[0]) if c[0] == "pathfinding.free_steps"])
    assert int(by["pathfinding.free_steps"][1]) == n
    assert int(by["pathfinding.astar_toward"][5]) > 0     # goal is a callable


def test_monkeypatching_test_records_nothing(tmp_path):
    (tmp_path / "t").mkdir()
    (tmp_path / "t" / "test_tiny.py").write_text(TINY)
    out = tmp_path / "out"
    r = run_traced(out, tmp_path / "t" / "test_tiny.py")
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
    srcs = [c[1] for c in read_cases(out)]
    assert not [s for s in srcs if s.endswith("::test_patched")]
    assert len([s for s in srcs if s.endswith("::test_control")]) >= 3     # Map.__init__, idx, free_steps
    rows = {r.split("\t")[0]: r.split("\t") for r in (out / "cases" / "SUMMARY.tsv").read_text().splitlines()}
    assert int(rows["pathfinding.free_steps"][4]) == 1


def test_two_runs_are_byte_identical(pathfinding_runs):
    a, b = pathfinding_runs
    fa = sorted(p.name for p in (a / "cases").iterdir())
    assert fa == sorted(p.name for p in (b / "cases").iterdir())
    for name in fa:
        assert (a / "cases" / name).read_bytes() == (b / "cases" / name).read_bytes(), name
    ba = sorted(p.relative_to(a) for p in (a / "blobs").rglob("*.gz"))
    assert ba and ba == sorted(p.relative_to(b) for p in (b / "blobs").rglob("*.gz"))
    assert all((a / p).read_bytes() == (b / p).read_bytes() for p in ba)


def test_runs_under_different_hash_seeds_are_byte_identical(tmp_path):
    """test_policy.py hashes a Policy (a str hash inside): Policy.__hash__ is never recorded, so nothing
    seed-dependent reaches a case."""
    outs = []
    for seed in (1, 2):
        out = tmp_path / f"seed{seed}"
        r = run_traced(out, BOT / "tests" / "test_policy.py", BOT / "tests" / "test_pathfinding.py", hashseed=seed)
        assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
        outs.append(out)
    a, b = outs
    names = sorted(p.name for p in (a / "cases").glob("*.cases"))
    assert names and names == sorted(p.name for p in (b / "cases").glob("*.cases"))
    assert "policy.Policy.__hash__.cases" not in names
    for name in names:
        assert (a / "cases" / name).read_bytes() == (b / "cases" / name).read_bytes(), name
    rows = {r.split("\t")[0]: r.split("\t") for r in (a / "cases" / "SUMMARY.tsv").read_text().splitlines()}
    assert int(rows["policy.Policy.__hash__"][7]) > 0


# --- in-process rules ---------------------------------------------------------------------------

@pytest.fixture
def traced(tmp_path, monkeypatch):
    """The tracer installed into tmp_path, unit "pytest:unit", FakeCt wrapped; removed afterwards."""
    import conftest
    import intel
    import pathfinding
    import safety
    monkeypatch.setattr(trace, "_out", tmp_path)
    trace.install()
    pytest_trace.wrap_fakect(conftest.FakeCt)
    intel.board.reset()
    intel.claimed.clear()
    pathfinding.clear_cache()
    safety.clear_cache()
    trace.set_unit("pytest:unit")
    try:
        yield tmp_path
    finally:
        trace.set_unit(None)
        pytest_trace.unwrap_fakect(conftest.FakeCt)
        trace.uninstall()
        trace.reset()


def summary(qn):
    return trace._stats[qn]


def test_install_wraps_and_uninstall_restores(tmp_path, monkeypatch):
    import mapping
    import movement
    import pathfinding
    import selfbody
    monkeypatch.setattr(trace, "_out", tmp_path)
    orig = (pathfinding.free_steps, mapping.Map.__dict__["idx"], movement.can_enter, selfbody.pack_occ)
    trace.install()
    try:
        assert pathfinding.free_steps is not orig[0] and pathfinding.free_steps.__wrapped__ is orig[0]
        assert mapping.Map.__dict__["idx"].__wrapped__ is orig[1]
        assert movement.can_enter is pathfinding.can_enter       # `from pathfinding import can_enter`
        assert selfbody.pack_occ is mapping.pack_occ             # `from mapping import pack_occ`
        assert len(trace._wrapped) == 185
    finally:
        trace.uninstall()
        trace.reset()
    assert (pathfinding.free_steps, mapping.Map.__dict__["idx"], movement.can_enter, selfbody.pack_occ) == orig


def test_no_unit_records_nothing(traced):
    import pathfinding
    trace.set_unit(None)
    assert pathfinding.free_steps(9) == 3
    assert read_cases(traced) == [] and summary("pathfinding.free_steps").recorded == 0


def test_unit_cap_then_dedup_then_new_unit(traced, monkeypatch):
    import pathfinding
    monkeypatch.setattr(trace, "UNIT_CAP", 3)
    for k in range(5):
        pathfinding.free_steps(k)
    st = summary("pathfinding.free_steps")
    assert (st.recorded, st.skipped_cap) == (3, 2)
    trace.set_unit("pytest:unit2")
    pathfinding.free_steps(0)                     # same world and args as unit 1's first case
    pathfinding.free_steps(7)
    assert (st.recorded, st.skipped_dedup) == (4, 1)
    srcs = [c[1] for c in read_cases(traced)]
    assert srcs == ["pytest:unit"] * 3 + ["pytest:unit2"]


def test_total_cap(traced, monkeypatch):
    import pathfinding
    monkeypatch.setattr(trace, "TOTAL_CAP", 2)
    for k in range(4):
        trace.set_unit(f"pytest:u{k}")
        pathfinding.free_steps(k)
    st = summary("pathfinding.free_steps")
    assert (st.recorded, st.skipped_cap) == (2, 2)


def test_callable_argument_is_skipped(traced):
    import pathfinding
    from mapping import Map
    m = Map(6, 6)
    m.last_seen = [1] * m.n
    pathfinding.astar_toward(m, 0, 8, 1, lambda i: i == 8, 50)
    assert summary("pathfinding.astar_toward").skipped_callable_arg == 1
    assert summary("pathfinding.astar_toward").recorded == 0
    pathfinding.bfs(m, 0, 1, goal=Map)            # a class counts too
    assert summary("pathfinding.bfs").skipped_callable_arg == 1


def test_exception_is_recorded_and_reraised_unchanged(traced):
    import mapping
    err = None
    try:
        mapping.unpack_occ(None)
    except TypeError as e:
        err = e
    assert err is not None
    (case,) = [c for c in read_cases(traced) if c[0] == "mapping.unpack_occ"]
    assert case[4] == "!raise TypeError"
    assert decode(blob(traced, case[3]))[0] == (None,)


def test_patched_function_or_class_blocks_recording(traced, monkeypatch):
    import pathfinding
    import safety
    monkeypatch.setattr(safety, "enemy_check", lambda *a, **k: False)
    pathfinding.free_steps(3)
    assert summary("pathfinding.free_steps").skipped_patched == 1
    monkeypatch.undo()
    pathfinding.free_steps(3)
    assert summary("pathfinding.free_steps").recorded == 1
    monkeypatch.setattr(pathfinding, "Search", lambda *a, **k: None)
    pathfinding.free_steps(4)
    assert summary("pathfinding.free_steps").skipped_patched == 2


def test_fakect_lines_in_helper_format_and_nested_calls(traced):
    import actions
    import communication
    from conftest import FakeCt
    from helper import Direction
    ct = FakeCt(10, 10, (5, 5))
    actions.moves(ct, [Direction.NORTH, Direction.EAST])
    actions.split(ct, 2)
    ct.output_log("TURN", 3, True, None)
    assert ct.sent == ["MOVE NE", "SPLIT 2"] and ct.logs == ["TURN 3 True None"]   # FakeCt still records
    cases = {c[0]: c for c in read_cases(traced)}
    assert decode(cases["actions.moves"][7]) == ["MOVE NE"]
    assert decode(cases["actions.split"][7]) == ["SPLIT 2"]
    word = communication.encode_status(1, 2, 3)
    communication.send_all(ct, word)
    sa = cases_for(traced, "communication.send_all")
    assert decode(sa[0][7]) == [f"SONAR {d} {word}" for d in "NESW"]
    # nested: the outer recording gets its callee's lines and its own, in call order
    def outer(ct):
        ct.output_log("A", 1)
        actions.move(ct, Direction.SOUTH)
        print("LOG raw")
        ct.output_log()
    trace._stats["test.outer"] = trace.Stats()
    trace._wrapper("test.outer", outer)(ct)
    (o,) = cases_for(traced, "test.outer")
    assert decode(o[7]) == ["LOG A 1", "MOVE S", "LOG raw", "LOG"]
    (mv,) = [c for c in cases_for(traced, "actions.move")]
    assert decode(mv[7]) == ["MOVE S"]


def cases_for(out, qn):
    return [c for c in read_cases(out) if c[0] == qn]


def test_real_helper_print_is_captured_and_still_printed(traced, capsys):
    import actions
    from conftest import FakeCt
    from helper import Direction
    from tools.cppport.test_world import _real_controller
    fake = FakeCt(10, 10, (5, 5), dragon_id=4)
    fake.set_body([(5, 5), (5, 6)])
    ct = _real_controller(fake)
    actions.move(ct, Direction.WEST)
    assert capsys.readouterr().out == "MOVE W\n"
    (case,) = cases_for(traced, "actions.move")
    assert decode(case[7]) == ["MOVE W"]
    args = decode(blob(traced, case[3]))
    assert args[0][0].type == "Controller" and args[0][0].fields["id"] == 4


def test_implicit_map_of_a_search_argument(traced):
    import pathfinding
    from mapping import Map
    m = Map(6, 6)
    m.last_seen = [1] * m.n
    s = pathfinding.Search(m, 0, 1)
    assert s.dist_to(7) == 2
    (case,) = cases_for(traced, "pathfinding.Search.dist_to")
    args = decode(blob(traced, case[3]))
    assert args[0][0].fields["m"] == Ref("arg2")          # self.m: the first implicit map, after 2 positionals
    assert args[0][1] == 7 and args[1] == {}
    assert len(args[2]) == 1 and args[2][0].type == "Map" and args[2][0].fields["w"] == 6
    after = decode(blob(traced, case[6]))
    assert after[0][0].fields["m"] == Ref("arg2") and 7 in after[0][0].fields["dist"]


def test_constructor_self_is_empty_before_and_full_after(traced):
    from mapping import Map
    Map(4, 5)
    (case,) = cases_for(traced, "mapping.Map.__init__")
    before = decode(blob(traced, case[3]))
    assert before[0] == (PyObj("Map", {}), 4, 5)
    after = decode(blob(traced, case[6]))
    assert after[0][0].fields["w"] == 4 and case[4] == "N"


def test_encode_error_is_counted_and_not_recorded(traced, monkeypatch):
    import intel
    import pathfinding
    monkeypatch.setattr(intel.board, "extra", 1, raising=False)
    assert pathfinding.free_steps(3) == 1
    st = summary("pathfinding.free_steps")
    assert (st.recorded, st.skipped_encode_error) == (0, 1) and "Intel" in st.first_error
    assert read_cases(traced) == []


# --- game source ----------------------------------------------------------------------------------

def one_turn_stdin():
    """Spawn block, one round (dragon 5 at (10, 10) facing N, length 3, open board), then ENDGAME."""
    tiles = [f"{(10 + dx) % 20} {(10 + dy) % 20} 0 5\n" for dy in range(-3, 4) for dx in range(-3, 4)]
    parts = ["A 5 10 10 N 1\n", "A 5 10 11 N 0\n", "A 5 10 12 N 0\n"]
    edges = [" ".join(["."] * 7) + "\n"] * 8 + [" ".join(["."] * 8) + "\n"] * 7
    return ("ID 5\nTEAM A\nMAP 20 20\nLIMIT 10\n" + "ROUND 1\nDIR N\nLENGTH 3\nUNITS 1\nSONAR 0\n" + "".join(tiles)
            + f"PARTS {len(parts)}\n" + "".join(parts) + "".join(edges) + "ENDGAME\n")


def test_game_trace_main_records_game_cases(tmp_path):
    import shutil
    bot = tmp_path / "pyref_trace"
    bot.mkdir()
    for f in BOT.glob("*.py"):
        shutil.copy(f, bot / ("ref_main.py" if f.name == "main.py" else f.name))
    shutil.copy(ROOT / "tools" / "cppport" / "game_trace_main.py", bot / "main.py")
    out = tmp_path / "out"
    raw = tmp_path / "raw"
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env.update(CPPPORT_OUT=str(out), CPPPORT_REPO=str(ROOT), CPPPORT_MAP="tiny", CPPPORT_SEED="7",
               CPPPORT_OPP="botv7", CPPPORT_RAW=str(raw))
    r = subprocess.run([sys.executable, "main.py"], cwd=bot, env=env, input=one_turn_stdin(), capture_output=True,
                       text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-3000:]
    assert r.stdout.rstrip().endswith("ENDTURN")              # the engine still gets every line
    (proc,) = list(raw.iterdir())                              # one folder per process: <dragon id>-<pid>
    assert proc.name.startswith("5-") and proc.name[2:].isdigit()
    assert not (out / "cases").exists()                        # cases went to the process folder, not out/cases
    assert (out / "blobs").is_dir()                            # blobs go to the shared store
    cases = read_cases(out, cdir=proc)
    assert {c[1] for c in cases} == {"game:tiny:7:A:botv7:5:1"}
    qns = {c[0] for c in cases}
    assert {"mapping.Map.update", "normal_turn.execute_turn", "selfbody.SelfBody.update"} <= qns
    assert "main.main" not in qns and "mapping.Map.__init__" not in qns   # main() and its setup run untraced
    (et,) = [c for c in cases if c[0] == "normal_turn.execute_turn"]
    moves = [x for x in decode(et[7]) if x.startswith("MOVE")]
    assert moves and moves[-1] in r.stdout.splitlines()
    (summ,) = list(proc.glob("SUMMARY.tsv"))
    assert len(summ.read_text().splitlines()) == 1 + 185


def test_sample_turn_switch():
    from tools.cppport import trace
    # recording turns: the process's first two, then every round that is a multiple of EVERY
    assert [trace.sample_turn(t, 7, 10) for t in (1, 2, 3, 4)] == [True, True, False, False]
    assert trace.sample_turn(50, 10, 10) and trace.sample_turn(9, 20, 10) and trace.sample_turn(60, 0, 10)
    assert not trace.sample_turn(9, 11, 10) and not trace.sample_turn(9, 19, 10)
    assert trace.sample_turn(3, 3, 1)                       # every=1: every turn
    assert trace.sample_turn(1, 450, 10)                    # a split child's first turn: round 450, still recorded
    assert trace.sample_turn(2, 451, 10) and not trace.sample_turn(3, 452, 10)


def test_process_selected_stride():
    from tools.cppport import trace
    assert all(trace.process_selected(i, 1) for i in range(20))          # stride 1: every process
    assert [i for i in range(20) if trace.process_selected(i, 8)] == [0, 1, 8, 16]   # queens (ids 0, 1) always
    assert trace.process_selected(1, 100) and trace.process_selected(200, 100) and not trace.process_selected(50, 100)


def test_proc_cap_env_sets_total_cap(tmp_path):
    import shutil
    bot = tmp_path / "pyref_trace"
    bot.mkdir()
    for f in BOT.glob("*.py"):
        shutil.copy(f, bot / ("ref_main.py" if f.name == "main.py" else f.name))
    shutil.copy(ROOT / "tools" / "cppport" / "game_trace_main.py", bot / "main.py")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    base = dict(CPPPORT_OUT=str(tmp_path / "out"), CPPPORT_REPO=str(ROOT), CPPPORT_MAP="tiny", CPPPORT_SEED="7",
                CPPPORT_RAW=str(tmp_path / "raw"))
    # dragon 5 with stride 4: not selected, so the process records nothing but still plays
    r = subprocess.run([sys.executable, "main.py"], cwd=bot, env={**env, **base, "CPPPORT_STRIDE": "4"},
                       input=one_turn_stdin(), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and r.stdout.rstrip().endswith("ENDTURN")
    assert not list((tmp_path / "raw").glob("*/*.cases"))
    # selected (stride 5) with a per-process cap of 1: every function has at most one case
    r = subprocess.run([sys.executable, "main.py"], cwd=bot, env={**env, **base, "CPPPORT_STRIDE": "5", "CPPPORT_PROC_CAP": "1", "CPPPORT_UNIT_CAP": "1"},
                       input=one_turn_stdin(), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0
    files = list((tmp_path / "raw").glob("*/*.cases"))
    assert files and all(f.read_text().count("CASE ") == 1 for f in files)


def test_set_cases_dir_redirects_cases_not_blobs(tmp_path, traced):
    from tools.cppport import trace
    from mapping import Map
    trace.set_cases_dir(tmp_path / "mine")
    try:
        trace.set_unit("pytest:x")
        Map(3, 2).idx(1, 1)
    finally:
        trace.set_cases_dir(None)
    assert (tmp_path / "mine" / "mapping.Map.idx.cases").exists()
    assert not (traced / "cases" / "mapping.Map.idx.cases").exists()
    assert any((traced / "blobs").rglob("*.gz"))


def test_policy_hash_is_never_recorded(traced):
    import policy
    hash(policy.NORMAL)
    st = summary("policy.Policy.__hash__")
    assert (st.recorded, st.skipped_nondeterministic) == (0, 1)


def test_world_singleton_argument_is_a_reference(traced):
    import enemy_length
    import intel
    import policy
    from conftest import FakeCt
    from mapping import Map
    ct = FakeCt(10, 10, (5, 5), dragon_id=4)
    ct.set_body([(5, 5), (5, 6)])
    m = Map(10, 10)
    m.update(ct, 1)
    intel.board.update(ct, m, 1, policy.NORMAL)
    enemy_length.enemies.update(ct, m)
    fresh = enemy_length.EnemyLengths()
    fresh.update(ct, m)
    (iu,) = cases_for(traced, "intel.Intel.update")
    assert decode(blob(traced, iu[3]))[0][0] == Ref("intel.board")
    assert decode(blob(traced, iu[6]))[0][0] == Ref("intel.board")
    eu = cases_for(traced, "enemy_length.EnemyLengths.update")
    assert decode(blob(traced, eu[0][3]))[0][0] == Ref("enemy_length.enemies")
    assert decode(blob(traced, eu[1][3]))[0][0] == PyObj("EnemyLengths", {"table": {}})


def test_range_argument_is_recorded_as_a_list(traced):
    from mapping import Map
    m = Map(3, 2, lazy=True)
    m.set_edge(0, 1, 2, -1)                       # lazy map: set_edge builds the row with range(n)
    st = summary("mapping.Map._build_row")
    assert st.recorded >= 1 and st.skipped_encode_error == 0
    args = [decode(blob(traced, c[3]))[0] for c in cases_for(traced, "mapping.Map._build_row")]
    assert any(a[2] == list(range(6)) for a in args)


class SonarDouble:
    def send_sonar(self, d, word):
        return True


class BodyDouble:
    def __init__(self, tiles):
        self.predicted = tiles


def test_test_doubles_are_skipped(traced):
    import communication
    import pathfinding
    communication.send_all(SonarDouble(), 5)
    assert summary("communication.send_all").skipped_test_double == 1
    with pytest.raises(AttributeError):                             # nested in a container counts too
        pathfinding.tiles_to_dirs(None, 0, [BodyDouble([1])])
    st = summary("pathfinding.tiles_to_dirs")
    assert (st.recorded, st.skipped_test_double) == (0, 1)
    assert read_cases(traced) == []


def test_implicit_map_of_a_keyword_search(traced):
    import pathfinding
    from mapping import Map
    m = Map(6, 6)
    m.last_seen = [1] * m.n
    s = pathfinding.Search(m, 0, 1)
    trace._stats["test.kw"] = trace.Stats()
    assert trace._wrapper("test.kw", lambda s=None: s.dist_to(1))(s=s) == 1
    (case,) = cases_for(traced, "test.kw")
    args = decode(blob(traced, case[3]))
    assert args[0] == () and args[1]["s"].fields["m"] == Ref("arg0") and args[2][0].type == "Map"
