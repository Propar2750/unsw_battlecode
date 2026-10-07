"""Download every ladder game one submission played into ladder_replays/<subid>-<subname>/, in parallel.

usage: python .claude/skills/ladder-pull/pull.py [--sub ID] [--workers N] [--ranked-only] [--dry-run] [--out DIR]

Default submission = our newest upload (GET /api/v1/submissions). Its games are the series in
GET /api/v1/battles?limit=200 requested between its uploadedAt and the next newer upload's uploadedAt
(the filing rule in ladder_replays/README.md). For each series it writes series/<battleid>.json and,
for each completed game with a replay, games/<gid>.json + games/<gid>.replay (gzip as served) +
games/<gid>.raw.replay (unzipped). Files already on disk are skipped, so re-running only fetches new games.
Needs BC_API_KEY (read from .env at the repo root if not in the environment).
"""
import argparse
import concurrent.futures as cf
import gzip
import json
import os
import random
import socket
import sys
import threading
import time
import urllib.error
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
OUT = os.path.join(ROOT, "ladder_replays")
API = "https://game.battlecode.au/api/v1"
# API calls normally answer in ~1 s but some stall 30 s+; a short timeout + retry beats waiting.
# The replay itself (1-2 MB from R2) gets longer.
API_TIMEOUT, R2_TIMEOUT = 8, 60
TRIES = 8
# Per address. game.battlecode.au resolves to two Cloudflare IPs and 172.67.187.154 never answers from the
# campus network; a reachable one connects in ~0.2 s.
CONNECT_TIMEOUT = 3


def fast_create_connection(address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None, **_):
    """socket.create_connection, but each resolved address gets at most CONNECT_TIMEOUT s to connect.

    The stdlib waits the full request timeout on a dead address before trying the next, so every call that
    resolved the dead IP first cost ~8 s (the old "stalls"). Edge cases: the connected socket gets `timeout`
    back for the reads (None/default = blocking); addresses are tried in getaddrinfo order; when all fail the
    last OSError is raised; DNS errors propagate as from the stdlib; extra keywords (all_errors) are ignored."""
    host, port = address
    blocking = timeout is None or timeout is socket._GLOBAL_DEFAULT_TIMEOUT
    err = OSError(f"no addresses for {host}")
    for family, kind, proto, _, addr in socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM):
        sock = socket.socket(family, kind, proto)
        try:
            sock.settimeout(CONNECT_TIMEOUT if blocking else min(timeout, CONNECT_TIMEOUT))
            if source_address:
                sock.bind(source_address)
            sock.connect(addr)
            sock.settimeout(None if blocking else timeout)
            return sock
        except OSError as e:
            err = e
            sock.close()
    raise err


# Process-wide: also covers ranked.py's POSTs and compare.py, which import this module.
socket.create_connection = fast_create_connection


def api_key():
    if os.environ.get("BC_API_KEY"):
        return os.environ["BC_API_KEY"]
    for line in open(os.path.join(ROOT, ".env")):
        k, _, v = line.strip().partition("=")
        if k == "BC_API_KEY":
            return v.strip().strip('"').strip("'")
    sys.exit("BC_API_KEY not set and not in .env")


KEY = api_key()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_no_redirect = urllib.request.build_opener(_NoRedirect)

# The API answers 429 when hit too fast. One 429 pauses every worker (shared cool-down), then all resume.
_cool_lock = threading.Lock()
_cool_until = 0.0


def _wait_cool():
    while (d := _cool_until - time.monotonic()) > 0:
        time.sleep(d)


def _cool(e, attempt):
    global _cool_until
    try:
        wait = float(e.headers.get("Retry-After") or 0)
    except ValueError:
        wait = 0
    wait = max(wait, min(30, 2 ** attempt)) + random.random()
    with _cool_lock:
        _cool_until = max(_cool_until, time.monotonic() + wait)


def fetch(url, auth=True, location=False):
    """GET url with retries. location=True returns the 302 Location instead of following it."""
    timeout = API_TIMEOUT if auth else R2_TIMEOUT
    last = None
    for attempt in range(TRIES):
        if auth:
            _wait_cool()
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {KEY}"} if auth else {})
        try:
            if location:
                try:
                    _no_redirect.open(req, timeout=timeout).read()
                except urllib.error.HTTPError as e:
                    if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                        return e.headers["Location"]
                    raise
                raise RuntimeError("no redirect")
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429:
                _cool(e, attempt)
            elif e.code < 500:
                break  # 4xx other than 429 will not get better
            else:
                time.sleep(0.5 * attempt)
        except Exception as e:  # noqa: BLE001 - timeouts, resets: retry
            last = e
            time.sleep(0.5 * attempt)
    raise RuntimeError(f"{url}: {last}")


