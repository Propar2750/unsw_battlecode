# lab/crowd

Based on claudebot6 (frozen), the current best. Topic: survival in crowds (small crowded maps,
many enemy dragons).

## Diagnosis (claudebot6, before any change)

Scratch tools (session scratchpad, not the repo): an instrumented copy of the bot prints one
line per turn (strategy label, round, length, team size, step statuses, chosen step, head and
destination, flood counts); a parser pairs every death with the dying dragon's last 6 turns and
its rank by length in the team. A recorder dumps each dragon's engine input so any turn can be
replayed and drawn (window, memory, kelp, portals) with the current code.

claudebot6 vs claudebot5 and swarm, 9 official maps + 7 small generated maps (g01, g02, g03,
g11, g13, g14, g22), both colours:

- **Almost every death is an "all-blocked" turn** (every step fatal). Official maps vs claudebot5:
  1189 hit another dragon + 590 hit itself + 177 head-on out of 2252 deaths; vs swarm 1062 + 439
  + 149 of 1886. About 40% of them came after two or more "all-trapped" turns (the dragon knew it
  was in a pocket). The rest of the head-ons: we stepped onto a RISKY tile ("target" 109 / 83,
  "all-trapped" 92 / 91).
- **The survival flood was the bottleneck.** On arena vs swarm 52% of all our turns were
  "all-trapped" (Colosseum 10%, default_small 13%): the flood treats all three free tiles next to
  every foreign head as walls, so in a crowd every step looks like a pocket, targets are not
  pursued, no voluntary split passes, and the least-bad local step is taken over and over.
- **Crowd losses vs swarm are eliminations.** On the small maps cb6 lost 6 of 26 to swarm, 5 by
  elimination (g01, g03 both colours, g11, g22): our team split to 16 dragons on a 12x12 map and
  swarm's 60 short dragons filled the rest.
- **Deaths of the team's top two dragons (length >= 6)**, official maps vs claudebot5: 167 in 18
  games; 62 hit itself and 37 hit another dragon all-blocked, 17 + 6 died on a blind portal step.
- **Blind portal steps** (the far side is out of view): on Colosseum claudebot6 took 141 in two
  games vs claudebot5 and 68 of those dragons died on the step; 1 in 4 on default. But demoting
  them (see negative results) did not help: on Colosseum the dragons at a portal usually had no
  other exit at all (the portals sit in the gaps of the inner wall).
- **Case studies** (replayed): a length-10 dragon split in a pocket of 20 tiles, its child filled
  the pocket and the parent died three turns later; a split child born behind a portal found
  kelp on two sides and a teammate's head on the third and hit the kelp ("hit a wall",
  queen_of_spades); a length-2 dragon stepped onto a pearl in a pocket whose way out was a
  teammate's tail, which did not move (the teammate ate).

## What changed (cb/config.py, cb/movement.py, cb/strategy.py, cb/split.py)

1. **Calm heads do not close the flood (small maps).** `movement.head_free_steps` /
   `pressing_risky`: a risky tile (next to a foreign head) is a wall for the survival flood only
   when that head has at most `flood_risky_max_free` = 1 free step. A head with two or more
   choices takes one tile and leaves the rest, and every bot we know (claudebot, swarm, greedy,
   hunter) takes a free tile before it ever steps onto a head. The first step's own status is
   unchanged (a step next to a head is still RISKY and only taken when no SAFE step survives).
   Only on maps of at most `flood_calm_max_area` = 400 tiles: on big maps it loses (see below).
   All-trapped turns fell from 52% to 29% (arena vs swarm), 13% to 6% (default_small), 10% to 5%
   (Colosseum).
2. **Other bodies vacate a step later** (`flood_foreign_slack` = 1, `Occupancy.slack`): in the
   survival flood every foreign segment stays one step longer than reconstructed, because its
   owner may eat or split (its tail then stands still). Our own body stays exact.
3. **Split children born out of view need two exits** (`split_child_exits_unseen` = 2,
   `movement.split_child_viable(exits_unseen=...)`): around a tail outside the window we see
   neither its edges nor the heads that may move next to it before the child's first move.
4. **All-blocked fallback prefers an unlinked portal to kelp and to a body**
   (`movement.fallback_direction(portal_dirs=...)`): the far side is unknown, not certain death.
   Enemy head still first, teammate head still last. This removes the "hit a wall" deaths the
   other changes exposed (a child born with kelp, kelp, parent head, unlinked portal).
5. Kept as switches, off: `split_parent_check` / `split_parent_extra` (the parent must stay
   survivable after a voluntary split, `movement.parent_occupancy`), `flood_contested_max_free`
   (the same calm filter for the tiles next to lower-id teammates).

Tests: `tests/test_crowd_flood.py` (17 tests; skipped for bots without `pressing_risky`).

## Screening (scratch runner, games vs claudebot6 unless noted)

Small set = arena, Colosseum, default, default_small, queen_of_spades, trophy + g01, g02, g03,
g11, g13, g14, g22 (26 games per opponent). W-L, elimination wins, mean final longest margin:

| build | vs claudebot6 | vs claudebot5 | vs swarm |
|---|---|---|---|
| claudebot6 | 13-13 (mirror) | 16-10 | 20-6 (5 lost by elimination) |
| calm, max free 0 (no risky tile blocks the flood) | 19-7 (6 elim wins) | 18-8 | 24-2 |
| calm, max free 1 | 16-10 | 17-9 | 25-1 |
| calm 0 + contested calm 0 | 13-13 | 19-7 | 24-2 |
| calm 1 + contested calm 1 | 15-11 | 16-10 | 24-2 |
| calm 1 + parent check | 18-8 | 13-13 | 23-3 |
| **calm 1 + slack 1** | **20-6** | **19-7** | **24-2** |
| calm 0 + parent check | 18-8 | 17-9 | 26-0 |

