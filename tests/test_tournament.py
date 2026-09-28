"""Engine-free tests for the tournament harness (arena/tournament.py)."""
from arena.tournament import (
    build_command, build_schedule, display_names, parse_result, render_markdown, summarize,
)


# ---------------------------------------------------------------- parse_result

def test_parse_team_a_wins_by_elimination():
    text = (
        "loaded python vs python\n"
        "running round 0\nrunning round 1\n"
        "round 68: bot 0 (team A) died: hit itself\n"
        "team A wins after 69 rounds (by elimination) (0.1s)\n"
        "skipped writing replay\n"
    )
    r = parse_result(text)
    assert r["winner"] == "A"
    assert r["rounds"] == 69
    assert r["reason"] == "by elimination"
    assert r["elapsed"] == 0.1
    assert r["deaths"] == [{"round": 68, "bot": 0, "team": "A", "reason": "hit itself"}]


def test_parse_team_b_wins_after_500_rounds():
    r = parse_result("team B wins after 500 rounds (longest living dragon) (2.3s)\n")
    assert r["winner"] == "B"
    assert r["rounds"] == 500
    assert r["reason"] == "longest living dragon"
    assert r["elapsed"] == 2.3
    assert r["deaths"] == []


def test_parse_draw_with_two_deaths():
    text = (
        "round 18: bot 0 (team A) died: lost a head-to-head\n"
        "round 18: bot 1 (team B) died: lost a head-to-head\n"
        "draw after 19 rounds (both teams eliminated) (0.0s)\n"
    )
    r = parse_result(text)
    assert r["winner"] == "draw"
    assert r["rounds"] == 19
    assert r["reason"] == "both teams eliminated"
    assert [d["team"] for d in r["deaths"]] == ["A", "B"]
    assert [d["bot"] for d in r["deaths"]] == [0, 1]
    assert all(d["reason"] == "lost a head-to-head" for d in r["deaths"])


def test_parse_sandbox_verbose_points_and_events():
    text = (
        "loaded python vs python in the judge's sandbox\n"
        "round 0: bot 0 (team A) exceeded CPU limit\n"
        "round 0: bot 0 (team A) died: no valid action\n"
        "round 0: bot 1 (team B) stdout:\n"
        "LOG Moving in S\n"
        "MOVE S\n"
        "\n"
        "round 0: bot 1 (team B) points 17143846 memory 21561344\n"
        "round 1: bot 1 (team B) points 100 memory 21561344\n"
        "team B wins after 1 rounds (by elimination) (0.9s)\n"
    )
    r = parse_result(text)
    assert r["winner"] == "B" and r["rounds"] == 1
    assert r["points"] == {"A": [], "B": [17143846, 100]}
    assert r["deaths"] == [{"round": 0, "bot": 0, "team": "A", "reason": "no valid action"}]
    assert r["events"] == [{"round": 0, "bot": 0, "team": "A", "text": "exceeded CPU limit"}]


def test_parse_garbage_gives_no_winner():
    r = parse_result("Traceback (most recent call last):\n  boom\nround: nonsense\n")
    assert r["winner"] is None
    assert r["rounds"] is None
    assert r["deaths"] == [] and r["events"] == []
    assert parse_result("")["winner"] is None


# ---------------------------------------------------------------- build_schedule

def test_schedule_both_colours_and_pair_count():
    bots = ["x", "y", "z"]
    maps = ["m1", "m2"]
    sched = build_schedule(bots, maps, repeats=2)
    # 3 unordered pairs x 2 colours x 2 maps x 2 repeats
    assert len(sched) == 3 * 2 * 2 * 2
    orders = {(m["botA"], m["botB"]) for m in sched}
    assert orders == {("x", "y"), ("y", "x"), ("x", "z"), ("z", "x"), ("y", "z"), ("z", "y")}
    assert {m["map"] for m in sched} == {"m1", "m2"}
    assert {m["repeat"] for m in sched} == {1, 2}
    assert [m["index"] for m in sched] == list(range(len(sched)))
    assert all(m["botA"] != m["botB"] for m in sched)


