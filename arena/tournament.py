#!/usr/bin/env python3
"""Round-robin tournament harness for UNSW Battlecode bots.

Plays every unordered pair of the listed bots on every selected map, in both
colour orders, ``--repeats`` times each, via ``unswbc run``.  Results go to
``arena/results/<timestamp>[-tag].json`` and ``.md`` (plus ``latest.*`` copies).

    env -u PYTHONPATH ../.venv/bin/python arena/tournament.py bots/claudebots/claudebot1 bots/starterbot \\
        --maps arena,default_small --jobs 6 --tag smoke

Stdlib only.  The pure functions (``parse_result``, ``build_schedule``,
``summarize``, ``render_markdown``) are engine-free and unit tested.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as _dt
import itertools
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import tempfile
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "arena" / "results"
MAPS_DIR = ROOT / "maps"
UNSWBC = shutil.which("unswbc") or str(Path.home() / ".local" / "bin" / "unswbc")
# The Python of the uv tool environment that has `unswbc` installed. When it exists,
# matches run through arena/unswbc_lengths.py, which is `unswbc` plus a LENGTHS line
# per team (final longest, total, alive, peak).
UNSWBC_PY = Path.home() / ".local" / "share" / "uv" / "tools" / "unswbc" / "bin" / "python"
LENGTHS_WRAPPER = Path(__file__).resolve().parent / "unswbc_lengths.py"

WIN_POINTS = 1.0
DRAW_POINTS = 0.5

# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------

_RESULT_RE = re.compile(
    r"^(?:team\s+(?P<team>[AB])\s+wins|(?P<draw>draw))\s+after\s+(?P<rounds>\d+)\s+rounds?"
    r"(?P<rest>.*)$"
)
_ELAPSED_RE = re.compile(r"\((?P<secs>\d+(?:\.\d+)?)s\)\s*$")
_EVENT_RE = re.compile(r"^round\s+(?P<round>\d+):\s+bot\s+(?P<bot>\d+)\s+\(team\s+(?P<team>[AB])\)\s+(?P<what>.*)$")
_DEATH_RE = re.compile(r"^died:\s*(?P<reason>.*?)\s*$")
_LENGTHS_RE = re.compile(r"^LENGTHS team=(?P<team>[AB]) longest=(?P<longest>\d+) total=(?P<total>\d+) "
                         r"alive=(?P<alive>\d+) peak=(?P<peak>\d+)")
_POINTS_RE = re.compile(r"^points\s+(?P<points>\d+)(?:\s+memory\s+(?P<memory>\d+))?\s*$")
_IGNORED_EVENTS = ("stdout:", "stderr:")


def _parse_result_line(line: str) -> dict | None:
    m = _RESULT_RE.match(line.strip())
    if not m:
        return None
    rest = m.group("rest").strip()
    elapsed = None
    em = _ELAPSED_RE.search(rest)
    if em:
        elapsed = float(em.group("secs"))
        rest = rest[: em.start()].strip()
    reason = rest.strip()
    if reason.startswith("(") and reason.endswith(")"):
        reason = reason[1:-1].strip()
    return {
        "winner": "draw" if m.group("draw") else m.group("team"),
        "rounds": int(m.group("rounds")),
        "reason": reason,
        "elapsed": elapsed,
    }


def parse_result(text: str) -> dict:
    """Parse the stdout of one ``unswbc run`` into a dict.

    Keys: ``winner`` ("A", "B", "draw" or None when no result line was found),
    ``rounds``, ``reason``, ``elapsed`` (engine-reported seconds), ``deaths``
    (list of {round, bot, team, reason}), ``points`` ({"A": [...], "B": [...]}
    from ``--sandbox -v`` output), ``events`` (other per-bot notices such as
    "exceeded CPU limit") and ``dragons`` ({"A": n, "B": n}: distinct bot ids that
    appear in any per-bot line; with ``-v`` every dragon that ever took a turn prints
    one, so this is the number of dragons each team fielded, split children included).
    Never raises on garbage input.
    """
    out: dict = {
        "winner": None,
        "rounds": None,
        "reason": None,
        "elapsed": None,
        "deaths": [],
        "points": {"A": [], "B": []},
        "events": [],
        "dragons": {"A": 0, "B": 0},
        "lengths": {},
    }
    ids: dict = {"A": set(), "B": set()}
    block = None     # (round, bot, team, "stdout"/"stderr", reported) while inside a -v output block
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            block = None
            continue
        if line.startswith("running round"):
            continue
        if block is not None and not _EVENT_RE.match(line):
            # a line a bot printed: a traceback on stderr, or our bots' `LOG ERROR` line
            # (main.py prints it when the decision pipeline raised) on stdout
            rnd, bot, team, kind, reported = block
            if kind == "stderr" and not reported:
                out["events"].append({"round": rnd, "bot": bot, "team": team, "text": "stderr output",
                                      "detail": line[:200]})
                block = (rnd, bot, team, kind, True)
            elif kind == "stdout" and line.startswith("LOG ERROR"):
                words = line.split()
                out["events"].append({"round": rnd, "bot": bot, "team": team,
                                      "text": "LOG ERROR " + (words[2] if len(words) > 2 else "?"),
                                      "detail": line[:200]})
            continue
        block = None
        lm = _LENGTHS_RE.match(line)
        if lm:
            out["lengths"][lm["team"]] = {k: int(lm[k]) for k in ("longest", "total", "alive", "peak")}
            continue
        res = _parse_result_line(line)
        if res:
            out.update(res)  # last result line wins
            continue
        ev = _EVENT_RE.match(line)
        if not ev:
            continue
        rnd, bot, team, what = int(ev["round"]), int(ev["bot"]), ev["team"], ev["what"].strip()
        ids[team].add(bot)
        dm = _DEATH_RE.match(what)
        if dm:
            out["deaths"].append({"round": rnd, "bot": bot, "team": team, "reason": dm["reason"]})
            continue
        pm = _POINTS_RE.match(what)
        if pm:
            out["points"][team].append(int(pm["points"]))
            continue
        if what.startswith(_IGNORED_EVENTS):
            block = (rnd, bot, team, what[:6], False)
            continue
        out["events"].append({"round": rnd, "bot": bot, "team": team, "text": what})
    out["dragons"] = {team: len(v) for team, v in ids.items()}
    return out


# --------------------------------------------------------------------------
# Scheduling
# --------------------------------------------------------------------------


def build_schedule(bots: list[str], maps: list[str], repeats: int = 1,
                   paths: dict[str, str] | None = None) -> list[dict]:
    """Every unordered pair (a bot alone plays itself) x every map x both colours x repeats.

    A self-pairing is scheduled once per map per repeat, since the two colour
    orders would be identical.  ``bots`` are display names; ``paths`` maps a
    display name to the project directory passed to ``unswbc`` (default: the
    name itself), stored per match as ``pathA``/``pathB``.
    """
    bots = list(dict.fromkeys(bots))  # dedupe, keep order
    pairs = list(itertools.combinations(bots, 2)) if len(bots) > 1 else [(bots[0], bots[0])]
    schedule = []
    for rep in range(1, max(1, repeats) + 1):
        for map_name in maps:
            for x, y in pairs:
                orders = [(x, y)] if x == y else [(x, y), (y, x)]
                for bot_a, bot_b in orders:
                    match = {
                        "index": len(schedule),
                        "map": map_name,
                        "botA": bot_a,
                        "botB": bot_b,
                        "repeat": rep,
                    }
                    if paths:
                        match["pathA"] = paths.get(bot_a, bot_a)
                        match["pathB"] = paths.get(bot_b, bot_b)
                    schedule.append(match)
    return schedule


def display_names(bot_paths: list[str]) -> list[str]:
    """Folder basenames for the leaderboard (``arena/refbots/greedy`` -> ``greedy``).

    A basename shared by two different paths keeps the full path for both, so
    names stay unique.
    """
    bases = [Path(p.rstrip("/")).name or p for p in bot_paths]
    return [b if bases.count(b) == 1 else p for b, p in zip(bases, bot_paths)]


# --------------------------------------------------------------------------
# Running
# --------------------------------------------------------------------------


def build_command(match: dict, *, sandbox: bool, replay_path: Path | None) -> list[str]:
    # botA/botB are display names; pathA/pathB (when present) are the project directories.
    path_a = match.get("pathA", match["botA"])
    path_b = match.get("pathB", match["botB"])
    # -v always: its per-dragon lines are how dragons are counted (parse_result); it
    # does not slow a match down measurably.
    runner = [str(UNSWBC_PY), str(LENGTHS_WRAPPER)] if UNSWBC_PY.exists() else [UNSWBC]
    # a match may carry its own map folder ("mapdir", from --mapdir); default maps/
    mapdir = Path(match.get("mapdir") or MAPS_DIR)
    cmd = runner + ["run", "-v", str(mapdir / f"{match['map']}.map"), path_a, path_b]
    if replay_path is None:
        cmd.append("--no-replay")
    else:
        cmd += ["-o", str(replay_path)]
    if sandbox:
        cmd.append("--sandbox")
    return cmd


def _team_bot(match: dict, team: str | None) -> str | None:
    return {"A": match["botA"], "B": match["botB"]}.get(team or "")


def run_match(match: dict, *, sandbox: bool = False, replay_path: Path | None = None,
              timeout: float = 600.0, env: dict | None = None) -> dict:
    """Play one match with ``unswbc run`` and return a full record.

    Never raises: crashes, timeouts and missing result lines become
    ``record["error"]`` (a string) with ``winner`` left as None.
    """
    # Each match plays private copies of its bots: unswbc builds into the project's
    # `.unswbc-build/`, and parallel matches of one bot raced on that folder.
    workdir = Path(tempfile.mkdtemp(prefix="arena-"))
    private = dict(match)
    for key in ("A", "B"):
        src = ROOT / match.get(f"path{key}", match[f"bot{key}"])
        dst = workdir / key / src.name
        if not dst.parent.exists():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".unswbc-build", "__pycache__"))
        private[f"path{key}"] = str(dst)
    try:
        return _run_match(match, private, sandbox=sandbox, replay_path=replay_path,
                          timeout=timeout, env=env)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def _run_match(match: dict, private: dict, *, sandbox: bool, replay_path: Path | None,
               timeout: float, env: dict | None) -> dict:
    cmd = build_command(private, sandbox=sandbox, replay_path=replay_path)
    record = dict(match)
    record.update({
        "command": cmd,
        "winner": None,
        "winner_bot": None,
        "rounds": None,
        "reason": None,
        "elapsed": None,
        "duration": None,
        "deaths": [],
        "events": [],
        "points": {},
        "dragons": {},
        "lengths": {},
        "error": None,
        "returncode": None,
        "replay": str(replay_path) if replay_path else None,
        "started": _dt.datetime.now().isoformat(timespec="seconds"),
    })
    start = time.monotonic()
    try:
        proc = subprocess.run(
            cmd, cwd=str(ROOT), env=env or os.environ.copy(), capture_output=True,
            text=True, timeout=timeout, check=False,
        )
        text = proc.stdout + "\n" + proc.stderr
        record["returncode"] = proc.returncode
    except subprocess.TimeoutExpired as exc:
        record["duration"] = round(time.monotonic() - start, 2)
        record["error"] = f"timeout after {timeout:.0f}s"
        record["output_tail"] = _tail(_decode(exc.stdout) + "\n" + _decode(exc.stderr))
        return record
    except OSError as exc:  # unswbc missing, permission problems, ...
        record["duration"] = round(time.monotonic() - start, 2)
        record["error"] = f"failed to launch: {exc}"
        return record
    record["duration"] = round(time.monotonic() - start, 2)
    parsed = parse_result(text)
    return _fill_from_parsed(record, parsed, text)


def _fill_from_parsed(record: dict, parsed: dict, text: str) -> dict:
    match = {"botA": record["botA"], "botB": record["botB"]}
    record["deaths"] = [dict(d, bot_name=_team_bot(match, d["team"])) for d in parsed["deaths"]]
    record["events"] = [dict(e, bot_name=_team_bot(match, e["team"])) for e in parsed["events"]]
    dragons = parsed.get("dragons") or {}
    lengths = parsed.get("lengths") or {}
    record["lengths"] = {team: dict(v, bot_name=_team_bot(match, team)) for team, v in lengths.items()}
    if record["botA"] == record["botB"]:
        record["dragons"] = {f"{record['botA']} ({team})": n for team, n in dragons.items() if n}
    else:
        record["dragons"] = {_team_bot(match, team): n for team, n in dragons.items() if n}
    record["points"] = {
        _team_bot(match, team): _points_stats(vals)
        for team, vals in parsed["points"].items() if vals
    } if parsed["points"] else {}
    # Self-play collapses both teams onto one name; keep both series then.
    if record["botA"] == record["botB"] and any(parsed["points"].values()):
        record["points"] = {
            f"{record['botA']} ({team})": _points_stats(vals)
            for team, vals in parsed["points"].items() if vals
        }
    if parsed["winner"] is None:
        record["error"] = "no result line" if record["returncode"] == 0 else \
            f"exit code {record['returncode']}"
        record["output_tail"] = _tail(text)
        return record
    record["winner"] = parsed["winner"]
    record["winner_bot"] = None if parsed["winner"] == "draw" else _team_bot(match, parsed["winner"])
    record["rounds"] = parsed["rounds"]
    record["reason"] = parsed["reason"]
    record["elapsed"] = parsed["elapsed"]
    return record


def _points_stats(vals: list[int]) -> dict:
    return {"max": max(vals), "mean": round(statistics.fmean(vals), 1), "turns": len(vals)}


def _decode(b) -> str:
    if b is None:
        return ""
    return b.decode("utf-8", "replace") if isinstance(b, bytes) else str(b)


def _tail(text: str, lines: int = 30) -> str:
    kept = [ln for ln in text.splitlines() if not ln.startswith("running round")]
    return "\n".join(kept[-lines:])


def run_schedule(schedule: list[dict], *, jobs: int, sandbox: bool, replay_dir: Path | None,
                 timeout: float, env: dict, progress=lambda line: print(line, flush=True)) -> list[dict]:
    """Run all matches with a thread pool; records come back in schedule order."""
    records: list[dict | None] = [None] * len(schedule)
    total = len(schedule)

    def _replay_path(m: dict) -> Path | None:
        if replay_dir is None:
            return None
        return replay_dir / f"{m['index']:03d}-{m['map']}-{m['botA']}-vs-{m['botB']}-r{m['repeat']}.replay"

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        futures = {
            pool.submit(run_match, m, sandbox=sandbox, replay_path=_replay_path(m),
                        timeout=timeout, env=env): m
            for m in schedule
        }
        done = 0
        for fut in concurrent.futures.as_completed(futures):
            m = futures[fut]
            try:
                rec = fut.result()
            except Exception as exc:  # belt and braces: never lose a slot
                rec = dict(m, winner=None, error=f"harness exception: {exc!r}", deaths=[],
                           events=[], points={}, rounds=None, reason=None, duration=None)
            records[m["index"]] = rec
            done += 1
            progress(f"[{done}/{total}] {_describe(rec)}")
    return [r for r in records if r is not None]


def _describe(rec: dict) -> str:
    head = f"{rec['map']}: {rec['botA']} (A) vs {rec['botB']} (B)"
    if rec.get("error"):
        return f"{head} -> ERROR: {rec['error']}"
    if rec["winner"] == "draw":
        return f"{head} -> draw after {rec['rounds']} rounds ({rec['reason']})"
    return f"{head} -> {rec['winner_bot']} wins as {rec['winner']} after {rec['rounds']} rounds ({rec['reason']})"


# --------------------------------------------------------------------------
# Summaries
# --------------------------------------------------------------------------


def _points_for_team(rec: dict, team: str) -> float:
    """Tournament points the side playing as ``team`` ("A"/"B") earned in this record."""
    if rec["winner"] == "draw":
        return DRAW_POINTS
    return WIN_POINTS if rec["winner"] == team else 0.0


def _new_stats() -> dict:
    return {"played": 0, "wins": 0, "draws": 0, "losses": 0, "points": 0.0, "win_rate": 0.0}


def _add_outcome(stats: dict, pts: float) -> None:
    stats["played"] += 1
    stats["points"] += pts
    if pts == WIN_POINTS:
        stats["wins"] += 1
    elif pts == DRAW_POINTS:
        stats["draws"] += 1
    else:
        stats["losses"] += 1
    stats["win_rate"] = round(stats["wins"] / stats["played"], 3) if stats["played"] else 0.0


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a success rate of ``successes`` out of ``n``
    (95% with the default ``z``).  ``n == 0`` gives ``(0.0, 1.0)``: nothing is known."""
    if n <= 0:
        return 0.0, 1.0
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def summarize(records: list[dict]) -> dict:
    """Aggregate match records into leaderboard / head-to-head / per-map / deaths / sandbox tables."""
    bots: list[str] = []
    for r in records:
        for b in (r["botA"], r["botB"]):
            if b not in bots:
                bots.append(b)
    maps = list(dict.fromkeys(r["map"] for r in records))

    leaderboard = {b: _new_stats() for b in bots}
    colour = {b: {"A": _new_stats(), "B": _new_stats()} for b in bots}
    h2h = {b: {o: _new_stats() for o in bots if o != b} for b in bots}
    per_map = {m: {b: {"points": 0.0, "played": 0} for b in bots} for m in maps}
    deaths = {b: {} for b in bots}
    events = {b: {} for b in bots}
    dragons = {b: 0 for b in bots}
    sandbox = {b: {"max": None, "mean": None, "turns": 0, "_weighted": 0.0} for b in bots}
    errors = []

    for r in records:
        if r.get("error"):
            errors.append({k: r.get(k) for k in ("index", "map", "botA", "botB", "repeat", "error")})
        for d in r.get("deaths", []):
            name = d.get("bot_name") or _team_bot(r, d.get("team"))
            if name in deaths:
                deaths[name][d["reason"]] = deaths[name].get(d["reason"], 0) + 1
        for e in r.get("events", []):
            name = e.get("bot_name") or _team_bot(r, e.get("team"))
            if name in events:
                events[name][e["text"]] = events[name].get(e["text"], 0) + 1
        for name, n in (r.get("dragons") or {}).items():
            base = name.split(" (")[0]
            if base in dragons:
                dragons[base] += n
        for name, st in (r.get("points") or {}).items():
            base = name.split(" (")[0]
            if base not in sandbox:
                continue
            sb = sandbox[base]
            sb["max"] = st["max"] if sb["max"] is None else max(sb["max"], st["max"])
            sb["_weighted"] += st["mean"] * st["turns"]
            sb["turns"] += st["turns"]
        if r.get("error") or r.get("winner") is None:
            continue
        sides = {"A": r["botA"], "B": r["botB"]}
        for team, bot in sides.items():
            pts = _points_for_team(r, team)
            _add_outcome(leaderboard[bot], pts)
            _add_outcome(colour[bot][team], pts)
            per_map[r["map"]][bot]["points"] += pts
            per_map[r["map"]][bot]["played"] += 1
            other = sides.get("B" if team == "A" else "A")
            if other is not None and other != bot:
                _add_outcome(h2h[bot][other], pts)

    for st in leaderboard.values():
        st["win_rate_ci"] = [round(x, 3) for x in wilson_interval(st["wins"], st["played"])]
    for sb in sandbox.values():
        sb["mean"] = round(sb["_weighted"] / sb["turns"], 1) if sb["turns"] else None
        del sb["_weighted"]
    has_sandbox = any(sb["turns"] for sb in sandbox.values())

    ranking = sorted(bots, key=lambda b: (-leaderboard[b]["points"], -leaderboard[b]["wins"], b))
    return {
        "bots": bots,
        "maps": maps,
        "ranking": ranking,
        "leaderboard": leaderboard,
        "by_colour": colour,
        "head_to_head": h2h,
        "per_map": per_map,
        "deaths": deaths,
        "events": events,
        "dragons": dragons,
        "sandbox": sandbox if has_sandbox else {},
        "matches": len(records),
        "errors": errors,
        "games": [_game_row(r) for r in records],
    }


