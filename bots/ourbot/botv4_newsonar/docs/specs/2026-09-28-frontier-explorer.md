# Frontier Explorer: Behaviour

Date: 2026-09-28. Branch `feat/explore-frontier`. Code: `explorer.py` (`explore_dir`).
Replaces the sector/A* explorer (`2026-09-28-explore-unseen-design.md`, kept as history).

## When it runs

`main.execute_turn`, every turn except a split child's first turn:

1. `pearls.find_nearest_pearl` gives a pearl target → step towards it. **The explorer doesn't run.**
2. No pearl target (and no idle split, which is off) and `hyperparameters.EXPLORE` is on →
   `explorer.explore_dir(m, body.tiles, head, now, heading)`.
3. `explore_dir` returns -1 → `fallback.fallback_dir` picks a step we can keep moving from.
4. Fallback returns -1 too → trapped split, or keep heading if the split isn't legal.

The explorer has no memory. Every call looks at the map from scratch, so there's no goal,
budget, blacklist or cooldown. As the snake moves and sees new tiles, the answer changes
from turn to turn.

## What it looks for

A **candidate** is one of:

| Kind | Test | Distance |
|---|---|---|
| Unknown tile | `m.last_seen[idx] == -1` (never seen) | BFS steps `t` to the tile |
| Unlinked portal side on a reached tile | `m.nbr[idx*4 + d] == -2` | `t + 1` (walk there, then cross) |
| Unlinked portal side on the head tile | `m.nbr[head*4 + d] == -2` | `1` (cross now) |

Each candidate carries the **first step** of the walk to it. For a head-tile portal, that's the
crossing direction itself.

Unknown tiles and portals get **equal weight**. Only distance counts, and a portal pays one
extra step for the crossing.

## How candidates are found

- **The search.** It reuses this turn's cached optimistic BFS (`pathfinding.bfs(m, head, now, max_dist=0)`),
  the same search `find_nearest_pearl` has just run to `PEARL_RADIUS` (5). The explorer
  extends it to at most `EXPLORE_RADIUS` (20) steps, so the first 5 steps cost nothing extra.
- **BFS rules** (shared with every planner, see `pathfinding.py`):
  - Edges we haven't seen count as open, so the BFS walks into the fog. That's how it reaches unknown tiles.
  - Kelp is never crossed, and neither is an unlinked portal (`-2`), which is why portals are
    candidates rather than paths.
  - Our own body blocks a tile until the tail has left it (the body is modelled step by step).
  - **Other dragons seen this round block their tile at every depth.** Older sightings don't block.
- **Stopping.** The BFS stops as soon as `EXPLORE_TRIES` (7) candidates are collected, or at depth 20,
  or when nothing more is reachable.
- **Ordering.** Candidates are stable-sorted by `(distance, first step != heading)`: nearest first,
  then the one straight ahead, then BFS order (N, E, S, W expansion). Only the first 7 are kept.

## How one is chosen

The candidates are tried in order. A candidate's first step `d` is **accepted** if:

- `movement.can_move(m, head, d, now)` allows it: no kelp, no own body, no dragon seen this round.
  A step into an unlinked portal always passes this check; **and**
