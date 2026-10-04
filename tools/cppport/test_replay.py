"""replay.py and record_io.py: pure helpers, a synthetic corpus with a shell-script bot, the tee. No engine is run."""
import io
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from tools.cppport import io_tee_main, record_io, replay

IN = "ID 3\nTEAM A\nMAP 16 16\nUNIT_LIMIT 64\nROUND 6\nDIR S\nROUND 7\nDIR N\nENDGAME\n"
OUT = "MOVE S\nLOG TURN 6 NORMAL first\nPROTOCOL 1\nENDTURN\nMOVE N\nPROTOCOL 1\nENDTURN\n"


def make_corpus(tmp_path, corpus="debug", out=OUT):
    g = tmp_path / corpus / "m__1__AB__ourbot"
    g.mkdir(parents=True)
    (g / "11.in").write_text(IN)
    (g / "11.out").write_text(out)
    (g / "procs.tsv").write_text("11 3 6\n")
    return g


def script(tmp_path, body):
    p = tmp_path / "fakebot"
    p.write_text("#!/bin/sh\n" + body)
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return p


def test_split_turns_keeps_endturn_and_partial_tail():
    assert replay.split_turns("a\nENDTURN\nb\nENDTURN\nc\n") == ["a\nENDTURN\n", "b\nENDTURN\n", "c\n"]
    assert replay.split_turns("") == []
    assert replay.split_turns("a\nENDTURN\n") == ["a\nENDTURN\n"]


def test_rounds_and_first_diff():
    assert replay.rounds_of(IN) == [6, 7]
    assert replay.first_diff(["a", "b"], ["a", "b"]) is None
    assert replay.first_diff(["a", "b"], ["a", "c"]) == (1, "b", "c")
    assert replay.first_diff(["a"], ["a", "x"]) == (1, None, "x")


def test_render_diff_context():
    a = "\n".join(f"l{i}" for i in range(10)) + "\n"
    b = a.replace("l5", "X5")
    text = replay.render_diff(a, b)
    assert "first differing line: 6" in text and "> " in text and "l5" in text and "X5" in text
    assert " l0" not in text and "l9" not in text           # only 5 +-... lines 2..8 are shown
    assert "(no such turn)" in replay.render_diff(None, "x\n")


def test_fake_bot_echoing_expected_output_is_100_percent(tmp_path, capsys):
    make_corpus(tmp_path)
    bot = script(tmp_path, f"cat <<'EOF'\n{OUT}EOF\n")
    rc = replay.main(["--bin", str(bot), "--io", str(tmp_path)])
    assert rc == 1                      # only 0 split children: the >= 50 assertion trips
    text = capsys.readouterr().out
    assert "processes identical 1/1, turns identical 2/2" in text
    assert replay.main(["--bin", str(bot), "--io", str(tmp_path), "--only", "m__1__AB__ourbot"]) == 0


def test_differing_bot_reports_turn_round_and_python_log(tmp_path, capsys):
    make_corpus(tmp_path)
    bot = script(tmp_path, "printf 'MOVE N\\nPROTOCOL 1\\nENDTURN\\n'\n")
    rc = replay.main(["--bin", str(bot), "--io", str(tmp_path / "debug"), "--only", "m__1__AB__ourbot"])
    text = capsys.readouterr().out
    assert rc == 1
    assert "turn 1 (round 6)" in text and "LOG TURN 6 NORMAL first" in text and "MOVE S" in text and "MOVE N" in text
    assert "processes identical 0/1, turns identical 0/2" in text


def test_debug_flag_follows_corpus_and_timeout_is_a_difference(tmp_path, capsys):
    make_corpus(tmp_path, "debug", out="D\nENDTURN\n")
    make_corpus(tmp_path, "nodebug", out="N\nENDTURN\n")
    bot = script(tmp_path, "if [ -e debug.flag ]; then echo D; else echo N; fi\necho ENDTURN\n")
    assert replay.main(["--bin", str(bot), "--io", str(tmp_path), "--only", "m__1__AB__ourbot"]) == 0
    slow = script(tmp_path, "sleep 5\n")
    out, note = replay.run_bin(slow, tmp_path / "debug/m__1__AB__ourbot/11.in", False, timeout=0.3)
    assert "timeout" in note


