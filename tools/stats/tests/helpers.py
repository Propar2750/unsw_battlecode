"""Shared test helpers: fixture loading and a fake ladder_replays tree."""
import json
import os
import shutil

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


def load(name):
    """Parsed fixture JSON."""
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as f:
        return json.load(f)


def replays_tree(root, files):
    """Build <root>/<folder>/series/<name> from {folder: [(target_name, fixture_name or raw str)]}."""
    for folder, items in files.items():
        d = os.path.join(root, folder, "series")
        os.makedirs(d, exist_ok=True)
        for target, src in items:
            path = os.path.join(d, target)
            if src.endswith(".json") and os.path.exists(os.path.join(FIXTURES, src)):
                shutil.copy(os.path.join(FIXTURES, src), path)
            else:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(src)
    return str(root)
