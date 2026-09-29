"""claudebot entry point. Wires the engine's protocol (cb.protocol) to the cb package.

cb.protocol reads stdin in place of the official helper, whose import alone costs ~12M
points in the judge; the helper stays in this folder as the reference the tests use.

Any exception in the decision pipeline is caught and an emergency move that uses only
the raw protocol lines is emitted, because a turn with no action is death.
"""
import time

_PROCESS_START_NS = time.perf_counter_ns()   # the judge charges imports and setup to the first turn

# cb's modules, each after every cb module it imports.
_CB_MODULES = ("config", "geometry", "budget", "protocol", "world", "vision", "dragons", "movement",
               "pathing", "targets", "split", "threat", "harvest", "sprint", "hunt", "actions", "comms", "merge",
               "giant", "strategy")


def _preload_compiled(package: str, names: tuple) -> None:
    """Loads a package's modules straight from their .pyc files, when the bot runs compiled.

    The judge (and `unswbc run --sandbox`) runs `compileall -b` and deletes the sources,
    so /bot/cb holds only .pyc files. importlib's finder and loader are Python code that
    costs ~0.7M points per module in the judge, about 9M over cb; reading a .pyc and
    exec'ing its code object costs a fraction of that. With `names` in dependency order
    every import inside cb is then a sys.modules hit. The modules are ordinary modules
    (same code, same globals) minus __spec__/__loader__, which cb never reads.

    Does nothing when the sources are present (local runs, tests) or a .pyc is missing;
    whatever is not preloaded is imported normally by the import statements below.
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
        if full in sys.modules:
            continue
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


_preload_compiled("cb", _CB_MODULES)

from cb import protocol
from cb.budget import Budget
from cb.config import Config, apply_giant_profile, apply_map_profile, apply_merge_profile
from cb.strategy import Brain
from cb.vision import observe_turn
from cb.world import WorldMap

_STEPS = ((0, -1), (1, 0), (0, 1), (-1, 0))   # N, E, S, W as (dx, dy)


def emergency_move(turn) -> None:
    """Protocol-only fallback: the first of N, E, S, W whose edge from the head is not kelp
    and whose neighbouring tile holds no dragon part, else keep facing."""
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
            print("MOVE " + "NESW"[d])
            return
        print("MOVE " + turn.facing)
    except Exception:
        print("MOVE N")


def main() -> None:
    turn = protocol.init()
    cfg = Config()
    apply_map_profile(cfg, turn.width, turn.height)
    apply_merge_profile(cfg)
    apply_giant_profile(cfg)
    world = WorldMap(turn.width, turn.height)
    brain = Brain(cfg, world)
    budget = Budget(cfg.budget_soft_ns, cfg.budget_hard_ns, cfg.budget_search_ns)
    first_turn = True
    errors_logged = 0

    while protocol.update(turn):
        if first_turn:
            budget.start(_PROCESS_START_NS, cfg.budget_first_turn_credit_ns)
            first_turn = False
        else:
            budget.start()
        try:
            snap = observe_turn(turn, world)
            decision = brain.decide(snap, budget)
            line = decision.action.to_line()
            if decision.sonar:
                for d, word in enumerate(decision.sonar):
                    if word is not None:
                        line += "\nSONAR " + "NESW"[d] + " " + str(word)
            print(line)
            if cfg.indicator:
                print(f"INDICATOR {decision.reason} {decision.action!r}")
            if cfg.debug_log:
                print("LOG", decision.reason, repr(decision.action), repr(decision.target))
        except Exception as exc:  # noqa: BLE001 - a crash is a death; keep playing
            emergency_move(turn)
            if errors_logged < 3:
                errors_logged += 1
                print("LOG", "ERROR", type(exc).__name__, str(exc)[:80])
        protocol.end_turn()


if __name__ == "__main__":
    main()
