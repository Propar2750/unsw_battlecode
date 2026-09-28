#!/usr/bin/env python3
"""Local web page for arena tournament results, live while a run is going.

Serves ``arena/live.html`` plus a small JSON API over the files in
``arena/results/``.  The tournament rewrites its ``<stem>.json`` after every
match (``meta.status`` is "running" until the end), so the page shows a run's
progress, leaderboard and game feed as it happens, and browses past runs too.

    env -u PYTHONPATH .venv/bin/python arena/live.py            # http://127.0.0.1:8765/
    env -u PYTHONPATH .venv/bin/python arena/live.py --port 9000 --results-dir arena/results

Endpoints:

- ``GET /``               the page (read from disk on every request).
- ``GET /api/runs``       every ``<stem>.json`` except ``latest.json``, newest first, with
                          meta read from the head of the file only (results can be 65 MB).
- ``GET /api/run/<stem>`` ``{meta, summary, games}``; ``games`` is a slim copy of ``records``.

Stdlib only.  Parsed files are cached by (mtime_ns, size), so polling a
finished run parses it once.  ``start_server`` runs the server in a daemon
thread for ``tournament.py`` and tests.  Importable as ``arena.live`` and, from
a script run inside ``arena/``, as ``live``.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"
PAGE = HERE / "live.html"
DEFAULT_PORT = 8765

HEAD_BYTES = 256 * 1024
_SUMMARY_MARK = '\n  "summary":'
_STEM_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
_STEM_PARTS_RE = re.compile(r"^(?P<ts>\d{8}-\d{6})(?:-(?P<tag>.*))?$")
GAME_KEYS = ("index", "map", "botA", "botB", "repeat", "winner", "winner_bot", "rounds", "reason",
             "duration", "error", "output_tail", "lengths", "started", "finished")


# --------------------------------------------------------------------------
# Reading result files
# --------------------------------------------------------------------------


def stem_fields(stem: str) -> dict:
    """``timestamp`` and ``tag`` from a stem like ``20260928-132726-frontier``; nulls if it does not match."""
    m = _STEM_PARTS_RE.match(stem)
    if not m:
        return {"timestamp": None, "tag": None}
    return {"timestamp": m.group("ts"), "tag": m.group("tag") or ""}


def read_head_meta(path: Path, head_bytes: int = HEAD_BYTES) -> dict | None:
    """The ``meta`` object of a results file, parsed from its first ``head_bytes`` only.

    Relies on the writer putting ``meta`` first with ``indent=2``: the head is cut at
    the top-level ``"summary"`` key and closed with ``}``.  A file that fits in the
    head whole is parsed normally.  None when neither works (e.g. mid-write).
    """
    with open(path, "rb") as f:
        raw = f.read(head_bytes + 1)
    whole = len(raw) <= head_bytes
    head = raw[:head_bytes].decode("utf-8", errors="ignore")
    cut = head.find(_SUMMARY_MARK)
    try:
        if cut >= 0:
            obj = json.loads(head[:cut].rstrip().rstrip(",") + "\n}")
        elif whole:
            obj = json.loads(head)
        else:
            return None
    except ValueError:
        return None
    meta = obj.get("meta") if isinstance(obj, dict) else None
    return meta if isinstance(meta, dict) else None


def _mtime_iso(st) -> str:
    return _dt.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")


def run_entry(path: Path, meta: dict | None, st) -> dict:
    """One row of ``/api/runs``.  Files without ``status`` are finished runs from before live results."""
    stem = path.stem
    entry = {"stem": stem, **stem_fields(stem), "status": None, "done": None, "total": None,
             "bots": None, "maps": None, "updated": _mtime_iso(st), "size": st.st_size}
    if meta is None:
        return entry
    if meta.get("timestamp"):
        entry["timestamp"] = meta["timestamp"]
    if "tag" in meta:
        entry["tag"] = meta.get("tag") or ""
    entry["status"] = meta.get("status") or "done"
    entry["done"] = meta.get("done")
    entry["total"] = meta.get("total")
    entry["bots"] = meta.get("bots")
    entry["maps"] = meta.get("maps")
    entry["updated"] = meta.get("updated") or entry["updated"]
    return entry


def slim_game(rec: dict) -> dict:
    return {k: rec.get(k) for k in GAME_KEYS}


def load_run(path: Path) -> dict:
    """``{meta, summary, games}`` from a full parse.  Raises ValueError on invalid JSON."""
    with open(path, "rb") as f:
        data = json.loads(f.read())
    if not isinstance(data, dict):
        raise ValueError("results file is not a JSON object")
    records = data.get("records") or []
    return {"meta": data.get("meta") or {}, "summary": data.get("summary") or {},
            "games": [slim_game(r) for r in records if isinstance(r, dict)]}


class _Cache:
    """Values per path, valid while the file's (mtime_ns, size) is unchanged."""

    def __init__(self):
        self._lock = threading.Lock()
        self._items: dict[Path, tuple[tuple[int, int], object]] = {}

    def get(self, path: Path, key: tuple[int, int]):
        with self._lock:
            hit = self._items.get(path)
        return hit[1] if hit and hit[0] == key else None

    def put(self, path: Path, key: tuple[int, int], value) -> None:
        with self._lock:
            self._items[path] = (key, value)