def test_schedule_single_bot_plays_itself_once_per_map():
    sched = build_schedule(["solo"], ["m1", "m2"], repeats=1)
    assert len(sched) == 2
    assert all(m["botA"] == m["botB"] == "solo" for m in sched)


def test_display_names_are_folder_basenames():
    assert display_names(["claudebot1", "arena/refbots/greedy", "arena/refbots/hunter/"]) == [
        "claudebot1", "greedy", "hunter"]


def test_display_names_keep_full_paths_when_basenames_clash():
    assert display_names(["mybot", "old/mybot", "arena/refbots/swarm"]) == [
        "mybot", "old/mybot", "swarm"]


def test_schedule_with_paths_passes_directories_to_unswbc():
    paths = {"greedy": "arena/refbots/greedy", "mybot": "mybot"}
    sched = build_schedule(["greedy", "mybot"], ["m1"], paths=paths)
    assert [(m["botA"], m["pathA"], m["botB"], m["pathB"]) for m in sched] == [
        ("greedy", "arena/refbots/greedy", "mybot", "mybot"),
        ("mybot", "mybot", "greedy", "arena/refbots/greedy"),
    ]
    cmd = build_command(sched[0], sandbox=False, replay_path=None)
    assert cmd[-3:] == ["arena/refbots/greedy", "mybot", "--no-replay"]


def test_schedule_without_paths_uses_names_as_directories():
    sched = build_schedule(["x", "y"], ["m1"])
    assert all("pathA" not in m and "pathB" not in m for m in sched)
    assert build_command(sched[0], sandbox=False, replay_path=None)[-3:] == ["x", "y", "--no-replay"]


# ---------------------------------------------------------------- summarize / render

def _rec(idx, map_name, a, b, winner, rounds=100, reason="by elimination", deaths=(), error=None, points=None):
    winner_bot = None if winner in (None, "draw") else {"A": a, "B": b}[winner]
    return {
        "index": idx, "map": map_name, "botA": a, "botB": b, "repeat": 1,
        "winner": winner, "winner_bot": winner_bot, "rounds": rounds, "reason": reason,
        "deaths": [dict(d, bot_name={"A": a, "B": b}[d["team"]]) for d in deaths],
        "events": [], "points": points or {}, "error": error, "duration": 1.0, "elapsed": 0.5,
    }


def test_summarize_and_render_events():
    rec = _rec(0, "arena", "cb", "mb", "B")
    rec["events"] = [{"round": 0, "bot": 0, "team": "A", "text": "exceeded CPU limit", "bot_name": "cb"}]
    s = summarize([rec])
    assert s["events"] == {"cb": {"exceeded CPU limit": 1}, "mb": {}}
    md = render_markdown(s, {"timestamp": "x"})
    assert "## Other notices" in md and "| cb | 1 |" in md
    assert "## Other notices" not in render_markdown(summarize(_records()), {"timestamp": "x"})


def _records():
    return [
        _rec(0, "arena", "cb", "mb", "A", deaths=[{"round": 5, "bot": 1, "team": "B", "reason": "hit wall"}]),
        _rec(1, "arena", "mb", "cb", "B", deaths=[{"round": 9, "bot": 0, "team": "A", "reason": "hit itself"}]),
        _rec(2, "big", "cb", "mb", "draw", reason="both teams eliminated",
             deaths=[{"round": 3, "bot": 0, "team": "A", "reason": "lost a head-to-head"},
                     {"round": 3, "bot": 1, "team": "B", "reason": "lost a head-to-head"}]),
        _rec(3, "big", "mb", "cb", "A", deaths=[{"round": 7, "bot": 1, "team": "B", "reason": "no valid action"}]),
        _rec(4, "big", "cb", "mb", None, error="timeout after 600s"),
    ]


