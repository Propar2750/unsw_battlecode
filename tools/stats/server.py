"""Stats site server: stdlib ThreadingHTTPServer serving web/ and the JSON API (SPEC.md).

usage: python -m tools.stats.server [--host 127.0.0.1] [--port 8787] [--db PATH] [--replays DIR] [--no-sync]
"""
import argparse
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from . import stats
from .importer import TEAM_ID
from .store import Store
from .sync import Syncer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
WEB = os.path.join(HERE, "web")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".webmanifest": "application/manifest+json",
         ".json": "application/json", ".png": "image/png", ".svg": "image/svg+xml", ".ico": "image/x-icon",
         ".txt": "text/plain; charset=utf-8"}


class App:
    """What the request handlers need: the store, the syncer, our team id and the web root."""

    def __init__(self, store, syncer, team_id=TEAM_ID, web_dir=WEB):
        self.store, self.syncer, self.team_id, self.web_dir = store, syncer, team_id, os.path.realpath(web_dir)


# --- API handlers: (app, query, *path groups) -> (status code, payload) ----------------------------------

def h_status(app, q):
    """GET /api/status."""
    s = app.store
    return 200, stats.status_payload(app.syncer.running, s.get_meta("last_sync"), s.get_meta("last_error"),
                                     s.counts(), s.team(app.team_id), app.team_id)


def h_sync(app, q):
    """POST /api/sync: 202 started, or 200 when a sync is already running (nothing is started)."""
    if app.syncer.start():
        return 202, {"started": True}
    return 200, {"started": False, "reason": "already syncing"}


def h_rating(app, q):
    """GET /api/rating?top=N."""
    top = stats.parse_top(q.get("top"))
    teams = app.store.teams()
    ids = [app.team_id] + stats.top_ids(teams, app.team_id, top)
    return 200, stats.rating_payload(app.team_id, teams, app.store.history(ids), app.store.submissions(), top)


def h_teams(app, q):
    """GET /api/teams."""
    return 200, stats.teams_payload(app.store.teams())


def h_history(app, q, team_id):
    """GET /api/team/<id>/history. Edge cases: a team not on the leaderboard -> 404."""
    team = app.store.team(int(team_id))
    if team is None:
        return 404, {"error": f"unknown team {team_id}"}
    return 200, stats.history_payload(team, app.store.history([team["id"]])[team["id"]])


def h_maps(app, q):
    """GET /api/maps."""
    return 200, stats.maps_payload(app.store.submissions(), app.store.submission_maps())


def _filters(app, q):
    """(subs, version, ranked) from the query. Raises stats.BadQuery on bad values."""
    subs = app.store.submissions()
    return subs, stats.parse_version(q.get("version"), subs), stats.parse_ranked(q.get("ranked"))


def h_opponents(app, q):
    """GET /api/opponents?version=&ranked=."""
    subs, version, ranked = _filters(app, q)
    s = app.store
    return 200, stats.opponents_payload(s.series(), s.games(), s.teams(), subs, version, ranked)


def h_opponent(app, q, team_id):
    """GET /api/opponents/<id>?version=&ranked=. Edge cases: a team neither on the leaderboard nor met -> 404."""
    subs, version, ranked = _filters(app, q)
    s = app.store
    out = stats.opponent_payload(int(team_id), s.series(), s.games(), s.teams(), subs, version, ranked)
    return (404, {"error": f"unknown team {team_id}"}) if out is None else (200, out)


ROUTES = [(m, re.compile(p + r"\Z"), fn) for m, p, fn in [
    ("GET", r"/api/status", h_status), ("POST", r"/api/sync", h_sync), ("GET", r"/api/rating", h_rating),
    ("GET", r"/api/teams", h_teams), ("GET", r"/api/team/(\d+)/history", h_history), ("GET", r"/api/maps", h_maps),
    ("GET", r"/api/opponents", h_opponents), ("GET", r"/api/opponents/(\d+)", h_opponent)]]


def route(method, path):
    """(handler, groups) for an API path, or None. Edge cases: a known path with the wrong method -> None (404)."""
    for m, rx, fn in ROUTES:
        if m == method and (hit := rx.match(path)):
            return fn, hit.groups()
    return None


def query_dict(query):
    """Query string -> {name: first value}. Edge cases: blank values are kept as ''."""
    return {k: v[0] for k, v in parse_qs(query, keep_blank_values=True).items()}


def static_path(web_dir, path):
    """File under web_dir for a URL path, or None.

    Edge cases: '/' -> index.html; '..', symlinks or encoded escapes resolving outside web_dir -> None;
    directories and missing files -> None."""
    rel = unquote(path).lstrip("/") or "index.html"
    full = os.path.realpath(os.path.join(web_dir, rel))
    if not full.startswith(web_dir + os.sep) or not os.path.isfile(full):
        return None
    return full


class Handler(BaseHTTPRequestHandler):
    """Routes /api/* to the handlers above and everything else to web/."""

    app = None  # set by make_server
    server_version = "KaizenStats/1"

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)  # drain an (ignored) body so keep-alive stays in step
        self._dispatch("POST")

    def _dispatch(self, method):
        """Answer one request. Edge cases: bad query -> 400, unknown route/file -> 404, handler crash -> 500;
        every error body is JSON {error}."""
        url = urlsplit(self.path)
        if url.path.startswith("/api/") or url.path == "/api":
            hit = route(method, url.path)
            if hit is None:
                return self._json(404, {"error": f"no route {method} {url.path}"})
            fn, groups = hit
            try:
                code, payload = fn(self.app, query_dict(url.query), *groups)
            except stats.BadQuery as e:
                code, payload = 400, {"error": str(e)}
            except Exception as e:  # noqa: BLE001 - keep serving, report the failure
                self.log_error("handler crash: %r", e)
                code, payload = 500, {"error": f"internal error: {e}"}
            return self._json(code, payload)
        full = static_path(self.app.web_dir, url.path) if method == "GET" else None
        if full is None:
            return self._json(404, {"error": f"not found: {url.path}"})
        with open(full, "rb") as f:
            body = f.read()
        ctype = TYPES.get(os.path.splitext(full)[1].lower(), "application/octet-stream")
        self._send(200, body, ctype, "no-cache")

    def _json(self, code, payload):
        """Send a JSON response that is never cached."""
        self._send(code, json.dumps(payload).encode(), "application/json", "no-store")

    def _send(self, code, body, ctype, cache):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(body)


def make_server(app, host="127.0.0.1", port=8787):
    """A ThreadingHTTPServer bound to (host, port) serving `app`. Edge cases: port 0 picks a free port
    (read it from server.server_address)."""
    handler = type("BoundHandler", (Handler,), {"app": app})
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    return server


def parse_args(argv=None):
    """Command-line options (defaults: 127.0.0.1:8787, tools/stats/stats.db, <repo root>/ladder_replays)."""
    ap = argparse.ArgumentParser(description="Kaizen Battlecode stats site")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--db", default=os.path.join(HERE, "stats.db"))
    ap.add_argument("--replays", default=os.path.join(ROOT, "ladder_replays"))
    ap.add_argument("--no-sync", action="store_true", help="skip the sync at startup")
    return ap.parse_args(argv)


def main(argv=None):
    """Open the store, start the startup sync (unless --no-sync) and serve until interrupted."""
    a = parse_args(argv)
    store = Store(a.db)
    syncer = Syncer(store, a.replays)
    server = make_server(App(store, syncer), a.host, a.port)
    host, port = server.server_address[:2]
    print(f"serving on http://{host}:{port}", file=sys.stderr, flush=True)
    if not a.no_sync:
        syncer.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
