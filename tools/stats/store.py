"""SQLite store for the stats site: schema, upserts and reads (one row per thing, upsert by id).

One connection shared by every thread, guarded by a lock: the sync thread writes while request
threads read. Reads return plain dicts so stats.py never sees sqlite types.
"""
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY, name TEXT, version INTEGER, uploaded_at TEXT, status TEXT,
    description TEXT, rating INTEGER, wins INTEGER, draws INTEGER, losses INTEGER);
CREATE TABLE IF NOT EXISTS submission_maps (
    sub_id INTEGER, map TEXT, rating INTEGER, wins INTEGER, draws INTEGER, losses INTEGER,
    PRIMARY KEY (sub_id, map));
CREATE TABLE IF NOT EXISTS teams (id INTEGER PRIMARY KEY, name TEXT, elo INTEGER, rank INTEGER);
CREATE TABLE IF NOT EXISTS elo_history (team_id INTEGER, date TEXT, elo INTEGER, PRIMARY KEY (team_id, date));
CREATE TABLE IF NOT EXISTS series (
    id INTEGER PRIMARY KEY, ranked INTEGER, requested_at TEXT, completed_at TEXT, opp_id INTEGER,
    opp_name TEXT, our_elo INTEGER, opp_elo INTEGER, our_elo_change INTEGER, our_side TEXT,
    complete INTEGER, sub_id INTEGER);
CREATE TABLE IF NOT EXISTS games (id INTEGER PRIMARY KEY, series_id INTEGER, idx INTEGER, map TEXT, result TEXT);
CREATE INDEX IF NOT EXISTS games_series ON games (series_id);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""

SUB_COLS = ("id", "name", "version", "uploaded_at", "status", "description", "rating", "wins", "draws", "losses")
MAP_COLS = ("rating", "wins", "draws", "losses")
SERIES_COLS = ("id", "ranked", "requested_at", "completed_at", "opp_id", "opp_name", "our_elo", "opp_elo",
               "our_elo_change", "our_side", "complete", "sub_id")
GAME_COLS = ("id", "series_id", "idx", "map", "result")


def _upsert_sql(table, cols):
    """INSERT OR REPLACE statement with named parameters for `cols`.

    Edge cases: REPLACE rewrites the whole row, so callers always pass every column."""
    return f"INSERT OR REPLACE INTO {table} ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)})"


