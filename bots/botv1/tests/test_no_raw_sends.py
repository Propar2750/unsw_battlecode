"""Guard: every action goes through actions.py, or the body tracker silently drifts."""
import os
import re

BOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOWED = {"actions.py", "helper.py"}
PATTERN = re.compile(r'make_move|make_moves|do_split|print\("MOVE|print\("SPLIT')


def test_no_raw_sends_outside_actions():
    offenders = []
    for name in sorted(os.listdir(BOT_DIR)):
        if not name.endswith(".py") or name in ALLOWED:
            continue
        with open(os.path.join(BOT_DIR, name)) as f:
            for lineno, line in enumerate(f, 1):
                if PATTERN.search(line):
                    offenders.append(f"{name}:{lineno}: {line.strip()}")
    assert offenders == [], "\n".join(offenders)
