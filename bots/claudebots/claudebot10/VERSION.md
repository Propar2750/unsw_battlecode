# claudebot10

Based on claudebot9 (frozen at 5b692a7). Goal of this push: win at least 90% (preferably 95%) of games
against gptbot and botv3 (bots/ourbot/botv3), by adding attacking (sprint head-on trades), defending
(sprint-aware threat avoidance) and exploring on top of claudebot9's survival and growth.

## Changes

- **Sprint head-on trades** (feat/c10-sprint-attack; cb/sprint.py, hunt.sprint_trade). Nothing
  moves during our turn, so an enemy head reachable by one sprinting MOVE (`MOVE NWW`) is a
  certain trade. cb/sprint.py simulates a MOVE step by step exactly (pay check, own body incl.
  the unmoved tail, heads vs bodies, pearls, portals, window-only tiles); hunt.sprint_trade runs
  an A* over body states toward each worthwhile enemy head. It replaces the adjacent-only
  trade_direction while `sprint_attack` is on (trade_enabled stays the master switch). Gates:
  our length <= 16, enemy known length >= max(5, ours + 2), team >= 3 dragons, <= 3 enemy
  heads in view, <= 8 steps, <= 300 simulated steps per turn, soft budget.
  Arena, 14 maps x both colours: vs gptbot 24-4 (claudebot9 23-5 in the same run), vs
  claudebot9 17-11. A debug copy traded 707 times in 56 games (587 of them sprints of 2-8
  steps) and every one ended in a head-to-head death that round. Estimated cost of a search
  on random boards: mean ~0.6M, worst ~9M points.
- **Champion survival** (feat/c10-champion; cb/split.py, cb/movement.py, Brain.decide). Against botv3
  we lost only on the round-500 longest-dragon tiebreak: our 30+ dragons lost their length to
  emergency splits (halving cascades, bulk handed to a stuck child) and to self-hits at 64/64
  dragons, where no split is legal. Defaults on:
  - `emergency_reserve_units` 12 + `emergency_reserve_min_length` 48 (split.reserve_blocks): a
    dragon shorter than 48 may not emergency- or trapped-split once the team has 52+ dragons;
    voluntary splits obey the reserve too (`split_respect_reserve`). Swept 8 / 12 / 16.
  - `emergency_wait_huge`: a dragon >= `emergency_split_huge_length` (48) with no own segment
    next to its head splits off 2 (waits) instead of halving (split.emergency_choice).
  - `emergency_stuck_child`: a split that would leave the parent under half our length, with a
    child that has no safe survivable first step, splits off 2 instead.
  - `giant_risky_length` 48: a giant whose only survivable steps are next to an enemy head (or
    blind portals) takes a SAFE pocket of >= `giant_pocket_min_count` (12) tiles ("giant-pocket").
  Off (negative): `big_length` (movement.trap_limits: margin + 0.25 L, flood cap up to 300 for
  dragons >= 60) lost 13-23 to claudebot10 and 18-18 on top of the rest; `split_max_units` 8
  and `emergency_split_max_units` 32 (for dragons < 48) did not help.

- **Small-map profile** (feat/c10-smallmap; config.apply_map_profile, config.split_cooldown_now).
  On small maps the side with more dragons wins by elimination (claudebot10 was 18-18 vs gptbot
  there; gptbot splits 2+2 with no cooldown). On a map of at most `small_map_area` = 256 tiles
  (arena 11x11, Colosseum and default_small 16x16 among the official maps), main.py switches cfg
  to: trap_fill_margin 3, split_child_margin 2, sprint_min_enemy 3, sprint_min_gain 1,
  sprint_min_units 2, sprint_max_enemy_heads 0 (no limit); and an opening rush: split cooldown 1
  (a fresh split child too) while round <= 50 and the team has fewer than ceil(area / 12)
  dragons, then the normal 5. `small_map_profile = False` turns it all off.

## Results

