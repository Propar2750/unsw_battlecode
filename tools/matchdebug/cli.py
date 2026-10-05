"""matchdebug command line. Run from the repo root with Python 3.11+ (e.g. python3.13):

    python3.13 -m tools.matchdebug run <game id | replay path> [--full-dragon ID] [--full-rounds A-B] [--html] [--open]
                                       [--ref TAG] [--team A|B] [--no-trace] [--no-debug]
    python3.13 -m tools.matchdebug lldb <game id | replay path> --dragon K --round N [--ref TAG]
    python3.13 -m tools.matchdebug selftest [--ref TAG] [--map maps/portals.map] [--seed 1]

run       Replays our side of a game with the bot binary that played it and writes <game>.debug.replay: the
          ladder replay with the bot's LOG lines, a label per turn, one line of the functions the planner
          called, the whole call tree where asked (--full-dragon / --full-rounds), and DIFF lines where the
          bot now moves differently. Open it in VS Code (the official viewer). --html adds the HTML viewer.
          A game id is looked up in ladder_replays/*/games/<id>.raw.replay (or the gzipped .replay). The replay
          names each side by the submission id that played it: ours is the one in GET /api/v1/submissions
          (cached in ladder_replays/_api/submissions.json), and its name is the git tag (tools/submit.sh).
          Without the API, the folder <subid>-<subname> is used. The
          per-dragon processes (stdin.txt for lldb, stderr.txt) go to lab/matchdebug/runs/<id>/.
          Output folder: ladder_replays/<folder>/analysis/matchdebug/<id>/.
          For a replay path give --ref and --team; output goes to lab/matchdebug/out/<name>/.
lldb      Prints the lldb command that runs dragon K's process on the exact stdin it got and stops at the
          start of its round-N turn (needs a `run` of that game first, with any options).
selftest  Plays a local game (tee bot vs the bot) with engine 1.2.9 and checks that every process's rebuilt
          stdin equals what the engine really sent, and that every move matches. Re-run after engine updates.
"""

from __future__ import annotations

import argparse
import gzip
import json
import shutil
import subprocess
import sys
import tempfile
import webbrowser
from pathlib import Path

from tools.matchdebug import build as B
from tools.matchdebug.pearls import clock_for
from tools.matchdebug.augment import augment, inserts_for
from tools.matchdebug.report import act_text, write
from tools.matchdebug.sim import run as sim_run
from tools.matchdebug.world import turns
from tools.replayview.decode import decode

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab" / "matchdebug"
LADDER = ROOT / "ladder_replays"
VSCODE = "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"   # when `code` is not on PATH


def locate(game: str) -> dict:
    """Replay bytes plus whatever the ladder folder tells: ref, our team's name, game JSON, output folder."""
    p = Path(game)
    if p.exists():
        raw = p.read_bytes()
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        return {"raw": raw, "gid": p.name.split(".")[0], "folder": None, "json": None}
    hits = sorted(LADDER.glob(f"*/games/{game}.raw.replay")) or sorted(LADDER.glob(f"*/games/{game}.replay"))
    if not hits:
        raise SystemExit(f"game {game}: not in ladder_replays/*/games/ (pull it with /ladder-pull first)")
    f = hits[0]
    raw = f.read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    folder = f.parents[1]
    js = f.with_name(f"{game}.json")
    return {"raw": raw, "gid": game, "folder": folder, "json": json.loads(js.read_text()) if js.exists() else None}


SUBMISSIONS = LADDER / "_api" / "submissions.json"     # GET /api/v1/submissions


def submissions(refresh: bool = False) -> dict[str, str]:
    """Our submission id -> its name (= the git tag, tools/submit.sh). Cached; refreshed when an id is missing."""
    if refresh or not SUBMISSIONS.exists():
        sys.path.insert(0, str(ROOT / ".claude" / "skills" / "ladder-pull"))
        import pull
        data = pull.fetch(pull.API + "/submissions")
        SUBMISSIONS.parent.mkdir(parents=True, exist_ok=True)
        SUBMISSIONS.write_text(data.decode() if isinstance(data, bytes) else data)
    return {str(x["id"]): x["name"] for x in json.loads(SUBMISSIONS.read_text())}


