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
- **Grower role, all off by default** (feat/c10-grower; split.is_grower, split.grower_holds,
  choose_split). A process is a grower if its first turn is round 0 (an original dragon) or,
  with `grower_inherit_length` > 0, if it starts at least that long (the piece that took the
  bulk in an emergency or trapped split; a voluntary child is 2 long). With `grower` on, a
  grower makes no voluntary split once `grower_min_length` long, or at any length with
  `grower_never_split`, or once the team has `grower_min_team` dragons. `grower_late_round`
  stops every dragon of `grower_late_length`+ late. `split_max_team_in_view` blocks voluntary
  splits with that many of our heads in view. Emergency and trapped splits are unchanged.
  Measured below: none of it clearly helps, so it stays off (see Results).

## Results

### Grower role (feat/c10-grower, 2026-09-29)

Official maps, 14 maps x 2 colours; "base" = claudebot10 unchanged (lab/c10base). Points / games.

| variant | vs botv3 | vs gptbot | vs base | notes |
|---|---|---|---|---|
| base, sweep runs 1-4 | 68/112 | 94/112 | - | |
| base, final run (x2) | 36/56 | 41/56 | - | |
| g6 / g10 (min length 6 / 10) | 18/28, 18/28 | 21/28, 22/28 | 12.5/28, 14/28 | originals of 3-4 split at 4 before reaching the threshold |
| gnever (a grower never splits) | 16/28 | 15/28 | 9/28 | longest 42.8 (base 25.6) but eliminated on small maps |
| gt3 / gt5 / gt8 (min team 3/5/8) | 18, 18, 17 /28 | 22, 22, 23 /28 | 13, 18, 10 /28 | |
| gi (gt5 + inherit 6), run 3 + final | 52/84 | 61/84 | 45/84 | final alone 33/56, 39/56, 25/56 |
| gi3 / gi8 (team 3 / 8, inherit 6) | 17/28, 20/28 | 21/28, 21/28 | 10/28, 16/28 | |
| gi8, run 4 + final | 57/84 | 62/84 | 48/84 | final alone 37/56, 41/56, 32/56 |
| gil (gi + late round 300, length 12) | 16/28 | 20/28 | 8/28 | |
| gic3 / c3 (team-in-view 3) | 16/28, 18/28 | 17/28, 22/28 | 14/28, 14/28 | |

autarky, dilemma, stronghold, trauma vs botv3: base 2/16 in the final run (4 games each); gi
0/16, gi8 2/16. No variant fixed them. Bench subset (14 maps x 2): vs botv3 base 22/28, gi
20/28, gi8 23/28; vs base gi 13/28, gi8 11/28. Mean final longest at round 500 on the bench:
base 45.2, gi8 51.4; on the official maps base 27.9, gi8 25.5 (botv3 75).

Why the grower does not fix the four maps (replays, gt5/gi vs botv3; lineage of every
round-0 dragon's bulk):
- dilemma and autarky: the long original spawns heading into a dead end of a one-wide kelp
  corridor. Every step is blocked at round 1-2, the emergency split halves it (13 -> 7+6,
  17 -> 9+8 -> 5+4) and the parent, still at the dead end, hits kelp by round 6. botv3's
  parent keeps 2 and the child walks out with the rest. That is split.emergency_split's
  fallback (keep_front with no freeing segment), not the voluntary policy.
- stronghold: ten of our children crowd one kelp room; the grower is boxed in and a trapped
  split leaves the parent 2 long and the child 12 (grower_inherit_length makes that child the
  grower). botv3's single dragon camps the twelve 1-1 pearl tiles and reaches 70-127.
- trauma: our dragons stay in the pearl-free open room on the left and never enter the pearl
  maze (x 11-36, the 1-1 tiles are at x = 11 and 36); the originals peak at 4-8. Movement or
  targeting, not splitting.
- everywhere: the longest piece loses most of its length in halving cascades of emergency
  splits (help: 94 -> 43+42 -> 22+21 -> 11+11 -> dead) and in trapped splits that hand the
  bulk to a child (2+N). Mean peak 42 vs final longest 28 on the official maps.

