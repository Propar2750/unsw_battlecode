"""Every tunable number for botv4's planner, in one place.

Read as hyperparameters.X at call time (never `from hyperparameters import X`),
so tests and tuning can change a value in one place.
"""

PEARL_RADIUS = 5   # walking steps (no sprint) we look for pearls within
MEMORY_PEARL_RADIUS = 12   # beyond PEARL_RADIUS: walking steps we look for pearls we saw earlier (pearls.find_remembered_pearl)
MEMORY_PEARL_BUDGET = 25   # ... only if walking steps + rounds since we last saw its tile is at most this
ROOM_TILES = 50    # tiles a safety search must reach to call it room to keep moving
TRAIL_GAP = 1      # spare steps when following our own trail; absorbs one surprise pearl
IDLE_SPLIT = True  # early on, split the tail half off when long, before chasing any pearl (main.py)
SPLIT_BEFORE_ROUND = 175  # idle split only before this round ...
SPLIT_MIN_LENGTH = 4      # ... and only when at least this long

# Enemy heads (safety.enemy_check): don't step our head in reach of an enemy head when we could split instead
HEAD_SPLIT_MIN_LENGTH = 7   # enemy_check only applies from this length (we must be able to split instead)
SPRINT_KILL_MIN_LENGTH = 3  # an enemy head 2 steps away counts once its known minimum length is this (it can sprint 2 steps)
SPRINT_ATTACK_MAX_STEPS = 5  # attacking.sprint_attack_viable: longest sprint (steps, the last into the enemy head) it looks for

# Exploring (explorer.explore_dir; history: docs/specs/2026-09-28-explore-unseen-design.md)
EXPLORE = True         # head for unseen tiles or unlinked portals when there is no pearl target (main.py)
EXPLORE_RADIUS = 20    # walking steps the explorer's BFS looks for unknown tiles / unlinked portals within
EXPLORE_TRIES = 7      # candidates (nearest first) whose first step is tried before giving up

# Endgame local collection handshake: the longest dragon wins the round-500 tiebreak
MERGE_ROUNDS = 75      # window for locally validated collector/donor transactions

# Sonar feature rollout: optional behavior requires separate arena evidence.
SONAR_STATIC = True
SONAR_CHILDREN = False
SONAR_PORTALS = False
SONAR_ATTACKERS = False
SONAR_MERGE = False
SONAR_ENEMY_REPORTS = False  # deferred; no wire kind allocated
SONAR_TEAM_CODE = 10
SONAR_RECEIVE_LIMIT = 64
SONAR_STARTUP_RECEIVE_LIMIT = 8
SONAR_CACHE_LIMIT = 256
SONAR_ASSEMBLY_LIMIT = 8
SONAR_ASSEMBLY_TTL = 12
SONAR_QUEUE_LIMIT = 256
SONAR_FACT_BUDGET = 32
SONAR_FAIR_INTERVAL = 8
SONAR_PORTAL_RADIUS = 2
SONAR_EXPLORER_TTL = 20
SONAR_ATTACK_TTL = 2
SONAR_COURIER_TTL = 12
SONAR_ATTACK_MIN_ENEMY = 7
SONAR_MERGE_TTL = 2
SONAR_COLLECTION_TTL = 6

# Leave time for body prediction, a bounded sonar flush and ENDTURN. The judge's
# monotonic virtual clock advances one nanosecond per metered CPU point.
SONAR_SEARCH_POINTS = 60_000_000
SONAR_BACKGROUND_POINTS = 72_000_000
SONAR_RECEIVE_POINTS = 80_000_000
SONAR_SYMMETRY_TILE_BUDGET = 4
