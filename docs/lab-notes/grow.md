# lab/grow

Based on claudebot6 (frozen at 5c2f5c2). Target: our dragons grow slowly on some maps. On schooltime
(60x40) claudebot6 loses to swarm in both colours on length, and its dragons never pass ~17.

## Diagnosis (claudebot6, schooltime vs swarm, both colours)

Tools (scratchpad, not in the repo): an instrumented copy of the bot that writes one line per turn
(round, id, length, team size, reason, target kind and distance, head, tiles seen), an instrumented
swarm that writes its head and length, and a sweep runner that plays a config variant against
claudebot6, claudebot5 and swarm on the 9 maps in both colours and records final lengths and deaths.

- **We eat almost nothing.** The map spawns about 7.6 pearls a round (326 spawning tiles). Our whole
  team ate 255 pearls in 500 rounds (0.5 a round) as A and 215 as B. swarm ate about 2240.
- **Deaths and splitting are not the problem.** We lost 166 and 126 length in deaths, and no dragon of
  length 10+ died before round 300. There were no budget cutoffs locally. Total length stayed at 12-30
  for the first 100 rounds and never reached 110.
- **Where the pearls are.** By rows of 5 tiles, the spawn rate is 0.4, 0.7, 1.2, 1.45, 0.2, 0.2, 0.4 and
  3.0 pearls a round. The top edge is kelp, so the map does not wrap vertically. Both teams spawn in
  the top band (rows 0-9, 1.1 a round for both teams). Our dragons spent 78% (A) and 68% (B) of
  their turns there, and had 0 and 2 head-turns below row 30. Dragon 0 had seen 549 of 2400 tiles by round 100.
  Target kinds: predicted spawn 56%, visible pearl 28%, explore 11%, remembered 4.5%. Each dragon
  waited near the few slow spawns in the top band and re-checked stale tiles there. Every target's
  value is divided by its distance, so a far unexplored region never won.
- **Where swarm eats.** 1098 of swarm's ~2240 pearls came from the 20-80 gap tiles. Those tiles lie
  inside the kelp "classrooms" (rows 9-21), and swarm's heads were on them for 3147 turns. Ours ate 40
  there, in 154 turns. The classrooms fill up with pearls, and our survival flood (`movement.flood`)
  does not count a pearl tile as room: eating stops the tail, so a region carpeted with pearls is
  worth zero. A classroom therefore always looks like a trap. For a dragon that never splits that is
  true: in a dead end where every step eats, the tail never moves and the dragon fills the room with
  itself. swarm splits at length 4, so the length it eats leaves as 2-long children. The richest
  zone (1-20 gap, 2.5 a round, rows 33-38) can only be reached through portals, and neither bot
  reached it.
- **Hungry dragons.** Across the 9 maps (vs swarm), claudebot6's dragons spent 44-48% of their turns
  more than 40 rounds past their last pearl on default and queen_of_spades, and 25-35% on schooltime,
  trophy and default_small. On help and arena it was 0%.

## What changed