def test_summarize_leaderboard_and_head_to_head():
    s = summarize(_records())
    assert s["ranking"] == ["cb", "mb"]
    cb, mb = s["leaderboard"]["cb"], s["leaderboard"]["mb"]
    assert (cb["played"], cb["wins"], cb["draws"], cb["losses"], cb["points"]) == (4, 2, 1, 1, 2.5)
    assert (mb["played"], mb["wins"], mb["draws"], mb["losses"], mb["points"]) == (4, 1, 1, 2, 1.5)
    assert cb["win_rate"] == 0.5
    assert s["head_to_head"]["cb"]["mb"]["points"] == 2.5
    assert s["head_to_head"]["mb"]["cb"]["wins"] == 1
    assert s["by_colour"]["cb"]["A"]["points"] == 1.5  # win + draw as A
    assert s["by_colour"]["cb"]["B"]["points"] == 1.0
    assert s["matches"] == 5
    assert len(s["errors"]) == 1 and s["errors"][0]["error"] == "timeout after 600s"


def test_summarize_per_map_and_deaths():
    s = summarize(_records())
    assert s["per_map"]["arena"]["cb"] == {"points": 2.0, "played": 2}
    assert s["per_map"]["big"]["mb"] == {"points": 1.5, "played": 2}
    assert s["deaths"]["cb"] == {"lost a head-to-head": 1, "no valid action": 1}
    assert s["deaths"]["mb"] == {"hit wall": 1, "hit itself": 1, "lost a head-to-head": 1}
    assert s["sandbox"] == {}


def test_summarize_sandbox_points():
    recs = [
        _rec(0, "arena", "cb", "mb", "A", points={"cb": {"max": 10, "mean": 5.0, "turns": 2},
                                                  "mb": {"max": 7, "mean": 7.0, "turns": 1}}),
        _rec(1, "arena", "mb", "cb", "B", points={"cb": {"max": 20, "mean": 10.0, "turns": 2}}),
    ]
    s = summarize(recs)
    assert s["sandbox"]["cb"] == {"max": 20, "mean": 7.5, "turns": 4}
    assert s["sandbox"]["mb"] == {"max": 7, "mean": 7.0, "turns": 1}


def test_summarize_self_play_counts_both_sides():
    s = summarize([_rec(0, "arena", "solo", "solo", "A"), _rec(1, "arena", "solo", "solo", "draw")])
    lb = s["leaderboard"]["solo"]
    assert (lb["played"], lb["wins"], lb["draws"], lb["losses"], lb["points"]) == (4, 1, 2, 1, 2.0)
    assert s["head_to_head"] == {"solo": {}}


def test_render_markdown_contains_all_tables():
    s = summarize(_records())
    md = render_markdown(s, {"timestamp": "20260101-000000", "tag": "t", "repeats": 1, "sandbox": False})
    for heading in ("## Leaderboard", "## Head to head", "## Per map", "## Deaths by reason", "## Errors"):
        assert heading in md
    assert "| 1 | cb | 4 | 2 | 1 | 1 | 2.5 | 50.0% | 15–85% |" in md
    assert "| arena | 2/2 | 0/2 |" in md
    assert "hit wall" in md and "no valid action" in md
    assert "timeout after 600s" in md
    assert "## Sandbox CPU points" not in md


def test_render_markdown_sandbox_section():
    recs = [_rec(0, "arena", "cb", "mb", "A", points={"cb": {"max": 10, "mean": 5.0, "turns": 2}})]
    md = render_markdown(summarize(recs), {"timestamp": "x", "sandbox": True})
    assert "## Sandbox CPU points" in md
    assert "max CPU pts/turn" in md


# ---------------------------------------------------------------- dragon counts

def test_parse_counts_distinct_dragons_per_team_from_verbose_lines():
    text = (
        "round 0: bot 0 (team A) stdout:\n"
        "MOVE S\n"
        "round 0: bot 1 (team B) stdout:\n"
        "round 1: bot 0 (team A) stdout:\n"
        "round 1: bot 2 (team A) stdout:\n"          # a split child
        "round 1: bot 2 (team A) died: hit itself\n"
        "round 2: bot 3 (team B) died: hit another dragon\n"   # died before any output line
        "team A wins after 3 rounds (by elimination) (0.1s)\n"
    )
    assert parse_result(text)["dragons"] == {"A": 2, "B": 2}
    assert parse_result("")["dragons"] == {"A": 0, "B": 0}


