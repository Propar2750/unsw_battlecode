"""Tests for the live results server (arena/live.py), against a temporary results dir."""
import json
import urllib.error
import urllib.request

import pytest

from arena.live import GAME_KEYS, read_head_meta, start_server

OLD_STEM = "20260101-120000-old"
RUN_STEM = "20260102-090000-live"
BIG_STEM = "20260101-080000-big"


def _record(i, **extra):
    rec = {"index": i, "map": "arena", "botA": "a", "botB": "b", "repeat": 1, "winner": "A",
           "winner_bot": "a", "rounds": 50, "reason": "by elimination", "duration": 1.5,
           "deaths": [{"round": 3, "bot": 0, "team": "B", "reason": "hit a wall"}], "error": None,
           "lengths": {"A": {"longest": 5, "total": 5, "alive": 1, "peak": 6}},
           "started": "2026-01-02T09:00:00"}
    rec.update(extra)
    return rec


def _write(path, meta, summary, records):
    path.write_text(json.dumps({"meta": meta, "summary": summary, "records": records}, indent=2))


def _running(done):
    meta = {"timestamp": "20260102-090000", "tag": "live", "bots": ["a", "b"], "maps": ["arena"],
            "status": "running", "done": done, "total": 4, "updated": f"2026-01-02T09:00:0{done}",
            "running": [{"index": done, "map": "arena", "botA": "a", "botB": "b", "repeat": 1,
                         "started": "2026-01-02T09:00:00"}]}
    records = [_record(i, finished="2026-01-02T09:00:01") for i in range(done)]
    return meta, {"matches": done}, records


@pytest.fixture
def results(tmp_path):
    # Old format: no status/done/total; records lack `finished`.
    _write(tmp_path / f"{OLD_STEM}.json",
           {"timestamp": "20260101-120000", "tag": "old", "bots": ["a", "b"], "maps": ["arena"]},
           {"matches": 1, "leaderboard": {}}, [_record(0)])
    meta, summary, records = _running(1)
    _write(tmp_path / f"{RUN_STEM}.json", meta, summary, records)
    # Big file: ~1 MB of records after the meta, so only the head trick keeps listing cheap.
    big = [_record(i, output_tail="x" * 2000) for i in range(500)]
    _write(tmp_path / f"{BIG_STEM}.json",
           {"timestamp": "20260101-080000", "tag": "big", "bots": ["a", "b"], "maps": ["arena"],
            "status": "done", "done": 500, "total": 500},
           {"matches": 500, "games": [{"map": "arena"}] * 500}, big)
    (tmp_path / "latest.json").write_text((tmp_path / f"{OLD_STEM}.json").read_text())
    (tmp_path / "junk.json").write_text("{ not json")
    return tmp_path


@pytest.fixture
def server(results):
    srv = start_server(results, port=0)
    yield srv
    srv.shutdown()
    srv.server_close()


def _url(srv, path):
    host, port = srv.server_address[:2]
    return f"http://{host}:{port}{path}"


def _get(srv, path):
    with urllib.request.urlopen(_url(srv, path), timeout=10) as resp:
        return resp.status, resp.headers, resp.read()


def _get_json(srv, path):
    status, _, body = _get(srv, path)
    return status, json.loads(body)


def _status_of(srv, path):
    try:
        return _get(srv, path)[0]
    except urllib.error.HTTPError as e:
        return e.code


# ---------------------------------------------------------------- /api/runs

def test_runs_newest_first_and_latest_excluded(server):
    status, runs = _get_json(server, "/api/runs")
    assert status == 200
    stems = [r["stem"] for r in runs]
    assert stems == sorted(stems, reverse=True)
    assert "latest" not in stems
    assert set(stems) == {OLD_STEM, RUN_STEM, BIG_STEM, "junk"}


