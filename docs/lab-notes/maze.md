# lab/maze

claudebot6 (frozen) + lab/robust's fixes (portal-aware `dragons.reconstruct`, `avoid_blind_portals`;
merged so that `tests/test_robust_*` pass) + two emergency-split changes for big maps. Version string
`lab-maze`. Every new rule is a `cb/config.py` switch; the claudebot6 teammate rules are unchanged by
default.

## Question

claudebot6 beats claudebot5 12-6 on the 9 standard maps but lost 21-23 on the 22 generated maps
(`arena/results/20260924-104415-robust-gen-baseline.md`); claudebot5 won g04, g06, g07, g10, g14, g16,
g20, g21 in both colours. Why?

## Diagnosis (measured)

Tools (session scratchpad, not in the repo): a variant builder that sets Config defaults and adds a
per-decision CSV log (round, id, length, team size, reason, open/safe step counts, the safe count
recomputed with `contested` emptied, closes_teammate hits, after_path pass/fail, CPU ns), and a match
runner with private bot copies. Logging does not change play: the instrumented claudebot6 replays the
baseline games exactly (g07: 73/996 vs 139/922 in both).

1. **The 21-23 is noise.** A claudebot6 build with both teammate rules switched off plays exactly
   claudebot5's games (every map mirror-identical in both colours; claudebot5 self-play is decided
   by colour on every map). The teammate rules change few decisions, but any change makes a whole
   game diverge, so each diverged map is a coin flip between 2-0, 1-1 and 0-2 (SD of a 44-game total
   about 3.3). Instrumented claudebot6 vs claudebot5 on all 22 maps (21-23 again): relative margin of
   final longest (me-op)/(me+op) = **+0.010 +- 0.031**; claudebot6 had the *higher* total length
   (13440 vs 12906) and peak (2601 vs 2475). There is no measurable deficit on those maps.
2. **What the teammate rules do cost** (same 44 games, per decision; claudebot6 / claudebot5):
   "target" decisions 46.4% / 50.3%, "all-trapped" 40.1% / 36.3%, after_path failures 31.1% / 28.3%.
   Contested tiles remove a safe step in 4.2% of claudebot6's decisions and make 2.9% all-trapped on
   their own; closes_teammate fires in 1.1%. Budget: local p99 6 ms, never near the cutoffs (no
   budget-soft/hard decisions), so CPU is not the cause.
3. **Contested tiles at the end of a path are stale** (the set is where lower-id teammates' heads are
   now; after_path already drops `risky` for that reason). Dropping them (`team_contested_after_path =
   False`) brings after_path failures back to 28.2%; vs claudebot6 25-19, margin +0.023 +- 0.042
   (noise). Not shipped (kept as claudebot6).
4. **The real loss on big maps is the 32-dragon cap on the emergency split.** On the generated maps
   the team sits at 31-33 dragons from round ~100 on. All 668 deaths of dragons of length >= 30 on an
   all-blocked turn (44 games, both sides) came with 32+ dragons, where `emergency_split_long_max_units
   = 32` forbids the split; 406 (claudebot6) / 391 (claudebot5) such long deaths per 44 games.
5. **Halving destroys the longest.** With no own segment next to the head, emergency_split cuts the
   rear half, turn after turn: g20 (h30 build), dragon 10: 147 -> 74 -> 37 -> 19 -> dead in 4 rounds
   while the body in front of it was still moving on.

## Change

