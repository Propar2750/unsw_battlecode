# claudebot7

Based on claudebot6 (frozen at 5c2f5c2), the current best. A merge of four labs, each run against
claudebot6 on its own; every change sits behind its own switch in `cb/config.py`, so the orchestrator
can bench ablations. Version string `claudebot7`.

## Features and switches

Defaults are the labs' shipped builds (all on). With every switch in the "off" column set, the bot
plays claudebot6 (for robust and hunt) or the pre-merge claudebot7 (for crowd and maze) exactly.

| feature | switch(es) in `cb/config.py` | default | off | source |
|---|---|---|---|---|
| portal-aware dragon reconstruction | none (a bug fix: `dragons.reconstruct(snap, nbr)`, `OwnBody`) | on | - | lab/robust |
| drop blind portal steps while another step is open | `avoid_blind_portals` | True | False | lab/robust |
| head-on trade: a short dragon steps onto a longer enemy head | `trade_enabled`, `trade_max_length`, `trade_min_gain`, `trade_min_enemy`, `trade_min_units` | True, 4, 1, 4, 0 | `trade_enabled=False` | lab/hunt |
| calm heads do not close the survival flood (small maps) | `crowd_calm_heads`, `crowd_calm_max_free`, `crowd_calm_max_area` | True, 1, 400 | `crowd_calm_heads=False` | lab/crowd |
| other bodies vacate a step later in the survival flood | `crowd_body_slack` | 1 | 0 | lab/crowd |
| a split child born out of view needs two exits | `crowd_child_exits_unseen` | 2 | 0 | lab/crowd |
| all-blocked fallback prefers an unlinked portal to kelp and bodies | `crowd_blind_portal_fallback` | True | False | lab/crowd |
| huge dragons may emergency-split whatever the team size | `emergency_split_huge_length` | 48 | 0 | lab/maze |
| a boxed-in long dragon splits off 2 and waits when its blocker moves on soon | `emergency_wait_max` | 8 | 0 | lab/maze |

Not ported (off by default in their labs, negative or neutral there): lab/crowd's
`split_parent_check` / `split_parent_extra` / `flood_contested_max_free`, lab/maze's `team_contested`,
`team_contested_forced_only`, `team_contested_after_path`, `team_polite` (claudebot6's teammate rules
stay as they are). Their tests skip on claudebot7.

## Sources in brief

- **lab/robust** (`lab/robust/VERSION.md`). Code review + 22 generated maps. (1) A segment just out of
  a portal whose far end is out of view was taken for a confirmed tail (vacate 1): now `reconstruct`
  follows `WorldMap.nbr`. (2) Blind portal steps died 39-58% of the time on the portal maps (0.3% for
  other target steps): `avoid_blind_portals`. vs claudebot6: 24-20 generated, 9-9 standard; vs swarm
  41-3 generated.
- **lab/hunt** (`lab/hunt/VERSION.md`). A longer enemy head next to one of ours about 60 times a game on
  crowded maps; a dragon of length <= 4 steps onto it (`cb/hunt.py`, `trade_*`). Standard maps: 15-3 vs
  claudebot6, 15-3 vs claudebot5, 14-4 vs swarm.
- **lab/crowd** (`lab/crowd/VERSION.md`). Almost every death is an all-blocked turn; on arena vs swarm
  52% of claudebot6's turns were "all-trapped" because the survival flood walls off every tile next to
  every foreign head. Calm heads (a head with >= 2 free steps takes one tile, not all three) cut that to
  29%; slack covers bodies that stand still while eating or splitting. Calm heads lose on big maps
  (screening 2-16 with it on every map), so they run only on maps of <= 400 tiles. Final: vs claudebot6
  12-6 standard, 27-17 generated; vs swarm 16-2. Max 43.5M points per turn.
- **lab/maze** (`lab/maze/VERSION.md`). On big generated maps the team sits at the 32-dragon cap, and
  all 668 deaths of dragons of length >= 30 on an all-blocked turn came with 32+ dragons, where the long
  emergency split was forbidden; halving then destroyed the longest (147 -> 74 -> 37 -> 19 -> dead).
  48, not 30, because `tests/test_endgame.py` pins "40 long at 32 dragons: no split". vs claudebot6
  24-20 generated, 9-9 standard (self-hits per dragon 0.249 vs 0.224 on standard maps: a known
  regression, probably the 2-segment wait children).

## Bench (arena/bench: 97 maps x 2 colours = 194 games vs claudebot6)

| build | W-L |
|---|---|
| claudebot7 before the crowd/maze merge (robust + hunt) | 127-67 |
| lab/crowd | 123-71 |
| lab/maze (includes robust) | 114-80 |
| claudebot7 with crowd + maze (this build) | **143-51** |

## Tests

`tests/test_crowd_flood.py` (claudebot7 names via `calm_cfg` / `slack_cfg`, plus a switch-off
fallback test and a `crowd_child_exits_unseen` wiring test; the two parent-check tests skip) and
`tests/test_maze_team.py` (emergency-split tests run; the four teammate-diagnostic tests skip). Both
still skip entirely on claudebot6.

## Results (orchestrator, 2026-09-24)

The bench (`arena/bench/`: the 9 standard maps, the 22 `arena/genmaps` and the same 22 generators
with seeds 1-3; 97 maps, both colours, 194 games per pairing) replaces the 18-game runs. Games are
deterministic, but any rule change makes games diverge, so each map is close to a coin flip between
near-equal builds: 18 games carry about +-3 of noise, 194 games about +-7 (one standard deviation).

| pairing (194 games) | result | file |
|---|---|---|
| claudebot7 vs claudebot6 | **143-51** | `20260924-164841-bench-c7full-vs-claudebot6` |
| claudebot7 vs itself without the crowd switches | 115-79 | `20260924-165645-bench-c7full-vs-c7_nocrowd` |
| claudebot7 vs itself without the maze switches | 107-87 | `20260924-170558-bench-c7full-vs-c7_nomaze` |
| claudebot7 vs swarm | **176-18** (standard 18-0, genmaps 38-6, seeds 1-3 120-12) | `20260924-171539-bench-c7-vs-swarm` |
| lab/grow vs claudebot6 | 96.5-97.5 (not merged) | `20260924-160600-bench-grow-vs-cb6` |

- claudebot6 against swarm was 15-3 on the standard maps and 38-6 on the genmaps.
- Trade sweep (lab/hunt variants against lab/hunt, 194 games each): `trade_max_length` 6 lost
  90-104, `trade_min_gain` 0 99-95 (noise), `trade_min_units` 8 92-101.5. The defaults stay.
- Deaths vs claudebot6: 0 wall (claudebot6 1), 0 no-valid-action, 0 timeouts. Self-hits per
  dragon 0.294 against claudebot6's 0.298.
- Sandbox (`20260924-171539-c7-sandbox`, big_empty, help and schooltime vs claudebot6): max
  **44.3M** points per turn (claudebot6 44.6M), mean 23.7M. No CPU events.
- Remaining swarm losses: small crowded maps (g22, g03 variants) and coiled starts (g11), mostly by
  elimination; ties on longest at round 500 (g18) go to total length.

## Promotion

Promoted over claudebot6 and frozen: it is the best bot and the submission candidate (not submitted).