def _game_row(r: dict) -> dict:
    """One match for the Games table: sides, winner, and each side's final lengths."""
    ln = r.get("lengths") or {}
    return {"map": r["map"], "botA": r["botA"], "botB": r["botB"], "repeat": r.get("repeat"),
            "winner_bot": r.get("winner_bot") or ("draw" if r.get("winner") == "draw" else None),
            "rounds": r.get("rounds"), "reason": r.get("reason"),
            "A": ln.get("A"), "B": ln.get("B")}


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------


def _fmt_pts(x: float) -> str:
    return f"{x:g}"


def _dash(x) -> str:
    return "-" if x is None else str(x)


def _fmt_ci(ci) -> str:
    """``[0.37, 0.68]`` -> ``37–68%`` (whole percents, en dash); ``-`` when missing."""
    if not ci:
        return "-"
    return f"{round(100 * ci[0])}–{round(100 * ci[1])}%"


def _table(header: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(c) for c in row) + " |")
    return "\n".join(lines)


def render_leaderboard(summary: dict) -> str:
    sb = summary.get("sandbox") or {}
    header = ["#", "bot", "played", "wins", "draws", "losses", "points", "win rate", "95% CI",
              "pts as A", "pts as B"]
    if sb:
        header += ["max CPU pts/turn", "mean CPU pts/turn"]
    rows = []
    for i, bot in enumerate(summary["ranking"], 1):
        s = summary["leaderboard"][bot]
        c = summary["by_colour"][bot]
        row = [i, bot, s["played"], s["wins"], s["draws"], s["losses"], _fmt_pts(s["points"]),
               f"{100 * s['win_rate']:.1f}%", _fmt_ci(s.get("win_rate_ci")),
               _fmt_pts(c["A"]["points"]), _fmt_pts(c["B"]["points"])]
        if sb:
            row += [_dash(sb[bot]["max"]), _dash(sb[bot]["mean"])]
        rows.append(row)
    return _table(header, rows)


