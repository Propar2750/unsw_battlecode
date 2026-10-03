"""Every tunable number for botv4's planner, in one place.

Read as hyperparameters.X at call time (never `from hyperparameters import X`),
so tests and tuning can change a value in one place.
"""

PEARL_RADIUS = 5   # walking steps (no sprint) we look for pearls within
MEMORY_PEARL_RADIUS = 12   # beyond PEARL_RADIUS: walking steps we look for pearls we saw earlier (pearls.find_remembered_pearl)
MEMORY_PEARL_BUDGET = 25   # ... only if walking steps + rounds since we last saw its tile is at most this
PEARL_VETO_ROUNDS = 20     # rounds find_remembered_pearl skips a pearl find_nearest_pearl rated NO_WAY_BACK (pearls.veto; issue #21)
ROOM_TILES = 50    # tiles a safety search must reach to call it room to keep moving
QUEEN_ROOM_TILES = 75     # the queen's room search must reach this many tiles (policy.QUEEN; spec docs/specs/2026-10-02-queen.md)
QUEEN_UNSURE_EXTRA = 4    # the queen takes an unsure enemy length ("at least n") as n + this
QUEEN_FOG_TILES = 25      # the queen's room search counts as room if it reached this many tiles before unseen edges stopped it
QUEEN_SPRINT_RADIUS = 1   # the queen's sprints stay within this wrapped Chebyshev distance of her start head: the 3x3 bubble (policy.QUEEN; spec docs/specs/2026-10-02-queen-bubble.md)
QUEEN_FALLBACK_SPLIT = 2  # segments the queen splits off when no step passes her checks (queen_turn fallback)
QUEEN_SPLIT_UNTIL_ROUND = 75  # queen_turn step 1b (her strategic split) only before this round; her trapped split (4.3) is not bound by it (spec docs/specs/2026-10-03-split-rule-v2.md §2)
DEFENSE_MAX_STEPS = 4     # defense.py: longest free-step sprint considered for hiding (path CPU)
DEFENSE_DIST_CAP = 20     # defense.py: threat BFS depth; further counts as DEFENSE_DIST_CAP + 1
DEFENSE_ROOM_CHECKS = 8   # defense.py: trap-class room searches per defense turn at most (each ~1-5M points; spec 2026-10-02-queen-survival.md §4)
PATROL_RADIUS = 15        # patrol.py: walking steps the queen's pearl patrol looks within (was 40: CPU, spec 2026-10-02-queen-cpu.md)

# Splitting (splitting.decide; strategy docs/strategy/splitting.md, specs docs/specs/2026-10-02-splitting.md, 2026-10-03-split-rule-v2.md)
SPLIT_UNTIL_ROUND = 350      # rule 1: before this round, split as soon as length >= SPLIT_MIN_LEN; no strategy splits from this round on
SPLIT_MIN_LEN = 4            # rule 1: the smallest length that splits (4 = 2 + 2, the smallest legal split)
SPLIT_CHILD_LEN = 2          # segments the child gets (the rear SPLIT_CHILD_LEN of our body)
EAT_FIRST_MARGIN = 1         # rule E: no split this turn if the head would eat more than this many pearls more than the child
PAST_FEW_ROUNDS = 3          # a pearl seen at most this many rounds ago still counts for the tail
EAT_FIRST_MAX_STEPS = 4      # rule E: path length cap for counting pearls eaten this turn (CPU)
TRAIL_GAP = 1      # spare steps when following our own trail; absorbs one surprise pearl
IDLE_SPLIT = True  # early on, split the tail half off when long, before chasing any pearl (main.py)
SPLIT_BEFORE_ROUND = 350  # idle split only before this round (issue #6: fixed for now, dynamic later) ...
SPLIT_MIN_LENGTH = 4      # ... and only when at least this long

# Enemy heads (safety.enemy_check): don't step our head where an enemy head that sees us as longer can sprint to it
SPRINT_ATTACK_MAX_STEPS = 5  # longest sprint (steps, the last into the head) attacking.sprint_attack_viable looks for, and enemy_check fears
CHASE_RADIUS = 20         # attacking.chase_path: BFS steps a normal dragon looks for a way next to the enemy queen's head

# Allies (safety.friendly_check; spec docs/specs/2026-10-02-friendly-check.md): don't take an ally head's last free neighbour
FRIENDLY_CHECK = True     # normal dragons' planners avoid boxing in an ally (Level 1); False = the check is off (A/B, kill switch)

