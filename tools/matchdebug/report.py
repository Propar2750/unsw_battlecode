"""Writes the viewer: <out>/index.html (the static viewer.html) + <out>/data/game.js + one data/trace_d<id>.js
per dragon, loaded by the page with <script> tags so it opens straight from disk (file://, no server).

game.js sets ``window.MD`` to:
- ``meta``: game id, map, size, teams and names, our team, ref, summary of the check, pearl-timer note;
- ``map``: kelp edges ``[x, y, side]`` and portals ``[id, x1, y1, side1, x2, y2, side2]``;
- ``init``: the map's dragons ``[id, team, facing, [[x, y]...]]``;
- ``rounds``: per round, its events as short arrays (the viewer replays them to draw any moment):
    ``["t", id]`` turn start, ``["u", id, facing, hx, hy, tx, ty]`` step, ``["s", parent, child, team, facing,
    parentBody, childBody]`` split, ``["d", id, reason]`` death, ``["p", x, y, 0|1]`` pearl,
    ``["r", sender, dir, ox, oy, ex, ey, hitId|null, kind|null]`` sonar ray, ``["a", id, actionText]`` action;
- ``turns``: our team's turns in order: round, dragon, event index of its turn start in that round, status
  (ok / diff / tle), sim and replay actions, LOG lines, indicator, drawings, sonar sent / heard / echoes, the
  number of guessed pearl timers in view, and the process folder (for lldb);
- ``fns``: function names for the call trees.
trace_d<id>.js calls ``MD.addTrace(id, {turnIndex: [steps...]})``; a step is ``[fn, calls, microseconds,
[children]]`` (see trace_rt.cpp; std:: frames are folded into their callers, see sim.py).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from tools.replayview.model import Match

HERE = Path(__file__).resolve().parent


def _act(a) -> str:
    if a is None:
        return "none"
    if a.kind == "move":
        return "MOVE " + "".join(a.steps)
    if a.kind == "split":
        return f"SPLIT {a.child_segment_count}"
    return a.kind.upper()


def _event(e) -> list | None:
    t = e.type
    if t == "turn_start":
        return ["t", e.id]
    if t == "dragon_update":
        return ["u", e.id, e.facing, *e.head, *e.tail]
    if t == "dragon_split":
        return ["s", e.parent_id, e.child_id, e.team, e.child_facing, [list(p) for p in e.parent_body],
                [list(p) for p in e.child_body]]
    if t == "dragon_death":
        return ["d", e.id, e.reason]
    if t == "tile_change":
        return ["p", *e.tile, 1 if e.has_pearl else 0]
    if t == "sonar_ping":
        return ["r", e.sender_id, e.direction, *e.origin, *e.end, e.hit_id, e.hit_kind]
    if t == "dragon_action":
        return ["a", e.id, _act(e.action) + (" (TLE)" if e.tle else "")]
    return None


def act_text(a: dict | None) -> str:
    if not a:
        return "none"
    if a["kind"] == "move":
        return "MOVE " + a["steps"]
    if a["kind"] == "split":
        return f"SPLIT {a['count']}"
    return a["kind"].upper()


def write(out: Path, match: Match, result: dict, meta: dict, guessed: list[int]) -> Path:
    data_dir = out / "data"
    if data_dir.exists():
        shutil.rmtree(data_dir)
    data_dir.mkdir(parents=True)
    shutil.copy(HERE / "viewer.html", out / "index.html")
    info = match.map
    rounds = []
    for r in match.rounds:
        evs = [x for x in (_event(e) for e in r.events) if x is not None]
        rounds.append([r.round, evs])
    # event index (within the compact list) of each turn start, per round and dragon
    tstart = {}
    for rnum, evs in rounds:
        for i, ev in enumerate(evs):
            if ev[0] == "t":
                tstart[(rnum, ev[1])] = i
    turns = []
    traces: dict[int, dict[int, list]] = {}
    for i, t in enumerate(result["turns"]):
        turns.append({
            "r": t["round"], "d": t["dragon"], "ev": tstart.get((t["round"], t["dragon"]), 0), "st": t["status"],
            "sim": act_text(t["sim"]["action"]) + (" (crashed)" if t["sim"].get("crash") else ""),
            "rep": act_text(t["replay"]["action"]), "tle": t["replay"]["tle"],
            "ins": t["replay"]["instructions"], "exc": t["replay"]["exceeded"],
            "logs": t["sim"]["logs"], "ind": t["sim"]["indicator"], "draw": t["sim"]["draws"],
            "son": t["sim"]["sonar"], "ping": t["replay"]["pings"], "son_ok": t["sonar_ok"],
            "msgs": t["msgs"], "ech": t["echoes"], "len": t["length"], "head": t["head"], "new": t["new"],
            "died": t["replay"]["died"], "proc": t["proc"], "guess": guessed[i], "tr": bool(t["trace"]),
        })
        if t["trace"]:
            traces.setdefault(t["dragon"], {})[i] = t["trace"]
    md = {
        "meta": {**meta, "width": info.width, "height": info.height, "map": info.name, "symmetry": info.symmetry,
                 "summary": result["summary"], "winner": match.result.winner, "end_reason": match.result.end_reason},
        "map": {
            "kelp": [[e.x, e.y, e.side] for e in info.kelp_edges],
            "portals": [[p.id, p.ends[0].x, p.ends[0].y, p.ends[0].side, p.ends[1].x, p.ends[1].y, p.ends[1].side]
                        for p in info.portals],
        },
        "init": [[d.id, d.team, d.facing, [list(p) for p in d.body]] for d in match.initial_state.dragons],
        "rounds": rounds,
        "turns": turns,
        "fns": result["fn_names"],
        "traced": sorted(traces),
    }
    (data_dir / "game.js").write_text("window.MD = " + json.dumps(md, separators=(",", ":")) + ";\n")
    for did, tr in traces.items():
        (data_dir / f"trace_d{did}.js").write_text(
            f"MD.addTrace({did}," + json.dumps(tr, separators=(",", ":")) + ");\n")
    return out / "index.html"
