"""Puts the bot under test on sys.path.

Set CB_BOT=claudebot3 (a folder name at the repo root) to test a specific version;
the default is the highest-numbered claudebotN folder.
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def newest_bot_dir() -> Path:
    best, best_n = None, -1
    for p in ROOT.iterdir():
        m = re.fullmatch(r"claudebot(\d+)", p.name)
        if m and p.is_dir() and int(m.group(1)) > best_n:
            best, best_n = p, int(m.group(1))
    if best is None:
        raise RuntimeError("no claudebotN folder found")
    return best


BOT_DIR = ROOT / os.environ.get("CB_BOT", newest_bot_dir().name)
sys.path.insert(0, str(BOT_DIR))
sys.path.insert(0, str(ROOT))
