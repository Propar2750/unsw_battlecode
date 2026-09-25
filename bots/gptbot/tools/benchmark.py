"""Run paired real-engine CLI matches, preserving logs and machine-readable results.

Example: .venv/bin/python git/bots/gptbot/tools/benchmark.py --sandbox
All subprocesses are local; no submission/network calls are made.
"""
import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
import shutil
import tempfile
from pathlib import Path
from unswbc.project import Project

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sandbox", action="store_true")
    parser.add_argument("--opponent", type=Path, default=ROOT.parent / "starterbot")
    parser.add_argument("--maps", nargs="*")
    parser.add_argument("--timeout", type=int, default=1800,
                        help="host seconds per match; separate from the judge turn limit")
    parser.add_argument("--mapdir", type=Path, default=ROOT.parents[1] / "maps")
    parser.add_argument("--setting", action="append", default=[], metavar="NAME=VALUE",
                        help="override a config constant in the frozen experimental copy only")
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "benchmark.json")
    args = parser.parse_args()
    maps = sorted(args.mapdir.glob("*.map"))
    if args.maps:
        maps = [p for p in maps if p.stem in args.maps]
    records = []
    digest = hashlib.sha256()
    for source in sorted(ROOT.glob("*.py")):
        digest.update(source.name.encode() + source.read_bytes())
    version = digest.hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    cli = Path(sys.executable).with_name("unswbc")
    # Freeze both projects: editing the working copy during a long run must not
    # silently mix bot versions under one source hash.
    stage = tempfile.TemporaryDirectory(prefix="gptbot-benchmark-")
    frozen = []
    source_hashes = []
    for i, source in enumerate((ROOT, args.opponent)):
        destination = Path(stage.name) / ("gptbot" if i == 0 else "opponent")
        destination.mkdir()
        project = Project.from_dir(source)
        project.collect_sources()
        source_digest = hashlib.sha256()
        for name in ["bot.toml", *project.sources]:
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target)
            source_digest.update(name.encode() + (source / name).read_bytes())
        frozen.append(destination)
        source_hashes.append(source_digest.hexdigest())
    overrides = {}
    for specification in args.setting:
        name, value = specification.split("=", 1)
        assert name.isidentifier() and name.isupper(), name
        overrides[name] = ast.literal_eval(value)
    if overrides:
        with (frozen[0] / "config.py").open("a") as config:
            for name, value in overrides.items():
                config.write(f"\n{name} = {value!r}\n")
    for map_path in maps:
        for side in ("A", "B"):
            opponents = frozen if side == "A" else frozen[::-1]
            label = f"{args.output.stem}-{map_path.stem}-{args.opponent.name}-{side}-{'sandbox' if args.sandbox else 'local'}"
            log = args.output.parent / (label + ".log")
            replay = args.output.parent / (label + ".replay")
            cmd = [sys.executable, str(ROOT / "tools" / "match_metrics.py"), "run", "-v",
                   str(map_path), *map(str, opponents), "-o", str(replay)]
            if args.sandbox:
                cmd.append("--sandbox")
            with log.open("w") as output:
                try:
                    run = subprocess.run(cmd, stdout=output, stderr=subprocess.STDOUT, timeout=args.timeout)
                    returncode = run.returncode
                except subprocess.TimeoutExpired:
                    returncode = 124
            text = log.read_text()
            match = re.search(r"team ([AB]) wins after (\d+) rounds", text)
            draw = re.search(r"draw after (\d+) rounds", text)
            points = [int(p) for team, p in re.findall(r"\(team ([AB])\) points (\d+)", text) if team == side]
            memories = [int(p) for team, p in re.findall(r"\(team ([AB])\) points \d+ memory (\d+)", text) if team == side]
            deaths = re.findall(r"\(team " + side + r"\) died: ([^\n]+)", text)
            errors = re.findall(r"GPTBOT_ERROR [^\n]+", text)
            measured = re.search(r"GPTBOT_METRICS (.+)", text)
            outcome = ("win" if match[1] == side else "loss") if match else "draw" if draw else "error"
            invalid_actions = re.findall(r"\(team ([AB])\) died: no valid action",text)
            competitive_valid = not (errors or returncode or invalid_actions)
            engine_outcome = outcome
            if not competitive_valid:
                outcome = "invalid"
            record = dict(competitive_valid=competitive_valid,engine_outcome=engine_outcome,
                          invalid_action_teams=invalid_actions,map=map_path.name, side=side, opponent=args.opponent.name,
                          sandbox=args.sandbox, outcome=outcome, returncode=returncode,
                          host_timeout=returncode == 124,
                          map_sha256=hashlib.sha256(map_path.read_bytes()).hexdigest(),
                          rounds=int(match[2]) if match else int(draw[1]) if draw else None,
                          max_points=max(points, default=None), max_memory=max(memories, default=None),
                          deaths=deaths, errors=errors, log=log.name, replay=replay.name,
                          metrics=json.loads(measured[1]) if measured else None)
            records.append(record)
            args.output.write_text(json.dumps({"source_sha256": version, "overrides": overrides,
                                               "project_sha256": source_hashes[0],
                                               "opponent_sha256": source_hashes[1],
                                               "matches": records}, indent=2) + "\n")
            print(json.dumps(record), flush=True)
            if errors or returncode or "no valid action" in deaths:
                print("CHECK REQUIRED: runtime failure", flush=True)
    stage.cleanup()


if __name__ == "__main__":
    main()
