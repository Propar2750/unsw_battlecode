"""Desktop notification of our ladder rating and rank, refreshed every 15 s.

User request (verbatim): "Can you create an app that refreshes every 15 seconds my rating and rank and shows it
as a notification.. an app is not necessary i just want this functionality ill give u my api key u don't need to
remotely connect to laptop or anything"

usage: .venv/bin/python tools/rating_notify.py [--every SEC]

Behaviour
- Team id comes from GET /me once at start; each poll is GET /teams/{id} (~60 KB; /leaderboard is 1.3 MB).
  That endpoint's `rank` can differ by 1 from the leaderboard page's rank; we show what /teams says.
- Each poll shows one notification: title "#<rank>  <elo> elo", body = change since the last poll and since the
  script started (Elo and rank), plus the peak. The notification replaces the previous one (same D-Bus id), so
  they don't stack, and is transient, so they don't fill the GNOME message tray.
- Polls are spaced --every seconds from start to start; a poll that takes longer than that starts the next one
  straight away.
- API key: BC_API_KEY from the environment or .env (via the ladder-pull helper, which also skips the dead
  Cloudflare IP and retries 429 / timeouts).

Edge cases
- A failed poll (network down, every retry used) prints the error to stderr and leaves the last notification
  as it is; the next poll tries again. A failed GET /me at start exits.
- No D-Bus notification daemon: falls back to notify-send (stacks, no replacement); if that fails too the line
  is still printed to stdout.
- Ctrl-C exits without a traceback.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".claude", "skills", "ladder-pull"))
import pull  # noqa: E402


def get(path):
    return json.loads(pull.fetch(pull.API + path))


def signed(n):
    return f"{n:+d}" if n else "±0"


def notify(title, body, replaces):
    """Show (or replace) the notification; returns its id for the next call, 0 if not known."""
    try:
        out = subprocess.run(
            ["gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications",
             "--object-path", "/org/freedesktop/Notifications", "--method", "org.freedesktop.Notifications.Notify",
             "Battlecode", str(replaces), "", title, body, "[]", "{'transient': <true>}", "10000"],
            capture_output=True, text=True, timeout=5, check=True).stdout
        m = re.search(r"uint32 (\d+)", out)
        return int(m.group(1)) if m else 0
    except (OSError, subprocess.SubprocessError):
        try:
            subprocess.run(["notify-send", "-a", "Battlecode", title, body], timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass
        return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--every", type=float, default=15, help="seconds between polls (default 15)")
    a = ap.parse_args()

    team = get("/me")["team"]["id"]
    first = last = None
    nid = 0
    while True:
        start = time.monotonic()
        try:
            d = get(f"/teams/{team}")
            now = (d["team"]["elo"], d["rank"])
        except Exception as e:  # noqa: BLE001 - keep polling through any API/network failure
            print(f"{time.strftime('%H:%M:%S')} poll failed: {e}", file=sys.stderr, flush=True)
        else:
            first = first or now
            last = last or now
            elo, rank = now
            title = f"#{rank}  {elo} elo"
            # Rank change is shown as places gained: going from #25 to #24 is +1.
            body = (f"last {a.every:g}s: elo {signed(elo - last[0])}, rank {signed(last[1] - rank)}\n"
                    f"since start: elo {signed(elo - first[0])}, rank {signed(first[1] - rank)}   peak {d.get('peak')}")
            print(f"{time.strftime('%H:%M:%S')} {title} | {body.replace(chr(10), ' | ')}", flush=True)
            nid = notify(title, body, nid)
            last = now
        time.sleep(max(0.0, a.every - (time.monotonic() - start)))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