def test_build_command_is_always_verbose():
    sched = build_schedule(["x", "y"], ["m1"])
    assert "-v" in build_command(sched[0], sandbox=False, replay_path=None)
    cmd = build_command(sched[0], sandbox=True, replay_path=None)
    assert cmd.count("-v") == 1 and "--sandbox" in cmd


def test_summarize_and_render_dragons_and_self_hits_per_dragon():
    recs = _records()
    recs[0]["dragons"] = {"cb": 3, "mb": 1}
    recs[1]["dragons"] = {"mb": 4, "cb": 5}
    s = summarize(recs)
    assert s["dragons"] == {"cb": 8, "mb": 5}
    md = render_markdown(s, {"timestamp": "x"})
    assert "## Dragons" in md
    assert "| mb | 5 | 1 | 0.200 |" in md and "| cb | 8 | 0 | 0.000 |" in md
    assert "## Dragons" not in render_markdown(summarize(_records()), {"timestamp": "x"})


def test_self_play_dragons_keep_both_sides():
    from arena.tournament import _fill_from_parsed
    rec = {"botA": "solo", "botB": "solo", "returncode": 0}
    parsed = parse_result("round 0: bot 0 (team A) stdout:\nround 0: bot 1 (team B) stdout:\n"
                          "round 0: bot 2 (team B) stdout:\ndraw after 1 rounds (x) (0.0s)\n")
    _fill_from_parsed(rec, parsed, "")
    assert rec["dragons"] == {"solo (A)": 1, "solo (B)": 2}
    assert summarize([dict(_rec(0, "m", "solo", "solo", "draw"), dragons=rec["dragons"])])["dragons"] == {"solo": 3}


# ---------------------------------------------------------------- --mapdir and bot output events

def test_mapdir_defaults_to_maps_and_goes_into_the_command(tmp_path):
    from arena.tournament import MAPS_DIR, parse_args, resolve_mapdir
    assert parse_args(["x"]).mapdir is None
    assert resolve_mapdir(None) == MAPS_DIR
    sched = build_schedule(["x", "y"], ["m1"])
    assert build_command(sched[0], sandbox=False, replay_path=None)[-4] == str(MAPS_DIR / "m1.map")
    sched[0]["mapdir"] = str(tmp_path)
    assert build_command(sched[0], sandbox=False, replay_path=None)[-4] == str(tmp_path / "m1.map")


def test_resolve_maps_reads_the_given_folder(tmp_path):
    import pytest
    from arena.tournament import resolve_mapdir, resolve_maps
    (tmp_path / "b.map").write_text("MAP 10 10\n")
    (tmp_path / "a.map").write_text("MAP 10 10\n")
    (tmp_path / "notes.txt").write_text("x")
    assert resolve_mapdir(str(tmp_path)) == tmp_path.resolve()
    assert resolve_maps("all", tmp_path) == ["a", "b"]
    assert resolve_maps("b.map,a", tmp_path) == ["b", "a"]
    with pytest.raises(SystemExit):
        resolve_maps("arena", tmp_path)          # a maps/ name, not in this folder
    with pytest.raises(SystemExit):
        resolve_mapdir(str(tmp_path / "missing"))
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(SystemExit):
        resolve_maps("all", empty)


def test_resolve_maps_default_is_unchanged():
    from arena.tournament import available_maps, resolve_maps
    assert resolve_maps("all") == available_maps()
    assert "arena" in resolve_maps("all")


