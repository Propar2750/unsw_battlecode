"""Create and verify a self-contained submission ZIP; never uploads it."""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from unswbc.project import Project

ROOT = Path(__file__).resolve().parents[1]


def main():
    project = Project.from_dir(ROOT)
    project.collect_sources()
    files = ["bot.toml", *project.sources]
    assert all("/" not in name for name in files), files
    destination = ROOT / "dist" / "gptbot.zip"
    destination.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in files:
            archive.write(ROOT / name, name)
    with tempfile.TemporaryDirectory(prefix="gptbot-package-") as temporary:
        extracted = Path(temporary)
        with zipfile.ZipFile(destination) as archive:
            assert archive.testzip() is None
            archive.extractall(extracted)
        built = Project.from_dir(extracted).compile()
        check = subprocess.run([sys.executable, str(built / "main.py")], input=b"",
                               capture_output=True, timeout=5)
        assert check.returncode == 0 and not check.stderr, check.stderr
        # A complete judge-like match confirms the artifact's imports, protocol,
        # split children and independently started processes work from extraction.
        cli = Path(sys.executable).with_name("unswbc")
        run = subprocess.run([str(cli), "run", "--sandbox", "-v", "--no-replay",
                              str(ROOT.parents[1] / "maps" / "arena.map"), str(extracted),
                              str(extracted)], capture_output=True, text=True, timeout=180)
        log = ROOT / "results" / "package-check.log"
        log.parent.mkdir(exist_ok=True)
        transcript = run.stdout + run.stderr
        log.write_text(transcript)
        assert run.returncode == 0 and "GPTBOT_ERROR" not in transcript, transcript[-2000:]
        assert "died: no valid action" not in transcript, transcript[-2000:]
        assert "Traceback (most recent call last)" not in transcript, transcript[-2000:]
        points = [int(n) for n in re.findall(r'\(team A\) points (\d+)',transcript)]
        assert points and max(points) < 100_000_000, 'missing meter data or CPU failure'
    report = {"archive": str(destination.relative_to(ROOT)), "bytes": destination.stat().st_size,
              "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(), "files": files,
              "clean_extraction_build": "passed", "sandbox_match": "passed", "opponent":"same extracted archive (self-play)", "max_points":max(points)}
    (ROOT / "results" / "package.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
