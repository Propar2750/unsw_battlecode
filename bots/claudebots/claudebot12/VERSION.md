# claudebot12

Based on claudebot11 (frozen, merged to main). Goal: robust long dragons (the ladder rewards them:
botv3 beats our claudebots there) and at least 90% vs gptbot and botv3 locally.

Focus (from the trap analysis of claudebot11, lab/c12_trapdbg, 28 games, 405k dragon-turns):
3,779 trapped splits and 6,226 emergency splits against 397 voluntary; children of forced splits die
within 10 turns 28-51% of the time. Causes: giants' split-off-2 wait loop (emergency_wait_huge),
knife-edge static after_path (room == need, frozen heads, open-at-cap), teammate crowding (a
teammate entered the region in 65% of bad runs), own coiling in pearl fields for 20+ dragons.

## Changes

### feat/c12-robust-path: robust target checks (all flags, all OFF by default)

- `after_path_headroom` / `_ratio` (tested 4 / 0.25): after_path needs room >= need + max(4, L/4),
  the flood keeps going past need (movement.after_path).
- `after_path_head_reach` / `_near` (tested 2 / 6): future_state blocks tiles within 2 steps of any
  foreign head (teammates too) within Manhattan 6 of the path end.
- `after_path_cap_strict_length` / `after_path_cap_max` (tested 40 / 300): from new length 40 a flood at
  its cap is not "open"; the cap rises to min(300, max(cap, 2L)); a long dragon whose check failed does
  not take the next target unchecked when the budget runs out.
- `growth_control_length` / `growth_region_ratio` (tested 20 / 2.0): first-step floods run to room 2L;
  when no step reaches count 2L or the cap ("cramped"), _best_local prefers no-pearl steps (count >= half
  the best) and a pearl path needs first-step tail slack >= pearls on it. `growth_roomy_fallback`
  (tested on top): targets-trap ranks safe steps by count up to 2L.
- Tests: tests/test_robust_path.py; test_regressions help r100 accepts targets-trap with a strict cap.

## Results

### feat/c12-robust-path (plain, logging copies; lab/maps6 = stronghold, help, big_empty, trauma, g06, g07)

6 maps, both colours, repeats 2 (24 games per cell), W-D-L of the variant:

| variant | vs botv3 | vs gptbot | vs c12base |
|---|---|---|---|
| base (claudebot12 @ f72ee69) | 14-0-10 | 15-0-9 | - |
| headroom only | 11-0-13 | 16-0-8 | 12-0-12 |
| heads only | 10-0-14 | 16-0-8 | 14-0-10 |
| strict cap only | 11-0-13 | 20-0-4 | 11-0-13 |
| growth only | 13-0-11 | 17-0-7 | 12-0-12 |
| all four | 12-0-12 | 18-0-6 | 10-0-14 |
| all four + roomy fallback | 12-0-12 | 17-0-7 | 8-0-16 |

All 14 official maps, repeats 2 (56 games): all four vs c12base **15-4-37**, vs botv3 34-0-22, vs gptbot
42-0-14 (the base-vs-targets official run was stopped at wrap-up, so no reference for those two).

Traps (vs botv3 / vs gptbot): "bad starts" = turns entering all-trapped / trapped-split /
emergency-split / all-blocked, per 1000 dragon-turns; 20+ = % of turns of 20+ dragons all-trapped.

| variant | bad starts /1000 | 20+ all-trapped % | 60+ all-trapped % | turn before a bad start |
|---|---|---|---|---|
| base | 66.2 / 70.4 | 41.6 / 37.6 | 62.5 / 59.7 | target 64-66%, targets-trap 6% |
| headroom | 64.0 / 70.4 | 41.0 / 37.7 | 64.3 / 56.6 | target 60%, targets-trap 12% |
| heads | 64.6 / 69.3 | 42.0 / 37.6 | 65.5 / 62.0 | target 47%, targets-trap 23% |
| strict cap | 67.6 / 71.8 | 40.3 / 38.3 | 61.9 / 59.2 | target 62-65%, targets-trap 8% |
| growth | 66.0 / 69.8 | 39.8 / 38.1 | 60.1 / 56.3 | target 64-66%, targets-trap 7% |
| all four | 63.5 / 67.3 | 40.2 / 35.0 | 63.2 / 55.6 | target 40-43%, targets-trap 30-31% |
| all + roomy | - | 37.7 / 36.1 | 57.7 / 59.8 | - |

Reading: the checks do move the bad starts away from "target" turns (64% -> 40%), but the fallback
step (targets-trap) walks into the same traps, so bad starts drop only ~4% and deaths are unchanged
(9045 vs 9032 vs botv3). Most giant all-trapped turns are pockets under L/4 tiles with the tail
unreachable (trapdbg: 52% of 60+ all-trapped turns), which these end-of-path checks never touch.
No feature clearly reduces traps and all four clearly lose head-to-head on the official maps, so all
default OFF (code kept behind flags).

CPU (instrumented flood-node counts, help / g06 / big_empty vs botv3): mean flood nodes per turn
20-59 long 131 -> 185, 60+ 118 -> 176 (+40-50%), max 700 -> 1320 (60+). At ~30-40k judge points per
node that is ~+2M mean and up to ~+20M worst case for giants; the flood's soft-budget check still
bounds it. Zero extra cost with the defaults (flags off).
