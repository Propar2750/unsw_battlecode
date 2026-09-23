# claudebot5

Based on claudebot3 (frozen at 7fe99c4), the current best. It does not include claudebot4's
mirror fill, which was a negative result.

## Hypothesis

Between strong bots, games go the distance: all 18 claudebot3-vs-claudebot4 games ended on length at
round 500. At round 500 the longest single living dragon wins, then total length. claudebot3 splits
until round 400 and never decides which dragon should be the long one. A length endgame should win
those games: grow one designated dragon for the tiebreak, stop splitting it, protect it, and put the
right team structure in place early enough. It must not give up claudebot3's resistance to elimination.

**Verdict: confirmed, by a different mechanism than the one proposed.** The measurements showed
that splitting and pearl policy are not what loses the tiebreak: the long dragons die, nearly
always on a turn where every step is fatal, and claudebot3 forbade the emergency split for them
once the team had 8 dragons. Letting a long dragon split there (keeping the bulk of its body)
wins the head-to-head against claudebot3 14-4 (7-2 in each colour). The designated-grower ideas
were tested and moved nothing beyond noise.

## Measurements (claudebot3, before any change)

Scratch tools (in the session scratchpad, not the repo): a runner that wraps unswbc's own
`run.execute` and records the `LENGTH` line of every ROUND block the engine sends to every dragon
(both teams, every turn) plus every death; `-v` alone does not print lengths. Each worker slot has
private copies of the bots, so there is no `.unswbc-build` race. The games are deterministic: the
same pairing gave the same games in the harness (claudebot3 vs claudebot4 10-8 here, 8-10 from
claudebot4's side in cb4-mirror) and in repeated scratch runs.

claudebot3 against itself (9 maps, 18 sides), claudebot4 and swarm (9 maps x 2 colours):

| vs | W-L | to r500 | final longest ours / theirs | total ours / theirs | dragons ours / theirs | our 2nd longest | our peak (any round) |
|---|---|---|---|---|---|---|---|
| claudebot3 | 9-9 | 18 | 48.5 / 48.5 | 197 / 197 | 8.6 / 8.6 | 40.3 | 75.5 |
| claudebot4 | 10-8 | 18 | 46.1 / 47.8 | 197 / 202 | 8.1 / 8.7 | 39.3 | 74.6 |
| swarm | 16-2 | 16 | 34.5 / 21.8 | 121 / 356 | 7.4 / 47.1 | 22.0 | 40.0 |

- **Length curve** (mean longest, ours / theirs), rounds 100, 200, 300, 400, 450, 499:
  - vs claudebot3: 16.7, 31.4, 43.1, 45.4, **58.2, 48.5** (the same for both sides);
  - vs claudebot4: 17.1/16.3, 31.8/31.7, 46.6/42.5, 43.7/48.2, 42.4/53.6, 46.1/47.8;
  - vs swarm: 16.2/14.0, 15.7/19.5, 23.1/23.8, 22.8/23.4, 28.6/20.8, 34.5/21.8.

  Between strong bots the longest dragon shrinks over the last 50 rounds (58.2 -> 48.5): it dies,
  and the peak over the game (75.5) is far above what is alive at the end.
- **Short dragons hold little length.** Dragons of length <= 4 carry 3-5% of the team's
  length at round 500. The team is 7-9 dragons, mostly long. Splitting does not waste the
  length; losing the long dragons does.
- **The longest dies late, often.** The team's longest (length >= 10) died from round 400 on
  1.5 times a game against claudebot3 and 2.1 against claudebot4. On help, dragons of 350 and 380
  died at rounds 382 and 451; on big_empty, 82 at round 378.
- **How the long dragons die.** Deaths of our dragons of length >= 10 in the 45 games: 421 hit
  itself and 332 hit another dragon on an **all-blocked** turn (every step fatal). Only ~60 were
  on any other turn (target, all-trapped, head-on). **All 785** of those all-blocked deaths had
  the team at 8 dragons or more, where `emergency_split_max_units = 8` forbids the emergency split.
  121 of them were the team's longest at the time. Head-on deaths of long dragons are rare
  (~30), so "avoid risky steps late" has little to win.

## What a dragon can know (for any endgame rule)

- Its own length, the round, the team's dragon count (`UNIT_COUNT`), `UNIT_LIMIT`, its own id,
  and whether its process started at round 0. It sees other dragons only in its 7x7 window,
  and a teammate's length only if the whole body is in view.
- It cannot know whether it is the team's longest. Every process is alone, and a child starts
  with nothing.
- **Sonar** (sonar.md) sends one uint32 a turn along the facing, after the action. It stops at
  the first dragon or kelp, either team, with no sender. On a 64x64 map with 8-30 of our
  dragons, a ray reaches whoever is ahead, often an enemy or our own body. A "team longest"
  value would spread slowly and unreliably, and could be spoofed by any sender. It would also
  only help a rule that picks one grower, and the grower tests below found no value in that. It
  was not implemented.

## Design (cb/split.py, wired in cb/strategy.py)

- **`split.emergency_allowed(snap, cfg)`** (new). The emergency split may be used when
  `cfg.emergency_split` is on, the team is below `UNIT_LIMIT`, and either:
  - the team has fewer than `emergency_split_max_units` (8) dragons (claudebot3's rule); or
  - we are at least `emergency_split_long_length` (10) long and the team has fewer than
    `emergency_split_long_max_units` (32) dragons.
- **`split.emergency_split(..., keep_front)`** (new argument). For a dragon at least
  `emergency_split_long_length` long, the largest candidate j wins instead of the most even
  split. So the parent keeps the bulk (the child's tail is our segment next to the head, freed
  when the child moves). The parent has the map memory and knows its whole body. A long child
  would be a new process with an empty map that does not know its body for `length` moves. With
  no candidate, the rear half is still split off.
- Every rule is local (own length, team count), so each process applies it alone. No sonar.
- Config (`cb/config.py`): `emergency_split_long_length = 10`,
  `emergency_split_long_max_units = 32`, `emergency_keep_front = True`. The voluntary policy
  is unchanged (min 4, max 24, stop at round 400).

## Sweeps (scratch runner: variant vs claudebot3, claudebot4 and swarm, 9 maps, both colours; 54 games)

The same build gives the same games under this load, so repeats add nothing. Between builds,
about +-3 games is noise.

| build | vs cb3 | vs cb4 | vs swarm | total /54 | final longest vs cb3 (ours / theirs) |
|---|---|---|---|---|---|
| claudebot3 | 9-9 | 10-8 | 16-2 | 35 | 48.5 / 48.5 |
| long >= 10 exempt, even split, no team cap | 10-8 | - | 16-2 | - | 34.3 / 28.8 |
| + keep_front, no team cap (the team reaches 64) | 14-4 | - | 16-2 | - | 39.3 / 22.6 |
| + keep_front, cap 32 (**shipped**) | **14-4** | **11-7** | **16-2** | **41** | **51.3 / 35.0** |
| cap 24 | 13-5 | - | 16-2 | - | 52.4 / 44.3 |
| cap 20 | 13-5 | 11-7 | 13-5 | 37 | 45.1 / 42.8 |
| cap 40 | 14-4 | 11-7 | 16-2 | 41 | 41.5 / 23.1 |
| long >= 6 | 9-9 | 9-9 | 15-3 | 33 | 45.2 / 43.6 |
| long >= 8 | 10-8 | 11-7 | 15-3 | 36 | 53.9 / 36.8 |
| long >= 13 | 9-9 | 14-4 | 17-1 | 40 | 41.7 / 39.6 |
| long >= 16, no team cap | 9-9 | - | 17-1 | - | 35.1 / 23.4 |

**Negative results** (on top of the shipped build; all removed from the code):

| idea | vs cb3 | vs cb4 | vs swarm | total /54 |
|---|---|---|---|---|
| designated growers: from round 250, no voluntary split above length 8 | 11-7 | 11-7 | 16-2 | 38 |
| ... from round 300, above 10 | 15-3 | 10-8 | 16-2 | 41 |
| ... from round 200, above 12 | 16-2 | 10-8 | 16-2 | 42 |
| ... from round 300, above 6 | 12-6 | 12-6 | 15-3 | 39 |
| voluntary splits stop at round 300 (instead of 400) | 12-6 | 14-4 | 13-5 | 39 |
| ... at round 350 | 11-7 | 12-6 | 13-5 | 36 |
| max length 16 (instead of 24) | 14-4 | 11-7 | 16-2 | 41 |
| trapped split: when every step is a pocket, split the rear off so the parent fits the roomiest | 8-10 | 11-7 | 14-4 | 33 |
| ... only from round 400 and length >= 10 | 11-7 | 13-5 | 16-2 | 40 |

A grower rule that needs no communication (a late length cap on splitting) changes nothing
beyond noise. The stop round and length cap from claudebot3 are still right. Splitting to fit a
pocket costs more than it saves.

**What changed in the games** (shipped build against claudebot3; claudebot3 self-play in
brackets):
- Our team is 14.7 dragons at round 500 [8.6], with total length 352 [197].
- The team's longest (length >= 10) dies from round 400 on 0.94 times a game [1.50].
- Our final longest is 51.3 against claudebot3's 35.0. Part of the margin is that our
  larger team crowds the board and claudebot3's champion grows less.
- The remaining losses are on the small crowded maps (arena, queen_of_spades, default,
  default_small), where every dragon stays at 8-15. There, the longest dies after a few
  "all-trapped" turns and an emergency split only delays it.

## CPU (judge pricing, `--sandbox`)

- `arena/results/20260924-001329-cb5-sandbox.md` (vs mybot on big_empty, help and schooltime,
  `--jobs 3`): max **42.8M** points per turn, mean 26.5M.
- vs swarm, 500 rounds, both colours (scratch run, files deleted):

  | map | colour | max | mean |
  |---|---|---|---|
  | big_empty | A / B | 42.6M / 43.0M | 26.5M / 26.3M |
  | help | A / B | 43.3M / **44.2M** | 23.1M / 23.0M |

  claudebot3 reached 43.0M on help and claudebot4 44.4M. The change adds no per-turn work. The
  maxima are child first turns, and the team makes more children now. Under the 45M target,
  with little margin; the judge limit is 100M.

## Tests

`CB_BOT=claudebot5 ./run_tests.sh`: 363 passed, 3 skipped. `CB_BOT=claudebot3` still passes;
the new file skips on older bots.

`tests/test_endgame.py` covers:
- `emergency_allowed`: small team, the team cap, the long exemption and its cap, `UNIT_LIMIT`
  (never at the limit, limit - 1 allowed), 0 disabling the exemption, the master switch;
- `keep_front`: the largest candidate (and the child's tail next to the head), the rear-half
  fallback, partial bodies, legality over lengths 2-39 and team sizes;
- Brain wiring on arena.map with a coiled dragon: a long dragon in a team of 10 splits and keeps
  the front; a short one dies "all-blocked" as before (and so does a long one with the
  exemption off); a small team splits evenly unless the dragon is long.

## Results

### Final tournament

`arena/results/20260924-002358-cb5-length.md`: claudebot5, claudebot3, swarm, hunter and greedy on
all 9 maps, both colours, 180 games. There were 0 errors and 0 CPU events. The only round-0/1
deaths are the known coiled help spawns, 8 for every bot: no build race.

| # | bot | W-D-L | points | as A | as B |
|---|---|---|---|---|---|
| 1 | **claudebot5** | 66-0-6 | **66** | 33 | 33 |
| 2 | claudebot3 | 55-0-17 | 55 | 27 | 28 |
| 3 | swarm | 38-0-34 | 38 | 19 | 19 |
| 4 | hunter | 16-0-56 | 16 | 8 | 8 |
| 5 | greedy | 5-0-67 | 5 | 2 | 3 |

- **Head to head.** vs claudebot3 **14-4**: 7-2 as A and 7-2 as B, every game on length at
  round 500. The losses were arena (as B), default (as A), and queen_of_spades (both colours).
  This is not close, so no second head-to-head was run.
- **Against the refbots.** vs swarm 16-2 (claudebot3 16-2), vs hunter 18-0 (18-0), vs greedy
  18-0 (17-1).
- **Deaths.**

  | bot | hit a wall | no valid action | timeouts | hit itself | hit another dragon | head-to-head |
  |---|---|---|---|---|---|---|
  | claudebot5 | 0 | 0 | 0 | 1411 | 3083 | 778 |
  | claudebot3 | 0 | 0 | 0 | 1166 | 1774 | 686 |

  The absolute counts are higher because claudebot5 fields 6438 dragons against 4364.
- **Self-hits per dragon**: claudebot5 1411 / 6438 = **0.219**; claudebot3 1166 / 4364 = 0.267 in
  this run (0.263 in cb3-split).

**Promotion bar:**

| requirement | met |
|---|---|
| more points than claudebot3 (66 against 55) | yes |
| wins the head-to-head in both colours (7-2 and 7-2) | yes |
| self-hits per dragon no worse than claudebot3's (0.219 against 0.263) | yes |
| zero wall, no-valid-action and timeout deaths | yes |
| no worse against swarm than 16-2 (16-2) | yes |

## Next

- **Small crowded maps** (arena, queen_of_spades, default_small, default) are where the
  remaining head-to-head losses are. The longest stays at 8-15 and dies after a few
  all-trapped turns. A better survival flood near the end, not a split rule, is the likely fix.
- **The 44.2M help maximum** leaves little room under 45M. A cheaper child first turn would
  help if anything is added.
- **Sonar** stays unused. See "What a dragon can know" for why a team-longest broadcast is
  unlikely to pay.

## Promotion (orchestrator, 2026-09-24)

Promoted over claudebot3 and frozen. It meets every part of the bar in cb5-length: 66 points against 55,
14-4 head to head (7-2 in each colour), self-hits per dragon 0.219 against 0.267, no wall,
no-valid-action or timeout deaths, and 16-2 against swarm (the same as claudebot3).
It is now the best bot and the submission candidate (not submitted: that waits for the user's go-ahead).