def render_markdown(summary: dict, meta: dict | None = None) -> str:
    meta = meta or {}
    parts = [f"# Tournament {meta.get('timestamp', '')} {meta.get('tag') or ''}".rstrip()]
    if meta:
        bits = [f"bots: {', '.join(summary['bots'])}", f"maps: {', '.join(summary['maps'])}",
                f"repeats: {meta.get('repeats', 1)}", f"matches: {summary['matches']}",
                f"errors: {len(summary['errors'])}"]
        if meta.get("sandbox"):
            bits.append("sandbox: yes")
        if meta.get("wall_seconds") is not None:
            bits.append(f"wall time: {meta['wall_seconds']:.1f}s")
        parts.append("\n".join(f"- {b}" for b in bits))

    parts.append("## Leaderboard\n\nwin = 1, draw = 0.5. Points as A/B show colour dependence.\n\n"
                 + render_leaderboard(summary))

    bots = summary["ranking"]
    if len(bots) > 1:
        rows = []
        for b in bots:
            row = [b]
            for o in bots:
                if o == b:
                    row.append("-")
                else:
                    s = summary["head_to_head"][b][o]
                    row.append(f"{s['wins']}-{s['draws']}-{s['losses']} ({_fmt_pts(s['points'])})")
            rows.append(row)
        parts.append("## Head to head\n\nrow vs column: wins-draws-losses (points).\n\n"
                     + _table(["bot \\ vs"] + bots, rows))

    rows = []
    for m in summary["maps"]:
        row = [m]
        for b in bots:
            pm = summary["per_map"][m][b]
            row.append(f"{_fmt_pts(pm['points'])}/{pm['played']}")
        rows.append(row)
    parts.append("## Per map\n\npoints / games played.\n\n" + _table(["map"] + bots, rows))

    reasons = sorted({r for d in summary["deaths"].values() for r in d})
    if reasons:
        rows = [[b] + [summary["deaths"][b].get(r, 0) for r in reasons]
                + [sum(summary["deaths"][b].values())] for b in bots]
        parts.append("## Deaths by reason\n\n" + _table(["bot"] + reasons + ["total"], rows))
    else:
        parts.append("## Deaths by reason\n\nNo deaths recorded.")

    dragons = summary.get("dragons") or {}
    if any(dragons.values()):
        rows = []
        for b in bots:
            n = dragons.get(b, 0)
            hits = summary["deaths"][b].get("hit itself", 0)
            rows.append([b, n, hits, f"{hits / n:.3f}" if n else "-"])
        parts.append("## Dragons\n\ndragons fielded (split children included) and \"hit itself\" "
                     "deaths per dragon.\n\n"
                     + _table(["bot", "dragons", "hit itself", "self-hits per dragon"], rows))

    notices = sorted({t for e in summary.get("events", {}).values() for t in e})
    if notices:
        rows = [[b] + [summary["events"][b].get(t, 0) for t in notices] for b in bots]
        parts.append("## Other notices\n\nengine lines such as `exceeded CPU limit`, counted per bot.\n\n"
                     + _table(["bot"] + notices, rows))

    if summary.get("sandbox"):
        rows = [[b, _dash(summary["sandbox"][b]["max"]), _dash(summary["sandbox"][b]["mean"]),
                 summary["sandbox"][b]["turns"]] for b in bots]
        parts.append("## Sandbox CPU points\n\n" + _table(["bot", "max/turn", "mean/turn", "turns sampled"], rows))

    games = summary.get("games") or []
    if any(g["A"] or g["B"] for g in games):
        def fmt(v):
            return "-" if not v else f"{v['longest']}/{v['total']}/{v['alive']}/{v['peak']}"
        rows = [[g["map"], g["botA"], g["botB"], _dash(g["winner_bot"]), _dash(g["rounds"]),
                 _dash(g["reason"]), fmt(g["A"]), fmt(g["B"])] for g in games]
        parts.append("## Games\n\nlengths at the end as longest/total/alive/peak (peak: the longest "
                     "any dragon of that side was at any round).\n\n"
                     + _table(["map", "A", "B", "winner", "rounds", "reason", "A lengths", "B lengths"], rows))

    if summary["errors"]:
        rows = [[e["index"], e["map"], e["botA"], e["botB"], e["repeat"], e["error"]] for e in summary["errors"]]
        parts.append("## Errors\n\n" + _table(["#", "map", "A", "B", "rep", "error"], rows))

    return "\n\n".join(parts) + "\n"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def available_maps(mapdir: Path = MAPS_DIR) -> list[str]:
    return sorted(p.stem for p in Path(mapdir).glob("*.map"))