def test_runs_fields_for_new_and_old_files(server):
    runs = {r["stem"]: r for r in _get_json(server, "/api/runs")[1]}
    keys = {"stem", "timestamp", "tag", "status", "done", "total", "bots", "maps", "updated", "size"}
    for r in runs.values():
        assert keys <= set(r)
    live = runs[RUN_STEM]
    assert (live["status"], live["done"], live["total"]) == ("running", 1, 4)
    assert live["timestamp"] == "20260102-090000" and live["tag"] == "live"
    assert live["bots"] == ["a", "b"] and live["maps"] == ["arena"]
    assert live["updated"] == "2026-01-02T09:00:01"
    old = runs[OLD_STEM]
    assert (old["status"], old["done"], old["total"]) == ("done", None, None)
    assert old["size"] > 0
    junk = runs["junk"]
    assert junk["status"] is None and junk["timestamp"] is None


def test_runs_big_file_meta_from_head(server, results):
    assert (results / f"{BIG_STEM}.json").stat().st_size > 1_000_000
    runs = {r["stem"]: r for r in _get_json(server, "/api/runs")[1]}
    assert (runs[BIG_STEM]["status"], runs[BIG_STEM]["done"], runs[BIG_STEM]["total"]) == ("done", 500, 500)


def test_read_head_meta_needs_only_the_head(results):
    path = results / f"{BIG_STEM}.json"
    meta = read_head_meta(path, head_bytes=4096)
    assert meta["tag"] == "big" and meta["total"] == 500
    # A head that ends before "summary" in a larger file cannot be parsed.
    assert read_head_meta(path, head_bytes=50) is None


def test_runs_listing_updates_when_file_changes(server, results):
    assert {r["stem"]: r for r in _get_json(server, "/api/runs")[1]}[RUN_STEM]["done"] == 1
    meta, summary, records = _running(3)
    _write(results / f"{RUN_STEM}.json", meta, summary, records)
    assert {r["stem"]: r for r in _get_json(server, "/api/runs")[1]}[RUN_STEM]["done"] == 3


# ---------------------------------------------------------------- /api/run/<stem>

def test_run_returns_meta_summary_and_slim_games(server):
    status, run = _get_json(server, f"/api/run/{RUN_STEM}")
    assert status == 200
    assert run["meta"]["status"] == "running"
    assert run["summary"] == {"matches": 1}
    assert len(run["games"]) == 1
    g = run["games"][0]
    assert set(g) == set(GAME_KEYS)
    assert "deaths" not in g
    assert g["finished"] == "2026-01-02T09:00:01"
    assert g["output_tail"] is None


def test_run_old_file_missing_keys_are_null(server):
    g = _get_json(server, f"/api/run/{OLD_STEM}")[1]["games"][0]
    assert g["finished"] is None and g["winner_bot"] == "a"


def test_run_cache_returns_updated_data(server, results):
    assert len(_get_json(server, f"/api/run/{RUN_STEM}")[1]["games"]) == 1
    assert len(_get_json(server, f"/api/run/{RUN_STEM}")[1]["games"]) == 1  # cached
    meta, summary, records = _running(3)
    _write(results / f"{RUN_STEM}.json", meta, summary, records)
    run = _get_json(server, f"/api/run/{RUN_STEM}")[1]
    assert len(run["games"]) == 3 and run["meta"]["done"] == 3


def test_run_missing_is_404_json(server):
    with pytest.raises(urllib.error.HTTPError) as e:
        _get(server, "/api/run/20990101-000000-nope")
    assert e.value.code == 404
    assert "error" in json.loads(e.value.read())


@pytest.mark.parametrize("path", ["/api/run/..%2Fx", "/api/run/../x", "/api/run/a%2F..%2Fb",
                                  "/api/run/bad%20name", "/api/run/"])
def test_run_rejects_bad_names_and_traversal(server, path):
    assert _status_of(server, path) == 404


def test_run_invalid_json_is_503(server):
    assert _status_of(server, "/api/run/junk") == 503


# ---------------------------------------------------------------- page and misc

def test_root_serves_html_no_store(server):
    status, headers, body = _get(server, "/")
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    assert headers["Cache-Control"] == "no-store"
    assert b"<html" in body.lower()


def test_api_responses_are_no_store(server):
    _, headers, _ = _get(server, "/api/runs")
    assert headers["Cache-Control"] == "no-store"
    assert headers["Content-Type"].startswith("application/json")


def test_unknown_path_is_404(server):
    assert _status_of(server, "/nope") == 404


def test_busy_port_raises(server, results):
    with pytest.raises(OSError):
        start_server(results, port=server.server_address[1])
