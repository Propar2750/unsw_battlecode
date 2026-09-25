# claudebot6

Based on claudebot5 (frozen at b8ab70d), the current best.

## Hypothesis

In claudebot5's measurements, 753 of about 840 deaths of dragons of length 10+ came on an "all-blocked"
turn, where every step was fatal, and all of those happened with 8 or more dragons on the team. The
emergency split now saves some long dragons, but the pockets still close. A large team of our own bodies
probably boxes itself in: teammates cut each other off, and the survival flood treats a teammate's body
like an enemy's without using the fact that teammates run the same rules. Find out who closes the pockets
(own team, enemy, own body) and prevent it where it starts. Small crowded maps (Colosseum, arena), where
our longest stays at 8-15, are the other known weakness.

## Results

(pending)

## Design (as implemented)

- `movement.build_occupancy`: tiles next to a lower-id teammate's head are `contested`; the survival
  flood (and after_path / child_occupancy) treats them as blocked, like risky tiles.
- `movement.closes_teammate`: a step that shuts a nearby teammate (head within 2 steps) into a pocket
  smaller than its visible length + 1, when leaving the tile free would not, is dropped from the safe
  steps whenever another safe step exists (wired in `Brain.decide`).
- Tests: `tests/test_team.py`.

`arena/results/20260924-102649-cb6-team.md` (claudebot6, claudebot5, swarm; 9 maps, both colours,
2 repeats; the games are deterministic, so each repeat is identical):

| # | bot | points (per 2 repeats) |
|---|---|---|
| 1 | claudebot6 | 54 / 72 |
| 2 | claudebot5 | 44 / 72 |
| 3 | swarm | 10 / 72 |

- Head to head vs claudebot5: **12-6** (6-3 as A, 6-3 as B). The colour decides Colosseum, arena and
  big_empty (B wins) and default, default_small, trophy (A wins); claudebot6 takes help,
  queen_of_spades and schooltime in both colours.
- vs swarm 15-3 (claudebot5 16-2): losses on schooltime (both colours, on length) and arena as A.
- Self-hits per dragon 0.220 (claudebot5 0.231). No wall, no-valid-action or timeout deaths.
- Sandbox (`20260924-015706-cb6-sandbox`, `...-015735-cb6-sandbox-swarm`): max 43.7M points per turn.

## Promotion (orchestrator, 2026-09-24)

Promoted over claudebot5 and frozen: more points, head to head won in both colours, fewer self-hits
per dragon. The one-game drop against swarm (schooltime, where both lose) is the target of claudebot7.
