"""Every tunable number for botv2's planner, in one place.

Read as hyperparameters.X at call time (never `from hyperparameters import X`),
so tests and tuning can change a value in one place.
"""

PEARL_RADIUS = 5   # walking steps (no sprint) we look for pearls within
ROOM_TILES = 50    # tiles a safety search must reach to call it room to keep moving
TRAIL_GAP = 1      # spare steps when following our own trail; absorbs one surprise pearl
IDLE_SPLIT = False  # split the tail half off when long with no pearl target early on (main.py)

# Exploring (explorer.explore_dir; history: docs/specs/2026-09-28-explore-unseen-design.md)
EXPLORE = True         # head for unseen tiles or unlinked portals when there is no pearl target (main.py)
EXPLORE_RADIUS = 20    # walking steps the explorer's BFS looks for unknown tiles / unlinked portals within
EXPLORE_TRIES = 7      # candidates (nearest first) whose first step is tried before giving up
