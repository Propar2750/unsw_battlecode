"""Version attribution and a full sync against a fake API (no network)."""
import threading

from tools.stats import api
from tools.stats.store import Store
from tools.stats.sync import Syncer, one_line, version_at, version_index
from tools.stats.tests.helpers import load, replays_tree

SUBS = [{"id": 10, "uploaded_at": "2026-10-01T00:00:00.000Z"}, {"id": 20, "uploaded_at": "2026-10-03T00:00:00.000Z"}]


def test_version_at_boundaries():
    idx = version_index(SUBS + [{"id": 99, "uploaded_at": None}])
    assert version_at(idx, "2026-09-30T23:59:59.999Z") is None  # before the first upload
    assert version_at(idx, "2026-10-01T00:00:00.000Z") == 10  # equal to an upload time
    assert version_at(idx, "2026-10-02T23:59:59.999Z") == 10
    assert version_at(idx, "2026-10-03T00:00:00.000Z") == 20
    assert version_at(idx, "2026-10-03T00:00:00.001Z") == 20
    assert version_at(idx, None) is None and version_at([], "2026-10-05T00:00:00Z") is None


def test_one_line_joins_and_cuts():
    assert one_line([]) is None
    assert one_line(["a\nb", "c"]) == "a b; c"
    assert len(one_line(["x" * 1000])) == 400


def fake_api(extra=None):
    """get_json over a dict of path -> response; a value that is an Exception is raised."""
    sub = {"id": 10, "teamId": 178, "name": "v1", "uploadedAt": "2026-10-01T00:00:00.000Z", "status": "idle",
           "description": "", "version": 1, "wins": 1, "draws": 0, "losses": 0, "rating": 1600,
           "byMap": {"Autarky": {"wins": 1, "draws": 0, "losses": 0, "rating": 1650}}}
    lb = [{"rank": 1, "id": 70, "name": "cheji bt", "elo": 2100, "history": [{"date": "2026-10-01T00:00:00Z", "elo": 1500}]},
          {"rank": 2, "id": 178, "name": "Kaizen", "elo": 2000, "history": []}]
    routes = {"/submissions": [sub], "/leaderboard": lb, "/battles?limit=200": [{"id": 1001}, {"id": 3001}],
              "/battles/1001": load("series_a.json"), "/battles/3001": load("series_pending.json")}
    routes.update(extra or {})
    calls = []

    def get_json(path):
        calls.append(path)
        v = routes[path]
        if isinstance(v, BaseException):
            raise v
        return v
    get_json.calls = calls
    return get_json


def test_full_sync(tmp_path):
    root = replays_tree(tmp_path, {"10-v1": [("2001.json", "series_b_unranked.json"), ("1001.json", "series_a.json")]})
    s = Store(":memory:")
    get = fake_api()
    out = Syncer(s, root, get).run()
    assert out["errors"] == [] and out["imported"]["stored"] == 2
    assert get.calls == ["/submissions", "/leaderboard", "/battles?limit=200", "/battles/3001"]  # 1001 stored complete
    assert {r["id"]: r["sub_id"] for r in s.series()} == {1001: 10, 2001: 10, 3001: 10}
    assert s.get_meta("last_sync") and s.get_meta("last_error") is None
    # second sync: the pending series is fetched again
    get2 = fake_api()
    Syncer(s, root, get2).run()
    assert "/battles/3001" in get2.calls and "/battles/1001" not in get2.calls


def test_sync_failures_recorded_data_kept(tmp_path):
    s = Store(":memory:")
    Syncer(s, str(tmp_path), fake_api()).run()
    last = s.get_meta("last_sync")
    get = fake_api({"/leaderboard": RuntimeError("boom"), "/battles/3001": RuntimeError("slow")})
    out = Syncer(s, str(tmp_path), get).run()
    assert out["errors"] == ["leaderboard: boom", "1 series detail(s) failed, first: 3001: slow"]
    assert s.get_meta("last_error") == "leaderboard: boom; 1 series detail(s) failed, first: 3001: slow"
    assert s.get_meta("last_sync") == last  # only a clean sync moves last_sync
    assert s.counts()["series"] == 2 and len(s.teams()) == 2


def test_key_missing_skips_api_steps_but_imports(tmp_path):
    root = replays_tree(tmp_path, {"10-v1": [("1001.json", "series_a.json")]})
    s = Store(":memory:")
    get = fake_api({"/submissions": api.KeyMissing("BC_API_KEY not set")})
    out = Syncer(s, root, get).run()
    assert get.calls == ["/submissions"] and out["imported"]["stored"] == 1
    assert s.get_meta("last_error") == "BC_API_KEY not set"


def test_one_sync_at_a_time(tmp_path):
    gate, entered = threading.Event(), threading.Event()
    base = fake_api()

    def slow(path):
        entered.set()
        gate.wait(5)
        return base(path)
    sy = Syncer(Store(":memory:"), str(tmp_path), slow)
    assert sy.start() is True
    entered.wait(5)
    assert sy.running and sy.start() is False and sy.run() is None
    gate.set()
    for _ in range(100):
        if not sy.running:
            break
        threading.Event().wait(0.05)
    assert not sy.running


def test_failed_build_is_not_a_version():
    subs = [{"id": 1, "uploaded_at": "2026-10-05T14:00:00Z", "status": "active"},
            {"id": 2, "uploaded_at": "2026-10-05T14:20:00Z", "status": "failed"},
            {"id": 3, "uploaded_at": "2026-10-05T14:26:00Z", "status": "active"}]
    idx = version_index(subs)
    assert version_at(idx, "2026-10-05T14:22:00Z") == 1
    assert version_at(idx, "2026-10-05T14:26:00Z") == 3