def setup(args) -> tuple:
    """Replay, tag and our team. The replay names each side by the submission id that played it, which is
    the truth (the folder can be off: games played minutes after an upload, while the new submission was still
    "processing", were played by the previous one but are filed under the new one, e.g. 1113636 in 17421-v26
    was played by 16871 = v25). The opponent's side is the empty name."""
    loc = locate(args.game)
    match = decode(loc["raw"])
    ref, team = args.ref, args.team
    if team is None or ref is None:
        try:
            subs = submissions()
            if match.team_a not in subs and match.team_b not in subs:
                subs = submissions(refresh=True)
        except Exception as e:                       # offline / no key: fall back on the folder name below
            print(f"could not read our submissions from the API: {e}")
            subs = {}
        side = "A" if match.team_a in subs else "B" if match.team_b in subs else None
        if side:
            team = team or side
            ref = ref or subs[match.team_a if side == "A" else match.team_b]
    if loc["folder"] is not None and (ref is None or team is None):
        subid, _, subname = loc["folder"].name.partition("-")
        ref = ref or subname
        if team is None:
            team = "A" if match.team_a == subid else "B" if match.team_b == subid else None
    if not ref:
        raise SystemExit("--ref TAG is needed (the git tag of the bot that played)")
    if team is None:
        raise SystemExit(f"--team A|B is needed (teams in the replay: A={match.team_a!r} B={match.team_b!r})")
    return loc, match, ref, team


def guessed_counts(result, clock, w: int, h: int) -> list[int]:
    """Per turn: tiles in view whose pearl timer is not known exactly (a diff there may come from a timer)."""
    out = []
    for t in result["turns"]:
        hx, hy = t["head"]
        n = 0
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                tile = ((hx + dx) % w, (hy + dy) % h)
                if clock.value(tile, t["round"]) >= 0 and clock.quality(tile, t["round"]) != "exact":
                    n += 1
        out.append(n)
    return out


def cmd_run(args) -> None:
    loc, match, ref, team = setup(args)
    clock, note = clock_for(match)
    print(f"game {loc['gid']} on {match.map.name}: replaying team {team} with {ref}")
    print(note)
    flavour = "bot" if args.no_trace else "bot-trace"
    binary = B.build(ref, flavour)
    names, main = B.symbols(binary) if flavour == "bot-trace" else ({}, -1)
    run_dir = LAB / "runs" / loc["gid"]
    last = [-1]

    def progress(rnd):
        if rnd // 50 != last[0] // 50:
            print(f"  round {rnd}", flush=True)
        last[0] = rnd

    result = sim_run(match, team, binary, clock, run_dir, debug=not args.no_debug, main_off=main, names=names,
                     progress=progress)
    s = result["summary"]
    js = loc["json"] or {}
    names_ab = {"A": js.get("teamAName") or match.team_a or "A", "B": js.get("teamBName") or match.team_b or "B"}
    meta = {"game": loc["gid"], "ref": ref, "team": team, "names": names_ab, "pearls": note,
            "run_dir": str(run_dir.relative_to(ROOT)), "bot_debug": str((B.bot_dir(ref) / "bot-debug").relative_to(ROOT))}
    out = (loc["folder"] / "analysis" / "matchdebug" / loc["gid"]) if loc["folder"] else LAB / "out" / loc["gid"]
    out.mkdir(parents=True, exist_ok=True)
    full = None
    if args.full_dragon or args.full_rounds:
        lo, _, hi = (args.full_rounds or "0-999").partition("-")
        full = (set(args.full_dragon or []), range(int(lo), int(hi or lo) + 1))
    rep = out / f"{loc['gid']}.debug.replay"
    rep.write_bytes(augment(loc["raw"], inserts_for(match, result, full, act_text)))
    page = None
    if args.html:
        page = write(out, match, result, meta, guessed_counts(result, clock, match.map.width, match.map.height))
    (run_dir / "summary.json").write_text(json.dumps({**meta, "summary": s}, indent=1))
    print(f"moves identical to the ladder: {s['ok']}/{s['turns']}  different: {s['diff']}  ladder TLE: {s['tle']}  "
          f"sonar mismatches: {s['sonar_diff']}  ({s['seconds']}s)")
    if s["first_divergence"]:
        fd = s["first_divergence"]
        print(f"first divergence: round {fd['round']} dragon {fd['dragon']}")
    print(f"replay with the bot's logs and calls: {rep.relative_to(ROOT)}  (open it in VS Code)")
    if page:
        print(f"html viewer: {page.relative_to(ROOT)}")
    if args.open:
        code = shutil.which("code") or VSCODE
        if Path(code).exists():
            subprocess.run([code, str(rep)])
        elif page:
            webbrowser.open(page.as_uri())


