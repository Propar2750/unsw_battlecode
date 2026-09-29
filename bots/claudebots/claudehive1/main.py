"""claudehive1 entry point: reads each round block (hive.protocol), decides
(hive.brain) and prints one action line.

Any exception in the decision is caught and a protocol-only step is printed instead,
because a turn with no action is death. Nothing else is ever printed (stdout costs
judge points).
"""
_MODULES = ("grid", "world", "protocol", "view", "search", "danger", "trade", "merge",
            "economy", "roam", "steer", "brain")


def _preload_compiled(package: str, names: tuple) -> None:
    """Loads a package's modules straight from their .pyc files when the bot runs
    compiled (the judge runs `compileall -b` and deletes the sources): importlib's
    Python-level finder costs ~0.7M points per module in the judge, reading a .pyc
    and exec'ing it a fraction of that. `names` must be in dependency order so every
    import inside the package is then a sys.modules hit.

    Adapted from claudebot13's main.py. Does nothing when the sources are present
    (local runs, tests) or a .pyc is missing; the imports below then work normally.
    """
    import marshal
    import sys
    root = (__file__.rpartition("/")[0] or ".") + "/" + package
    if package in sys.modules:
        return
    try:
        with open(root + "/__init__.pyc", "rb") as f:
            init_data = f.read()
    except OSError:
        return
    pkg = type(sys)(package)
    pkg.__file__ = root + "/__init__.pyc"
    pkg.__path__ = [root]
    pkg.__package__ = package
    sys.modules[package] = pkg
    exec(marshal.loads(memoryview(init_data)[16:]), pkg.__dict__)
    for name in names:
        full = package + "." + name
        path = root + "/" + name + ".pyc"
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            return
        mod = type(sys)(full)
        mod.__file__ = path
        mod.__package__ = package
        sys.modules[full] = mod
        try:
            exec(marshal.loads(memoryview(data)[16:]), mod.__dict__)
        except BaseException:
            del sys.modules[full]
            raise
        setattr(pkg, name, mod)


_preload_compiled("hive", _MODULES)

from hive import protocol
from hive.brain import decide
from hive.roam import Roam
from hive.view import observe
from hive.world import WorldMap

_STEPS = ((0, -1), (1, 0), (0, 1), (-1, 0))   # N, E, S, W as (dx, dy)


def emergency_move(turn) -> str:
    """Protocol-only fallback: the first of N, E, S, W whose edge from the head is not
    kelp and whose tile holds no dragon part; else keep the heading."""
    try:
        size = protocol.VISION_SIZE
        centre = len(turn.tile_lines) // 2
        horizontal = " ".join(turn.edge_lines[:size + 1]).split()
        vertical = " ".join(turn.edge_lines[size + 1:]).split()
        west = centre + centre // size
        edges = (horizontal[centre], vertical[west + 1], horizontal[centre + size], vertical[west])
        taken = set()
        for line in turn.body_lines:
            fields = line.split()
            taken.add((int(fields[2]), int(fields[3])))
        for d, (dx, dy) in enumerate(_STEPS):
            if edges[d] == "w":
                continue
            if ((turn.head_x + dx) % turn.width, (turn.head_y + dy) % turn.height) in taken:
                continue
            return "MOVE " + "NESW"[d]
        return "MOVE " + turn.facing
    except Exception:
        return "MOVE N"


def main() -> None:
    turn = protocol.init()
    world = WorldMap(turn.width, turn.height)
    roam = Roam()
    while protocol.update(turn):
        try:
            line = decide(observe(turn, world), world, roam)
        except Exception:  # noqa: BLE001 - a crash is a death; keep playing
            line = emergency_move(turn)
        if line:
            print(line)
        protocol.end_turn()


if __name__ == "__main__":
    main()
