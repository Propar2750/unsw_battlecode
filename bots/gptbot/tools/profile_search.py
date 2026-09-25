"""Instrument a frozen copy to see whether the meter starves resource planning."""
import ast
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unswbc.project import Project

ROOT = Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory(prefix="gptbot-profile-") as tmp:
        stage = Path(tmp)
        project = Project.from_dir(ROOT)
        project.collect_sources()
        for name in ["bot.toml", *project.sources]:
            shutil.copyfile(ROOT / name, stage / name)
        config = stage / "config.py"
        config.write_text(config.read_text() + "\nDEBUG = True\n")
        policy = stage / "policy.py"
        code = policy.read_text()
        marker = 'self.last_stats = {"nodes": SEARCH_NODES - budget.nodes,'
        assert marker in code
        policy.write_text(code.replace(marker, 'self.last_stats = {"field": len(field), "nodes": SEARCH_NODES - budget.nodes,'))
        main_path = stage / "main.py"
        code = main_path.read_text()
        main_path.write_text(code.replace('"INDICATOR " + bot.last_reason', '"INDICATOR PROFILE " + repr(bot.last_stats)'))
        cli = Path(sys.executable).with_name("unswbc")
        run = subprocess.run([str(cli), "run", "--sandbox", "-v", "--no-replay",
                              str(ROOT.parents[1] / "maps" / "arena.map"), str(stage),
                              str(ROOT.parent / "claudebots" / "claudebot6")], capture_output=True, text=True, timeout=180)
    (ROOT / "results" / "profile-search.log").write_text(run.stdout + run.stderr)
    rows = [ast.literal_eval(line[len("INDICATOR PROFILE "):]) for line in run.stdout.splitlines()
            if line.startswith("INDICATOR PROFILE ")]
    rows = [row for row in rows if row]
    report = {"turns": len(rows), "with_resource_field": sum(bool(r['field']) for r in rows),
              "mean_nodes": sum(r['nodes'] for r in rows) / max(1,len(rows)),
              "mean_depth": sum(r['depth'] for r in rows) / max(1,len(rows)), "returncode": run.returncode}
    (ROOT / "results" / "profile-search.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