- either the step is a portal crossing from the head tile (no safety check, because where we land
  can't be simulated), **or** `safety.safe_check(m, body_tiles, [next tile], now, eat=False)` is
  not `NO_WAY_BACK`. Both `ROOM` and `UNKNOWN_NO_PATH` are fine, since exploring means stepping
  towards edges we haven't seen.

The first accepted candidate's first step is returned. A direction rejected once isn't checked
again. There are at most 4 directions, so at most 4 `can_move` calls and 3 safety searches, and
repeated safety checks come from the per-turn cache for free.

Only the **first step** is judged. The rest of the path to the candidate isn't checked, because
the explorer re-plans next turn with whatever it sees then.

## When it returns -1

- `head < 0` (the body tracker lost the head) or `body_tiles` is empty;
- no candidate within 20 steps: the whole map is seen with no unlinked portals, the fog is further than 20 steps,
  or the reachable area is cut off by our body, kelp or dragons seen this round;
- every candidate's first step is rejected. Candidates past the first 7 are never tried.

In all these cases `fallback_dir` picks the step.

## Known approximations

- **Stopping at 7 collected isn't exactly "the 7 nearest".** A portal found at depth `t` counts
  as `t + 1`, so it can beat an unknown tile at depth `t` that the BFS hadn't reached yet. A
  heading tie at the last depth can also miss the tile straight ahead. The pick is at most
  one step worse than the true nearest.
- **Duplicate first steps.** Many candidates share a first step, so in practice the 7 tries cover
  2–3 distinct directions.
- **No commitment.** When two areas of fog are about equally far, the heading tie-break is the only
  thing stopping the snake from flip-flopping between them.
- **Dragons as walls.** A dragon seen this round blocks its tile at every BFS depth, although it
  will have moved by the time we get there. In a crowd this can hide fog that is really reachable.

## Tunables (`hyperparameters.py`)

| Name | Value | Meaning |
|---|---|---|
| `EXPLORE` | `True` | explorer on/off |
| `EXPLORE_RADIUS` | `20` | deepest BFS step the explorer searches to |
| `EXPLORE_TRIES` | `7` | candidates collected and tried, nearest first |

Removed with the old explorer: `SECTOR_SIZE`, `PORTAL_RADIUS`, `ASTAR_MAX_NODES`, `MAX_GOAL_TRIES`,
`GOAL_SLACK`, `RETRY_COOLDOWN`. `pathfinding.astar` is still there but nothing calls it now.

## Cost

- **BFS:** at most 20 steps of the shared BFS; the first 5 were already paid for by the pearl search.
  It stops early once 7 candidates are found, which is cheap when fog is close.
- **Checks:** at most 4 `can_move` checks and 3 safety searches (at most `ROOM_TILES` = 50 tiles each).
- **Worst case:** open, fully seen ground around the head with fog about 20 steps away, where
  the BFS expands the whole 20-step diamond (several hundred tiles).

## Measured behaviour (vs the old explorer on main 22178af)

Full numbers: `arena/results/20260928-frontier-explorer-vs-old.md` (102 traced games, unsandboxed,
17 maps x 2 colours x seeds 1-3), plus the sandboxed runs below.

- **Wins:** new 60, old 38, draws 4. Strong maps: schooltime 6-0, trauma 6-0,
  default 5-1, default_small 5-1. Weak: g20_huge_portal_maze 1-5, g09_portal_heavy 2-4.
- **What the explorer does per call:**

  | Outcome | Share |
  |---|---|
  | step towards fog | 61.9% |
  | cross a portal | 1.0% |
  | -1, no candidate | 37.1% |
  | -1, all rejected | ~0% |

- **Why no candidate** (12 extra traced games): in 77% the head's BFS reaches 3 tiles or fewer (median 2),
  a tight spot made of kelp, our own coils and other dragons. Ignoring our body, the median area is ~230
  tiles, so these are **not** explored-out areas.

  | Cause | Share |
  |---|---|
  | own body hides the fog | 40% |
  | other dragons (walls at every depth) hide it | 45% |
  | no fog within 20 steps at all | 15% |

- **Coverage** (best dragon's share of the map seen): 0.60 / 0.685 / 0.731 at rounds 100 / 200 / 300,
  against 0.59 / 0.701 / 0.734 for the old explorer. New tiles seen per no-pearl turn: 3.84 vs 3.38.
- **CPU** (traced estimate, 4.1M + 400 per bytecode) inside `explore_dir` per call:

  | | p50 | p99 | max |
  |---|---|---|---|
  | new | 3.2M | 24M | 56M |
  | old | 3.5M | 13.5M | 18.7M |

  Whole-turn p99: 37.5M new vs 31.0M old. The traced estimate puts some turns over 100M in both bots,
  all from the pearl search's safety checks (up to 155M estimated), which the explorer didn't change.
- **Sandbox (the judge's real CPU pricing), 114 games:**
  - `arena/results/20260928-131147-frontier-sandbox-official.md`: 13 official maps x 3 repeats.
    New 51-27. Worst turn 90.5M new, 98.6M old.
  - `arena/results/20260928-132726-frontier-sandbox-genmaps.md`: 6 generated maps x 3 repeats,
    including the max-size `g06_max_open` and `g07_max_maze`. New 19-17. Worst turn 99.96M new,
    99.95M old.
  - **0 "exceeded CPU limit" events, 0 errors.** Both bots come within 1% of the 100M limit on
    the max-size maps. Tracing puts those turns in the pearl search's safety checks; the explorer's
    own worst call there is 11M. That margin is a pearl-search problem that needs its own fix.

## Tests

`tests/test_explore.py` (16 tests):
- nearest unknown by walking distance, not straight-line;
- a portal counts as `t + 1`, and a portal met first in BFS order still sorts after a nearer unknown;
- the heading tie-break;
- a rejected first step falls through to another direction, and `UNKNOWN_NO_PATH` is accepted;
- `can_move` refusal;
- all rejected → -1;
- the `EXPLORE_TRIES` cap, and stopping early once 7 are found;
- crossing on a portal tile, and a head-tile portal counting as 1;
- nothing within the radius → -1, and everything seen → -1;
- unknown head or empty body → -1;
- `find_nearest_pearl` then `explore_dir` in the same turn (shared cache).

`tests/test_main.py`: `test_real_explorer_heads_for_nearest_unseen_tile`, plus the main flow with
`explore_dir` patched.
