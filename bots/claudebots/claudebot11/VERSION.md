# claudebot11

Based on claudebot10 (frozen at 7598efa, merged to main in 6b906c6). Goal: at least 90% (preferably
95%) wins against gptbot and botv3 (bots/ourbot/botv3) on the official maps.

claudebot10 at the freeze, 14 official maps x 2 colours x 2 repeats: vs gptbot 41-15 (73%), vs
botv3 37-19 (66%). Remaining losses: trauma, stronghold, autarky, dilemma (all on the round-500
longest-dragon tiebreak: our dragons stay short) and a few elimination losses to gptbot.

## Changes

- **Sacrifice the front** (feat/c11-sacrifice; split.emergency_choice, movement.split_child_safe_steps).
  dilemma/autarky start our dragons in 1-wide kelp columns whose ends are every-round pearl tiles;
  with no own segment to free the emergency split halved (13 -> 7 -> 4 -> 2 -> dead by round 5),
  while botv3 keeps 2 at the front and shuttles +2 -2 all game. `emergency_sacrifice_front`: when the
  parent is doomed (no own segment next to the head to free, and no foreign neighbour freeing within
  `emergency_doomed_free` = 8 turns; unknown vacate times may free), split off length - 2 when the
  child (head on our tail) has a SAFE first step; with our tail out of sight
  (`emergency_sacrifice_blind`) the split is made unchecked, since halving leaves the child the same
  head. Order: own segment to free, then a real wait (keep_front, a foreign neighbour freeing within
  emergency_wait_max) splits off 2, then the sacrifice, then the giants' wait / halving and the
  stuck-child rule. The sacrifice beats the giants' wait because a parent walled in by kelp and its
  own neck never frees.
- **Loose trapped-split child** (`trapped_split_loose_child`; split.trapped_split,
  movement.split_child_loose): a child that fails split_child_viable is still accepted with a SAFE
  first step and either length >= 4 (it can split again) or >= `trapped_loose_min_pearls` (2) pearls
  within `trapped_loose_reach` (12) tiles.
- **Corridor harvest** (`corridor_harvest`, off; cb/harvest.py). A pearl target rejected by
  after_path (or a pocket step next to the head) is taken when its end lies in a dead-end pocket
  (<= `harvest_max_depth` 10 tiles, walls seen), pearls - 2 >= `harvest_min_net` (2), an
  emergency split is legal at the end (unit limit, reserve), the child has room for its length +
  `harvest_child_margin` (4) outside the pocket, no enemy head within `harvest_enemy_radius` (4) of
  the mouth and fewer than `harvest_max_per_farm` (1) of our other dragons (no enemy) in or near it.
  It fires (137 "harvest" moves in one stronghold game) but loses: see Results.

## Results

Measured on claudebot10 (feat/c10-sacrifice; claudebot11 is the same code), no sandbox, both colours:

- Corridor maps dilemma, autarky, stronghold, trauma x 2 repeats (`sac-b-corridor`, 240 games): sacB (sacrifice + loose child +
  blind) vs base 12.5-3.5; points out of 80: sacB 39, sacF (no loose child) 34.5, base 31.5,
  sacNB (no blind sacrifice) 25. vs botv3 2-14 (base 1-15), vs gptbot 7-9 (base 9-7). dilemma
  13.5/20 (base 8), autarky 13 (8); stronghold 4 (9) and trauma 8.5 (6.5) are noisy.
- Harvest on top (`sac-a-corridor`): harB vs sacB 4-12; harB vs base 10-6, vs botv3 2-14, vs gptbot
  5-11, stronghold 2/16 (sacB 7/16). So harvest stays off.
- 14 official maps x 2 repeats (`sac-official`): cand vs base 30-26; vs botv3 36-20 (base 37-19); vs
  gptbot 45-11 (base 47-9). Gains on dilemma (8/12 vs 4), stronghold (7 vs 2) and default/trophy;
  down on help (7 vs 11), default_small (8 vs 11) and Colosseum (8 vs 10). trauma is still 2/12.
- Bench subset (g17_deadends, g07_max_maze, g21_pillars_perfect_maze, g10_corridors, g16_odd_maze,
  g02_tiny_maze, g11_coils, s1_g17_deadends) x 2 repeats (`sac-bench`): cand vs base 20.5-11.5; vs
  gptbot 27-5 (base 27-5), vs botv3 29-3 (base 29-3). Down only on g02_tiny_maze (7 vs 10) and
  s1_g17_deadends (8 vs 10).
