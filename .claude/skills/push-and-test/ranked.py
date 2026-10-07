"""Ranked testing of a new upload: wait for its build, pick the teams we may challenge ranked, send the
challenges, wait until they are played.

usage: python .claude/skills/push-and-test/ranked.py build   [--sub ID] [--timeout MIN]
       python .claude/skills/push-and-test/ranked.py targets [--n 12]
       python .claude/skills/push-and-test/ranked.py send    [--n 12] [--sub ID] [--record FILE]
       python .claude/skills/push-and-test/ranked.py wait    [--sub ID] [--every SEC] [--timeout MIN] [--record FILE]

build    polls GET /submissions/:id every 30 s until the build leaves "processing". Exit 0 when it is "active";
         exit 1 when it is anything else (the build log tail is printed) or still processing after --timeout
         (default 20) minutes.
targets  the top --n teams by Elo a ranked challenge may go to (GET /leaderboard): not us, not a dev team, has a
         bot, and its settings.ranked is on.
send     refuses unless the submission is "active". POSTs /battles {teamId, ranked: true} to the targets, best
         first, until --n were sent. A 4xx for one team (not 429) skips that team and takes the next one; three
         skips in a row stop. A 429 (60 games an hour), a 5xx or a network error stops at once. A POST is never
         retried: a retry could send the same challenge twice. Everything is recorded in
         ladder_replays/<subid>-<subname>/challenges.json after each POST, and a re-run continues from it
         (already challenged teams count toward --n and are not sent again). Its active_at is when send first ran,
         so it is at or after the moment the build went active: compare.py drops games requested before it.
--record  the record file in the submission folder (default challenges.json). A repeat batch against the same teams
         needs its own file (e.g. challenges-2.json), since send skips teams already in the record.
wait     polls each recorded series (GET /battles/:id) every --every (default 120) s until none of its games is
         pending, and the queue no longer lists it. Exit 0 when all are finished; exit 1 after --timeout
         (default 240) minutes.
The API key comes from ladder-pull's pull.py (BC_API_KEY in the environment or the repo-root .env).
"""
import argparse
import collections
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ladder-pull"))
import pull  # noqa: E402  (API, KEY, OUT, fetch, pick_submission, write_atomic)

PENDING = {"queued", "pending", "running"}   # game / match statuses that are not finished yet


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def get(path):
    return json.loads(pull.fetch(f"{pull.API}{path}"))


def post(path, body):
    """One POST, no retry. Returns (HTTP status, JSON body); status 0 = no answer (it may or may not have arrived)."""
    req = urllib.request.Request(f"{pull.API}{path}", data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {pull.KEY}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}
    except Exception as e:  # noqa: BLE001 - timeout, reset: unknown whether the server got it
        return 0, {"error": str(e)}


def submission(sub_id):
    return pull.pick_submission(get("/submissions"), sub_id)[0]


def record_path(sub, name="challenges.json"):
    return os.path.join(pull.OUT, f"{sub['id']}-{sub['name']}", name)


def eligible():
    """Every team a ranked challenge may go to, highest Elo first."""
    me = get("/me")["team"]["id"]
    ok = [t for t in get("/leaderboard")
          if t["id"] != me and not t.get("dev") and t.get("hasBot") and (t.get("settings") or {}).get("ranked")]
    return sorted(ok, key=lambda t: -(t.get("elo") or 0))


def cmd_build(a):
    sub = submission(a.sub)
    deadline = time.monotonic() + 60 * a.timeout
    while True:
        s = get(f"/submissions/{sub['id']}")
        print(f"{time.strftime('%H:%M:%SZ', time.gmtime())} {sub['name']} (sub {sub['id']}): {s.get('status')}", flush=True)
        if s.get("status") != "processing":
            break
        if time.monotonic() > deadline:
            sys.exit(f"still processing after {a.timeout} min")
        time.sleep(30)
    if s.get("status") != "active":
        print((s.get("buildLog") or "(no build log)")[-2000:], file=sys.stderr)
        sys.exit(1)


def cmd_targets(a):
    for i, t in enumerate(eligible()[:a.n], 1):
        print(f"{i:2} team {t['id']:>5} elo {t.get('elo')} rank {t.get('rank')} {t['name']}")