class Results:
    """The results directory as the API sees it, with per-file caches."""

    def __init__(self, results_dir: Path):
        self.dir = Path(results_dir).resolve()
        self._meta = _Cache()
        self._runs = _Cache()

    def list_runs(self) -> list[dict]:
        out = []
        for path in self.dir.glob("*.json"):
            if path.name == "latest.json":
                continue
            try:
                st = path.stat()
            except OSError:
                continue
            key = (st.st_mtime_ns, st.st_size)
            entry = self._meta.get(path, key)
            if entry is None:
                try:
                    meta = read_head_meta(path)
                except OSError:
                    meta = None
                entry = run_entry(path, meta, st)
                if meta is not None:  # a failed read may be a half-written file: retry next time
                    self._meta.put(path, key, entry)
            out.append(entry)
        out.sort(key=lambda e: e["stem"], reverse=True)
        return out

    def path_for(self, stem: str) -> Path | None:
        """The results file for ``stem``, or None if the name is invalid or escapes the directory."""
        if not _STEM_RE.match(stem):
            return None
        path = (self.dir / f"{stem}.json").resolve()
        if path.parent != self.dir:
            return None
        return path

    def run_bytes(self, path: Path) -> bytes:
        """The encoded ``/api/run`` body.  FileNotFoundError / ValueError propagate."""
        st = path.stat()
        key = (st.st_mtime_ns, st.st_size)
        body = self._runs.get(path, key)
        if body is None:
            body = json.dumps(load_run(path)).encode("utf-8")
            self._runs.put(path, key, body)
        return body


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------


class Handler(BaseHTTPRequestHandler):
    server_version = "ArenaLive/1"
    results: Results  # set on the subclass made by make_handler
    page: Path

    def log_message(self, format, *args):  # noqa: A002 - silence per-request logging
        pass

    def _send(self, status: int, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, obj) -> None:
        self._send(status, json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8")

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        try:
            if path in ("/", "/index.html"):
                self._page()
            elif path == "/api/runs":
                self._json(200, self.results.list_runs())
            elif path.startswith("/api/run/"):
                self._run(urllib.parse.unquote(path[len("/api/run/"):]))
            else:
                self._json(404, {"error": "not found"})
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _page(self) -> None:
        try:
            body = self.page.read_bytes()
        except OSError as e:
            self._json(500, {"error": f"cannot read page: {e}"})
            return
        self._send(200, body, "text/html; charset=utf-8")

    def _run(self, stem: str) -> None:
        path = self.results.path_for(stem)
        if path is None:
            self._json(404, {"error": "invalid run name"})
            return
        for attempt in range(2):
            try:
                body = self.results.run_bytes(path)
            except FileNotFoundError:
                self._json(404, {"error": f"no such run: {stem}"})
                return
            except (ValueError, OSError):  # mid-replace or half-written: try once more
                if attempt == 0:
                    time.sleep(0.2)
                    continue
                self._json(503, {"error": "results file is being written; try again"})
                return
            self._send(200, body, "application/json; charset=utf-8")
            return


def make_handler(results_dir: Path, page: Path = PAGE) -> type[Handler]:
    return type("BoundHandler", (Handler,), {"results": Results(results_dir), "page": Path(page)})


def start_server(results_dir: Path = RESULTS_DIR, host: str = "127.0.0.1",
                 port: int = DEFAULT_PORT) -> ThreadingHTTPServer:
    """Bind and serve in a daemon thread; ``server.server_address`` has the real port.

    Raises OSError if the port is taken.  Stop with ``server.shutdown(); server.server_close()``.
    """
    server = ThreadingHTTPServer((host, port), make_handler(Path(results_dir)))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1},
                     name="arena-live", daemon=True).start()
    return server


def page_url(server: ThreadingHTTPServer, stem: str | None = None) -> str:
    host, port = server.server_address[:2]
    return f"http://{host}:{port}/" + (f"#{stem}" if stem else "")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Serve the arena live results page.")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        server = start_server(args.results_dir, args.host, args.port)
    except OSError as e:
        print(f"cannot listen on {args.host}:{args.port}: {e}")
        return 1
    print(f"arena live: {page_url(server)}  (results: {Path(args.results_dir).resolve()}; Ctrl-C to stop)")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
