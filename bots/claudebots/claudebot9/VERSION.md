# claudebot9

Based on claudebot8 (frozen at 7d0ceab). One change, from lab/endgame (`docs/lab-notes/endgame.md`):

**Unit reserve for long dragons** (`emergency_reserve_units` = 8, `cb/split.py` emergency_allowed): a
dragon shorter than `emergency_split_long_length` (10) may emergency-split only while the team has
fewer than unit_limit - 8 dragons. Measured in claudebot8 vs claudebot7: 210 of 211 all-blocked deaths
of a near-longest dragon (>= 10 long, within 3 of the team's longest) happened with the team at the
64-dragon unit limit, where no split is legal, because short dragons had filled every slot with
emergency children. 0 = claudebot8.

## Results

| pairing | result | file |
|---|---|---|
| claudebot9 vs claudebot8 (bench, 194 games) | 104-90 (+7 over even, ~1 SD: positive but within noise) | `20260924-210242-bench-endgame-vs-c8` |
| claudebot9 vs swarm (9 standard + 22 genmaps, 62 games) | **61-1**, 0 errors, 0 wall deaths | `20260924-212346-c9-vs-swarm` |

- Deaths vs claudebot8: 189.6k against 206.0k (fewer doomed emergency children).
- CPU: the change only removes work (fewer splits); claudebot8's sandbox max was 45.96M points per
  turn (limit 100M) and 22.3MB memory per dragon (limit 48MB).
- Tests: `CB_BOT=claudebot9 ./run_tests.sh`: 509 passed, 11 skipped.

## Status

Final version of this push (the user is submitting). claudebot8 is the fallback: it has the stronger
evidence (141-53 vs claudebot7, 194-0 vs swarm); claudebot9 adds one small, conservative rule on top.