def resolve_mapdir(spec: str | None) -> Path:
    """The folder maps are read from: `spec` relative to the repo root (or absolute),
    default maps/. Exits with a message if it is not a directory."""
    if not spec:
        return MAPS_DIR
    path = Path(spec)
    if not path.is_absolute():
        path = ROOT / path
    if not path.is_dir():
        raise SystemExit(f"map directory not found: {path}")
    return path.resolve()


def resolve_maps(spec: str, mapdir: Path = MAPS_DIR) -> list[str]:
    mapdir = Path(mapdir)
    if spec.strip().lower() == "all":
        names = available_maps(mapdir)
        if not names:
            raise SystemExit(f"no .map files in {mapdir}")
        return names
    names = []
    for raw in spec.split(","):
        name = raw.strip()
        if not name:
            continue
        name = name[:-4] if name.endswith(".map") else name
        if not (mapdir / f"{name}.map").exists():
            raise SystemExit(f"unknown map '{name}'; available: {', '.join(available_maps(mapdir))}")
        names.append(name)
    if not names:
        raise SystemExit("no maps selected")
    return names


def match_env() -> dict:
    """The environment each match runs in: ours minus PYTHONPATH (the ROS install
    pollutes it) and minus FORCE_COLOR / CLICOLOR_FORCE, which make unswbc colour its
    result line so ``parse_result`` finds no result line in any match."""
    env = os.environ.copy()
    for key in ("PYTHONPATH", "FORCE_COLOR", "CLICOLOR_FORCE"):
        env.pop(key, None)
    env.setdefault("UNSWBC_PYTHON", sys.executable)
    return env


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("bots", nargs="+",
                    help="bot project directories, relative to the repo root (e.g. bots/gptbot, arena/refbots/greedy)")
    ap.add_argument("--maps", default="all", help="'all' or comma-separated map names (default all)")
    ap.add_argument("--mapdir", default=None,
                    help="folder to read the maps from, relative to the repo root (default maps/), "
                         "e.g. arena/genmaps")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--sandbox", action="store_true", help="run in the judge's sandbox and collect CPU points")
    ap.add_argument("--replays", action="store_true", help="write a .replay per match under arena/results/")
    ap.add_argument("--tag", default="", help="suffix for the output file names")
    ap.add_argument("--timeout", type=float, default=600.0, help="seconds per match")
    return ap.parse_args(argv)


