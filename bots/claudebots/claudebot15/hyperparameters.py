"""Every tunable number for claudebot15's planner, in one place.

Read as hyperparameters.X at call time (never `from hyperparameters import X`),
so tests and tuning can change a value in one place.
"""

PEARL_RADIUS = 5   # walking steps (no sprint) we look for pearls within
MEMORY_PEARL_RADIUS = 12   # beyond PEARL_RADIUS: walking steps we look for pearls we saw earlier (pearls.find_remembered_pearl)
PEARL_REJECT_ROUNDS = 20  # a pearl find_nearest_pearl found a certain trap is no remembered target for this many rounds
MEMORY_PEARL_BUDGET = 25   # ... only if walking steps + rounds since we last saw its tile is at most this
ROOM_TILES = 50    # tiles a safety search must reach to call it room to keep moving
TRAIL_GAP = 1      # spare steps when following our own trail; absorbs one surprise pearl
IDLE_SPLIT = True  # early on, split the tail half off when long, before chasing any pearl (main.py)
SPLIT_BEFORE_ROUND = 175  # idle split only before this round ...
SPLIT_MIN_LENGTH = 4      # ... and only when at least this long

# Enemy heads (safety.enemy_check): don't step our head in reach of an enemy head when we could split instead
HEAD_SPLIT_MIN_LENGTH = 7   # enemy_check only applies from this length (we must be able to split instead)
SPRINT_KILL_MIN_LENGTH = 3  # an enemy head 2 steps away counts once its known minimum length is this (it can sprint 2 steps)
GROWER_FROM = 150          # grower mode (safety.STRICT) from this round ...
GROWER_MIN_LENGTH = 10     # ... for dragons at least this long: enemy_check also counts unknown sprinters 2 steps away ...
GROWER_REACH = 3           # ... and, if 3, heads 3 steps away
SPRINT_ATTACK_MAX_STEPS = 5  # attacking.sprint_attack_viable: longest sprint (steps, the last into the enemy head) it looks for

# Exploring (explorer.explore_dir; history: bots/ourbot/botv4/docs/specs/2026-09-28-explore-unseen-design.md)
EXPLORE = True         # head for unseen tiles or unlinked portals when there is no pearl target (main.py)
EXPLORE_RADIUS = 20    # walking steps the explorer's BFS looks for unknown tiles / unlinked portals within
EXPLORE_TRIES = 7      # candidates (nearest first) whose first step is tried before giving up

# Endgame merge (communication.py, main.py): the longest dragon wins the round-500 tiebreak
MERGE_ROUNDS = 75      # in the last this-many rounds, broadcast (head, length) by sonar and suicide next to a longer ally

# CPU (budget.py): on the judge a turn over 100M points kills the dragon; keep every turn under ~70M
CPU_SOFT = 45_000_000  # points spent this turn after which optional searches stop (more pearl checks, remembered pearls, explorer)
CPU_HARD = 58_000_000  # ... after which fallback_dir takes a legal step without safety checks
