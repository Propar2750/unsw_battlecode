"""Plays one team of a replay again with a real bot binary, turn by turn, and checks every move against the
replay.

One process per dragon, as on the ladder (a split child is a fresh process, a TLE restarts one). Each turn the
process gets the stdin world.py rebuilt, and its reply is read up to ``ENDTURN``. Per turn the result holds:

- ``sim``: what the bot said: action (last ``MOVE``/``SPLIT`` wins; none = suicide, the engine's default),
  sonars (last per direction), ``LOG`` lines, indicator, drawings;
- ``replay``: what the ladder recorded: action, tle, instruction count, pings cast;
- ``sonar_ok``: every ping the replay shows for this turn was sent by the bot with the same value. The other way
  round is not checked: the engine leaves some rays out of the replay (seen on local games: the ray opposite
  the heading, which leaves from the tail, is often missing);
- ``ok``: sim action == replay action. A TLE turn on the ladder is ``tle`` (the bot was killed there, the
  replay shows suicide, our replay of it cannot be compared) and the process is restarted like the engine did;
- ``trace``: the call trees of the turn (bot-trace build only), see trace_rt.cpp.

Each process runs in its own folder under the run folder with ``stdin.txt`` (everything it was sent, for lldb),
``stderr.txt`` and ``trace.jsonl``. With ``debug`` a ``debug.flag`` is put one folder up, which turns on the
bot's DEBUG logs (config.cpp looks in the start folder and 3 parents).

Edge cases:
- A process that exits or closes stdout mid-turn is recorded as ``crash`` for that turn (action = suicide) and
  restarted on the next turn of that dragon, as the engine would.
- Processes of dead dragons are closed as soon as the dragon leaves the board.
- The replay is the truth for the board: a turn where the bot moved differently does not change later turns,
  so one divergence never cascades into fake ones; later turns show what the bot did given the real board
  (its own memory may still differ after a divergence: ``first_divergence`` is the one to trust).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path
from typing import Optional

from tools.matchdebug.world import turns

SONAR_DIRS = "NESW"


class Proc:
    def __init__(self, binary: Path, folder: Path, main_off: int):
        folder.mkdir(parents=True, exist_ok=True)
        self.folder = folder
        if main_off >= 0:
            (folder / "trace.cfg").write_text(f"{main_off:x}\n")
        self.stdin_log = open(folder / "stdin.txt", "w")
        self.stderr = open(folder / "stderr.txt", "w")
        self.p = subprocess.Popen([str(binary)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.stderr,
                                  cwd=folder, text=True, bufsize=1)
        self.trace_pos = 0

    def turn(self, text: str) -> tuple[list[str], bool]:
        """Send one turn, return (reply lines up to ENDTURN, crashed)."""
        self.stdin_log.write(text)
        self.stdin_log.flush()
        try:
            self.p.stdin.write(text)
            self.p.stdin.flush()
        except (BrokenPipeError, OSError):
            return [], True
        lines = []
        while True:
            line = self.p.stdout.readline()
            if not line:
                return lines, True
            line = line.rstrip("\n")
            if line == "ENDTURN":
                return lines, False
            lines.append(line)

    def new_trace(self) -> list:
        f = self.folder / "trace.jsonl"
        if not f.exists():
            return []
        with open(f) as fh:
            fh.seek(self.trace_pos)
            data = fh.read()
        end = data.rfind("\n") + 1
        self.trace_pos += end
        return [json.loads(l) for l in data[:end].splitlines() if l]

    def close(self):
        try:
            self.p.stdin.close()
        except OSError:
            pass
        try:
            self.p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.p.kill()
        self.stdin_log.close()
        self.stderr.close()


def parse_reply(lines: list[str]) -> dict:
    action = None
    sonar: dict[str, int] = {}
    logs, draws = [], []
    indicator = None
    for line in lines:
        cmd, _, rest = line.partition(" ")
        if cmd == "MOVE" and rest.strip():
            action = {"kind": "move", "steps": rest.strip()}
        elif cmd == "SPLIT":
            try:
                action = {"kind": "split", "count": int(rest)}
            except ValueError:
                pass
        elif cmd == "SONAR":
            p = rest.split()
            if len(p) == 2 and p[0] in SONAR_DIRS:
                sonar[p[0]] = int(p[1])
        elif cmd == "LOG":
            logs.append(rest)
        elif cmd == "INDICATOR":
            indicator = rest
        elif cmd in ("DOT", "LINE"):
            draws.append([cmd] + [int(v) for v in rest.split()])
    return {"action": action or {"kind": "suicide"}, "sonar": sonar, "logs": logs, "indicator": indicator,
            "draws": draws}


def qualified_name(demangled: str) -> str:
    """The function's qualified name without return type, template arguments or parameters:
    ``void std::__1::vector<int>::push_back(int const&)`` -> ``std::__1::vector::push_back``."""
    out, depth = [], 0
    for ch in demangled.replace("decltype(auto) ", ""):
        if ch == "<":
            depth += 1
        elif ch == ">":
            depth -= 1
        elif depth == 0:
            if ch == "(" and out and not "".join(out).endswith("operator"):
                break
            out.append(ch)
    name = "".join(out).strip().removeprefix("decltype(auto) ")
    return name.rsplit(" ", 1)[-1] if " " in name and not name.endswith("operator") else name


def is_library(demangled: str) -> bool:
    """std:: internals: folded into their caller in the call tree."""
    return qualified_name(demangled).startswith("std::")


# The helper's input parsing: shown as one node, children dropped. Its time is mostly the wait for the next
# turn's stdin, not work.
OPAQUE = ("unswbc::update", "unswbc::init", "unswbc::parse_util::")


def same_action(a: Optional[dict], b: Optional[dict]) -> bool:
    return (a or {"kind": "suicide"}) == (b or {"kind": "suicide"})


def run(match, team: str, binary: Path, clock, run_dir: Path, debug: bool = True, main_off: int = -1,
        names: Optional[dict] = None, progress=None) -> dict:
    procs_dir = run_dir / "procs"
    if procs_dir.exists():
        shutil.rmtree(procs_dir)
    procs_dir.mkdir(parents=True)
    if debug:
        (run_dir / "debug.flag").write_text("")
    elif (run_dir / "debug.flag").exists():
        (run_dir / "debug.flag").unlink()
    procs: dict[int, Proc] = {}
    started: dict[int, int] = {}
    crashed: set[int] = set()
    out_turns = []
    fn_ids: dict[int, int] = {}
    fn_names: list[str] = []
    t0 = time.time()

    def name_of(addr):
        return (names or {}).get(addr, hex(addr))

    def fold(kids):
        """Children with std:: frames replaced by their own (folded) children, same functions merged."""
        merged: dict[int, list] = {}
        for k in kids:
            addr, calls, ns, sub = k
            if is_library(name_of(addr)):
                for f in fold(sub):
                    _merge(merged, f)
            else:
                opaque = qualified_name(name_of(addr)).startswith(OPAQUE)
                _merge(merged, [addr, calls, ns, [] if opaque else fold(sub)])
        return list(merged.values())

    def _merge(merged, node):
        cur = merged.get(node[0])
        if cur is None:
            merged[node[0]] = node
        else:
            cur[1] += node[1]
            cur[2] += node[2]
            cur[3] = fold_lists(cur[3], node[3])

    def fold_lists(a, b):
        merged = {n[0]: n for n in a}
        for n in b:
            _merge(merged, n)
        return list(merged.values())

    def intern(tree):
        addr, calls, ns, kids = tree
        if addr not in fn_ids:
            fn_ids[addr] = len(fn_names)
            fn_names.append(name_of(addr))
        return [fn_ids[addr], calls, ns // 1000, [intern(k) for k in kids]]

    def steps(raw):
        out = []
        for t in raw:
            if is_library(name_of(t[0])):
                out.extend(fold(t[3]))
            else:
                out.extend(fold([t]))
        return [intern(t) for t in out]

    for ti, world in turns(match, team, clock.value):
        if ti.new_process or ti.dragon in crashed or ti.dragon not in procs:
            if ti.dragon in procs:
                procs.pop(ti.dragon).close()
            k = started.get(ti.dragon, 0)
            started[ti.dragon] = k + 1
            procs[ti.dragon] = Proc(binary, procs_dir / f"d{ti.dragon}-{k}", main_off)
            text = ti.text
            if not ti.new_process:       # restarted by us after a crash: the engine would send an init block
                text = f"ID {ti.dragon}\nTEAM {team}\nMAP {world.w} {world.h}\nUNIT_LIMIT {world.unit_limit}\n" + text
            crashed.discard(ti.dragon)
        else:
            text = ti.text
        proc = procs[ti.dragon]
        lines, crash = proc.turn(text)
        sim = parse_reply(lines)
        if crash:
            sim["action"] = {"kind": "suicide"}
            sim["crash"] = True
            crashed.add(ti.dragon)
        trace = steps(proc.new_trace())
        replay = {"action": ti.action, "tle": ti.tle, "instructions": ti.instructions, "exceeded": ti.exceeded,
                  "pings": {d: v for d, v in ti.pings}, "died": ti.died}
        status = "tle" if ti.tle else ("ok" if same_action(sim["action"], ti.action) else "diff")
        sonar_ok = None
        if ti.died is None and not ti.tle:
            sonar_ok = all(sim["sonar"].get(d) == v for d, v in ti.pings)
        out_turns.append({"round": ti.round, "dragon": ti.dragon, "new": ti.new_process, "head": list(ti.head),
                          "length": ti.length, "msgs": [str(v) for v in ti.msgs], "echoes": ti.echoes,
                          "sim": {**sim, "sonar": {d: str(v) for d, v in sim["sonar"].items()}},
                          "replay": {**replay, "pings": {d: str(v) for d, v in replay["pings"].items()}},
                          "status": status, "sonar_ok": sonar_ok, "trace": trace,
                          "proc": f"d{ti.dragon}-{started[ti.dragon] - 1}"})
        if ti.tle:
            procs.pop(ti.dragon).close()     # the engine killed it; world.py sends a fresh init block next turn
        for did in [d for d in procs if d not in world.dragons]:
            procs.pop(did).close()
        if progress:
            progress(ti.round)
    for p in procs.values():
        p.close()
    n = len(out_turns)
    diffs = [t for t in out_turns if t["status"] == "diff"]
    return {
        "turns": out_turns,
        "fn_names": fn_names,
        "summary": {
            "turns": n,
            "ok": sum(t["status"] == "ok" for t in out_turns),
            "diff": len(diffs),
            "tle": sum(t["status"] == "tle" for t in out_turns),
            "sonar_diff": sum(t["sonar_ok"] is False for t in out_turns),
            "first_divergence": {"round": diffs[0]["round"], "dragon": diffs[0]["dragon"]} if diffs else None,
            "seconds": round(time.time() - t0, 1),
            "debug": debug,
        },
    }