def write_outputs(records: list[dict], summary: dict, meta: dict) -> tuple[Path, Path]:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stem = meta["timestamp"] + (f"-{meta['tag']}" if meta.get("tag") else "")
    json_path = RESULTS_DIR / f"{stem}.json"
    md_path = RESULTS_DIR / f"{stem}.md"
    json_path.write_text(json.dumps({"meta": meta, "summary": summary, "records": records}, indent=2))
    md_path.write_text(render_markdown(summary, meta))
    shutil.copyfile(json_path, RESULTS_DIR / "latest.json")
    shutil.copyfile(md_path, RESULTS_DIR / "latest.md")
    return json_path, md_path


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    for bot in args.bots:
        if not (ROOT / bot).is_dir():
            print(f"bot directory not found: {ROOT / bot}", file=sys.stderr)
            return 2
    mapdir = resolve_mapdir(args.mapdir)
    maps = resolve_maps(args.maps, mapdir)
    tag = re.sub(r"[^A-Za-z0-9_.-]+", "-", args.tag).strip("-")
    timestamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    names = display_names(args.bots)
    schedule = build_schedule(names, maps, args.repeats, paths=dict(zip(names, args.bots)))
    if mapdir != MAPS_DIR:
        for m in schedule:
            m["mapdir"] = str(mapdir)

    replay_dir = None
    if args.replays:
        replay_dir = RESULTS_DIR / (timestamp + (f"-{tag}" if tag else "") + "-replays")
        replay_dir.mkdir(parents=True, exist_ok=True)

    print(f"{len(schedule)} matches: bots={names} maps={maps} repeats={args.repeats} "
          f"jobs={args.jobs} sandbox={args.sandbox}")
    t0 = time.monotonic()
    records = run_schedule(schedule, jobs=args.jobs, sandbox=args.sandbox, replay_dir=replay_dir,
                           timeout=args.timeout, env=match_env())
    wall = time.monotonic() - t0
    summary = summarize(records)
    meta = {
        "timestamp": timestamp, "tag": tag, "bots": names, "bot_paths": args.bots, "maps": maps, "repeats": args.repeats,
        "mapdir": str(mapdir), "jobs": args.jobs, "sandbox": args.sandbox, "replays": str(replay_dir) if replay_dir else None,
        "timeout": args.timeout, "wall_seconds": round(wall, 1), "unswbc": UNSWBC,
        "python": match_env().get("UNSWBC_PYTHON"),
    }
    json_path, md_path = write_outputs(records, summary, meta)
    print()
    print(render_leaderboard(summary))
    if summary["errors"]:
        print(f"\n{len(summary['errors'])} match(es) errored; see the Errors section in the report.")
    print(f"\nwrote {json_path}\nwrote {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