1. **Pearls count as room while the team may still split** (`cb/movement.py`, `cb/strategy.py`).
   `Occupancy.pearl_room` (`cfg.pearl_room = 1.0`) makes the survival flood's safety test and its early
   stop use the pearl-free room plus `pearl_room` for each pearl tile counted
   (`movement.pearl_weighted_room`). `trap_rank`, `after_path` and the split-child check use it. The
   *reported* room stays pearl-free, so `_best_local`'s "fewer pearls" tie-break and the old
   regression tests behave as before. strategy sets the weight to 1 only when a voluntary split is
   still possible (`cfg.pearl_room_needs_split`: round < `split_stop_round` and team <
   `split_max_units`). Then a dragon can shed what it eats. Otherwise it is 0 (claudebot6's rule).
2. **Hungry dragons explore far** (`cb/explore.py`, new; wired in `Brain._goal_step`). A dragon that
   has not grown for `cfg.hunger_rounds` (20) rounds, and has no visible or remembered pearl within
   `hunger_pearl_dist` (6), heads for a goal. The goal is the centre of the best far 8x8 cell of its
   own map memory: (unseen + 2 x probable pearls) / (distance + 8), sampled every 2nd tile, with a
   per-(id, cell) jitter so teammates spread out (`explore.pick_goal`). It steers to the BFS-reached
   tile nearest the goal. "Nearest" is measured on `explore.GoalField`, a BFS distance field from the
   goal over the static map (kelp, linked portals, unknown edges open). The field is built over
   several turns, up to `goal_field_ns` (18M) of a turn, because Manhattan distance leads into kelp
   dead ends. The first `goal_check_steps` (4) tiles of the path must pass `after_path`. Checking
   the whole path failed 84% of the time, because the far end of an exploration path is unseen and
   unseen tiles are not room. A goal is dropped when it is reached, after 60 rounds, or when it
   cannot be reached (it is then never picked again).
3. Config (`cb/config.py`): `pearl_room`, `pearl_room_needs_split`, `pearl_room_path`,
   `pearl_room_needs_emergency`, `pearl_room_max_length`, `hunger_rounds`, `hunger_pearl_dist` and
   `goal_*`. The ones not used by default are kept at their neutral values for the sweeps below.
4. `main.py`: `explore` added to the compiled-module preload list (`_CB_MODULES`). This came after the
   sandbox run, which therefore imported explore the slow way (~0.7M points more on a first turn).
5. Tests: `tests/test_grow_explore.py` (skipped for bots without `cb/explore.py`). It covers the
   weighted room (0, 0.5, 1, early stop, `trap_rank`), `pick_goal` (fresh memory, nothing left, disabled,
   unseen and pearl cells, exclusions, jitter spreading teammates), `GoalField` (round a wall over the
   wrap, grown over several turns equal to one pass, unreachable goal), `goal_step_target` (field
   against Manhattan dead end), and Brain wiring (hunger triggers goals, off switch, eating resets
   hunger, pearl_room gated on splitting).

## Results

### Final tournament: `arena/results/20260924-142824-grow-final.md`

lab/grow, claudebot6, claudebot5 and swarm on the 9 maps, both colours, 108 games, 0 errors.

| # | bot | points / 54 | as A | as B |
|---|---|---|---|---|
| 1 | **grow** | **36** | 18 | 18 |
| 2 | claudebot6 | 34 | 16 | 18 |
| 3 | claudebot5 | 32 | 17 | 15 |
| 4 | swarm | 6 | 3 | 3 |

- **Head to head.** vs claudebot6 **10-8**: 4-5 as A and 6-3 as B. vs claudebot5 9-9 (5-4 as A, 4-5 as B).
  vs swarm **17-1** (claudebot6 15-3, claudebot5 16-2). The one loss is Colosseum as B, where our
  last dragon was 3 long.
- **Per map** (points / 6): Colosseum 1 (claudebot6 5), arena 4 (3), big_empty 3 (5), default 6 (3),
  default_small 4 (4), help 4 (4), queen_of_spades 5 (4), **schooltime 6** (2), trophy 3 (4).
- **Schooltime final lengths** (longest/total/alive/peak):

  | game | grow | opponent |
  |---|---|---|
  | vs claudebot6, grow A | 81/323/23/81 | 24/114/11/24 |
  | vs claudebot6, grow B | 83/405/28/102 | 13/91/13/15 |
  | vs claudebot5, grow A | 96/320/22/96 | 17/95/13/17 |
  | vs claudebot5, grow B | 56/310/23/56 | 15/119/14/25 |
  | vs swarm, grow A | 21/222/21/52 | 10/205/65/29 |
  | vs swarm, grow B | 15/148/16/18 | 10/229/64/60 |

  claudebot6 on the same map: 14/99/11/17 against swarm's 18/237/64/39 as A, and 13/101/11/16 against
  15/271/66/28 as B.
- **Deaths.** No wall, no-valid-action or timeout deaths. Self-hits per dragon **0.218**
  (1664 / 7630). claudebot6 was 0.216 (1544 / 7163) and claudebot5 0.229 in the same run. That is 0.002
  higher than claudebot6. The "no increase" bar is missed by that margin, which is within the
  run-to-run spread of the sweeps (0.216-0.220 for this configuration).

### Generated maps

`arena/results/20260924-145158-grow-final-gen.md` (lab/grow vs claudebot6 on the 22 generated maps, both
colours, 44 games): **grow 20.5 - claudebot6 23.5** (20-1-23; grow 9.5 as A, 11 as B). Final longest
averaged 35.3 for grow and 36.7 for claudebot6; total 296 against 307. Self-hits per dragon: 0.305
(5920 / 19405) against 0.296. grow had no wall deaths; claudebot6 had 1.
The scratch runner's earlier measurement of nearly the same build (gP1SG in the table below) was
26-18 on these maps. The two runs differ by about 5 games, and that is the size of the noise.
Against swarm on these maps (scratch runner, gP1SG): 40-4, where claudebot6 was 38-6.

### CPU (judge pricing): `arena/results/20260924-142824-grow-sandbox.md`

vs swarm on big_empty, help and schooltime, `--jobs 3`: max **44.46M** points per turn, mean 26.2M
(swarm 42.2M). That is under 45M, but with little margin: claudebot6 reached 43.7M. The goal field
is capped at `goal_field_ns` = 18M, which is below the soft budget. Both help games hit the harness's
600s wall-clock timeout under the machine's load (load average ~45). That is a harness timeout, not a
bot timeout, and no CPU event was reported. The 4 games that finished were all won.

### Promotion bar

| requirement | met |
|---|---|
| beats claudebot6 head to head (10-8; 4-5 as A, 6-3 as B) | yes overall, not in both colours |
| at least as good vs swarm (17-1 against claudebot6's 15-3; schooltime won in both colours) | yes |
| self-hits per dragon no higher (0.218 against 0.216) | no, by 0.002 (within noise) |
| zero wall / no-valid-action / timeout deaths | yes |
| max CPU < 45M (44.46M) | yes, barely |
| (orchestrator) no worse on the generated maps | no: 20.5-23.5 against claudebot6 |

**Verdict: mixed. Do not promote as it stands.** The diagnosis holds, and schooltime is fixed: 6/6,
where claudebot6 scored 2/6, and both colours against swarm. The standard maps come out 36 against
34 points and 17-1 against swarm. But the head-to-head against claudebot6 is 10-8 overall and 4-5 as
A, and on unseen maps it loses 20.5-23.5 with slightly more self-hits. Across both map sets it is
30.5-31.5 against claudebot6: no general improvement, within noise. What generalises is the total
length on maps whose pearls sit in pockets or far from spawn. The round-500 tiebreak is the longest
single dragon, and neither change grows that.


## Sweeps (scratch runner; each row is 54 games: 9 maps x 2 colours x {claudebot6, claudebot5, swarm})

The games are deterministic per build, but under the machine's load (4 agents, load ~45 on 24 cores)
local budget checks on wall time add some noise. Two runs of the same logic (P1 and proom) differed by
1-2 games per opponent. About +-3 of 18 games is noise.

| build | vs cb6 | vs cb5 | vs swarm | final longest vs cb6 (ours / theirs) | total vs cb6 | self-hits / dragon |
|---|---|---|---|---|---|---|
| claudebot6 (lab copy) | 8-10 | 11-7 | 15-3 | 27.5 / 32.4 | 273 | 0.227 |
| G: hunger goals only | 8-10 | 13-5 | 14-4 | 37.2 / 33.7 | 264 | 0.217 |
| P1: pearl_room 1, always | 13-5 | 12-6 | **18-0** | 46.0 / 30.5 | 327 | 0.242 |
| P1G: P1 + goals | 13-5 | 11-7 | 18-0 | 42.9 / 31.6 | 317 | 0.240 |
| P05: pearl_room 0.5, always | 12-6 | 14-4 | 16-2 | 40.4 / 34.6 | 271 | 0.234 |
| P1 for length <= 8 | 10-8 | 9-9 | 17-1 | 39.5 / 41.1 | 307 | 0.233 |
| P1 for length <= 16 | 11-7 | 12-6 | 18-0 | 36.4 / 40.8 | 290 | 0.239 |
| P1G for length <= 12 | 12-6 | 8-10 | 18-0 | 36.7 / 31.2 | 313 | 0.229 |
| P0.75G for length <= 12 | 7-11 | 12-6 | 15-3 | 36.6 / 34.9 | 293 | 0.221 |
| PA1: pearl_room only at the end of target paths | 8-10 | 13-5 | 15-3 | 37.5 / 34.2 | 276 | 0.228 |
| PA1G | 7-11 | 8-10 | 17-1 | 35.5 / 33.9 | 289 | 0.220 |
| P1Gc2: P1G, split cooldown 2 | 13-5 | 12-6 | 16-2 | 34.8 / 33.8 | 288 | 0.242 |
| P1S: P1 while the team may split | 9-9 | 8-10 | 18-0 | 31.7 / 33.9 | 280 | **0.216** |
| **P1SG: P1S + goals (shipped)** | 9-9 | 10-8 | 16-2 | 40.1 / 31.8 | 288 | 0.220 |

Generated maps (`arena/genmaps`, 22 maps x 2 colours; same runner):

| build | vs cb6 | vs swarm | final longest vs cb6 | total vs cb6 | self-hits / dragon |
|---|---|---|---|---|---|
| claudebot6 (lab copy) | - | 38-6 | - | - | 0.301 |
| P1G | 20-24 | 38-6 | 35.0 / 33.7 | 316 | 0.307 |
| P1, only while an emergency split is allowed, + goals | 20-24 | 39-5 | 34.5 / 35.0 | 301 | 0.301 |
| P1S (no goals) | 25-19 | 38-6 | 33.1 / 33.6 | 294 | 0.304 |
| **P1SG (shipped)** | **26-18** | **40-4** | 36.0 / 34.2 | 300 | 0.301 |

Reading: counting pearls as room is what grows the total (+15-50 over claudebot6 on the standard maps)
and wins the games against swarm. Always counting them adds self-hits per dragon, mostly on arena and
help: the extra deaths are short dragons (length 4-12) on "all-blocked" turns in carpeted pockets,
705 against 888 in 8 traced arena/help games. Gating by length does not remove them. Gating on
"the team may still split" does (0.216-0.220). That variant also did best on the generated maps.
The goals help growth on schooltime (vs swarm our longest went from 19-20 to 34-37) and do not hurt
elsewhere.

## Negative results

- **Pearls as room without a gate** (P1, P05, P1G): the most wins on the standard maps (13-5 against
  claudebot6), but more self-hits per dragon (0.234-0.242 against 0.227) and 20-24 on the generated maps.
- **Length gates** (pearl_room only up to length 8, 12 or 16): the self-hits stay (0.229-0.239); they
  come from short dragons.
- **Pearl room only when an emergency split is allowed**: 20-24 on the generated maps.
- **Pearl room only for the end-of-path check** (PA1, PA1G): nothing changes. The per-step trap check
  still keeps dragons out of the carpets.
- **Faster splitting while harvesting** (split cooldown 2): no fewer self-hits.
- **Goals without the distance field** (Manhattan steering): dragons stuck against kelp. With the whole
  path trap-checked, 2612 of 3121 goal attempts failed on schooltime.
- **Value tweaks** (schooltime only, 4 games each): `value_explore` 0.5/1.0, `value_predicted_spawn`
  0.3, and no stale-tile exploration moved single games either way. That is chaos, not signal: one
  dragon that happens to find a rich pocket reaches 80-110.

## Honest caveats

- On schooltime the shipped build still barely eats in the classrooms (12 of 329 pearls in a traced
  game against swarm). From about round 100 the team is at `split_max_units` (16), so the gate turns
  pearl_room off. The schooltime gain comes from the goals (101 pearls from the bottom rows, against 11
  before) and from the ungated early game. Total team intake went from 255 to 329 (A) and from 215 to
  298 (B), and we now win both colours against swarm.
- Nobody reaches schooltime's portal-only 1-20 zone: a portal is unlinked until both ends are seen.