- feat/c10-champion (18 hard maps x 2 colours, `arena/bench`): see the table below. On
  claudebot10 @ c880beb, all rules together beat that base 26-10 and botv3 28-8 (base 24-12);
  ablations against that combination: without big 24-12 (so big is off), without the giant rule
  10-26, without wait/stuck 19-17, reserve 8 18-18 / 16 13-23, split_max_units 8 11-25, cap 32
  16-20. Rebased on @ 9a422d3 (with the trapped split): champion vs claudebot10 22-14, vs botv3
  27-9 (base 27-9), vs gptbot 28-8 (base 25-11). Full bench (97 maps): champion vs claudebot10
  94-99-1 (neutral: better on g06/g07/g15/g21, worse on g04_thin_tall 1-7, g02_tiny_maze 2-6,
  g09 2-6), vs botv3 176-18, vs gptbot 139-55; on the 179 bench games the base also finished
  before the run was stopped, both bots scored the same (botv3 86-8 vs 85-9, gptbot 61-24 each).

- claudebot10 @ 016a1d6 (sprint trades + fallback fixes), 14 official maps x 2 colours x 2 repeats
  (`20260929-021044-c10-atk-fix-official`): **vs gptbot 45-11 (80.4%)**, **vs botv3 36-20 (64.3%)**.
  Every game lost on autarky, dilemma, stronghold, trauma vs botv3 (stronghold/trauma vs gptbot too),
  always on the length tiebreak: our peak longest there is 4-17 (voluntary splits keep every dragon short).
- Sprint defence (feat/c10-sprint-defence, not merged): on top of sprint trades, bench A/B cut short at
  336/582 games (`20260929-002502-c10-def-ab`): defence on vs off 48-64; vs gptbot 79-33 (on) vs 87-25 (off).
  Negative, not merged.

- Small-map profile (feat/c10-smallmap), vs an unmodified copy (c10base):
  - 7 small maps (arena/bench g01/g02 tiny open/maze + s1 seeds, g03_small_portals,
    g22_crowded_small, arena) x 2 colours x 2 repeats (`sm-small`): **vs gptbot 23-5** (c10base
    9-19 in the same run), vs c10base 26-2.
  - Threshold 196 vs 256 on Colosseum + default_small (`sm-256`, `sm-256b`, 3 + 6 repeats): 256 beat
    196 28-8 head to head; vs gptbot 35-1 (196: 36-0), vs botv3 12-0 (both). Kept 256.
  - Medium maps with the profile up to 700 tiles (c10_700) against 256: devil, dilemma, trophy
    x 2 repeats (`sm-med-official`): vs gptbot 11-1 (256: 12-0), vs botv3 8-4 (8-4), head to head
    8-4; g11_coils x3 seeds + g13_rich_pearls x 1 repeat (`sm-med-bench`): vs gptbot 7-1 (7-1),
    vs botv3 8-0 (8-0), head to head 7-1. Stronger in the mirror, no gain against the targets:
    not adopted (small sample).
  - 14 official maps x 2 colours x 2 repeats at 5c510dd (`sm-official-gpt`, `sm-official-v3`):
    **vs gptbot 47-9**, **vs botv3 38-18** (016a1d6: 45-11, 36-20). arena, Colosseum, default_small
    12/12 against each; the other 11 maps run the same code as before (the losses are the same
    length-tiebreak maps as above).
- Final build @ 7598efa (all of the above; champion rules off on small maps), 14 official maps x
  2 colours x 2 repeats: `20260929-052510-c10-7598-official` **vs gptbot 41-15 (73%)**, **vs botv3
  37-19 (66%)**; same-run A/B against 3b0538e (before champion), `20260929-053047-champ-ab-official`:
  head to head 27.5-28.5, vs gptbot 44-12 (3b0538e 43-13), vs botv3 33-23 (35-21): neutral.
  Official-map losses: trauma 0/8, stronghold 3/8, autarky 3/8, dilemma 4/8 (length tiebreak).
- Tried, not merged: sprint defence (negative, above); giant hunt (feat/c10-giant-hunt: enemy
  length memory + giant sprint gates; 34-14 vs botv3 on giant maps but 12-16 / 9-14 against
  claudebot10 on official / small maps); grower role (feat/c10-grower: no voluntary split for
  round-0 dragons; no variant won the four length-tiebreak maps).

## Status

Frozen at 7598efa (2026-09-29): the user asked for a checkpoint. Target not reached (90% vs both).
claudebot11 continues from here with the in-flight branches feat/c10-sacrifice (botv3's
"keep 2, the rear walks out" trapped split + dead-end harvest) and feat/c10-explore-frag
(blind portals when idle + fragmentation cap on big maps), aimed at trauma/stronghold/autarky/dilemma.