def test_parse_bot_stderr_and_log_error_become_events():
    text = (
        "round 3: bot 2 (team A) stdout:\n"
        "LOG ERROR KeyError 17\n"
        "MOVE N\n"
        "\n"
        "round 4: bot 1 (team B) stderr:\n"
        "Traceback (most recent call last):\n"
        "  File \"main.py\", line 1\n"
        "ZeroDivisionError: division by zero\n"
        "\n"
        "round 4: bot 1 (team B) stdout:\n"
        "MOVE S\n"
        "\n"
        "round 5: bot 1 (team B) died: no valid action\n"
        "team A wins after 6 rounds (by elimination) (0.1s)\n"
    )
    r = parse_result(text)
    assert r["winner"] == "A"
    assert r["deaths"] == [{"round": 5, "bot": 1, "team": "B", "reason": "no valid action"}]
    assert [(e["round"], e["bot"], e["team"], e["text"]) for e in r["events"]] == [
        (3, 2, "A", "LOG ERROR KeyError"), (4, 1, "B", "stderr output")]
    assert r["events"][1]["detail"].startswith("Traceback")


# ---------------------------------------------------------------- match environment

def test_match_env_strips_colour_forcing_and_pythonpath(monkeypatch):
    from arena.tournament import match_env
    monkeypatch.setenv("FORCE_COLOR", "3")
    monkeypatch.setenv("CLICOLOR_FORCE", "1")
    monkeypatch.setenv("PYTHONPATH", "/opt/ros")
    monkeypatch.setenv("SOMETHING_ELSE", "kept")
    env = match_env()
    assert "FORCE_COLOR" not in env and "CLICOLOR_FORCE" not in env and "PYTHONPATH" not in env
    assert env["SOMETHING_ELSE"] == "kept"
    assert env["UNSWBC_PYTHON"]


# ---------------------------------------------------------------- Wilson interval

def test_wilson_interval_known_values():
    from arena.tournament import wilson_interval
    lo, hi = wilson_interval(19, 36)
    assert round(lo, 3) == 0.370 and round(hi, 3) == 0.680
    lo, hi = wilson_interval(2, 4)
    assert round(lo, 3) == 0.150 and round(hi, 3) == 0.850
    assert wilson_interval(0, 0) == (0.0, 1.0)
    lo, hi = wilson_interval(0, 10)
    assert lo == 0.0 and 0.0 < hi < 0.35
    lo, hi = wilson_interval(10, 10)
    assert hi == 1.0 and 0.65 < lo < 1.0


def test_summarize_adds_win_rate_ci_and_render_shows_it():
    s = summarize(_records())
    assert s["leaderboard"]["cb"]["win_rate_ci"] == [0.15, 0.85]
    assert summarize([_rec(0, "m", "x", "y", None, error="boom")])["leaderboard"]["x"]["win_rate_ci"] == [0.0, 1.0]
    from arena.tournament import render_leaderboard
    table = render_leaderboard(s)
    assert "| win rate | 95% CI | pts as A |" in table
    assert "| 50.0% | 15–85% |" in table


# ---------------------------------------------------------------- incremental results and Ctrl-C

import json as _json  # noqa: E402
import sys as _sys  # noqa: E402

import pytest  # noqa: E402

import arena.tournament as T  # noqa: E402


def test_write_outputs_is_atomic_and_meta_comes_first(tmp_path, monkeypatch):
    monkeypatch.setattr(T, "RESULTS_DIR", tmp_path)
    recs = _records()
    meta = {"timestamp": "20260101-000000", "tag": "t", "status": "running", "done": 5, "total": 9}
    json_path, md_path = T.write_outputs(recs, summarize(recs), meta)
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "20260101-000000-t.json", "20260101-000000-t.md", "latest.json", "latest.md"]
    text = json_path.read_text()
    assert text.startswith('{\n  "meta": {')
    data = _json.loads(text)
    assert list(data) == ["meta", "summary", "records"]
    assert (tmp_path / "latest.json").read_text() == text
    assert "- status: running (5/9)" in md_path.read_text()


