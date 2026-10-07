"""One full sync: Battlecode API (+ local ladder_replays) -> store. One sync at a time.

Order: importer (local files first, so the pages fill at once) -> /submissions -> /leaderboard -> /battles?limit=200 -> details of listed series not stored
complete (WORKERS threads) -> recompute sub_id -> last_sync / last_error.
"""
import bisect
import concurrent.futures as cf
import sys
import threading
import time
from datetime import datetime, timezone

from . import api, importer

WORKERS = 8
MAX_ERROR = 400  # last_error is one line, cut to this many characters


def log(msg):
    """One line to stderr (the server's log). Edge cases: never given the API key."""
    print(f"sync: {msg}", file=sys.stderr, flush=True)


def parse_ts(s):
    """ISO timestamp -> aware datetime, or None when s is None/empty/unparseable.

    Edge cases: a trailing 'Z' is UTC; a naive timestamp is taken as UTC."""
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s)
    except (TypeError, ValueError):
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def version_index(subs):
    """Sorted [(uploaded_at datetime, sub_id)] for version_at. Edge cases: subs without a parseable upload time are left out;
    failed builds (status 'failed', e.g. v27) are left out because the ladder kept playing the previous active bot."""
    return sorted((t, s["id"]) for s in subs
                  if s.get("status") != "failed" and (t := parse_ts(s.get("uploaded_at"))) is not None)


def version_at(index, requested_at):
    """Id of the newest submission with uploaded_at <= requested_at, from version_index().

    Edge cases: requested_at equal to an upload time belongs to that upload; before the first upload,
    an empty index, or an unparseable requested_at -> None."""
    t = parse_ts(requested_at)
    if t is None:
        return None
    i = bisect.bisect_right([u for u, _ in index], t)
    return index[i - 1][1] if i else None


def submission_row(s):
    """Store row (with 'maps') from one /submissions entry. Edge cases: missing byMap -> no map rows."""
    return {"id": s["id"], "name": s.get("name"), "version": s.get("version"), "uploaded_at": s.get("uploadedAt"),
            "status": s.get("status"), "description": s.get("description"), "rating": s.get("rating"),
            "wins": s.get("wins"), "draws": s.get("draws"), "losses": s.get("losses"), "maps": s.get("byMap") or {}}


def team_row(t):
    """Store row (with 'history') from one /leaderboard entry. Edge cases: rank None = unranked team."""
    return {"id": t["id"], "name": t.get("name"), "elo": t.get("elo"), "rank": t.get("rank"),
            "history": [h for h in t.get("history") or [] if h.get("date")]}


def one_line(errors):
    """Errors joined into a single line of at most MAX_ERROR characters, or None when there are none."""
    if not errors:
        return None
    msg = "; ".join(" ".join(str(e).split()) for e in errors)
    return msg if len(msg) <= MAX_ERROR else msg[:MAX_ERROR - 3] + "..."


