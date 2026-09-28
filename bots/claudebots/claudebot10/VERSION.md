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

## Results

- claudebot10 @ 016a1d6 (sprint trades + fallback fixes), 14 official maps x 2 colours x 2 repeats
  (`20260929-021044-c10-atk-fix-official`): **vs gptbot 45-11 (80.4%)**, **vs botv3 36-20 (64.3%)**.
  Every game lost on autarky, dilemma, stronghold, trauma vs botv3 (stronghold/trauma vs gptbot too),
  always on the length tiebreak: our peak longest there is 4-17 (voluntary splits keep every dragon short).
- Sprint defence (feat/c10-sprint-defence, not merged): on top of sprint trades, bench A/B cut short at
  336/582 games (`20260929-002502-c10-def-ab`): defence on vs off 48-64; vs gptbot 79-33 (on) vs 87-25 (off).
  Negative, not merged.

(filled in as they land)