def test_write_atomic_removes_its_temp_file_on_failure(tmp_path):
    class Boom:
        def __str__(self):
            raise RuntimeError
    with pytest.raises(TypeError):
        T._write_atomic(tmp_path / "x.json", Boom())
    assert list(tmp_path.iterdir()) == []


def test_eta_seconds():
    assert T.eta_seconds(0, 10, 5.0) is None
    assert T.eta_seconds(10, 10, 50.0) == 0.0
    assert T.eta_seconds(4, 10, 20.0) == 30.0


def test_summarize_partial_and_empty_record_lists():
    s = summarize(_records()[:2])
    assert s["matches"] == 2 and s["leaderboard"]["cb"]["wins"] == 2
    empty = summarize([])
    assert empty["ranking"] == [] and empty["matches"] == 0
    md = render_markdown(empty, {"timestamp": "x", "status": "running", "done": 0, "total": 4})
    assert "status: running (0/4)" in md


def _fake_record(match, winner="A"):
    return dict(match, winner=winner, winner_bot=match["botA"], rounds=10, reason="by elimination",
                deaths=[], events=[], points={}, dragons={}, lengths={}, error=None, duration=0.0,
                elapsed=0.0, started=T._now_iso(), finished=T._now_iso())


@pytest.fixture
def fake_arena(tmp_path, monkeypatch):
    monkeypatch.setattr(T, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(T, "WRITE_GAP_FACTOR", 0.0)
    yield tmp_path
    T._STOP.clear()  # an interrupted run leaves it set


_ARGS = ["arena/refbots/greedy", "arena/refbots/hunter", "--maps", "arena", "--repeats", "2", "--jobs", "1"]


def test_main_writes_running_then_done(fake_arena, monkeypatch, capsys):
    seen = []

    def fake_run_match(match, **kw):
        meta = _json.loads((fake_arena / "latest.json").read_text())["meta"]
        seen.append(meta)
        return _fake_record(match)

    monkeypatch.setattr(T, "run_match", fake_run_match)
    assert T.main(_ARGS) == 0
    assert len(seen) == 4
    for i, meta in enumerate(seen):
        assert meta["status"] == "running" and meta["total"] == 4
        assert i in [r["index"] for r in meta["running"]]
        assert meta["done"] <= i
    data = _json.loads((fake_arena / "latest.json").read_text())
    meta = data["meta"]
    assert (meta["status"], meta["done"], meta["running"], meta["eta_seconds"]) == ("done", 4, [], None)
    assert len(data["records"]) == 4 and data["summary"]["matches"] == 4
    assert "win_rate_ci" in data["summary"]["leaderboard"]["greedy"]
    assert "[4/4]" in capsys.readouterr().out


def test_main_ctrl_c_keeps_completed_matches_and_exits_130(fake_arena, monkeypatch, capsys):
    calls = []

    def fake_run_match(match, **kw):
        calls.append(match["index"])
        if match["index"] == 2:
            raise KeyboardInterrupt
        return _fake_record(match)

    monkeypatch.setattr(T, "run_match", fake_run_match)
    assert T.main(_ARGS) == 130
    data = _json.loads((fake_arena / "latest.json").read_text())
    assert data["meta"]["status"] == "interrupted"
    assert data["meta"]["done"] == 2 and data["meta"]["running"] == []
    assert [r["index"] for r in data["records"]] == [0, 1]
    assert "2/4 matches finished" in capsys.readouterr().out
    assert not [p for p in fake_arena.iterdir() if p.name.endswith(".tmp")]


def test_run_match_timeout_kills_the_process_group_and_records_finished(monkeypatch):
    # a stand-in for unswbc: a shell that leaves a grandchild sleeping in its group
    monkeypatch.setattr(T, "build_command", lambda m, **kw: ["sh", "-c", "sleep 30 & echo started; wait"])
    match = {"index": 0, "map": "m", "botA": "x", "botB": "y", "repeat": 1}
    rec = T._run_match(match, dict(match), sandbox=False, replay_path=None, timeout=0.5, env=None)
    assert rec["error"] == "timeout after 0s"
    assert "started" in rec["output_tail"]
    assert rec["finished"] and rec["duration"] < 10
    assert not T._LIVE_PROCS


def test_run_match_parses_output_and_records_finished(monkeypatch):
    line = "team B wins after 7 rounds (by elimination) (0.1s)"
    monkeypatch.setattr(T, "build_command", lambda m, **kw: [_sys.executable, "-c", f"print({line!r})"])
    match = {"index": 0, "map": "m", "botA": "x", "botB": "y", "repeat": 1}
    rec = T._run_match(match, dict(match), sandbox=False, replay_path=None, timeout=30, env=None)
    assert (rec["error"], rec["winner_bot"], rec["rounds"]) == (None, "y", 7)
    assert rec["finished"] >= rec["started"]


def test_stop_matches_kills_live_groups_and_blocks_new_launches():
    proc = T._launch(["sh", "-c", "trap '' TERM; sleep 30 & wait"], None)
    try:
        assert proc in T._LIVE_PROCS
        assert T.stop_matches(grace=0.3) == 1
        proc.communicate(timeout=5)
        assert proc.returncode is not None
        assert T._launch(["true"], None) is None
    finally:
        T._STOP.clear()
        with T._PROCS_LOCK:
            T._LIVE_PROCS.discard(proc)
        if proc.poll() is None:
            proc.kill()


# ---------------------------------------------------------------- terminal progress

def test_format_duration():
    assert T.format_duration(42) == "42s"
    assert T.format_duration(252) == "4m12s"
    assert T.format_duration(3780) == "1h03m"
    assert T.format_duration(0) == "0s"
    assert T.format_duration(None) == "?"


def test_format_tally():
    assert T.format_tally(["a", "b"], {"a": 12, "b": 11}, {}) == "a 12–11 b"
    assert T.format_tally(["a", "b"], {}, {}) == "a 0–0 b"
    assert T.format_tally(["a", "b", "c"], {"b": 12}, {"a": 3.5, "b": 12.0, "c": 1}) == "leader: b 12pts"
    assert T.format_tally(["a", "b", "c"], {}, {}) is None
    assert T.format_tally(["solo"], {"solo": 3}, {"solo": 4.0}) is None


def test_format_status_and_truncation():
    line = T.format_status(23, 36, 252, 150, "frontier_new 12–11 explorer_old", 0, 200)
    assert line == "[██████░░░░] 23/36 64% · 4m12s, ETA 2m30s · frontier_new 12–11 explorer_old · 0 errors"
    assert T.format_status(0, 4, 3, None, None, 1, 200) == "[░░░░░░░░░░] 0/4 0% · 3s, ETA ? · 1 error"
    short = T.format_status(23, 36, 252, 150, "frontier_new 12–11 explorer_old", 0, 30)
    assert len(short) == 30 and short.endswith("…")


class _Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_progress_without_a_tty_appends_eta_and_writes_no_escapes():
    import io
    out, clock = io.StringIO(), _Clock()
    p = T.Progress(4, ["x", "y"], stream=out, clock=clock)
    assert p.tty is False
    p.start()
    clock.t = 10.0
    rec = _fake_record({"index": 0, "map": "m", "botA": "x", "botB": "y", "repeat": 1})
    p.record(rec)
    p.line("[1/4] m: x (A) vs y (B) -> x wins")
    p.record(dict(rec, error="timeout after 600s", winner=None))
    p.line("[2/4] m: boom")
    p.redraw()
    p.close()
    assert out.getvalue() == ("[1/4] m: x (A) vs y (B) -> x wins · ETA 30s\n"
                              "[2/4] m: boom · ETA 10s\n")
    assert (p.wins, p.errors) == ({"x": 1}, 1)
    assert "x 1–0 y" in p.status(200)


def test_progress_on_a_tty_keeps_the_status_line_at_the_bottom():
    import io
    out, clock = io.StringIO(), _Clock()
    p = T.Progress(2, ["x", "y"], stream=out, tty=True, clock=clock)
    p.record(_fake_record({"index": 0, "map": "m", "botA": "x", "botB": "y", "repeat": 1}))
    p.line("[1/2] first")
    p.close()
    text = out.getvalue()
    assert text.startswith("\r\x1b[K[1/2] first\n[█████░░░░░] 1/2 50%")
    assert text.endswith("\r\x1b[K")


# ---------------------------------------------------------------- --serve / --host

def test_serve_and_host_arguments():
    assert (T.parse_args(["x"]).serve, T.parse_args(["x"]).host) == (None, "127.0.0.1")
    assert T.parse_args(["x", "--serve"]).serve == T.DEFAULT_LIVE_PORT == 8765
    assert T.parse_args(["x", "--serve", "9000", "--host", "0.0.0.0"]).serve == 9000
    assert T.parse_args(["x", "--serve", "--host", "0.0.0.0"]).host == "0.0.0.0"


def test_live_url_shows_loopback_for_wildcard_hosts():
    assert T.live_url("127.0.0.1", 8765, "20260101-000000-t") == "http://127.0.0.1:8765/#20260101-000000-t"
    assert T.live_url("0.0.0.0", 9000, "s") == "http://127.0.0.1:9000/#s"
    assert T.live_url("myhost", 1, "s") == "http://myhost:1/#s"


class _FakeServer:
    def __init__(self, port):
        self.server_address = ("127.0.0.1", port)
        self.closed = False

    def shutdown(self):
        pass

    def server_close(self):
        self.closed = True


def _fake_live(monkeypatch, start_server):
    import types
    mod = types.ModuleType("live")
    mod.DEFAULT_PORT = 8765
    mod.start_server = start_server
    monkeypatch.setitem(_sys.modules, "live", mod)
    monkeypatch.setitem(_sys.modules, "arena.live", mod)
    import arena
    monkeypatch.setattr(arena, "live", mod, raising=False)
    return mod


def test_main_serve_starts_the_server_after_the_first_write_and_waits_at_the_end(fake_arena, monkeypatch, capsys):
    calls, servers, waited = [], [], []

    def start_server(results_dir, host, port):
        calls.append((results_dir, host, port, (results_dir / "latest.json").exists()))
        servers.append(_FakeServer(4321))
        return servers[-1]

    _fake_live(monkeypatch, start_server)
    monkeypatch.setattr(T, "run_match", lambda m, **kw: _fake_record(m))
    monkeypatch.setattr(T, "_wait_for_ctrl_c", lambda: waited.append(True))
    assert T.main(_ARGS + ["--serve", "--host", "0.0.0.0"]) == 0
    assert calls == [(fake_arena, "0.0.0.0", 8765, True)]
    out = capsys.readouterr().out
    stem = _json.loads((fake_arena / "latest.json").read_text())["meta"]["timestamp"]
    assert f"live results: http://127.0.0.1:4321/#{stem}" in out and "reachable from the network" in out
    assert f"done; still serving at http://127.0.0.1:4321/#{stem} — Ctrl-C to exit" in out
    assert waited == [True] and servers[0].closed


def test_main_serve_port_busy_warns_and_runs_the_tournament(fake_arena, monkeypatch, capsys):
    def start_server(results_dir, host, port):
        raise OSError("Address already in use")

    _fake_live(monkeypatch, start_server)
    monkeypatch.setattr(T, "run_match", lambda m, **kw: _fake_record(m))
    monkeypatch.setattr(T, "_wait_for_ctrl_c", lambda: pytest.fail("must not wait without a server"))
    assert T.main(_ARGS + ["--serve", "9999"]) == 0
    out = capsys.readouterr().out
    assert "warning: cannot serve live results on 127.0.0.1:9999" in out and "[4/4]" in out
    assert _json.loads((fake_arena / "latest.json").read_text())["meta"]["status"] == "done"


def test_default_live_port_matches_live_module():
    live = pytest.importorskip("arena.live")
    assert live.DEFAULT_PORT == T.DEFAULT_LIVE_PORT