def cmd_send(a):
    sub = submission(a.sub)
    status = get(f"/submissions/{sub['id']}").get("status")
    if status != "active":
        sys.exit(f"{sub['name']} is {status}, not active: wait for the build (ranked.py build) first")
    path = record_path(sub, a.record)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rec = json.load(open(path)) if os.path.exists(path) else {
        "submission": sub["id"], "name": sub["name"], "active_at": now(), "sent": [], "skipped": []}
    done = {b["teamId"] for b in rec["sent"]}
    skips = 0
    for t in eligible():
        if len(rec["sent"]) >= a.n:
            break
        if t["id"] in done:
            continue
        code, body = post("/battles", {"teamId": t["id"], "ranked": True})
        row = {"teamId": t["id"], "name": t["name"], "elo": t.get("elo"), "at": now()}
        if 200 <= code < 300:
            row["ids"] = body.get("ids", [])
            rec["sent"].append(row)
            skips = 0
            print(f"sent  {t['name']} (team {t['id']}, elo {t.get('elo')}): {row['ids']}", flush=True)
        elif 400 <= code < 500 and code != 429:
            row["error"] = f"{code} {body.get('error', '')}".strip()
            rec["skipped"].append(row)
            skips += 1
            print(f"skip  {t['name']} (team {t['id']}): {row['error']}", flush=True)
        else:
            # no answer or a 5xx: the challenge may or may not exist (v34's run: a 502 had created nothing)
            what = ("no answer" if code == 0 else f"{code}") + \
                (": check GET /battles before re-running" if code == 0 or code >= 500 else "")
            print(f"STOP  {t['name']} (team {t['id']}): {what} {body.get('error', '')}", flush=True)
            pull.write_atomic(path, json.dumps(rec, indent=1).encode())
            break
        pull.write_atomic(path, json.dumps(rec, indent=1).encode())   # after every POST: a crash loses nothing
        if skips >= 3:
            print("STOP  three skips in a row: the problem is likely not the teams", flush=True)
            break
    print(f"{len(rec['sent'])}/{a.n} ranked challenges sent; record {path}")
    sys.exit(0 if len(rec["sent"]) >= a.n else 1)


def cmd_wait(a):
    sub = submission(a.sub)
    rec = json.load(open(record_path(sub, a.record)))
    ids = [b["ids"][0] for b in rec["sent"] if b.get("ids")]
    if not ids:
        sys.exit("no challenge ids recorded")
    deadline = time.monotonic() + 60 * a.timeout
    while True:
        status, open_series = collections.Counter(), 0
        for i in ids:
            s = get(f"/battles/{i}")
            games = s.get("games") or []
            status.update(g.get("status") for g in games)
            if s.get("wait") or not games or any(g.get("status") in PENDING for g in games):
                open_series += 1
        print(f"{time.strftime('%H:%M:%SZ', time.gmtime())} {len(ids) - open_series}/{len(ids)} series finished; games "
              f"{dict(status)}", flush=True)
        if not open_series:
            return
        if time.monotonic() > deadline:
            sys.exit(f"{open_series} series still unfinished after {a.timeout} min")
        time.sleep(a.every)


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("build")
    b.add_argument("--sub", type=int, help="submission id (default: newest upload)")
    b.add_argument("--timeout", type=int, default=20, help="minutes")
    t = sp.add_parser("targets")
    t.add_argument("--n", type=int, default=12)
    s = sp.add_parser("send")
    s.add_argument("--n", type=int, default=12)
    s.add_argument("--sub", type=int, help="submission id (default: newest upload)")
    s.add_argument("--record", default="challenges.json", help="record file in the submission folder")
    w = sp.add_parser("wait")
    w.add_argument("--sub", type=int, help="submission id (default: newest upload)")
    w.add_argument("--every", type=int, default=120, help="seconds between polls")
    w.add_argument("--timeout", type=int, default=240, help="minutes")
    w.add_argument("--record", default="challenges.json", help="record file in the submission folder")
    a = ap.parse_args()
    {"build": cmd_build, "targets": cmd_targets, "send": cmd_send, "wait": cmd_wait}[a.cmd](a)


if __name__ == "__main__":
    main()
