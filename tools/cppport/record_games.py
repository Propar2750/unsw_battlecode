"""Record game-sourced golden cases: real engine games played by a traced copy of the reference bot (spec §7.1, Task 9).

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++"
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

    .venv/bin/python -m tools.cppport.record_games [--maps FILE...] [--seeds 1 2 3] [--every 10] [--jobs 2]
                                                   [--modes mirror v7-a v7-b] [--estimate]

What it does
- Builds lab/cppport/pyref_trace: `tools/getbot.sh v22`, then game_trace_main.py over main.py (the original
  stays as ref_main.py), plus debug.flag (LOG lines become part of the cases). lab/cppport/pyref, the plain
  reference of Tasks 10 and 11, is never touched. Fetches botv7 into lab/opp/botv7 when absent.
- Plays unswbc unsandboxed with the engine's per-turn wall limit lifted (turn.WALL_LIMIT_S is set inside the
  runner process, the way lab/cpucheck/instrument.py does), so a slow traced turn is never killed and silently
  restarted.
- Matrix: for each map and seed, `mirror` (traced vs traced; both colours would be the same game) and
  `v7-a` / `v7-b` (traced vs botv7, traced on team A / B; botv7 is untraced, so only our side records).
  Maps: every maps/*.map (all official; the genmaps live in arena/genmaps and are not included) plus the
  arena/ladder/*.map whose bytes differ from every maps/ file (a byte-identical map with the same seed is
  the same game); a ladder-only map is named ladder-<stem>.
- Cost control: encoding a case takes time proportional to the map area (the baseline australia game takes 1
  minute, the traced one more than an hour), so a map records only the queens and the dragons whose id is a
  multiple of max(2, round(area / 256)) (stride_for: 2 for 16x16, 4 for 32x32, 16 for 64x64), and one process keeps at most PROC_CAP cases per
  function (proc_cap_for: 150 // stride, at least 20; the merge keeps 5000 per function in all).
- Output: lab/cppport/gameraw/<game key>/<dragon id>-<pid>/<qualname>.cases (one folder per dragon process,
  written by game_trace_main.py), blobs in the shared lab/cppport/blobs, logs in lab/cppport/gamelogs.
  A game that ends normally gets gameraw/<key>/COMPLETE (json: result, seconds). Re-running skips complete
  games; an interrupted game's folder is wiped and replayed. merge_game_cases.py builds cases_game/.
- A game whose log shows a dragon exiting with an error code or a timeout is a failure (not marked complete).
- Safety: at most 2 games at once (--jobs is clamped; a game has dozens of Python processes), and the free RAM
  is checked before each launch (it waits while less than --min-free-gb is available).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab" / "cppport"
UV_PY = Path(os.environ.get("CPUCHECK_UV_PY", str(Path.home() / ".local/share/uv/tools/unswbc/bin/python")))
VENV_PY = ROOT / ".venv" / "bin" / "python"
MODES = ("mirror", "v7-a", "v7-b")
MAX_JOBS = 2
WALL_LIMIT_S = 3600.0
PROC_CAP = 150          # cases of one function in one dragon process, divided by the stride (at least MIN_PROC_CAP)
MIN_PROC_CAP = 5
UNIT_CAP = 20           # = trace.UNIT_CAP; also cut to the process cap
AREA_PER_STRIDE = 256   # a map records the dragons whose id is a multiple of its stride (and the queens)
MIN_STRIDE = 2
RESULT_RE = re.compile(r"(team (\w) wins after (\d+) rounds|draw after (\d+) rounds)")
BAD_RE = re.compile(r"exited with code|ran out of time")      # a crashed tracer or a killed turn: not a usable game
# python -c program: the engine's CLI with the wall limit lifted. The engine hands a dragon only a fixed
# environment (bot.KEEP_ENV), so the CPPPORT_* variables are added to it.
RUNNER = ("import os, sys; from unswbc import bot, cli, turn; turn.WALL_LIMIT_S = %r; "
          "bot.KEEP_ENV = bot.KEEP_ENV + tuple(k for k in os.environ if k.startswith('CPPPORT_')); "
          "sys.exit(cli.main(sys.argv[1:]))" % WALL_LIMIT_S)


def select_maps(root=ROOT):
    """[(stem, path)]: maps/*.map, then the arena/ladder maps whose bytes are in no maps/ file (ladder-<stem>)."""
    root = Path(root)
    official = sorted((root / "maps").glob("*.map"))
    seen = {p.read_bytes() for p in official}
    out = [(p.stem, p) for p in official]
    for p in sorted((root / "arena" / "ladder").glob("*.map")):
        if p.read_bytes() not in seen:
            out.append((f"ladder-{p.stem}", p))
    return out


def stride_for(map_path):
    """Process thinning stride of a map: round(width * height / 256), at least 2. Encoding a case takes time
    proportional to the map area (a 64x64 case costs ~100 ms), and an unthinned 64x64 game ran for hours, so a
    64x64 map records every 16th dragon (and the queens), a 16x16 or smaller one every 2nd."""
    for line in (ROOT / map_path).read_text().splitlines():
        if line.startswith("MAP "):
            _, w, h = line.split()[:3]
            return max(MIN_STRIDE, int(int(w) * int(h) / AREA_PER_STRIDE + 0.5))
    raise ValueError(f"{map_path}: no MAP line")


def proc_cap_for(stride):
    """Per-process cap of one function: PROC_CAP // stride, at least MIN_PROC_CAP. A bigger map has costlier
    cases and records fewer processes, so each one records less (the merge keeps 5000 per function in all)."""
    return max(MIN_PROC_CAP, PROC_CAP // stride)


def unit_cap_for(stride):
    """Cases of one function in one recorded turn: UNIT_CAP, but never above the process cap."""
    return min(UNIT_CAP, proc_cap_for(stride))


def build_matrix(maps, seeds, modes=MODES, trace_dir="lab/cppport/pyref_trace", v7_dir="lab/opp/botv7"):
    """One dict per game: key, stem, map, seed, mode, a, b (bot folders), opp (what the unit calls the opponent)."""
    games = []
    for stem, path in maps:
        for seed in seeds:
            for mode in modes:
                a, b = {"mirror": (trace_dir, trace_dir), "v7-a": (trace_dir, v7_dir), "v7-b": (v7_dir, trace_dir)}[mode]
                games.append({"key": f"{stem}.s{seed}.{mode}", "stem": stem, "map": str(path), "seed": seed,
                              "mode": mode, "a": a, "b": b, "opp": "ourbot" if mode == "mirror" else "botv7"})
    return games


def is_complete(raw, key):
    return (Path(raw) / key / "COMPLETE").exists()


def game_env(game, repo=ROOT, out=LAB, every=10, base=None):
    env = dict(os.environ if base is None else base)
    for k in ("PYTHONPATH", "FORCE_COLOR", "CLICOLOR_FORCE"):
        env.pop(k, None)
    env.update(UNSWBC_PYTHON=str(VENV_PY), NO_COLOR="1", CPPPORT_OUT=str(out), CPPPORT_REPO=str(repo),
               CPPPORT_MAP=game["stem"], CPPPORT_SEED=str(game["seed"]), CPPPORT_OPP=game["opp"],
               CPPPORT_EVERY=str(every), CPPPORT_STRIDE=str(stride_for(game["map"])), CPPPORT_PROC_CAP=str(proc_cap_for(stride_for(game["map"]))),
               CPPPORT_UNIT_CAP=str(unit_cap_for(stride_for(game["map"]))),
               CPPPORT_RAW=str(Path(out) / "gameraw" / game["key"]))
    return env


def game_cmd(game):
    return [str(UV_PY), "-c", RUNNER, "run", "--no-replay", game["map"], game["a"], game["b"],
            "--seed", str(game["seed"])]


def prepare_bots(repo=ROOT):
    """Rebuild lab/cppport/pyref_trace (v22 + tracer main + debug.flag) and make sure botv7 is there."""
    repo = Path(repo)
    dest = repo / "lab" / "cppport" / "pyref_trace"
    subprocess.run([str(repo / "tools" / "getbot.sh"), "v22", "lab/cppport/pyref_trace"], cwd=repo, check=True,
                   stdout=subprocess.DEVNULL)
    (dest / "main.py").rename(dest / "ref_main.py")
    shutil.copy(repo / "tools" / "cppport" / "game_trace_main.py", dest / "main.py")
    (dest / "debug.flag").touch()
    if not (repo / "lab" / "opp" / "botv7" / "bot.toml").exists():
        subprocess.run([str(repo / "tools" / "getbot.sh"), "botv7", "lab/opp/botv7"], cwd=repo, check=True,
                       stdout=subprocess.DEVNULL)
    for d in (dest, repo / "lab" / "opp" / "botv7"):     # build once, so concurrent games find it stamped
        subprocess.run([str(UV_PY), "-c", "import sys; from unswbc.project import Project; Project.from_dir(sys.argv[1]).compile()",
                        str(d)], cwd=repo, check=True)


def free_gb():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1048576
    return 1e9


def play(game, out=LAB, repo=ROOT, every=10, min_free_gb=6.0, runner=subprocess.run):
    """Play one game unless it is complete. Returns the COMPLETE record (or None on failure)."""
    out = Path(out)
    raw = out / "gameraw"
    if is_complete(raw, game["key"]):
        return None
    shutil.rmtree(raw / game["key"], ignore_errors=True)
    (raw / game["key"]).mkdir(parents=True)
    while free_gb() < min_free_gb:
        time.sleep(20)
    (out / "gamelogs").mkdir(parents=True, exist_ok=True)
    log = out / "gamelogs" / f"{game['key']}.log"
    t0 = time.monotonic()
    with open(log, "w") as fh:
        proc = runner(game_cmd(game), cwd=str(repo), env=game_env(game, repo, out, every), stdout=fh,
                      stderr=subprocess.STDOUT, start_new_session=True)
    secs = round(time.monotonic() - t0)
    text = log.read_text(errors="replace")
    m = RESULT_RE.search(text)
    if proc.returncode != 0 or not m or BAD_RE.search(text):
        print(f"[{time.strftime('%H:%M:%S')}] FAILED {game['key']} rc={proc.returncode} ({secs}s) see {log}", flush=True)
        return None
    rec = {"key": game["key"], "result": m[1], "seconds": secs}
    (raw / game["key"] / "COMPLETE").write_text(json.dumps(rec))
    print(f"[{time.strftime('%H:%M:%S')}] {game['key']}: {m[1]} ({secs}s)", flush=True)
    return rec


def adopt_finished(out=LAB):
    """Mark COMPLETE every game folder that has no marker but whose log shows a clean finish (the runner that
    started it was stopped while the engine went on). Only call it when no engine is running."""
    out = Path(out)
    adopted = []
    for d in sorted((out / "gameraw").iterdir()):
        log = out / "gamelogs" / f"{d.name}.log"
        if d.is_dir() and not (d / "COMPLETE").exists() and log.exists():
            text = log.read_text(errors="replace")
            m = RESULT_RE.search(text)
            if m and not BAD_RE.search(text):
                (d / "COMPLETE").write_text(json.dumps({"key": d.name, "result": m[1], "seconds": 0}))
                adopted.append(d.name)
    return adopted


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--maps", nargs="+", help="map files (default: every official map + differing ladder maps)")
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--every", type=int, default=10)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--modes", nargs="+", choices=MODES, default=list(MODES))
    ap.add_argument("--min-free-gb", type=float, default=6.0)
    ap.add_argument("--no-prepare", action="store_true", help="reuse pyref_trace as it is")
    ap.add_argument("--stop-after-min", type=float, help="launch no new game after this many minutes")
    ap.add_argument("--adopt", action="store_true", help="mark cleanly finished unmarked games COMPLETE, then exit")
    a = ap.parse_args(argv)
    if a.adopt:
        print("adopted:", adopt_finished())
        return 0
    maps = [(("ladder-" if Path(p).resolve().parent.name == "ladder" else "") + Path(p).stem,
             Path(p).resolve().relative_to(ROOT)) for p in a.maps] if a.maps else \
        [(s, p.relative_to(ROOT)) for s, p in select_maps()]
    games = build_matrix(maps, a.seeds, a.modes)
    todo = [g for g in games if not is_complete(LAB / "gameraw", g["key"])]
    jobs = max(1, min(a.jobs, MAX_JOBS))
    print(f"{len(games)} games, {len(games) - len(todo)} already complete, {jobs} at once", flush=True)
    if not a.no_prepare:
        prepare_bots()
    t0 = time.monotonic()
    with ThreadPoolExecutor(jobs) as pool:
        def one(g):
            if a.stop_after_min is not None and time.monotonic() - t0 > a.stop_after_min * 60:
                print(f"not started (time is up): {g['key']}", flush=True)
                return None
            return play(g, every=a.every, min_free_gb=a.min_free_gb)
        recs = list(pool.map(one, todo))
    done = [r for r in recs if r]
    print(f"played {len(done)} of {len(todo)} games in {time.monotonic() - t0:.0f}s; "
          f"{len(todo) - len(done)} failed", flush=True)
    return 0 if len(done) == len(todo) else 1


if __name__ == "__main__":
    sys.exit(main())
