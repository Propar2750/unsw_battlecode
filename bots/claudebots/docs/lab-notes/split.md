# lab/split: bench sweep of the split and emergency parameters

Based on claudebot7 (frozen at b16a28a). The only change is one config value:
**`emergency_split_max_units = 32`** (was 8). Version string `lab-split`. Tests: 501 passed and
12 skipped with `CB_BOT=lab/split ./run_tests.sh`.

## Why

Before this, claudebot3-7 tuned every split and emergency parameter on 9 maps, in noisy runs of
18-72 games. There, emergency caps of 16 and 64 "moved nothing beyond noise" (claudebot3/VERSION.md).
The 97-map bench (194 games, 1 sd ~7 games) now includes the small crowded maps and coiled starts.
Those are where claudebot7 still loses by elimination (HANDOFF known problems 1 and 2: most deaths
are all-blocked turns in large teams). With the cap at 8, a dragon shorter than 10 in a team of 8 or
more just dies on an all-blocked turn. With a higher cap it splits and lives.

## Sweep (each variant vs claudebot7, 194 games, `--mapdir arena/bench`, `--jobs 4`)

Each variant was made with `arena/variant.py claudebot7 lab/sv_<name> key=value`.

| variant | overrides | result (variant-cb7) | file |
|---|---|---|---|
| sv_units32 | `split_max_units=32` | 93-101 (neutral) | arena/results/20260924-173843-sv-units32.md |
| sv_emerg16 | `emergency_split_max_units=16` | **116-78** (+38) | arena/results/20260924-173843-sv-emerg16.md |
| sv_emerg32 | `emergency_split_max_units=32` | **133-61** (+72) | arena/results/20260924-182027-sv-emerg32.md |
| sv_e16_stop450 (vs sv_emerg16, not cb7) | `emergency_split_max_units=16 split_stop_round=450` | 53-66 after 119 of 194 games, stopped (no gain; likely worse) | none (killed, log only) |
| sv_child3, sv_stop450 | `split_child_length=3`; `split_stop_round=450` | not run (cancelled for time; the emergency results took priority) | - |

Where emerg32 wins, by map family (8 games each: the base map plus seeds 1-3, both colours):
g03_small_portals, g11_coils, g13_rich_pearls, g14_many_dragons and g22_crowded_small 8-0;
g10_corridors 7-1; g16_odd_maze 7-1. It loses g07_max_maze 2-6, g20_huge_portal_maze 2-6,
g15_long_dragons 3-5, g12_sparse_pearls 3-5 and g19_portal_islands 3-5. The standard maps are even
or better (arena, big_empty, help and trophy 2-0). Colour split: 73 of 97 wins as A, 60 as B.
emerg16 showed the same pattern, only weaker (g03 and g22 8-0; g18 and g20 lost).

## Notes and follow-ups

- At 32, `emergency_split_max_units` equals `emergency_split_long_max_units`, so the length-10
  exemption no longer matters below 32 dragons. Above 32 dragons only `emergency_split_huge_length`
  (48) applies. Try **64** next (an emergency split whenever it is legal): the trend 8 -> 16 -> 32
  was +38, then +72.
- 16 -> 32 is +17 wins against the same opponent. That is just above the ~14 trust line, and the
  two runs never played each other directly. A head-to-head sv_emerg32 vs sv_emerg16 would confirm it.
- A higher `split_max_units` (16 -> 32) is neutral. More voluntary breadth does not help; surviving
  all-blocked turns does.
- The losses cluster on big maze and portal maps (g07, g20), where the team is already large. Those
  are candidates for a map-size condition if the 64 test regresses there.
- Needs a sandbox pricing pass (`--sandbox` on the big maps) before promotion: more emergency splits
  means more child processes and first turns.