def cmd_lldb(args) -> None:
    loc, match, ref, team = setup(args)
    run_dir = LAB / "runs" / loc["gid"]
    procs = sorted((run_dir / "procs").glob(f"d{args.dragon}-*")) if (run_dir / "procs").exists() else []
    if not procs:
        raise SystemExit(f"no process of dragon {args.dragon} in {run_dir.relative_to(ROOT)}: "
                         f"run `python3.13 -m tools.matchdebug run {args.game}` first")
    chosen = None
    for p in procs:                     # the process that played round N (a TLE restarts the process)
        rounds = [int(l.split()[1]) for l in (p / "stdin.txt").read_text().splitlines() if l.startswith("ROUND ")]
        if args.round in rounds:
            chosen = p
    if chosen is None:
        raise SystemExit(f"dragon {args.dragon} did not play round {args.round}")
    binary = B.build(ref, "bot-debug")
    cwd = run_dir / "lldb"
    cwd.mkdir(parents=True, exist_ok=True)
    (run_dir / "debug.flag").write_text("")     # DEBUG logs on, like the viewer's run
    stdin = chosen / "stdin.txt"
    print(f"dragon {args.dragon}, round {args.round}: process {chosen.name}, stdin {stdin.relative_to(ROOT)}")
    print("Paste this (it stops at the start of that turn, in mapping::Map::update; `n`, `s`, `p var`, `bt`):\n")
    print(f"cd {cwd} && lldb {binary} \\\n"
          f"  -o 'settings set target.input-path {stdin}' \\\n"
          f"  -o \"breakpoint set -n mapping::Map::update -c 'round_num == {args.round}'\" \\\n"
          f"  -o run")


def cmd_selftest(args) -> None:
    ref = args.ref
    binary = B.build(ref, "bot")
    unswbc = LAB / "venv" / "bin" / "unswbc"
    if not unswbc.exists():
        print("installing engine 1.2.9 into lab/matchdebug/venv (once)")
        subprocess.run([sys.executable, "-m", "venv", str(LAB / "venv")], check=True)
        subprocess.run([str(LAB / "venv" / "bin" / "pip"), "install", "-q", "unswbc==1.2.9"], check=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        tee = tmp / "teebot"
        shutil.copytree(Path(__file__).parent / "teebot", tee)
        rec = tmp / "rec"
        rec.mkdir()
        (tee / "tee.cfg").write_text(f"{binary}\n{rec}\n")
        rep = tmp / "game.replay"
        subprocess.run([str(unswbc), "run", "--seed", str(args.seed), "-o", str(rep), str(ROOT / args.map), str(tee),
                        str(B.unpack(ref))], check=True, stdout=subprocess.DEVNULL)
        match = decode(rep.read_bytes())
        clock, _ = clock_for(match)
        real: dict[int, list[str]] = {}
        for f in rec.glob("*.in"):
            t = f.read_text()
            if t.strip():
                real.setdefault(int(t.split()[1]), []).append(t)
        mine: dict[int, list[str]] = {}
        for ti, _w in turns(match, "A", clock.value):
            if ti.new_process:
                mine.setdefault(ti.dragon, []).append("")
            mine[ti.dragon][-1] += ti.text
        norm = lambda s: [l.strip() for l in s.splitlines() if l.strip()]
        same = sum(sorted(map(tuple, map(norm, mine.get(d, [])))) == sorted(map(tuple, map(norm, real[d]))) for d in real)
        print(f"stdin rebuilt exactly for {same}/{len(real)} dragons")
        res = sim_run(match, "A", binary, clock, tmp / "run", debug=False)
        s = res["summary"]
        print(f"moves identical: {s['ok']}/{s['turns']}  sonar mismatches: {s['sonar_diff']}")
        if same != len(real) or s["diff"] or s["sonar_diff"]:
            raise SystemExit("selftest FAILED")
        print("selftest passed")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python3.13 -m tools.matchdebug", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="replay our side of a game and write the viewer")
    r.add_argument("game")
    r.add_argument("--ref")
    r.add_argument("--team", choices=["A", "B"])
    r.add_argument("--no-trace", action="store_true", help="plain -O2 build, no call trees (faster)")
    r.add_argument("--no-debug", action="store_true", help="no debug.flag: no DEBUG logs")
    r.add_argument("--open", action="store_true", help="open the replay in VS Code")
    r.add_argument("--full-dragon", type=int, action="append", metavar="ID",
                   help="whole call tree in the replay for this dragon (repeatable; default: summary line only)")
    r.add_argument("--full-rounds", metavar="A-B", help="whole call tree for these rounds (with --full-dragon: "
                   "only those dragons; alone: every dragon, can make the replay large)")
    r.add_argument("--html", action="store_true", help="also write the HTML viewer")
    l = sub.add_parser("lldb", help="print an lldb command stopping at one dragon's turn")
    l.add_argument("game")
    l.add_argument("--dragon", type=int, required=True)
    l.add_argument("--round", type=int, required=True)
    l.add_argument("--ref")
    l.add_argument("--team", choices=["A", "B"])
    t = sub.add_parser("selftest", help="check the stdin rebuild and moves against a local game")
    t.add_argument("--ref", default="v26")
    t.add_argument("--map", default="maps/portals.map")
    t.add_argument("--seed", type=int, default=12345)
    args = ap.parse_args(argv)
    {"run": cmd_run, "lldb": cmd_lldb, "selftest": cmd_selftest}[args.cmd](args)
