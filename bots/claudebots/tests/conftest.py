"""Puts the bot under test on sys.path.

Set CB_BOT=claudebot3 (a folder name under bots/claudebots) to test a specific version;
the default is the highest-numbered claudebotN folder.
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]  # repo root (tests live in bots/claudebots/tests)


def newest_bot_dir() -> Path:
    best, best_n = None, -1
    for p in (ROOT / "bots" / "claudebots").iterdir():
        m = re.fullmatch(r"claudebot(\d+)", p.name)
        if m and p.is_dir() and int(m.group(1)) > best_n:
            best, best_n = p, int(m.group(1))
    if best is None:
        raise RuntimeError("no claudebotN folder found")
    return best


selection = os.environ.get("CB_BOT")
BOT_DIR = newest_bot_dir() if not selection else Path(selection)
if not BOT_DIR.is_absolute():
    BOT_DIR = (ROOT / BOT_DIR) if (ROOT / BOT_DIR).is_dir() else ROOT / "bots" / "claudebots" / BOT_DIR
sys.path.insert(0, str(BOT_DIR))
sys.path.insert(0, str(ROOT))

# claudehive bots have no `cb` package: under CB_BOT=claudehive* only the test_hive_*
# files run, and they are skipped for every other bot.
_HERE = Path(__file__).resolve().parent
if BOT_DIR.name.startswith("claudehive"):
    collect_ignore = [p.name for p in _HERE.glob("test_*.py") if not p.name.startswith("test_hive_")]
else:
    collect_ignore_glob = ["test_hive_*.py"]
