"""claudebot: a modular UNSW Battlecode dragon.

Layering (a module only imports modules to its left):

    config, geometry < world < symmetry, dragons, pathing < movement, targets < strategy < main
    protocol reads the engine's stdin (main.py uses it instead of the official helper,
    which costs ~12M points to import in the judge); vision parses its window, or the
    official helper's objects, and writes into world; nothing else touches either.
    symmetry infers the map's symmetry and mirror-fills world; strategy.Brain attaches it
    to the world (world.sym) and vision updates it after each observation.

CPU: the judge prices Python at ~0.5k points per bytecode and ~4k per call, 100M per
turn with the first turn's imports included. Hot loops (pathing.bfs, movement.flood,
targets.score_targets, vision) are written for that pricing and bounded by budget.Budget;
tests/test_cpu_equivalence.py checks them against plainly written references.
"""