def write_atomic(path, data):
    tmp = path + ".part"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def pick_submission(subs, sub_id):
    subs = sorted(subs, key=lambda s: s["uploadedAt"])
    idx = len(subs) - 1 if sub_id is None else next((i for i, s in enumerate(subs) if s["id"] == sub_id), None)
    if idx is None:
        sys.exit(f"submission {sub_id} not found")
    nxt = subs[idx + 1]["uploadedAt"] if idx + 1 < len(subs) else None
    return subs[idx], nxt


def get_game(gdir, gid):
    """Download one game's json + replay. Returns 'new', 'have' or raises."""
    jp, gz, raw = (os.path.join(gdir, f"{gid}{ext}") for ext in (".json", ".replay", ".raw.replay"))
    if os.path.exists(raw) and os.path.exists(jp):
        return "have"
    if not os.path.exists(jp):
        write_atomic(jp, fetch(f"{API}/battles/{gid}"))
    if not os.path.exists(raw):
        data = fetch(fetch(f"{API}/battles/{gid}/replay", location=True), auth=False)
        if data[:2] == b"\x1f\x8b":
            write_atomic(gz, data)
            data = gzip.decompress(data)
        write_atomic(raw, data)
    return "new"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sub", type=int, help="submission id (default: newest upload)")
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--out", default=OUT, help="root folder (default ladder_replays/)")
    ap.add_argument("--ranked-only", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="list series, download nothing")
    a = ap.parse_args()

    sub, until = pick_submission(json.loads(fetch(f"{API}/submissions")), a.sub)
    since = sub["uploadedAt"]
    folder = os.path.join(a.out, f"{sub['id']}-{sub['name']}")
    print(f"submission {sub['id']} {sub['name']} uploaded {since}" + (f", superseded {until}" if until else ", current"))

    battles = json.loads(fetch(f"{API}/battles?limit=200"))
    if battles and min(b["at"] for b in battles) > since:
        print(f"WARNING: the listing (max 200) only reaches back to {min(b['at'] for b in battles)}; "
              f"older series of this submission are not listed", file=sys.stderr)
    # `at` is the first game's completedAt (>= requestedAt), so `at >= since` drops nothing of ours; the
    # upper bound and the exact cut use the series json's requestedAt (README filing rule)
    cand = [b for b in battles if b["at"] >= since and (b["ranked"] or not a.ranked_only)]
    print(f"{len(cand)} series listed since upload ({sum(b['ranked'] for b in cand)} ranked)")
    if a.dry_run:
        for b in cand:
            print(f"  {b['id']} {'R' if b['ranked'] else 'U'} {b['opponent']} {b['wins']}-{b['losses']} {b['at']}")
        return

    sdir, gdir = os.path.join(folder, "series"), os.path.join(folder, "games")
    os.makedirs(sdir, exist_ok=True)
    os.makedirs(gdir, exist_ok=True)

    with cf.ThreadPoolExecutor(a.workers) as ex:
        series = {}
        for b, fut in [(b, ex.submit(fetch, f"{API}/battles/{b['id']}")) for b in cand]:
            try:
                s = json.loads(fut.result())
            except Exception as e:  # noqa: BLE001
                print(f"FAIL series {b['id']}: {e}", file=sys.stderr)
                continue
            req = s["match"]["requestedAt"]
            if req < since or (until and req >= until):
                continue
            write_atomic(os.path.join(sdir, f"{b['id']}.json"), json.dumps(s).encode())
            series[b["id"]] = s

        pending = [(sid, g) for sid, s in series.items() for g in s["games"]
                   if not (g["status"] == "completed" and g.get("hasReplay"))]
        todo = [g["id"] for s in series.values() for g in s["games"]
                if g["status"] == "completed" and g.get("hasReplay")]
        futs = {ex.submit(get_game, gdir, gid): gid for gid in todo}
        count = {"new": 0, "have": 0, "fail": 0}
        for fut in cf.as_completed(futs):
            try:
                count[fut.result()] += 1
            except Exception as e:  # noqa: BLE001
                count["fail"] += 1
                print(f"FAIL game {futs[fut]}: {e}", file=sys.stderr)
            done = sum(count.values())
            if done % 10 == 0 or done == len(todo):
                print(f"  {done}/{len(todo)} games", flush=True)

    print(f"{folder}\n{len(series)} series, {len(todo)} games: {count['new']} new, {count['have']} already here, "
          f"{count['fail']} failed; {len(pending)} not finished yet (re-run later)")
    sys.exit(1 if count["fail"] else 0)


if __name__ == "__main__":
    main()
