# claudebot11

Based on claudebot10 (frozen at 7598efa, merged to main in 6b906c6). Goal: at least 90% (preferably
95%) wins against gptbot and botv3 (bots/ourbot/botv3) on the official maps.

claudebot10 at the freeze, 14 official maps x 2 colours x 2 repeats: vs gptbot 41-15 (73%), vs
botv3 37-19 (66%). Remaining losses: trauma, stronghold, autarky, dilemma (all on the round-500
longest-dragon tiebreak: our dragons stay short) and a few elimination losses to gptbot.

## Changes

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
