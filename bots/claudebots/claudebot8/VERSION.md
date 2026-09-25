# claudebot8

Based on claudebot7 (frozen at b16a28a). Two changes, both from round-2 labs (write-ups in
`docs/lab-notes/tight.md` and `docs/lab-notes/split.md`):

1. **Trade gate** (lab/tight, `cb/hunt.py`): no head-on trade while our team has fewer than
   `trade_min_units` = 3 dragons, or while more than `trade_max_enemy_heads` = 2 enemy heads are in
   view (a swarm-like enemy has lives to spare; 1-for-1 trades only thinned our team and lost games by
   elimination). Both 0 = claudebot7.
2. **Emergency split always allowed** (lab/split sweep): `emergency_split_max_units` 8 -> 64 (and
   `emergency_split_long_max_units` 32 -> 64). A dragon that would die on an all-blocked turn now
   always splits (below the unit limit) instead of dying.

## Results (bench: 97 maps x 2 colours = 194 games per pairing; 1 SD ~7 games)

| pairing | result | file |
|---|---|---|
| claudebot8 vs claudebot7 | **141-53** | `20260924-200810-final-claudebot8-vs-claudebot7` |
| claudebot8 vs swarm | **194-0** (claudebot7 176-18) | `20260924-202240-final-claudebot8-vs-swarm` |
| claudebot8 (cap 32) vs trader | 179-15 (claudebot7 183-11) | `20260924-195135-bench-claudebot8-vs-trader` |
| cap 32 vs cap 8 (lab/split) | 133-61 | `20260924-182027-sv-emerg32` |
| cap 64 vs cap 32 | 130-64 | `bench-c8_e64-vs-claudebot8` |
| no trade gate vs gate (vs mirror) | 105-89 (noise; the gate wins vs swarm) | `bench-c8_nogate-vs-claudebot8` |
| lab/tight (gate only) vs swarm | 187-7 | `20260924-181948-bench-tight-vs-swarm` |

- Sandbox (`20260924-200810-c8-sandbox`, big_empty, help, schooltime vs claudebot7): max 45.96M
  points per turn (claudebot7 45.37M), mean 23.8M; the judge limit is 100M. The run logged "ran out
  of time" 1x for claudebot8 and 3x for claudebot7 while the machine was overloaded (load ~45 on 24
  cores); see the submission check.
- Deaths vs claudebot7: 0 wall, 0 no-valid-action. Far more dragons are fielded (always-split makes
  many children), so absolute death counts are ~4x claudebot7's.

## Promotion

Promoted over claudebot7 and frozen; the best bot until claudebot9.