calm 1 + slack 1 (every map, `c1sl`) on all 31 maps vs claudebot6: official 11-7, generated
22-22; vs swarm 17-1 and 42-2. It won every small crowded generated map but lost both colours
of g04, g06, g07, g08, g10, g19 and g21 (big, maze or corridor maps). Split by component on
those 7 maps + help + big_empty (18 games vs claudebot6):

| build | W-L |
|---|---|
| calm 1 + slack 1 | 2-16 |
| calm 1 only | 7-11 |
| slack 1 only | **13-5** |
| calm 1 + slack 1, calm only for length <= 12 | 4-8 (12 games) |

So the shipped build uses slack everywhere and calm only on small maps (<= 400 tiles: arena,
Colosseum, default_small, g01, g02, g03, g11, g22).

## Results (final build)

`arena/results/20260924-143014-crowd-final.md` (lab/crowd, claudebot6, claudebot5, swarm; the 9
official maps, both colours, 108 games, `--jobs 3`, run next to other agents' jobs):

| # | bot | points / 54 | as A | as B |
|---|---|---|---|---|
| 1 | **crowd** | **38** | 19 | 19 |
| 2 | claudebot6 | 33 | 14 | 19 |
| 3 | claudebot5 | 30 | 16 | 14 |
| 4 | swarm | 7 | 4 | 3 |

- **vs claudebot6 12-6**: 4-5 as A, 8-1 as B. Lost Colosseum, big_empty, default, queen_of_spades
  and schooltime as A, trophy as B; won arena, default_small and help in both colours.
- vs claudebot5 10-8 (6-3 as A, 4-5 as B); claudebot6 went 12-6 against it in the same run.
- **vs swarm 16-2** (claudebot6 15-3 in the same run): lost Colosseum as B by elimination (our
  last dragon, length 12) and schooltime as B on length (12 against 14).
- Per map (points / 6): arena 5 (claudebot6 2), default_small 6 (3), help 5 (4), Colosseum 3
  (4), queen_of_spades 4 (5), big_empty, default, trophy 4 (4), schooltime 3 (3).
- Final lengths, mean over the games (ours / theirs, longest and total): vs claudebot6 37.1 /
  29.7 and 272 / 254; vs claudebot5 39.3 / 31.5 and 263 / 242; vs swarm 26.2 / 13.4 and 274 / 240.
- Deaths: 0 hit a wall, 0 no valid action, 0 timeouts (and no CPU events); 3496 hit another
  dragon, 1558 hit itself, 1000 head-on (claudebot6: 3463 / 1523 / 1076) over 6880 dragons
  fielded (6850).
- **Self-hits per dragon 0.226** against claudebot6's 0.222 in the same run (claudebot5 0.222):
  slightly higher, within what one changed game produces, but not lower.

`arena/results/20260924-143014-crowd-gen.md` (lab/crowd vs claudebot6 on the 22 maps of
arena/genmaps, 44 games): **27-17** (14-8 as A, 13-9 as B). Won g01, g02, g03, g08, g11, g21 and
g22 in both colours, lost g05 and g13 in both; the rest split. Mean final longest 37.0 / 36.6,
total 311 / 295. Self-hits per dragon 0.305 (claudebot6 0.303). No wall deaths.

The screening run of the same build against swarm on the generated maps is not repeated here
(orchestrator: swarm only once); calm 1 + slack 1 on every map went 42-2 against swarm there.

CPU (judge pricing): `arena/results/20260924-144658-crowd-sandbox.md` (lab/crowd vs claudebot6,
big_empty and schooltime, both colours, `--jobs 3`): **max 43.5M points per turn** (claudebot6
43.3M in the same games), mean 25.5M. The two help games hit the harness's 600 s wall-clock
limit under the shared load (not a CPU event); the calm filter does not run on help (4096
tiles), and the slack costs one dict lookup per flood step.

## Negative results (all removed from the code)

| idea | result |
|---|---|
| demote blind portal steps (never trap-safe, rank as a pocket of 2 / 4 / 8) | vs cb6 11-7 / 10-8 / 10-8, vs swarm 14-4 (cb6 15-3); portal deaths unchanged (174 vs 171): the dragons at a portal had no other way out |
| demote a step onto an enemy head's last free tile ("cornered", rank as a pocket of 2) | small set vs cb6 15-11, vs swarm 20-6; head-ons on target steps halved, head-ons on all-trapped turns rose |
| enemy reach: the flood also blocks tiles an enemy head reaches first within 2 / 3 / 4 moves (Voronoi race) | small set vs cb6 8-18 / 4-22 / 4-22, vs cb5 3-23 / 7-19 / 7-19: more pessimism kills growth |
| no voluntary split with >= 3 / >= 5 other heads in view | vs cb6 13-13 / 9-17, vs cb5 7-19 / 14-12, vs swarm 17-9 / 17-9 |
| voluntary splits only while unit_count x 24 (16) < map tiles | vs cb6 11-15 (14-12), vs swarm 20-6 (21-5) |
| emergency split for length >= 20 / 30 / 45 at any team size | not measured (stopped for time) |
