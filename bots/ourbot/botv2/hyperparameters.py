"""Every tunable number for botv2's planner, in one place.

Read as hyperparameters.X at call time (never `from hyperparameters import X`),
so tests and tuning can change a value in one place.
"""

PEARL_RADIUS = 5   # walking steps (no sprint) we look for pearls within
ROOM_TILES = 50    # tiles a safety search must reach to call it room to keep moving
TRAIL_GAP = 1      # spare steps when following our own trail; absorbs one surprise pearl
IDLE_SPLIT = False  # split the tail half off when long with no pearl target early on (main.py)

# Exploring (decisions.Explorer; spec: docs/specs/2026-09-28-explore-unseen-design.md)
EXPLORE = True         # head for unseen sectors when there is no pearl target (main.py)
SECTOR_SIZE = 7        # sector side in tiles, about our 7x7 view
PORTAL_RADIUS = 10     # an unlinked portal this close (torus distance) beats any sector
ASTAR_MAX_NODES = 100  # A* expansions before a goal counts as TOO_COSTLY
MAX_GOAL_TRIES = 1     # A* calls per turn while choosing a goal
GOAL_SLACK = 10        # turn budget for a goal: 2 * its torus distance when picked + GOAL_SLACK
RETRY_COOLDOWN = 100   # rounds before a goal we couldn't plan or reach in time may be picked again
