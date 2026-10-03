"""Record the open-loop turn corpus: raw stdin/stdout of every dragon process of real engine games (spec §7.2, Task 10).

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++"
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

    .venv/bin/python -m tools.cppport.record_io [--corpus debug nodebug] [--seeds 1 2 3] [--jobs 2] [--estimate]
                                                [--maps FILE...] [--modes mirror v7-a v7-b]

What it does
- Builds two reference copies of v22 whose main.py is io_tee_main.py (the original stays as ref_main.py):
  lab/cppport/pyref_io_debug (with a debug.flag: LOG lines are printed) and lab/cppport/pyref_io (without).
  lab/cppport/pyref, the pristine lockstep reference, is never touched. botv7 comes from lab/opp/botv7.
- Plays unswbc unsandboxed with the 10 s wall limit lifted (the runner program of record_games.py, which is reused:
  map selection, env forwarding, free-RAM wait, crash/timeout detection).
- Output (default root: the main checkout's lab/cppport/io, git-ignored; override with --out):
  <out>/<debug|nodebug>/<game key>/<pid>.in, <pid>.out, procs.tsv (`<pid> <dragon id> <first round>`), COMPLETE.
  Game key: <map stem>__<seed>__<A|B|AB>__<opponent>. Against botv7 the colour is the one our bot plays (opponent
  `botv7`). A mirror game has both colours in one game, key colour `AB`, opponent `ourbot`.
- Matrix (build_matrix): DEBUG-on corpus: mirror + botv7 (both colours), every map; seeds beyond the first only on
  the maps in SEED_MAPS (maps/ twins of the arena/ladder maps). DEBUG-off corpus: mirror only, the first seed.
  A ladder-only map would be named ladder-<stem> (none exists today).
- Resumable: a game with a COMPLETE marker is skipped; an interrupted game's folder is wiped and replayed. A
  Python crash restarts the dragon in the engine: the new pid is in procs.tsv with the same dragon id and both
  files are kept.
- At most 2 games at once, RAM-gated, kill by PID only.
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

from tools.cppport import record_games as rg

ROOT = rg.ROOT
MAIN_LAB = Path("/data/College/Competitions/unsw_battlecode/lab/cppport")
OUT = Path(os.environ.get("CPPPORT_IO_OUT", str(MAIN_LAB / "io")))
LOGS = Path(os.environ.get("CPPPORT_IO_LOGS", str(MAIN_LAB / "iologs")))
IO_DIRS = {"debug": "lab/cppport/pyref_io_debug", "nodebug": "lab/cppport/pyref_io"}
# maps/ twins of the 10 arena/ladder maps (byte-identical files); only these get the extra seeds
SEED_MAPS = ("autarky", "default", "devil", "dilemma", "portals", "queen_of_spades", "schooltime", "slithery_fight", "trauma", "trophy")
CORPORA = ("debug", "nodebug")


def game_key(stem, seed, mode):
    colour = {"mirror": "AB", "v7-a": "A", "v7-b": "B"}[mode]
    return f"{stem}__{seed}__{colour}__{'ourbot' if mode == 'mirror' else 'botv7'}"


def build_matrix(maps, seeds, corpora=CORPORA, modes=rg.MODES, seed_maps=SEED_MAPS, v7_dir="lab/opp/botv7"):
    """One dict per game: corpus, key, stem, map, seed, mode, a, b (bot folders)."""
    games = []
    for corpus in corpora:
        mine = IO_DIRS[corpus]
        for stem, path in maps:
            for seed in seeds:
                if seed != seeds[0] and (corpus == "nodebug" or stem.lower() not in seed_maps):
                    continue
                for mode in modes:
                    if corpus == "nodebug" and mode != "mirror":
                        continue
                    a, b = {"mirror": (mine, mine), "v7-a": (mine, v7_dir), "v7-b": (v7_dir, mine)}[mode]
                    games.append({"corpus": corpus, "key": game_key(stem, seed, mode), "stem": stem, "map": str(path),
                                  "seed": seed, "mode": mode, "a": a, "b": b})
    return games


def game_dir(game, out=OUT):
    return Path(out) / game["corpus"] / game["key"]


def is_complete(game, out=OUT):
    return (game_dir(game, out) / "COMPLETE").exists()


def game_env(game, out=OUT, base=None):
    env = dict(os.environ if base is None else base)
    for k in ("PYTHONPATH", "FORCE_COLOR", "CLICOLOR_FORCE"):
        env.pop(k, None)
    env.update(UNSWBC_PYTHON=str(rg.VENV_PY), NO_COLOR="1", CPPPORT_IO_DIR=str(game_dir(game, out)))
    return env


def prepare_bots(repo=ROOT):
    """Rebuild pyref_io (no flag) and pyref_io_debug (debug.flag): v22 + io_tee_main.py as main.py."""
    repo = Path(repo)
    for corpus, rel in IO_DIRS.items():
        dest = repo / rel
        subprocess.run([str(repo / "tools" / "getbot.sh"), "v22", rel], cwd=repo, check=True, stdout=subprocess.DEVNULL)
        (dest / "main.py").rename(dest / "ref_main.py")
        shutil.copy(repo / "tools" / "cppport" / "io_tee_main.py", dest / "main.py")
        if corpus == "debug":
            (dest / "debug.flag").touch()
    if not (repo / "lab" / "opp" / "botv7" / "bot.toml").exists():
        subprocess.run([str(repo / "tools" / "getbot.sh"), "botv7", "lab/opp/botv7"], cwd=repo, check=True,
                       stdout=subprocess.DEVNULL)
    for d in [repo / r for r in IO_DIRS.values()] + [repo / "lab" / "opp" / "botv7"]:
        subprocess.run([str(rg.UV_PY), "-c", "import sys; from unswbc.project import Project; Project.from_dir(sys.argv[1]).compile()",
                        str(d)], cwd=repo, check=True)


def play(game, out=OUT, logs=LOGS, repo=ROOT, min_free_gb=6.0, runner=subprocess.run):
    """Play one game unless complete. Returns the COMPLETE record, or None (skipped or failed)."""
    if is_complete(game, out):
        return None
    d = game_dir(game, out)
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    while rg.free_gb() < min_free_gb:
        time.sleep(20)
    Path(logs).mkdir(parents=True, exist_ok=True)
    log = Path(logs) / f"{game['corpus']}__{game['key']}.log"
    t0 = time.monotonic()
    with open(log, "w") as fh:
        proc = runner(rg.game_cmd(game), cwd=str(repo), env=game_env(game, out), stdout=fh,
                      stderr=subprocess.STDOUT, start_new_session=True)
    secs = round(time.monotonic() - t0)
    text = log.read_text(errors="replace")
    m = rg.RESULT_RE.search(text)
    if proc.returncode != 0 or not m or rg.BAD_RE.search(text):
        print(f"[{time.strftime('%H:%M:%S')}] FAILED {game['corpus']}/{game['key']} rc={proc.returncode} ({secs}s) see {log}", flush=True)
        return None
    rec = {"key": game["key"], "corpus": game["corpus"], "result": m[1], "seconds": secs}
    (d / "COMPLETE").write_text(json.dumps(rec))
    print(f"[{time.strftime('%H:%M:%S')}] {game['corpus']}/{game['key']}: {m[1]} ({secs}s)", flush=True)
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--maps", nargs="+", help="map files (default: every official map + differing ladder maps)")
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--corpus", nargs="+", choices=CORPORA, default=list(CORPORA))
    ap.add_argument("--modes", nargs="+", choices=rg.MODES, default=list(rg.MODES))
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--min-free-gb", type=float, default=6.0)
    ap.add_argument("--no-prepare", action="store_true")
    ap.add_argument("--estimate", action="store_true", help="print the game list and exit")
    ap.add_argument("--stop-after-min", type=float, help="launch no new game after this many minutes")
    a = ap.parse_args(argv)
    maps = [(("ladder-" if Path(p).resolve().parent.name == "ladder" else "") + Path(p).stem,
             Path(p).resolve().relative_to(ROOT)) for p in a.maps] if a.maps else \
        [(s, p.relative_to(ROOT)) for s, p in rg.select_maps()]
    games = build_matrix(maps, a.seeds, a.corpus, a.modes)
    out = Path(a.out)
    todo = [g for g in games if not is_complete(g, out)]
    print(f"{len(games)} games, {len(games) - len(todo)} already complete", flush=True)
    if a.estimate:
        for g in todo:
            print(g["corpus"], g["key"])
        return 0
    if not a.no_prepare:
        prepare_bots()
    jobs = max(1, min(a.jobs, rg.MAX_JOBS))
    t0 = time.monotonic()
    with ThreadPoolExecutor(jobs) as pool:
        def one(g):
            if a.stop_after_min is not None and time.monotonic() - t0 > a.stop_after_min * 60:
                print(f"not started (time is up): {g['corpus']}/{g['key']}", flush=True)
                return None
            return play(g, out=out, min_free_gb=a.min_free_gb)
        recs = list(pool.map(one, todo))
    done = [r for r in recs if r]
    print(f"played {len(done)} of {len(todo)} games in {time.monotonic() - t0:.0f}s; {len(todo) - len(done)} failed", flush=True)
    return 0 if len(done) == len(todo) else 1


if __name__ == "__main__":
    sys.exit(main())