# Exploring (explorer.explore_dir; history: docs/specs/2026-09-28-explore-unseen-design.md)
# Free-step sprints along planned paths (movement.sprint_steps; spec docs/specs/2026-10-01-free-step-sprint.md)
SPRINT_MAX_CHECKS = 3  # sprint lengths (longest first) given the end-of-turn enemy/room checks per turn

EXPLORE = True         # head for unseen tiles or unlinked portals when there is no pearl target (main.py)
EXPLORE_RADIUS = 20    # walking steps the explorer's BFS looks for unknown tiles / unlinked portals within
EXPLORE_TRIES = 7      # candidates (nearest first) whose first step is tried before giving up
EXPLORE_ALLY_PENALTY = 3  # steps added to a candidate an ally head in view (not our queen) is closer to (policy.NORMAL; 0 = off; spec docs/specs/2026-10-02-explore-ally-penalty.md)

# Endgame merge (communication.py, main.py): the longest dragon wins the round-500 tiebreak
MERGE_ROUNDS = 75      # in the last this-many rounds merge by sonar (the queen sends QUEEN_POS, walkers TARGET, others STATUS) and suicide next to a longer ally
MERGE_EQUAL_DIES = True   # an equal ally in range kills us too if we have no merge target (merge.suicide_now; spec docs/specs/2026-10-03-merge-v2.md §1); False = strictly longer only
MERGE_RELAY = True        # endgame walkers send their merge target (TARGET word) instead of STATUS, and TARGET words are heard (intel.py; spec docs/specs/2026-10-03-merge-v2.md §2); False = STATUS as before, TARGET dropped
MERGE_TARGET_MAX_AGE = 7  # rounds a longer ally's position stays worth walking towards, counted from its sighting round, relays too (communication.MergeTarget)
MERGE_WALK_MAX_NODES = 200  # nodes the merge-walk A* (pathfinding.astar_toward) expands per turn; ~400 points per bytecode, ~300 bytecodes per node: at most ~25M points (aim ~10M)

# Sonar v2 (intel.py; spec docs/specs/2026-10-02-sonar.md). 3 positions per ENEMIES report (plus the queen's position) is fixed by the packet (communication.MAX_REPORTED)
QUEEN_POS_MAX_AGE = 2      # rounds a queen position (seen or heard) stays usable (intel.py)
ENEMY_REPORT_MAX_AGE = 1   # rounds an enemy report stays usable by the queen (intel.py)
ENEMY_REPORT_RADIUS = 5    # Chebyshev radius round the queen of the box normal dragons report enemy heads in (11x11)

# Pearl claims over sonar (intel.py, pearls.py, routes.py; spec docs/specs/2026-10-02-pearl-claims.md, issue #16)
PEARL_CLAIMS = True        # send pearl claims and skip pearls allies claimed (intel, pearls, routes); False = off
PEARL_CLAIM_ROUNDS = 2     # rounds a heard claim blacklists its pearl: the round it is heard and the next

# Multi-pearl routes (routes.py; spec docs/specs/2026-09-30-multi-pearl-route-design.md)
ROUTES = True             # plan an order of pearls (routes.plan); False = only the greedy find_nearest_pearl
ROUTE_MAX_PEARLS = 4      # pearls in one route at most
ROUTE_CANDIDATES = 5      # nearest pearls (within PEARL_RADIUS) routes are built from
ROUTE_CHECKS = 4          # distinct end states room-checked per turn (a room check is ~1-5M points)
ROUTE_WALKS = 12          # routes walked with the simulated body per turn
ROUTE_LEG_SLACK = 4       # a leg may be this many steps longer than the Manhattan distance between its pearls
ROUTE_LEG_MAX_TILES = 40  # a leg search gives up (no leg) after reaching this many tiles: CPU cap on unreachable pearls
POCKET_ROUTES = True      # normal dragons may plan pocket routes (normal_turn; spec docs/specs/2026-10-02-pocket-routes.md); False = room routes only
POCKET_MIN_PEARLS = 3     # pearls a route ending in a trap needs outside a pocket (the tail half splits out after)
ESCAPE_FOG_TILES = 8     # escape_check: a child room search that meets unseen tiles after at least this many tiles counts as room

# First turn CPU (main.py; spec docs/specs/2026-10-02-first-turn-cpu.md §2.4)
FIRST_TURN_ROWS = 5      # a process's first turn builds the map's nbr rows within this many rows of its head: vision radius 3 + 2 for an enemy head's sprint (its enemy_check); the rest next turn
