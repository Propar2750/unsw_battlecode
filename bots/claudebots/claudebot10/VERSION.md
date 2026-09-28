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

(filled in as they land)
