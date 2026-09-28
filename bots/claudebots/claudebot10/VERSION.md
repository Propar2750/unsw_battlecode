# claudebot10

Based on claudebot9 (frozen at 5b692a7). Goal of this push: win at least 90% (preferably 95%) of games
against gptbot and botv3 (bots/ourbot/botv3), by adding attacking (sprint head-on trades), defending
(sprint-aware threat avoidance) and exploring on top of claudebot9's survival and growth.

## Changes

- **Sprint head-on trades** (feat/c10-sprint-attack; cb/sprint.py, hunt.sprint_trade). Nothing
  moves during our turn, so an enemy head reachable by one sprinting MOVE (`MOVE NWW`) is a
  certain trade. cb/sprint.py simulates a MOVE step by step exactly (pay check, own body incl.
  the unmoved tail, heads vs bodies, pearls, portals, window-only tiles); hunt.sprint_trade runs
  an A* over body states toward each worthwhile enemy head. It replaces the adjacent-only
  trade_direction while `sprint_attack` is on (trade_enabled stays the master switch). Gates:
  our length <= 16, enemy known length >= max(5, ours + 2), team >= 3 dragons, <= 3 enemy
  heads in view, <= 8 steps, <= 300 simulated steps per turn, soft budget.
  Arena, 14 maps x both colours: vs gptbot 24-4 (claudebot9 23-5 in the same run), vs
  claudebot9 17-11. A debug copy traded 707 times in 56 games (587 of them sprints of 2-8
  steps) and every one ended in a head-to-head death that round. Estimated cost of a search
  on random boards: mean ~0.6M, worst ~9M points.

- **Giant hunt** (feat/c10-giant-hunt; cb/enemies.py, hunt.sprint_trade, hunt.approach_target).
  botv3 wins on length with 1-6 dragons of 100-300, which the window shows as <= 49 segments.
  - *Enemy length memory* (`enemy_memory`, `enemy_trail`, `enemy_memory_rounds` 40): per process,
    enemy id -> (last round, lower bound, exact), from the visible count (len(chain) when
    complete, else the parts in view) and a trail bound: an enemy head seen on a tile whose
    body still covers it N rounds later is at least N long. An exact sighting replaces the
    bound (split/sprint shrink); a bound not raised for 40 rounds is forgotten. Sprint targets
    are valued by max(visible count, bound).
  - *Giant gates* (`sprint_giant`, `sprint_giant_length` 40, `sprint_giant_max_length` 30,
    `sprint_giant_min_units` 2): a target known to be >= min(40, 2 * ours + 10) ignores the
    enemy-head crowd limit (in a crowd only giants are targets), needs a team of 2, and a
    dragon of ours up to 30 long may trade when the giant is >= 3x its length.
  - *Approach* (`giant_approach`, off; `giant_approach_value` 2.0): a target next to a giant
    head in view but out of sprint reach. Not better than the two above, so left off.

## Results

- claudebot10 @ 016a1d6 (sprint trades + fallback fixes), 14 official maps x 2 colours x 2 repeats
  (`20260929-021044-c10-atk-fix-official`): **vs gptbot 45-11 (80.4%)**, **vs botv3 36-20 (64.3%)**.
  Every game lost on autarky, dilemma, stronghold, trauma vs botv3 (stronghold/trauma vs gptbot too),
  always on the length tiebreak: our peak longest there is 4-17 (voluntary splits keep every dragon short).
- Sprint defence (feat/c10-sprint-defence, not merged): on top of sprint trades, bench A/B cut short at
  336/582 games (`20260929-002502-c10-def-ab`): defence on vs off 48-64; vs gptbot 79-33 (on) vs 87-25 (off).
  Negative, not merged.

(filled in as they land)

- **Giant hunt** (2026-09-29). 12 bench maps where botv3 grows giants (g06_max_open, g07_max_maze,
  big_empty, help, s1_g07_max_maze, s1_g06_max_open, s2_g06_max_open, s3_g07_max_maze,
  g10_corridors, s1_g08_rooms, g12_sparse_pearls, s1_g12_sparse_pearls), both colours, not
  sandboxed. Base = claudebot10 before the change. Kills counted from the replays: enemy dragons
  dying head-to-head on one of our dragons' turns, by their length at death; "longest" = the
  enemy's longest dragon at the start of that round (>= 20).

  | variant | vs botv3 (2 x 24) | vs gptbot (24) | kills >= 40 | kills >= 100 | longest killed |
  |---|---|---|---|---|---|
  | base | 30-18 (14-10, 16-8) | 23-1 | 175 | 57 | 44 |
  | memory only (`sprint_giant` off) | 15-9 (1 run) | 23-1 | 89 (1 run) | 28 (1 run) | 23 (1 run) |
  | memory + giant gates (**default**) | 34-14 (17-7, 17-7) | 23-1 | 174 | 68 | 52 |
  | + approach (`giant_approach`) | 33-15 (14-10, 19-5) | 22-2 | 170 | 75 | 42 |

  +4 wins in 48 vs botv3 is inside the noise (about +-7 at 95%), but consistent across the two
  runs and never worse vs gptbot. Approach raised the 100+ kills but not the wins, so it stays
  off. CPU: EnemyLengths.update costs ~15% of reconstruct() on a window with 35 enemy segments
  (~0.2M points); the sandbox check timed out under machine load and was not repeated.
