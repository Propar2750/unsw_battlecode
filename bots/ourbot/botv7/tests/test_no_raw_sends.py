"""Guard: every action goes through actions.py, or the body tracker silently drifts."""
import os
import re

BOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOWED = {"actions.py", "helper.py"}
PATTERN = re.compile(r'make_move|make_moves|do_split|print\("MOVE|print\("SPLIT')


SKIP_DIRS = {"tests", ".unswbc-build", "__pycache__", "docs"}


def test_no_raw_sends_outside_actions():
    offenders = []
    for root, dirs, files in os.walk(BOT_DIR):
        dirs[:] = [d for d in sorted(dirs) if d not in SKIP_DIRS]
        for name in sorted(files):
            if not name.endswith(".py") or name in ALLOWED:
                continue
            path = os.path.join(root, name)
            rel = os.path.relpath(path, BOT_DIR)
            with open(path) as f:
                for lineno, line in enumerate(f, 1):
                    if PATTERN.search(line):
                        offenders.append(f"{rel}:{lineno}: {line.strip()}")
    assert offenders == [], "\n".join(offenders)
