"""Server: subprocess smoke test (--no-sync, fixture DB) and in-process routing / sync-while-syncing."""
import http.client
import json
import os
import socket
import subprocess
import sys
import threading
import time

import pytest

from tools.stats import server
from tools.stats.importer import parse_series
from tools.stats.store import Store
from tools.stats.sync import Syncer
from tools.stats.tests.helpers import load

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


def fill(store):
    """Fixture data: two visible versions + one hidden, two teams, three series."""
    store.upsert_submissions([
        {"id": 10, "name": "v1", "uploaded_at": "2026-10-01T00:00:00.000Z", "rating": 1900, "wins": 3, "draws": 0,
         "losses": 2, "maps": {"Autarky": {"rating": 1950, "wins": 1, "draws": 0, "losses": 0}}},
        {"id": 11, "name": "claudebot", "uploaded_at": "2026-10-02T12:00:00.000Z", "rating": 1800, "maps": {}},
        {"id": 12, "name": "v2", "uploaded_at": "2026-10-03T00:00:00.000Z", "rating": 2000, "maps": {}}])
    store.upsert_teams([{"id": 178, "name": "Kaizen", "elo": 2000, "rank": 2, "history": [{"date": "2026-10-01", "elo": 1500}]},
                        {"id": 70, "name": "cheji bt", "elo": 2100, "rank": 1, "history": []}])
    for name in ("series_a.json", "series_b_unranked.json", "series_pending.json"):
        store.upsert_series(*parse_series(load(name)))
    Syncer(store, "/nonexistent").recompute_sub_ids()


