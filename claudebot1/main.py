"""claudebot entry point. Wires the official helper to the cb package.

Any exception in the decision pipeline is caught and an emergency move that uses only
the helper is emitted, because a turn with no action is death.
"""
import sys

import helper as unswbc
from helper import Direction, EdgeType

from cb.budget import Budget
from cb.config import Config
from cb.geometry import DIR_LETTERS
from cb.strategy import Brain
from cb.vision import observe
from cb.world import WorldMap

_DIR_ENUM = {"N": Direction.NORTH, "E": Direction.EAST, "S": Direction.SOUTH, "W": Direction.WEST}


def emergency_move(ct) -> None:
    """Helper-only fallback: first neighbouring tile with no kelp and no dragon, else keep facing."""
    try:
        here = ct.get_position()
        tile = ct.get_tile(here)
        for direction in Direction.get_direction_list():
            if tile is not None and tile.get_edge(direction).get_edge_type() == EdgeType.KELP:
                continue
            ahead = ct.get_tile(here.add_dir(direction))
            if ahead is not None and ahead.get_dragon() is not None:
                continue
            ct.make_move(direction)
            return
        ct.make_move(ct.get_dir())
    except Exception:
        print("MOVE N")


def main() -> None:
    ct, game = unswbc.init()
    cfg = Config()
    w, h = game.get_map_size()
    world = WorldMap(w, h)
    brain = Brain(cfg, world)
    budget = Budget(cfg.budget_soft_ns, cfg.budget_hard_ns)
    errors_logged = 0

    while unswbc.update(ct, game):
        budget.start()
        try:
            snap = observe(ct, game, world)
            decision = brain.decide(snap, budget)
            print(decision.action.to_line())
            if cfg.indicator:
                ct.set_indicator_string(f"{decision.reason} {decision.action!r}")
            if cfg.debug_log:
                ct.output_log(decision.reason, repr(decision.action), repr(decision.target))
        except Exception as exc:  # noqa: BLE001 - a crash is a death; keep playing
            emergency_move(ct)
            if errors_logged < 3:
                errors_logged += 1
                ct.output_log("ERROR", type(exc).__name__, str(exc)[:80])
        unswbc.end_turn()


if __name__ == "__main__":
    main()