- `split.emergency_allowed`: a dragon at least `emergency_split_huge_length` (48) long may emergency
  split whatever the team size (below UNIT_LIMIT). 48, not 30: `tests/test_endgame.py` pins
  "40 long at 32 dragons: no split" (claudebot5's contract); 20 and 30 measured the same (below).
- `split.emergency_split(wait=True)` / `Brain.decide`: with keep_front and no own segment to free, a
  long dragon whose blocked neighbour tile frees within `emergency_wait_max` (8) turns splits off 2
  segments (waits) instead of its rear half.
- Off-by-default switches for the diagnosis: `team_contested`, `team_contested_forced_only`,
  `team_contested_after_path`, `team_polite`.
- Tests: `tests/test_maze_team.py` (forced-only contested, after_path without contested, huge-dragon
  exemption, wait split, Brain wiring); skipped for bots without the options.

## Results (final build)

Generated maps, 22 x both colours (scratch runner, same engine and harness settings):

| vs | W-L | as A | as B | final longest (sum) | total (sum) | rel. longest margin |
|---|---|---|---|---|---|---|
| claudebot6 | **24-20** | 12-10 | 12-10 | 1710 vs 1458 | 15072 vs 12403 | +0.043 +- 0.034 |
| claudebot5 | **29-15** | 16-6 | 13-9 | 1642 vs 1424 | 15333 vs 11421 | +0.076 +- 0.036 |

Standard maps, `arena/results/20260924-145040-maze-final-std.md` (maze, claudebot6, claudebot5, swarm):

| vs | W-L | notes |
|---|---|---|
| claudebot6 | **9-9** (not a win) | maze takes Colosseum, schooltime, trophy both colours; loses arena, big_empty, queen_of_spades both; help, default, default_small split by colour |
| claudebot5 | 14-4 | claudebot6: 12-6 in the same run |
| swarm | 16-2 | claudebot6: 15-3 |

- Deaths: no hit-a-wall, no-valid-action or timeout deaths anywhere; no errors.
- **Self-hits per dragon: standard maps 0.249 (claudebot6 0.224) - a regression**; generated maps
  0.301 vs claudebot6's 0.310 and 0.312 vs claudebot5's 0.290. The 2-segment "wait" children are
  the likely source (not verified).
- Not run: the generated maps vs swarm (time).
- Sandbox `arena/results/20260924-142753-maze-sandbox.md` (big_empty, help vs claudebot6, judge
  pricing): max **44.46M** points/turn (claudebot6 44.60M), mean 23.8M; maze won all 4 there.

## Screening runs (generated maps, 44 games each, vs claudebot6 unless noted)

| build | W-L | rel. longest margin | notes |
|---|---|---|---|
| null (trap_fill_cap 141) | 22-22 | - | diverges on 3 maps only |
| cb6 + huge 30 | 23-21 | +0.044 +- 0.036 | vs claudebot5 25-19; long deaths 406 -> 72 |
| cb6 + huge 20 | 23-21 | +0.044 +- 0.038 | |
| cb6, no contested after path | 25-19 | +0.023 +- 0.042 | |
| robust (lab/robust) | 24-20 | +0.013 +- 0.028 | |
| robust + huge 30 | 26-18 | +0.002 +- 0.026 | |
| robust + huge 30 + wait 8 | 24-20 | +0.030 +- 0.033 | vs claudebot5 29-14 (1 draw), +0.094 +- 0.038 |
| robust + forced-only contested, none after path | **16-28** | **-0.075 +- 0.040** | negative |
| robust + forced-only + huge 30 + wait 8 | 24-20 | +0.051 +- 0.038 | |

## Negative results

- **Forced-only contested** (contest only a teammate's single free exit): restores claudebot5's
  decision mix (target 49.8%, all-trapped 36.9%) but loses 16-28 to claudebot6 with a significantly
  negative margin. claudebot6's pessimistic contested tiles are worth their cost; kept.
- Dropping contested tiles at the end of a path: fixes the stale-tile after_path failures but moves
  nothing beyond noise.
- No change beats claudebot6 on the standard maps: 9-9.

## Verdict

Mixed. Beats claudebot5 on both map sets and claudebot6 on the generated maps (24-20, both colours
12-10), with more length on the board. It only ties claudebot6 on the standard maps (9-9), and
self-hits per dragon go up there (0.249 vs 0.224). By the stated criteria it should not be promoted
as is. Next: look at what the 2-segment wait children die of, or keep the huge-dragon exemption
without the wait rule.