class Syncer:
    """Runs syncs against one store, one at a time.

    Edge cases: start()/run() while a sync runs do nothing and return False/None; get_json is injectable
    (tests pass a fake, no network)."""

    def __init__(self, store, replays_dir, get_json=api.get_json, team_id=importer.TEAM_ID):
        self.store, self.replays_dir, self.get_json, self.team_id = store, replays_dir, get_json, team_id
        self._lock = threading.Lock()

    @property
    def running(self):
        """True while a sync holds the lock."""
        return self._lock.locked()

    def start(self):
        """Start a sync in a background thread. Returns False (and does nothing) if one is already running."""
        if not self._lock.acquire(blocking=False):
            return False
        threading.Thread(target=self._run_locked, name="stats-sync", daemon=True).start()
        return True

    def run(self):
        """Run a sync in this thread and return its summary dict, or None if one is already running."""
        if not self._lock.acquire(blocking=False):
            return None
        return self._run_locked()

    def _run_locked(self):
        """The sync body; the caller holds the lock, released here.

        Edge cases: each step's failure is recorded and the next steps still run on what is stored; after
        KeyMissing the remaining API steps are skipped (same error); last_sync is written only when no step
        failed, last_error is set (one line) or cleared every run; any unexpected crash is still recorded."""
        try:
            t0 = time.monotonic()
            errors, summary = [], {}
            try:
                self._steps(errors, summary)
            except Exception as e:  # noqa: BLE001 - a crash must not leave the lock held or be silent
                errors.append(f"sync crashed: {e!r}")
            summary["duration"] = round(time.monotonic() - t0, 1)
            summary["errors"] = errors
            if not errors:
                self.store.set_meta("last_sync", datetime.now(timezone.utc).isoformat(timespec="seconds"))
            self.store.set_meta("last_error", one_line(errors))
            log(f"done in {summary['duration']}s: {summary}")
            return summary
        finally:
            self._lock.release()

    def _steps(self, errors, summary):
        """Run every step in order, appending one message per failed step to errors."""
        key_missing = False

        def api_step(name, fn):
            nonlocal key_missing
            if key_missing:
                return None
            try:
                return fn()
            except api.KeyMissing as e:
                key_missing = True
                errors.append(str(e))
            except Exception as e:  # noqa: BLE001 - network/API errors become last_error
                errors.append(f"{name}: {e}")
            return None

        summary["imported"] = importer.import_dir(self.store, self.replays_dir, self.team_id)
        summary["submissions"] = api_step("submissions", self._sync_submissions)
        summary["teams"] = api_step("leaderboard", self._sync_leaderboard)
        ids = api_step("battles", self._list_battles)
        summary["details"] = self._sync_details(ids or [], errors)
        summary["attributed"] = self.recompute_sub_ids()

    def _sync_submissions(self):
        """Store /submissions. Returns how many were stored."""
        subs = [submission_row(s) for s in self.get_json("/submissions")]
        self.store.upsert_submissions(subs)
        return len(subs)

    def _sync_leaderboard(self):
        """Store /leaderboard teams + Elo history. Returns how many teams were stored."""
        teams = [team_row(t) for t in self.get_json("/leaderboard")]
        self.store.upsert_teams(teams)
        return len(teams)

    def _list_battles(self):
        """Series ids from /battles?limit=200 (newest 200 only)."""
        return [b["id"] for b in self.get_json("/battles?limit=200")]

    def _fetch_series(self, sid):
        """Fetch and parse one series detail."""
        return importer.parse_series(self.get_json(f"/battles/{sid}"), self.team_id)

    def _sync_details(self, ids, errors):
        """Fetch details of listed series not stored complete (WORKERS threads) and store them.

        Returns {fetched, failed}. Edge cases: a failed series is skipped, reported in errors (one message for
        all failures) and retried by the next sync since it is still not complete; duplicate ids fetched once."""
        done = self.store.complete_series_ids()
        todo = list(dict.fromkeys(i for i in ids if i not in done))
        failed = []
        with cf.ThreadPoolExecutor(WORKERS) as ex:
            futs = {ex.submit(self._fetch_series, sid): sid for sid in todo}
            for fut in cf.as_completed(futs):
                try:
                    self.store.upsert_series(*fut.result())
                except Exception as e:  # noqa: BLE001
                    failed.append(f"{futs[fut]}: {e}")
        if failed:
            errors.append(f"{len(failed)} series detail(s) failed, first: {failed[0]}")
        return {"fetched": len(todo) - len(failed), "failed": len(failed)}

    def recompute_sub_ids(self):
        """Set every series' sub_id to the newest submission uploaded at or before its request time.

        Returns how many series got a version. Edge cases: series before the first upload (or with no
        requested_at) get None; with no submissions stored every sub_id becomes None."""
        index = version_index(self.store.submissions())
        mapping = {s["id"]: version_at(index, s["requested_at"]) for s in self.store.series()}
        self.store.set_sub_ids(mapping)
        return sum(v is not None for v in mapping.values())
