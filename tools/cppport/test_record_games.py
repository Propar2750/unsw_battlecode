"""record_games.py: map selection, matrix, env, resume and failure handling (Task 9). No engine is run."""
import subprocess
from pathlib import Path

from tools.cppport import record_games as rg


def test_select_maps_official_plus_differing_ladder(tmp_path):
    (tmp_path / "maps").mkdir()
    (tmp_path / "arena" / "ladder").mkdir(parents=True)
    (tmp_path / "maps" / "b.map").write_text("B")
    (tmp_path / "maps" / "a.map").write_text("A")
    (tmp_path / "arena" / "ladder" / "a.map").write_text("A")           # identical bytes: same game, left out
    (tmp_path / "arena" / "ladder" / "z.map").write_text("Z")           # ladder-only
    (tmp_path / "arena" / "ladder" / "b.map").write_text("B2")          # same name, different bytes
    got = [(s, p.relative_to(tmp_path).as_posix()) for s, p in rg.select_maps(tmp_path)]
    assert got == [("a", "maps/a.map"), ("b", "maps/b.map"), ("ladder-b", "arena/ladder/b.map"),
                   ("ladder-z", "arena/ladder/z.map")]


def test_real_repo_maps_are_the_23_official_ones():
    maps = rg.select_maps()
    assert len(maps) == 23 and all(s == p.stem for s, p in maps)


def test_matrix_mirror_once_and_both_colours_vs_v7():
    g = rg.build_matrix([("m", Path("maps/default_small.map"))], [1, 2])
    assert [x["key"] for x in g] == ["m.s1.mirror", "m.s1.v7-a", "m.s1.v7-b", "m.s2.mirror", "m.s2.v7-a", "m.s2.v7-b"]
    mirror, va, vb = g[:3]
    assert (mirror["a"], mirror["b"], mirror["opp"]) == (rg.build_matrix([("m", "x")], [1])[0]["a"],) * 2 + ("ourbot",)
    assert (va["a"].endswith("pyref_trace"), va["b"].endswith("botv7"), va["opp"]) == (True, True, "botv7")
    assert (vb["a"].endswith("botv7"), vb["b"].endswith("pyref_trace")) == (True, True)


def test_env_and_command(tmp_path):
    g = rg.build_matrix([("m", Path("maps/default_small.map"))], [3])[1]
    env = rg.game_env(g, repo=tmp_path, out=tmp_path / "lab", every=10,
                      base={"PYTHONPATH": "x", "FORCE_COLOR": "1", "HOME": "h"})
    assert "PYTHONPATH" not in env and "FORCE_COLOR" not in env and env["HOME"] == "h"
    assert env["CPPPORT_MAP"] == "m" and env["CPPPORT_SEED"] == "3" and env["CPPPORT_OPP"] == "botv7"
    assert env["CPPPORT_EVERY"] == "10" and env["CPPPORT_RAW"] == str(tmp_path / "lab" / "gameraw" / "m.s3.v7-a")
    cmd = rg.game_cmd(g)
    assert "--sandbox" not in cmd and "WALL_LIMIT_S" in cmd[2] and cmd[3] == "run" and "3" == cmd[-1]


def fake_runner(log_text, rc=0):
    calls = []

    def run(cmd, cwd, env, stdout, stderr, start_new_session):
        calls.append(env["CPPPORT_RAW"])
        stdout.write(log_text)
        stdout.flush()
        Path(env["CPPPORT_RAW"], "5-1").mkdir()
        return subprocess.CompletedProcess(cmd, rc)
    run.calls = calls
    return run


def test_play_marks_complete_and_resume_skips(tmp_path):
    g = rg.build_matrix([("m", Path("maps/default_small.map"))], [1])[0]
    r = fake_runner("team A wins after 500 rounds\n")
    rec = rg.play(g, out=tmp_path, repo=tmp_path, runner=r, min_free_gb=0)
    assert rec["result"] == "team A wins after 500 rounds" and (tmp_path / "gameraw" / g["key"] / "COMPLETE").exists()
    assert rg.play(g, out=tmp_path, repo=tmp_path, runner=r, min_free_gb=0) is None
    assert len(r.calls) == 1


def test_failed_game_is_wiped_and_replayed(tmp_path):
    g = rg.build_matrix([("m", Path("maps/default_small.map"))], [1])[0]
    bad = fake_runner("crash\n", rc=1)
    assert rg.play(g, out=tmp_path, repo=tmp_path, runner=bad, min_free_gb=0) is None
    assert not rg.is_complete(tmp_path / "gameraw", g["key"])
    stale = tmp_path / "gameraw" / g["key"] / "old"
    stale.mkdir(parents=True, exist_ok=True)
    good = fake_runner("draw after 500 rounds\n")
    assert rg.play(g, out=tmp_path, repo=tmp_path, runner=good, min_free_gb=0)["result"].startswith("draw")
    assert not stale.exists()                                        # an interrupted game's folder is wiped first


def test_jobs_are_clamped_to_two():
    assert rg.MAX_JOBS == 2


def test_runner_forwards_cppport_env_and_lifts_wall_limit():
    assert "KEEP_ENV" in rg.RUNNER and "CPPPORT_" in rg.RUNNER and "3600" in rg.RUNNER


def test_dragon_crash_in_log_is_a_failed_game(tmp_path):
    g = rg.build_matrix([("m", Path("maps/default_small.map"))], [1])[0]
    r = fake_runner("round 0: bot 0 (team A) exited with code 1\ndraw after 1 rounds (both teams eliminated)\n")
    assert rg.play(g, out=tmp_path, repo=tmp_path, runner=r, min_free_gb=0) is None
    assert not rg.is_complete(tmp_path / "gameraw", g["key"])


def test_stride_scales_with_map_area(tmp_path):
    def stride(w, h):
        f = tmp_path / f"{w}x{h}.map"
        f.write_text(f"MAP {w} {h}\nSYMMETRY xy\n")
        return rg.stride_for(f)
    assert [stride(11, 11), stride(16, 16), stride(32, 16), stride(32, 32)] == [2, 2, 2, 4]
    assert [stride(48, 24), stride(60, 40), stride(64, 64)] == [5, 9, 16]
    assert game_env_has(tmp_path)


def game_env_has(tmp_path):
    f = tmp_path / "64x64.map"
    g = rg.build_matrix([("big", f)], [1])[0]
    env = rg.game_env(g, repo=tmp_path, out=tmp_path, base={})
    return (env["CPPPORT_STRIDE"], env["CPPPORT_PROC_CAP"], env["CPPPORT_UNIT_CAP"]) == ("16", "9", "9")


def test_proc_cap_shrinks_with_the_stride():
    assert [rg.proc_cap_for(s) for s in (2, 4, 9, 16, 100)] == [75, 37, 16, 9, 5]
    assert [rg.unit_cap_for(s) for s in (2, 4, 9, 16, 100)] == [20, 20, 16, 9, 5]


def test_adopt_finished_marks_only_clean_unmarked_games(tmp_path):
    (tmp_path / "gamelogs").mkdir()
    for k, text in (("ok", "team A wins after 5 rounds\n"), ("crash", "bot 0 exited with code 1\ndraw after 1 rounds\n"),
                    ("running", "round 3\n")):
        (tmp_path / "gameraw" / k).mkdir(parents=True)
        (tmp_path / "gamelogs" / f"{k}.log").write_text(text)
    assert rg.adopt_finished(tmp_path) == ["ok"] and rg.is_complete(tmp_path / "gameraw", "ok")
