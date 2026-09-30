## What the user asked (verbatim)

> go ahead with improvements in claudebot series. do it all on a branch and dont merge it before my approval and this branch will obv have more branches u can take inspo from our best performing bot botv4 and nextchanges.md to implement in your own bot and also the input the claudeswarm wins locally but has no standing online . figure out why might that be and yeah just iterate on the claudebot series.

> also no valid_Action is a way of suicide that botv4 uses to merge the remains of small snakes into larger snakes in the end. it also prefers to die rather than hit an friendly snakes head. so higher no valid action

---

# Ladder loss analysis: 20 lost replays vs 1770-2100 rated opponents

## Request (verbatim, as relayed to this agent)

> You are analysing ladder replays for the UNSW Battlecode "dragons" game (snake-like; rules in /data/College/Competitions/unsw_battlecode/documentation/official/, esp. overview.md, movement.md, splitting.md, death.md, execution-order.md, sonar.md, timeouts.md). READ-ONLY on the repo except for the one report file named below. Do not commit anything.
>
> Python: always `env -u PYTHONPATH /data/College/Competitions/unsw_battlecode/.venv/bin/python` (cwd = repo root). Replay tooling: `python -m tools.replayview deaths|show|events <replay>` and the decoder `from tools.replayview.decode import decode` (Match -> .team_a/.team_b/.result/.map/.rounds[i].state_after.dragons (DragonState id, team 'A'/'B', facing, body head-first) and rounds[i] events; see tools/replayview/model.py, FORMAT.md).
>
> Replays (all are LOSSES for us; team A = us, team B = a ladder opponent rated ~1770-2100):
> - 15 replays from when our submission was claudeswarm2 (bots/claudebots/claudeswarm2): /tmp/claude-1000/-data-College-Competitions-unsw-battlecode/fa020d10-b87e-4683-b05a-f1447724d0fe/scratchpad/ladder0/M5797*.replay (3 battles x 5 games; *.events text dumps are next to them).
> - 5 replays from when our submission was botv3/botv4-like (bots/ourbot/botv4, splits until round 175): replays/ladder/1/M60864{5..9}.replay.
> Maps: Autarky, Schooltime, Portals, Slithery Fight, Prisoners Dilemma, Default, Trauma, Trophy, Queen Of Spades.
>
> Already known (don't redo, build on it): B wins every game; 13/20 by eliminating us (often round 60-360); B reaches ~60-64 dragons (UNIT_LIMIT 64) by round ~100-150, typical length 3-4; on big maps B ends with 1-3 long dragons (40-53) at round 499 (a late merge). Our swarm reached fewer units (26-52). On Portals our team sat at 3 dragons of length 3 all game with 0 deaths.
>
> Answer these with numbers, per game and aggregated, and give concrete replay/round/dragon examples a reader can check:
> 1. Opponent strategy profile: when/how B splits (lengths at split, rounds), units over time vs ours, pearl intake over time (total length curve), how B's dragons move (spread out? follow walls? chase pearls? chase our heads?), sprint usage (moves covering >1 tile), when and how the late merge happens (who dies where, next to what), whether different B teams differ (3 battles in the swarm batch may be 3 different teams; batch 1 one team).
> 2. How we die: for each of our deaths classify: head-to-head trade (who moved into whom: did our head step next to/onto an enemy head, or did they come to us? was it a sprint?), hit enemy body, hit own team, hit wall/self (deliberate merge suicide or blunder?), no_valid_action. Aggregate per bot version (swarm2 vs botv4). Attrition: count trades 1-for-1 vs kills where only we died. Who wins the numbers game and why.
> 3. no_valid_action for us (botv4 had 841 in M608645 alone): break down. The judge kills a dragon whose turn exceeds 100M CPU points (reason should show as no_valid_action / suicide). Distinguish: (a) dragon had no legal non-fatal move (boxed in) — check from the board; (b) deliberate endgame suicide (botv4: last 75 rounds, a dragon with a strictly longer ally in view sends no action; see bots/ourbot/botv4 communication.py/main.py); (c) split failing a condition (unit limit reached — splitting at 64 units kills the parent with no_valid_action! check botv4 and swarm2 split code for a unit_count<unit_limit guard); (d) otherwise unexplained = likely a CPU timeout or crash. Same breakdown for B for comparison.
> 4. Portals: why did our 3 dragons sit at length 3 for 500 rounds with 0 deaths? Look at the map (render it: python lab/render.py can't take replays, so print the map text from the decoded MapInfo) and the dragons' movement. Likely loops/never crossing portals.
> 5. What would it take to win these games: e.g. is B's longest dragon at the end small enough that simply keeping one of ours alive and long would have won? In which games could "don't get eliminated" alone have won? What would we need to survive the swarm (e.g. avoid heads when outnumbered, keep units near cap, hide a survivor)?
>
> Write the report to /tmp/claude-1000/-data-College-Competitions-unsw-battlecode/fa020d10-b87e-4683-b05a-f1447724d0fe/scratchpad/ladder-analysis.md. Plain language, short sentences, tables where useful, numbers with evidence. Keep any helper scripts in the scratchpad dir (not the repo). End your reply with a <=25-line summary of the key findings and your top 5 recommendations for a new bot that climbs this ladder.

Correction received mid-task (verbatim):

> Correction from the user for question 3: in botv4, no_valid_action is mostly DELIBERATE. botv4 uses it (a) as the endgame merge suicide, so small dragons' remains feed a longer ally, and (b) whenever its only remaining moves would hit a friendly dragon's head, it prefers to die rather than hit it. So a high no_valid_action count for botv4 is expected. Classify with those two cases first. Only call a death a likely CPU timeout when it fits neither case and the dragon had a safe move. Also the full ladder map list (from the API) is: Schooltime 60x40, Portals 32x16, Slithery Fight 63x27, Queen Of Spades 25x35, Default 32x32, Trophy 25x25, Prisoners Dilemma 32x16, Autarky 54x18, Devil 32x16, Trauma 48x24. More replays may be added to the scratchpad ladder dirs later; I'll tell you if so.

(No Devil replay is in this set.)

---

## 1. Key findings

1. **B wins on numbers, not on tricks.** B splits every dragon that reaches length 4 into 2+2 for the whole game. It keeps many more units than us (at round 100 B had more units in every game that lasted that long: B 6-64, us 1-45). Pearl intake grows with the number of dragons, so B eats 2-50x more pearls than us (the one exception is M608645, where botv4 ate more). Units and pearls compound.
2. **B trades heads whenever it is not longer.** When one of our heads is next to a B head, B moves into it 73-88% of the time if B is shorter, ~35-64% if equal, 10-35% if longer. We take the same chance 3% (swarm2) and 18% (botv4) of the time. A trade kills one dragon on each side. The side with more units wins that exchange. B's cheap 2-3 long dragons often kill our longer ones (vs botv4, our dragon was the longer one in 45 of 61 B-started trades).
3. **We walk into it.** In 53% of the trades B started against swarm2, our dragon closed the gap that round (stepped next to B's head, or into its sprint reach). 75% of those trades happened with 2+ B heads within 3 tiles of ours.
4. **We also kill ourselves a lot.** swarm2 lost 598 of 975 dragons to itself (own bodies, dead-end pockets, feeder suicides). botv4 lost 771 dragons as 2-long "stubs" left behind by trapped splits (mostly one game, Slithery Fight).
5. **No sign of CPU timeouts.** None of our 81,760 recorded turns went over 90M points (botv4 max 89.3M, swarm2 max 54.9M). No turn is flagged as over the limit. Every botv4 no_valid_action fits a deliberate or boxed-in case.
6. **Portals: our 3 dragons never crossed a portal.** Pearls there spawn in small rooms that are only reachable through portals. swarm2 needs 4+ units to step into an unseen portal, and 3-long dragons cannot split. So they circled a 2x2 block for 116-457 of 500 rounds and ate 0 pearls.
7. **B's late merge is a local cascade.** From about round 300 (earlier when B is at 64 units), a small B dragon with a strictly longer ally within 3 tiles kills itself (no action or into its own neck). That makes a 39-62 long dragon by round 499 on big maps.
8. **Only one game was close.** In M608645 (botv4, Slithery Fight) we lost the round-500 tiebreak 40 to 46. "Survive only" would not have won any eliminated game, because our longest dragon there was 3-19. B's total length was already 29-349 and still growing.

---

## 2. Data and method

- 20 replays. Team A = us, team B = opponent (team name hidden in the replay). Batches:
  - **b1** = M579791-95 (swarm2), **b2** = M579811-15 (swarm2), **b3** = M579967-71 (swarm2), **b4** = M608645-49 (botv4).
- I replayed every event in order to rebuild the board at the start of each dragon's turn. From that I classified every death:
  - **Mover.** The dragon whose turn it was.
  - **What it hit.** Kelp, its own neck or body, an ally cell or head, or an enemy cell or head.
  - **Free move.** Whether the dragon had any first step that was not instantly fatal.
  - **Split history.** Whether it had split in the last 3 rounds.
  - **Allies in view.** Whether a strictly longer ally head was within 3 tiles (Chebyshev).
  - **Distances.** How far apart the two heads were at round start and at the attacker's turn start.
- The replays hold CPU points only for our team (every one of our actions has an instruction count; B's have none).
- Pearl spawn windows are zeroed in the replay map text. I found spawn tiles from the `tile_change` events that come before the first turn of a round.
- The scripts are in `scratchpad/la/`:
  - `extract.py` builds the records.
  - `s_*.py` make the summaries.
  - `movement.py` and `aggr.py` compute the movement and trade-taking metrics.
  - `portals.py` traces our Portals dragons.
  - `table.py` makes the per-game table.

One correction to the "already known" list: B reaches 60-64 units in only 6 of 20 games, all on the big maps (Schooltime, Slithery Fight), at rounds 51-122. On the other maps B peaks at 13-56 units.

---

## 3. Per-game table

"Trades" = head-to-head deaths between the teams, split by who moved. "A self-inflicted" counts our deaths into walls, our own bodies and necks, and teammates, plus all no_valid_action deaths.

| game | our bot | B set | map | end | longest A / B at end | max units A / B | units A / B at r100 | pearls eaten A / B | splits A / B | deaths A / B | trades B-into-A / A-into-B | A self-inflicted deaths |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M579791 | swarm2 | b1 | Autarky | eliminated r174 | 0 / 3 | 15 / 44 | 9 / 29 | 26 / 179 | 14 / 80 | 20 / 42 | 18 / 0 | 1 |
| M579792 | swarm2 | b1 | Schooltime | eliminated r144 | 0 / 27 | 6 / 64 | 3 / 64 | 19 / 656 | 3 / 111 | 6 / 50 | 6 / 0 | 0 |
| M579793 | swarm2 | b1 | Portals | r499 tiebreak | 3 / 53 | 3 / 39 | 3 / 25 | 0 / 1138 | 0 / 383 | 0 / 385 | 0 / 0 | 0 |
| M579794 | swarm2 | b1 | Slithery Fight | r499 tiebreak | 33 / 47 | 36 / 64 | 24 / 64 | 1012 / 2103 | 370 / 395 | 374 / 395 | 75 / 10 | 281 |
| M579795 | swarm2 | b1 | Prisoners Dilemma | eliminated r94 | 0 / 4 | 8 / 21 | - / - | 6 / 104 | 6 / 48 | 11 / 34 | 9 / 0 | 2 |
| M579811 | swarm2 | b2 | Slithery Fight | r499 tiebreak | 17 / 62 | 52 / 64 | 42 / 60 | 726 / 2827 | 181 / 876 | 185 / 864 | 57 / 8 | 112 |
| M579812 | swarm2 | b2 | Prisoners Dilemma | eliminated r175 | 0 / 3 | 6 / 14 | 1 / 6 | 14 / 206 | 8 / 77 | 11 / 66 | 9 / 0 | 2 |
| M579813 | swarm2 | b2 | Default | eliminated r153 | 0 / 4 | 9 / 40 | 4 / 22 | 20 / 160 | 10 / 67 | 14 / 37 | 12 / 0 | 2 |
| M579814 | swarm2 | b2 | Portals | r499 tiebreak | 3 / 39 | 3 / 43 | 3 / 36 | 0 / 1565 | 0 / 584 | 0 / 581 | 0 / 0 | 0 |
| M579815 | swarm2 | b2 | Autarky | eliminated r305 | 0 / 8 | 18 / 56 | 17 / 30 | 76 / 586 | 33 / 220 | 39 / 175 | 32 / 2 | 5 |
| M579967 | swarm2 | b3 | Trauma | eliminated r362 | 0 / 19 | 4 / 56 | 4 / 12 | 11 / 551 | 2 / 210 | 4 / 194 | 3 / 1 | 0 |
| M579968 | swarm2 | b3 | Trophy | eliminated r130 | 0 / 4 | 14 / 52 | 8 / 35 | 53 / 192 | 21 / 75 | 23 / 25 | 20 / 1 | 1 |
| M579969 | swarm2 | b3 | Queen Of Spades | eliminated r254 | 0 / 6 | 10 / 29 | 7 / 11 | 71 / 216 | 30 / 90 | 32 / 65 | 11 / 2 | 18 |
| M579970 | swarm2 | b3 | Autarky | eliminated r147 | 0 / 4 | 11 / 50 | 1 / 28 | 17 / 254 | 10 / 105 | 16 / 62 | 14 / 0 | 1 |
| M579971 | swarm2 | b3 | Slithery Fight | r499 tiebreak | 26 / 39 | 52 / 64 | 45 / 64 | 798 / 2421 | 240 / 692 | 240 / 672 | 46 / 15 | 175 |
| M608645 | botv4 | b4 | Slithery Fight | r499 tiebreak | 40 / 46 | 48 / 64 | 32 / 46 | 2100 / 1599 | 888 / 510 | 887 / 514 | 24 / 9 | 854 |
| M608646 | botv4 | b4 | Queen Of Spades | eliminated r273 | 0 / 4 | 13 / 23 | 3 / 8 | 61 / 273 | 19 / 109 | 21 / 88 | 9 / 4 | 7 |
| M608647 | botv4 | b4 | Prisoners Dilemma | eliminated r59 | 0 / 3 | 10 / 13 | - / - | 13 / 59 | 7 / 29 | 12 / 23 | 7 / 1 | 4 |
| M608648 | botv4 | b4 | Schooltime | eliminated r228 | 0 / 25 | 11 / 64 | 9 / 32 | 105 / 817 | 27 / 151 | 30 / 90 | 14 / 5 | 10 |
| M608649 | botv4 | b4 | Trophy | eliminated r92 | 0 / 4 | 7 / 38 | - / - | 31 / 117 | 9 / 48 | 11 / 13 | 7 / 4 | 0 |

Totals: B started 373 trades and we started 62 (435 trades, 1-for-1). Kills where only we died (our head into a B body): 26. Kills where only B died (B head into our body): 12.

---

## 4. Question 1: opponent profile

### 4.1 Splitting

- **B splits at length 4 into 2+2, all game long.** This covers most of B's splits:

  | B set | 2+2 splits / all B splits | "keep 2" splits (trapped, or decoy) |
  |---|---|---|
  | b1 | 540 / 1017 | 223 |
  | b2 | 1521 / 1824 (83%) | 164 |
  | b3 | 896 / 1172 (76%) | 127 |
  | b4 | 450 / 847 | 269 |

- **B keeps splitting until the last rounds** when units are below 64. For example, M579811 has 445 B splits after round 300, and the last one is at r499.
- **B also splits at the cap.** Split attempts at 63 units happen: B split with 63 units 149 times in M579811 and 201 times in M579971. No B split failed at the limit, so B checks the unit count.
- **B's splits start slowly on sparse maps** and follow the food. On Schooltime B made 6 splits before r50, then 83 in r50-100 (M579792). On Trauma it made 2 splits before r50, then 208 afterwards (M579967).
- **Our split counts are low** on the same maps:
  - swarm2 made 3 splits all game on Schooltime and 2 on Trauma. Its food-poor rule (no voluntary split below length 10 when the team has ≤12 units for 50 rounds on a map that looks pearl-poor) switched splitting off exactly where B was exploding.
  - botv4 stops idle splits at r175.

### 4.2 Units and length over time (units / total length / longest)

Selected games (full timelines come from `la/s_timeline.py`):

| game | team | r25 | r50 | r100 | r150 | r300 | r400 | r499 |
|---|---|---|---|---|---|---|---|---|
| M579792 Schooltime | A | 6/12/2 | 6/14/3 | 3/12/6 | - | - | - | - |
| | B | 6/12/2 | 10/29/5 | 64/253/18 | - | - | - | - |
| M579968 Trophy | A | 3/8/3 | 8/17/3 | 8/20/3 | - | - | - | - |
| | B | 10/24/4 | 20/50/4 | 35/80/4 | - | - | - | - |
| M579811 Slithery | A | 26/61/4 | 34/80/4 | 42/106/6 | 52/133/7 | 52/161/18 | 39/106/5 | 3/35/17 |
| | B | 31/77/4 | 43/103/5 | 60/149/5 | 64/174/7 | 54/253/16 | 63/280/47 | 19/281/62 |
| M608645 Slithery | A | 23/73/8 | 41/103/7 | 32/120/13 | 29/139/12 | 20/175/17 | 19/157/19 | 8/111/40 |
| | B | 23/57/6 | 34/85/6 | 46/112/6 | 63/176/7 | 62/254/13 | 28/194/19 | 3/115/46 |
| M608648 Schooltime | A | 6/13/3 | 5/21/6 | 9/61/19 | 3/27/12 | - | - | - |
| | B | 6/12/2 | 7/16/3 | 32/78/3 | 64/214/7 | - | - | - |

- B's typical length stays at 2-4 until the merge.
- botv4 grows longer dragons (up to 19 by r100 on Schooltime) but has 3-5x fewer of them. Those long dragons are what B trades into.

### 4.3 Pearl intake

Cumulative pearls eaten:

| game | map | A: r<50 / r<100 / game | B: r<50 / r<100 / game |
|---|---|---|---|
| M579792 | Schooltime | 2 / 15 / 19 | 15 / 358 / 656 |
| M579967 | Trauma | 1 / 1 / 11 | 1 / 23 / 551 |
| M579791 | Autarky | 17 / 20 / 26 | 57 / 86 / 179 |
| M579968 | Trophy | 15 / 50 / 53 | 48 / 114 / 192 |
| M579811 | Slithery | 55 / 132 / 726 | 296 / 618 / 2827 |
| M608645 | Slithery | 217 / 458 / 2100 | 98 / 239 / 1599 |
| M608648 | Schooltime | 13 / 74 / 105 | 8 / 94 / 817 |

- **Per dragon:** pearls eaten per 100 dragon-turns in rounds 0-99:
  - swarm2: 0-7 (median ~2.8).
  - B: 4-16 (median ~8.5).
  - botv4: 5.8-13.6, equal to or better than B (Slithery 13.6 vs 7.3; Schooltime 10.6 vs 8.4; Trophy 9.1 vs 8.1).
- So swarm2 was bad per dragon. botv4 was fine per dragon but had far fewer dragons.
- **B's pearls are mostly open-floor spawns.** Pocket (dead-end) spawns are rare. On Schooltime B ate 553 of 615 spawned pearls by r144.

### 4.4 How B moves

These metrics are over all move actions, per batch. "Nearest ally head" is sampled every 25 rounds.

| | B (b1/b2/b3/b4) | us (same games) |
|---|---|---|
| mean distance to nearest ally head | 3.6 / 3.1 / 3.4 / 3.8 | 3.9 / 3.5 / 3.1 / 4.7 (up to 7-11 on small maps) |
| moves with an enemy head within 3 | 11% / 15% / 11% / 12% | 32% / 27% / 24% / 28% |
| first step toward nearest visible enemy head | 45% / 42% / 46% / 42% | 41% / 38% / 38% / 40% |
| head next to kelp (map baseline 20-74%) | 37% / 38% / 42% / 35% | 36% / 32% / 29% / 35% |

- **Spread.** B keeps an even mesh, one head every ~3-4 tiles. It does not clump.
- **Walls.** No wall-following: kelp contact is about the map baseline.
- **Hunting.** B does not hunt our heads. It walks toward them about as often as a random walk would. The kills come from a local rule instead (4.5).
- **Pearls.** The toward-pearl metric (Manhattan distance to the nearest visible pearl) is ~46-49% for B and 41-57% for us, so it cannot tell pearl-seeking apart. The intake numbers in 4.3 are the real measure.

### 4.5 Head trades: B's rule

When B's head is next to one of ours at the start of its turn, this is how often it steps into our head (`la/aggr.py`):

| B set | B shorter | equal | B longer |
|---|---|---|---|
| b1 | 24/38 (63%) | 19/54 (35%) | 6/17 |
| b2 | 36/38 (95%) | 14/36 (39%) | 4/19 |
| b3 | 17/29 (59%) | 13/41 (32%) | 4/40 |
| b4 | 23/26 (88%) | 9/14 (64%) | 2/15 |

Our rate in the same spots: swarm2 15/437 (3%), botv4 14/77 (18%). botv4 takes the trade only when it is shorter (7/7).

### 4.6 Sprints

- b2, b3 and b4 sprint almost only to trade heads:
  - b2: 56 of its 62 sprints were trades.
  - b3: 60 of 60.
  - b4: 27 of 27.
- The sprints are 2-3 steps (mean 2.3-2.6).
- b1 sprints far more: 690 sprints, 16 per 1000 actions, only 59 of them trades. M579794 alone has 514 B sprints costing 691 segments.
- Of all B-started trades, 175/312 vs swarm2 (56%) and 27/61 vs botv4 (44%) were sprints.
- We sprinted 7-11 times per batch, almost never.

### 4.7 The late merge

- **Rule.** A B dragon with a free move and a strictly longer B ally within 3 tiles kills itself:
  - b1 and b4 send no action.
  - b2 and b3 step into their own neck.
- **Evidence the rule is "next to a longer ally".** Of B's deliberate deaths (it had a free move but died into itself, kelp or no action), 95-100% had a strictly longer ally within 3 tiles. Per game:

  | game | with a longer ally within 3 | total |
  |---|---|---|
  | M579811 | 219 | 220 |
  | M579794 | 172 | 185 |
  | M579814 | 89 | 89 |
  | M579971 | 159 | 173 |
  | M608645 | 100 | 101 |

- **Not a gather at one champion.** 85-95% of these deaths are more than 4 tiles from B's longest dragon. It is a cascade: small feeds medium, medium feeds large.
- **When.** It ramps up at about r300. Deliberate deaths per 50 rounds in M579971: 0 before r300, then 27 / 63 / 47 / 34. M579811 starts at ~r200 (8, 22, 42, ...). On Schooltime it runs from r50 while B is at 64 units (16 of 19 at 64 units, M579792), so it also works as a recycler at the unit cap.
- **B units / longest at r300 → r400 → r499:**

  | game | map | B units | B longest |
  |---|---|---|---|
  | M579793 | Portals | 39 → 5 → 1 | 3 → 19 → 53 |
  | M579814 | Portals | 28 → 8 → 6 | 11 → 45 → 39 |
  | M579794 | Slithery | 64 → 12 → 7 | 11 → 32 → 47 |
  | M579811 | Slithery | 54 → 63 → 19 | 16 → 47 → 62 |
  | M579971 | Slithery | 63 → 39 → 27 | 18 → 24 → 39 |
  | M608645 | Slithery | 62 → 28 → 3 | 13 → 19 → 46 |

- **Conversion.** B's final longest is 16-20% of its peak total length on Slithery Fight, and 35-62% on Portals.
- **Examples:**
  - M579811 r220: B#312 (len 4, 64 units) dies into its neck with E and S free, next to B#157 (len 7).
  - M579793 r441: B#383 (len 23) sends no action next to B#381 (len 32).
  - The final B dragon on Portals, #388, grew 41 → 53 in the last 25 rounds.

### 4.8 Are the B teams different?

There are three distinct fingerprints (all names are hidden):

| | b1 | b2, b3 | b4 |
|---|---|---|---|
| trapped (no free move) | no action (319 boxed; 0 kelp deaths) | step into kelp or its own body (b2: 970 kelp deaths, all with no free move) | step into kelp (325) or its own neck |
| feeder death | no action | step into its own neck (b2: 315, b3: 213, with a free move) | no action (81 + 18) |
| sprints per 1000 actions | 16 | 1.1-1.3 | 0.7 |

- b2 and b3 behave the same, so they are probably the same team.
- All four share the same core: 2+2 splits, an even spread, trading when not longer, and the ~r300 "die next to a longer ally" merge. This is probably a common, well-known strategy at 1800-2100 rather than a single team.

---

## 5. Question 2: how we die

### 5.1 Per bot version

| category | swarm2 (15 games) | botv4 (5 games) |
|---|---|---|
| **all our deaths** | **975** | **961** |
| B moved into our head (trade) | 312 (175 sprint, 137 single step) | 61 (27 sprint, 34 step) |
| we moved into B's head (trade) | 39 (24 sprint) | 23 (9 sprint) |
| our head into a B body (only we die) | 24 | 2 |
| teammate head-to-head | 2 | 10 |
| our head into a teammate's body | 267 (263 with no free move) | 5 |
| kelp (wall) | 179 (all with no free move: dead-end pockets) | 0 |
| own neck | 112 (102 with a free move = merge feeders, r350-499) | 1 |
| own body, not the neck | 40 (all length 4-10 at 52+ units, see below) | 0 |
| no_valid_action | 0 | 859 (see section 6) |

### 5.2 Who closed the gap in B-started trades

Head distances at round start and at B's turn start, with who had already moved:

| | vs swarm2 (312) | vs botv4 (61) |
|---|---|---|
| we stepped next to B's head this round, B took one step | 88 | 20 |
| we stepped into B's sprint reach this round, B sprinted | 78 | 13 |
| already adjacent at round start (neither backed off) | 36 | 12 |
| B sprinted 2-5 tiles to us without us closing | 97 | 15 |
| other (portals) | 13 | 1 |

- About half the time we walked into B's reach.
- In 234/312 (75%) of trades vs swarm2, 2+ B heads were within 3 tiles of our head. In 153/312 no other head of ours was within 3.
- **Lengths:**
  - vs swarm2: mean 3.3 (ours) vs 3.1 (B).
  - vs botv4: 4.75 vs 2.84. Our dragon was the longer one in 45/61, so B trades cheap stubs for our growers.
- **Examples:**
  - M608648 r183: A#140 (len 12) killed by B#137 (len 3), sprint EES.
  - M579811 r339: A#135 (len 21) killed by B#662 (len 3), sprint WW.
  - M608645 r431: A#1266 (len 16) killed by B#1257 (len 6), sprint NNE.
  - M579968 r117-125: four of our last five dragons traded in 9 rounds, each with 2-4 B heads within 3 tiles.

### 5.3 swarm2's self-deaths

- **Crowding.** 263 deaths into a teammate's body with no free move. These are small (length 2-3) dragons boxed in by our own swarm. Example: M579794 r35, A#58 (len 2) with kelp N and E, ally S, neck W.
- **Dead-end pockets.** 179 kelp deaths, all length 2-3, none of which could split out (a split needs length 4). Example: M579794 r3, A#2 (len 3) with kelp on three sides.
- **Reserve rule.** 40 own-body deaths at length 4-10 with 52-55 units, where the 12-unit reserve blocked the escape split. Example: M579811 r116, A#381 (len 5, 52 units).
- **Feeders (deliberate).** 102 own-neck deaths with a free move, in the merge window. Examples: M579811 r371 A#76 and r372 A#653.

### 5.4 Attrition: who wins the numbers game

- All 435 head trades are 1-for-1. Only 26 of our deaths were "we died, they didn't" (our head into a B body). B lost 12 the same way.
- So the fights themselves are even.
- B wins because:
  1. **It has 2-10x more units** (units at r100: see the table). Each even trade costs us a bigger share of the team. Example, Trophy M579968: B started 20 trades, and B had 52 units left when we hit 0.
  2. **It replaces losses faster.** It eats 2-50x more pearls and splits every length-4 dragon. swarm2 made 928 splits in total vs B's 4,013; in the 14 eliminated games we made 2-33 splits per game.
  3. **It forces the trades.** B trades only when it is not longer, so the dragons we lose are our most valuable ones, and their bodies drop ⌈L/2⌉ pearls into a swarm of B mouths.

---

## 6. Question 3: no_valid_action

### 6.1 Guards against illegal splits

Both bots guard the unit limit, and no split failed:

- botv4 `helper.py:426` `can_split`: `... and self.unit_count < self.unit_limit`.
- swarm2 `helper.py:415` has the same, plus `cb/split.py:79,153,204` (`snap.unit_count >= snap.unit_limit` → no split).
- Zero deaths in any replay, on either team, came from an illegal split or an unpayable sprint. Every no_valid_action is a `suicide` / no-action turn.

### 6.2 Breakdown

Classified in this order, per the correction:

| class | botv4 (A) | swarm2 (A) | B vs swarm2 (b1 only) | B vs botv4 (b4) |
|---|---|---|---|---|
| (a1) boxed in (no free move), 2-long stub left by a trapped split ≤3 rounds earlier | **771** | 0 | 160 | 0 |
| (a2) boxed in, only an ally head left to hit (chose to die) | **64** | 0 | 122 | 3 |
| (a3) boxed in, other (no recent split) | 17 | 0 | 164 | 1 |
| (b) endgame merge (r≥425, free move, strictly longer ally within 3) | 7 | 0 | 26 | 18 |
| feeder with a free move before r425, longer ally within 3 | 0 | 0 | 196 | 81 |
| (c) illegal split / oversprint | 0 | 0 | 0 | 0 |
| (d) free move, no longer ally in view: unexplained | **0** | 0 | 29 | 1 |

B in b2/b3 never uses no_valid_action; it steps into kelp or its own neck instead.

### 6.3 Notes on botv4

- **771 stubs.** botv4's trapped-split rule ("split off all but 2 so the tail lives on") leaves a 2-long parent in the dead end. Next turn it has no move, and `movement.last_resort` sends no action.
  - 758 of them are in M608645 (Slithery Fight, a map full of 1-wide dead-end corridors). Examples: r3 A#14 and A#15, r4 A#3 (kelp on three sides, neck on the fourth, 10-12M points).
  - Cost: 1,469 length lost in M608645. Each stub drops 1 pearl back into the pocket, so it is partly re-eaten.
- **Endgame merge.** 62 of the 69 endgame no-action deaths were such stubs. Only 7 were real merge suicides with a free move.
- **Ally-head avoidance.** The 64 (a2) cases are the deliberate "don't hit a teammate's head" deaths.
- **The long dragons dive too.** In the last 75 rounds of M608645 botv4 made 100 trapped splits, including 17-20 long dragons (plen/child 20/18 ×17, 14/12 ×16, 13/11 ×13, 19/17 ×10). Our would-be champions kept diving into pockets and reversing out, paying 2 segments each time. Our total fell 137 → 83 in r425-450.
- **CPU.** No timeouts are visible.
  - botv4 turns: max 89.3M, 2-6 turns per game over 80M, none over 90M.
  - swarm2: max 54.9M.
  - No dragon_action has `exceeded` or `tle` set.
  - botv4's margin is thin (11M), but the losses are not CPU.
- **B's (d) "unexplained" deaths:** 29 in b1, mostly M579792 (Schooltime) at 64 units, plus 1 in b4. These could be B timeouts, or a rule I cannot see. They are far too few to matter.

---

## 7. Question 4: Portals

The map as seen at round 0 in M579814. `|` and `-` are kelp. Digits and letters on edges are portal labels. Our dragons are A, B, C (heads) and a, b, c (bodies):

```
      0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
 0   |. . . . . . . .|. .|. . C . . .|. .|.e.|. . . . . .|. .|. . . .|
 1   |. . . . .1. . .|.8.|. . c c .|o|. .|. .|. . . . . .|. .|. . . .|
              - -     - -     - -         - -     - -     - -
 2   |. . . .|.0.|. . .9. . .|. .|.|.|. . .f. . .|. .|. . . . . . . .|
              - -             - -                 - -
 3   |. . . .|. o|. . . . . .|.h.|.|o|. . . . . .|o .|. . . . . . O .|
              - -     - -     - -         - -     - -     - -
 4   |A . . . . . . .|. .|. . . . .|.|. .|. .|. . .d. . .|. .|. . o .|
 5   |a . . . . . . .|.a.|. . .i. .|o|. .|. .|. . . . . .|.4.|. . o .|
 ...
```

- **The rooms.** The 2x1 cells boxed by kelp on three sides, with a portal edge (`|.8.|`, `|o0o|` and so on), are where most pearls spawn. There are 104 spawn tiles, and 20 portals.
- **Our dragons never used a portal.** Across both games our 3 dragons made 0 portal crossings in 500 rounds.
  - They had a pearl within 3 tiles in 338-500 of 500 rounds, but always behind kelp.
  - Example: M579814 r300, A#2 at (3,6), with pearls at (4,6) and (5,6) one kelp edge away, in a room entered only through portals 3/2.
- **They looped.** Rounds spent in a 4-cycle (head back on the same tile every 4 rounds):
  - M579814: A#0 450/500, A#2 457/500 (cycle (3,6)→(2,6)→(2,5)→(3,5)), A#4 383/500.
  - M579793: A#1 388, A#3 116, A#5 319. A#5 circles (17,10)-(18,10)-(18,11)-(17,11) from round 7.
- **Why, in the swarm2 code:**
  1. **No blind portals.** `avoid_blind_portals = True` means a step through a portal onto an unseen tile is taken only when no other step is open (`cb/strategy.py:177`).
  2. **The idle exception needs 4 units.** `_blind_idle_ok` requires `unit_count >= blind_portal_min_units = 4` (`cb/config.py:266`). We start with 3 dragons.
  3. **No splitting.** Length 3 cannot split (a split needs length 4), so the team never reaches 4 units.
  4. **Circling wins the wander tie-break.** With no reachable target, `_best_local` ranks "reaching our tail first" highest. A 3-long dragon then circles its own tail in a 2x2 block forever.
- **Why nobody died.** B's rule trades only when adjacent and not longer, and our looping heads were rarely adjacent to theirs. B never came for them.
- **What B did.** B ate 1,138 and 1,565 pearls through the portals and merged to 53 and 39.
- **Fix.** Any bot that explores unlinked portals when it has no target, regardless of team size, would have fed here. botv4's explorer does target unlinked portals, but botv4 has not played Portals on the ladder yet.

---

## 8. Question 5: what would it take to win

### 8.1 Would "don't get eliminated" alone have won?

No, not with the lengths we had.

- In the 14 eliminated games our longest dragon after r50 was 3-19.
- B's total length at the moment of elimination was already 29-349 and still growing.
- In the 500-round games B's final longest was 16-62% of its peak total length.
- Upper bounds for B's longest at r500 if those eliminated games had run on (B total at elimination, plus its last-50-round growth rate projected to r500, times 0.16-0.6):

| map | games | B total at elim. | projected B total at 500 | likely B longest at 500 |
|---|---|---|---|---|
| Prisoners Dilemma | M579795, M579812, M608647 | 29-45 | ~117-182 | ~20-60 |
| Queen Of Spades | M579969, M608646 | 57-68 | ~133-156 | ~25-60 |
| Default | M579813 | 81 | ~260 | ~40+ |
| Autarky | M579791, M579815, M579970 | 97-130 | ~230-400 | ~40+ |
| Trophy | M579968, M608649 | 86-124 | ~500 | ~50+ |
| Trauma | M579967 | 96 | ~96 (B already 19 long) | ~20-40 |
| Schooltime | M579792, M608648 | 342-349 | 850-1170 | 50+ (already 25-27) |

- A survivor of **~25-30** would probably have won the three Dilemma games, and maybe Queen Of Spades and Trauma. Our dragons never got above 13 there.
- On Dilemma we even start with an 11-13 long dragon and split it at r0-1.
- So survival has to come with growth.

### 8.2 The games we reached r499 in

- M579794: 33 vs 47.
- M579811: 17 vs 62.
- M579971: 26 vs 39.
- M608645: 40 vs 46. Closest. botv4 had more pearls (2,100 vs 1,599) but burned 1,469 length in stubs, and 100 trapped splits in the last 75 rounds.
- Portals: 3 vs 53 and 3 vs 39.

### 8.3 What surviving the swarm needs

These all follow from the numbers above.

1. **Match the economy.** Split at length 4 into 2+2 all game, until the unit cap or the merge. Aim for 55-64 units by r100-150. No round cut-off at 175, and no food-poor rule. Unit count drives pearl intake: botv4's per-dragon intake already matches B's.
2. **Keep heads out of reach.** Keep every head at least 2 tiles, and out of 2-step sprint reach, from any B head that is not longer than it. That is the only case in which B reliably dives, 73-88% of the time.
   - Most important for our longer dragons, since B happily trades a 2-3 long stub for them.
   - When we are adjacent anyway and shorter or equal, take the trade ourselves (B will likely take it next turn).
3. **Don't be outnumbered locally.** 75% of our lost trades had 2+ B heads within 3 tiles. Back off, or move as a pair, when 2+ enemy heads are in view.
4. **Stop self-kills.**
   - A 2-3 long dragon must never enter a 1-wide dead end: it cannot split out (179 swarm2 deaths).
   - Don't pack teammates into corridors (263 deaths).
   - Keep the escape split legal (drop the 12-unit reserve for trapped dragons: 40 deaths).
   - Don't dive long dragons into pockets late in the game (botv4, 100 trapped splits in r425-499).
5. **Merge like B, but earlier and harder.** From ~r300, a dragon with a strictly longer ally within 3 kills itself; also do it at 64 units. botv4's version starts at r425 and made only 7 real merge suicides in M608645. Keep one long "survivor" dragon away from B heads from ~r300 so the tiebreak has a target.
6. **Use portals.** Step into unlinked or unseen portals when idle, at any team size. Portals is 2 of 20 games here, a free 0-to-something.

---

## 9. Top 5 recommendations for a new bot

1. **B-style economy.** Split at length 4 into 2+2 with a `can_split` guard, all game, until 64 units. Spread by id sectors (mesh ~3-4 tiles). Target: B-level unit counts by r100.
2. **Head-safety rule tuned to B's actual behaviour.**
   - Never end a turn with our head adjacent to, or within 2-step sprint reach of, an enemy head that is ≤ our length.
   - If already adjacent and ≤ its length, trade first.
   - Avoid areas with 2+ enemy heads in view.
3. **No self-inflicted losses.**
   - Length ≤3 never enters dead ends.
   - No reserve that blocks escape splits.
   - Long dragons avoid 1-wide pockets.
   - Stubs from trapped splits should be rare, not a pearl-farming loop.
4. **Early gradient merge from ~r300 (and at the unit cap).** Die next to a strictly longer ally in view. Keep a protected champion away from enemy heads during the last 150 rounds.
5. **Portal exploration.** Cross unlinked portals when idle, at any team size, so Portals-type maps are not 0-pearl games. Keep CPU under ~60M: botv4 already brushes 89M.