def test_split_child_count_and_assertion(tmp_path, capsys):
    for i in range(50):
        g = tmp_path / "debug" / f"g{i}"
        g.mkdir(parents=True)
        (g / "5.in").write_text(IN)
        (g / "5.out").write_text("ENDTURN\n")
        (g / "procs.tsv").write_text("5 3 6\n")
    bot = script(tmp_path, "echo ENDTURN\n")
    assert replay.main(["--bin", str(bot), "--io", str(tmp_path)]) == 0
    assert "split-child first turns (first round > 0): 50" in capsys.readouterr().out


def test_tee_main_records_stdin_and_stdout_and_procs(tmp_path):
    prog = (
        "import sys\n"
        "sys.path.insert(0, %r)\n"
        "import io_tee_main\n"
        "io_tee_main.install(%r)\n"
        "r = sys.stdin.readline\n"
        "for _ in range(5): r()\n"
        "print('MOVE S')\nprint('ENDTURN', flush=True)\n"
        "print('partial')\n" % (str(Path(io_tee_main.__file__).parent), str(tmp_path)))
    r = subprocess.run([sys.executable, "-c", prog], input=IN, capture_output=True, text=True)
    assert r.stdout == "MOVE S\nENDTURN\npartial\n"
    pid = (tmp_path / "procs.tsv").read_text().split()[0]
    assert (tmp_path / "procs.tsv").read_text() == f"{pid} 3 6\n"
    assert (tmp_path / f"{pid}.in").read_text() == "ID 3\nTEAM A\nMAP 16 16\nUNIT_LIMIT 64\nROUND 6\n"
    assert (tmp_path / f"{pid}.out").read_text() == "MOVE S\nENDTURN\npartial\n"      # a normal exit flushes the tail too


def test_matrix_sizes_and_keys():
    maps = [("autarky", Path("maps/autarky.map")), ("big_empty", Path("maps/big_empty.map"))]
    g = record_io.build_matrix(maps, [1, 2, 3])
    dbg = [x for x in g if x["corpus"] == "debug"]
    assert len(dbg) == 3 * 3 + 3 * 1                 # autarky: 3 seeds x 3 modes, big_empty: seed 1 x 3 modes
    nod = [x for x in g if x["corpus"] == "nodebug"]
    assert [x["key"] for x in nod] == ["autarky__1__AB__ourbot", "big_empty__1__AB__ourbot"]
    assert {x["key"] for x in dbg} >= {"autarky__2__A__botv7", "autarky__3__B__botv7", "big_empty__1__AB__ourbot"}
    b = next(x for x in dbg if x["key"] == "autarky__1__B__botv7")
    assert (b["a"], b["b"]) == ("lab/opp/botv7", "lab/cppport/pyref_io_debug")


def test_real_matrix_has_152_games():
    maps = [(s, p.relative_to(record_io.ROOT)) for s, p in record_io.rg.select_maps()]
    g = record_io.build_matrix(maps, [1, 2, 3])
    assert len(g) == 152 and len({(x["corpus"], x["key"]) for x in g}) == 152


def test_pristine_pyref_equals_fresh_v22(tmp_path):
    pyref = record_io.ROOT / "lab/cppport/pyref"
    if not pyref.exists():
        pytest.skip("lab/cppport/pyref not unpacked")
    fresh = "lab/cppport/pyref_fresh_check"
    subprocess.run([str(record_io.ROOT / "tools/getbot.sh"), "v22", fresh], cwd=record_io.ROOT, check=True,
                   stdout=subprocess.DEVNULL)
    try:
        # __pycache__ and .unswbc-build are build output (unswbc run stages a Python bot into .unswbc-build,
        # e.g. in test_lockstep's real games), not the bot's code
        r = subprocess.run(["diff", "-r", "-x", "__pycache__", "-x", ".unswbc-build", str(pyref), str(record_io.ROOT / fresh)],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stdout
    finally:
        subprocess.run(["rm", "-rf", str(record_io.ROOT / fresh)])


def test_eof_abort_is_benign_but_other_crash_is_not(tmp_path, capsys):
    make_corpus(tmp_path)
    ok = script(tmp_path, f"cat <<'EOF'\n{OUT}EOF\necho 'what(): unexpected end of controller input' >&2\nexit 134\n")
    assert replay.main(["--bin", str(ok), "--io", str(tmp_path), "--only", "m__1__AB__ourbot"]) == 0
    bad = script(tmp_path, f"cat <<'EOF'\n{OUT}EOF\necho boom >&2\nexit 3\n")
    assert replay.main(["--bin", str(bad), "--io", str(tmp_path), "--only", "m__1__AB__ourbot"]) == 1
    assert "exit status 3: boom" in capsys.readouterr().out