def get(port, path, method="GET"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request(method, path)
    r = c.getresponse()
    body = r.read()
    c.close()
    return r.status, r.getheader("Content-Type"), body


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def proc(tmp_path_factory):
    db = str(tmp_path_factory.mktemp("db") / "stats.db")
    st = Store(db)
    fill(st)
    st.close()
    port = free_port()
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    p = subprocess.Popen([sys.executable, "-m", "tools.stats.server", "--port", str(port), "--db", db, "--no-sync",
                          "--replays", "/nonexistent"], cwd=ROOT, env=env, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            get(port, "/api/status")
            break
        except OSError:
            time.sleep(0.05)
    yield port
    p.kill()
    p.wait()


def test_smoke_every_endpoint(proc):
    code, ctype, body = get(proc, "/api/status")
    st = json.loads(body)
    assert code == 200 and ctype == "application/json"
    assert st["syncing"] is False and st["last_sync"] is None  # --no-sync: nothing ran
    assert st["counts"] == {"submissions": 3, "series": 3, "games": 15}
    assert st["team"] == {"id": 178, "name": "Kaizen", "elo": 2000, "rank": 2}

    rating = json.loads(get(proc, "/api/rating?top=5")[2])
    assert [v["name"] for v in rating["versions"]] == ["v1", "v2"] and rating["versions"][1]["delta"] == 100
    assert [o["id"] for o in rating["others"]] == [70]
    assert len(json.loads(get(proc, "/api/teams")[2])) == 2
    assert json.loads(get(proc, "/api/team/178/history")[2])["history"] == [{"date": "2026-10-01", "elo": 1500}]
    maps = json.loads(get(proc, "/api/maps")[2])
    assert maps["cells"] == {"Autarky": {"10": {"rating": 1950, "offset": 50, "wins": 1, "draws": 0, "losses": 0}}}

    opp = json.loads(get(proc, "/api/opponents")[2])  # ranked only: series 1001 (v1) + 3001 (v2, pending)
    assert opp["coverage"]["series"] == 2
    assert [(r["team_id"], r["wins"], r["draws"], r["losses"]) for r in opp["rows"]] == [(70, 3, 1, 2)]
    allv = json.loads(get(proc, "/api/opponents?version=all&ranked=0")[2])
    assert allv["coverage"]["series"] == 3 and {r["team_id"] for r in allv["rows"]} == {70, 46}
    v2 = json.loads(get(proc, "/api/opponents?version=12&ranked=1")[2])
    assert v2["coverage"]["series"] == 1 and v2["rows"][0]["win_pct"] == 0.0
    detail = json.loads(get(proc, "/api/opponents/70")[2])
    assert [s["id"] for s in detail["series"]] == [3001, 1001] and detail["series"][0]["version"] == "v2"
    unknown_team = json.loads(get(proc, "/api/opponents/46")[2])  # met but not on the leaderboard
    assert unknown_team["team"]["name"] == "Sabotage-d" and unknown_team["series"] == []  # unranked filtered


@pytest.mark.parametrize("path,code", [
    ("/api/nope", 404), ("/api/team/999/history", 404), ("/api/opponents/999", 404), ("/api/team/x/history", 404),
    ("/nope.html", 404), ("/../server.py", 404), ("/%2e%2e/server.py", 404),
    ("/api/opponents?version=11", 400), ("/api/opponents?version=abc", 400), ("/api/opponents?ranked=2", 400),
    ("/api/opponents/70?version=999", 400), ("/api/rating?top=-3", 400), ("/api/rating?top=1000", 400)])
def test_errors(proc, path, code):
    status, ctype, body = get(proc, path)
    assert status == code and ctype == "application/json" and "error" in json.loads(body)


def test_get_sync_is_404(proc):
    assert get(proc, "/api/sync")[0] == 404


def test_root_serves_index(proc):
    if not os.path.isfile(os.path.join(server.WEB, "index.html")):
        pytest.skip("web/index.html not written yet")
    code, ctype, body = get(proc, "/")
    assert code == 200 and ctype == "text/html; charset=utf-8" and body


@pytest.fixture
def inproc(tmp_path):
    """In-process server with a tmp web dir and a sync whose API calls block until released."""
    web = tmp_path / "web"
    (web / "icons").mkdir(parents=True)
    (web / "index.html").write_text("<!doctype html>")
    (web / "app.js").write_text("1")
    (web / "manifest.webmanifest").write_text("{}")
    (web / "icons" / "i.png").write_bytes(b"\x89PNG")
    (tmp_path / "secret.txt").write_text("no")
    gate, entered = threading.Event(), threading.Event()

    def blocking(path):
        entered.set()
        gate.wait(10)
        raise RuntimeError("offline")
    store = Store(":memory:")
    app = server.App(store, Syncer(store, str(tmp_path), blocking), web_dir=str(web))
    srv = server.make_server(app, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1], app, gate, entered
    gate.set()
    srv.shutdown()
    srv.server_close()


def test_post_sync_while_syncing(inproc):
    port, app, gate, entered = inproc
    code, _, body = get(port, "/api/sync", "POST")
    assert code == 202 and json.loads(body) == {"started": True}
    entered.wait(5)
    assert json.loads(get(port, "/api/status")[2])["syncing"] is True
    code, _, body = get(port, "/api/sync", "POST")
    assert code == 200 and json.loads(body) == {"started": False, "reason": "already syncing"}
    gate.set()
    for _ in range(100):
        if not app.syncer.running:
            break
        time.sleep(0.05)
    st = json.loads(get(port, "/api/status")[2])
    assert st["syncing"] is False and st["last_error"].startswith("submissions: offline") and st["last_sync"] is None


def test_static_types_and_escape(inproc):
    port = inproc[0]
    assert get(port, "/")[1] == "text/html; charset=utf-8"
    assert get(port, "/app.js")[1] == "text/javascript; charset=utf-8"
    assert get(port, "/manifest.webmanifest")[1] == "application/manifest+json"
    assert get(port, "/icons/i.png")[1] == "image/png"
    assert get(port, "/app.js?v=2")[0] == 200
    assert get(port, "/icons")[0] == 404 and get(port, "/../secret.txt")[0] == 404
    assert get(port, "/%2E%2E/secret.txt")[0] == 404
