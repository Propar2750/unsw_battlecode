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

- **Portal exploration, off** (feat/c11-explore-frag; `blind_portal_explore`, strategy.decide,
  targets.KIND_PORTAL, WorldMap.unlinked_portal_tiles). On stronghold and trauma our home room
  reaches the rest of the map only through portals whose far end is never in view from inside,
  so the portal stays unlinked (BLOCKED) and 0 of our dragon-rounds were ever in the maze
  (x 11..36; botv3: 35-60%). An "exploring" dragon (for `blind_portal_idle_rounds` = 20 it has
  neither grown nor taken a visible pearl target, or it sees >= `blind_portal_crowd` = 6 teammate
  heads) keeps its blind portal steps, targets tiles next to an unlinked portal (worth
  `value_portal_explore` = 0.5 at distance + 1) and steps through when that beats the target it
  would take. Off on small maps (small-map profile). With it on, 474-4130 of our dragon-rounds
  per game were in the stronghold/trauma maze, but the tiebreak losses there remain. Not a clear
  gain (below), so it stays off.

## Results

- Split caps on big maps (measured on claudebot10 at 3b0538e + portal exploration, not kept):
  4 corridor maps (stronghold, trauma, dilemma, autarky) x 2 colours x 4 repeats vs botv3:
  base 2-30, portal explore 6-26, split_max_units 6: 3-29, 3: 6-26, 2: 4-28; explore + cap 4:
  12-20, + cap 3: 10-22, + cap 2: 15-17 (split_min_length 8 and no voluntary splits: 2-14 in
  16 games). On all 14 official maps x 2 x 2 (56 games each) the caps lose elsewhere:
  explore + cap 2: vs botv3 36-20, vs gptbot 26-30, vs claudebot10 18-38; explore + cap 4:
  37-19, 33-23, 21-35 (the losses move to devil, queen_of_spades, trophy, big_empty, schooltime).
  Most fragmentation on stronghold is not voluntary: with cap 6 a debug game had 4 voluntary
  splits, 41 trapped splits and 46 emergency splits (the team reached 34 dragons by round 475).
- Portal exploration alone, same 14 maps (56 games each): vs botv3 41-15, vs gptbot 46-10, vs
  claudebot10 25-31 (small maps run identical code; big maps 20-24). Bench subset (12 maps incl.
  the portal maps, 1 repeat, 4-bot run on claudebot11 `c11pe-bench`): explore on vs off 9-15;
  vs gptbot 20-4 (off 18-6), vs botv3 19-5 (off 20-4). Kept off.

- Portal exploration switched ON (`blind_portal_explore = True`, big maps only) on design grounds:
  without it our dragons never leave the home room on stronghold/trauma (0 dragon-rounds in the
  maze), a plain exploring deficiency. Local numbers were mixed (official, c10-based: vs botv3
  41-15 vs base 37-19, vs gptbot 46-10 vs 47-9, head to head 25-31; claudebot11 bench 9-15 head to
  head), and local results are a weak proxy for the ladder.

- CPU (sandbox timeout check, `lab/cpucheck/run.py`, engine-side hidden-restart detection): claudebot10
  @ 7598efa on help, big_empty, stronghold, Colosseum, g06_max_open, g07_max_maze, g22_crowded_small,
  both colours vs gptbot and botv3 (28 games, 352k turns): **0 hidden restarts, 0 turns > 80M**, max
  48.0M (a split child's first turn on help); warm turns max 35.7M. claudebot11 needs its own check
  before the freeze (sacrifice + portal exploration + defence changes).

## Status

Frozen at this commit (2026-09-29): claudebot10 + sacrifice-front emergency split + loose trapped
child + portal exploration (on, big maps) + corridor harvest (off). The long-dragon sprint defence
(feat/c11-defence) and the fragmentation fixes from the trap analysis (lab/c12_trapdbg; results
20260929-072641-trapdbg-*) go into claudebot12. Sandbox timeout check and official-map eval of this
freeze: see claudebot12/VERSION.md.