class Store:
    """Thread-safe wrapper over one SQLite file.

    Edge cases: path ':memory:' works (tests); the file and tables are created when missing;
    every public method takes the lock, so a long sync write blocks reads only for one statement batch."""

    def __init__(self, path):
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock, self._db:
            if path != ":memory:":
                self._db.execute("PRAGMA journal_mode=WAL")
            self._db.executescript(SCHEMA)

    def close(self):
        """Close the connection. Edge cases: later calls raise sqlite3.ProgrammingError."""
        with self._lock:
            self._db.close()

    def _write(self, fn):
        """Run fn(db) in one transaction under the lock. Edge cases: an exception rolls the whole batch back."""
        with self._lock, self._db:
            return fn(self._db)

    def _rows(self, sql, args=()):
        """All rows of a query as dicts. Edge cases: no rows -> []."""
        with self._lock:
            return [dict(r) for r in self._db.execute(sql, args)]

    # --- writes -------------------------------------------------------------------------------------

    def upsert_submissions(self, subs):
        """Upsert submissions and replace each one's map rows.

        subs: dicts with SUB_COLS plus 'maps': {map: {rating, wins, draws, losses}}.
        Edge cases: a submission whose 'maps' is empty ends with no map rows (failed builds);
        submissions missing from `subs` are kept as they are."""
        def go(db):
            for s in subs:
                db.execute(_upsert_sql("submissions", SUB_COLS), {c: s.get(c) for c in SUB_COLS})
                db.execute("DELETE FROM submission_maps WHERE sub_id = ?", (s["id"],))
                for name, m in (s.get("maps") or {}).items():
                    row = {c: m.get(c) for c in MAP_COLS} | {"sub_id": s["id"], "map": name}
                    db.execute(_upsert_sql("submission_maps", ("sub_id", "map") + MAP_COLS), row)
        self._write(go)

    def upsert_teams(self, teams):
        """Upsert teams and their Elo history points.

        teams: dicts {id, name, elo, rank, history: [{date, elo}]}.
        Edge cases: history points are upserted by (team_id, date), so old points never disappear;
        rank None (unranked team) is stored as NULL."""
        def go(db):
            db.executemany(_upsert_sql("teams", ("id", "name", "elo", "rank")),
                           [{c: t.get(c) for c in ("id", "name", "elo", "rank")} for t in teams])
            db.executemany(_upsert_sql("elo_history", ("team_id", "date", "elo")),
                           [{"team_id": t["id"], "date": h["date"], "elo": h["elo"]}
                            for t in teams for h in t.get("history") or []])
        self._write(go)

    def upsert_series(self, series, games):
        """Upsert one series row and replace its games.

        Edge cases: games are replaced as a set (deleted then inserted) so a series whose game ids change
        never keeps stale games; the series row keeps its sub_id only if the caller passes it."""
        def go(db):
            db.execute(_upsert_sql("series", SERIES_COLS), {c: series.get(c) for c in SERIES_COLS})
            db.execute("DELETE FROM games WHERE series_id = ?", (series["id"],))
            db.executemany(_upsert_sql("games", GAME_COLS), [{c: g.get(c) for c in GAME_COLS} for g in games])
        self._write(go)

    def set_sub_ids(self, mapping):
        """Set series.sub_id from {series_id: sub_id or None}. Edge cases: unknown series ids are ignored."""
        self._write(lambda db: db.executemany("UPDATE series SET sub_id = ? WHERE id = ?",
                                              [(v, k) for k, v in mapping.items()]))

    def set_meta(self, key, value):
        """Set a meta value. Edge cases: value None deletes the key."""
        if value is None:
            self._write(lambda db: db.execute("DELETE FROM meta WHERE key = ?", (key,)))
        else:
            self._write(lambda db: db.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                                              (key, str(value))))

    # --- reads --------------------------------------------------------------------------------------

    def get_meta(self, key):
        """Meta value or None when unset."""
        rows = self._rows("SELECT value FROM meta WHERE key = ?", (key,))
        return rows[0]["value"] if rows else None

    def complete_series_ids(self):
        """Ids of series stored with complete = 1. Edge cases: empty store -> empty set."""
        return {r["id"] for r in self._rows("SELECT id FROM series WHERE complete = 1")}

    def submissions(self):
        """All submissions, oldest upload first. Edge cases: NULL uploaded_at sorts first."""
        return self._rows("SELECT * FROM submissions ORDER BY uploaded_at, id")

    def submission_maps(self):
        """All (sub_id, map) rows."""
        return self._rows("SELECT * FROM submission_maps ORDER BY sub_id, map")

    def teams(self):
        """All teams (ranked ones first by rank, then unranked by Elo desc)."""
        return self._rows("SELECT * FROM teams ORDER BY rank IS NULL, rank, elo DESC, id")

    def team(self, team_id):
        """One team dict or None when unknown."""
        rows = self._rows("SELECT * FROM teams WHERE id = ?", (team_id,))
        return rows[0] if rows else None

    def history(self, team_ids):
        """{team_id: [{date, elo}] oldest first} for the given ids. Edge cases: ids without points map to []."""
        out = {t: [] for t in team_ids}
        if not out:
            return out
        marks = ", ".join("?" * len(out))
        for r in self._rows(f"SELECT team_id, date, elo FROM elo_history WHERE team_id IN ({marks}) "
                            "ORDER BY team_id, date", tuple(out)):
            out[r["team_id"]].append({"date": r["date"], "elo": r["elo"]})
        return out

    def series(self):
        """All series rows, newest request first."""
        return self._rows("SELECT * FROM series ORDER BY requested_at DESC, id DESC")

    def games(self):
        """All games rows, ordered by series then index."""
        return self._rows("SELECT * FROM games ORDER BY series_id, idx")

    def counts(self):
        """{submissions, series, games} row counts."""
        with self._lock:
            return {t: self._db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                    for t in ("submissions", "series", "games")}
