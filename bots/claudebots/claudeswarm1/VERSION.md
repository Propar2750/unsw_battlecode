# claudeswarm1

A swarm bot built on claudebot10 (frozen at 7598efa; copied verbatim in bab6cf3). claudebot10's
whole survival machinery (exact movement legality, trap checks, emergency and trapped splits,
sprint head-on trades, the small-map profile) is kept for every dragon; on top of it the team
commits to swarm play: split into as many short dragons as the map holds, spread out, gang up on
big enemy dragons, talk over sonar, and at the end merge the whole swarm into one champion for
the round-500 longest-dragon tiebreak.

## Design

`Config()` is still claudebot10's bot (the old tests pin it). `main.py` applies
`apply_map_profile` (claudebot10's small-map profile) and then `apply_swarm_profile`, which sets
every field in `Config._SWARM_KEYS` to its `swarm_` twin (the small-map profile's values win for
the keys both set) and turns on the rush below.

- **Swarm growth** (config.apply_swarm_profile, split_cooldown_now): on every map, voluntary
  splits every round (fresh children too) while round <= 300 and the team has fewer than
  ceil(area / 12) dragons, capped at the unit limit; split_max_units becomes that cap. The unit
  reserve stays claudebot10's 12 (dragons shorter than 48 stop splitting at 52; with 6 / 16 a
  226-long dragon died of a self-hit on help at 63-64 units).
- **Exploration spread** (cb/swarm.py spread_tables, targets.score_targets `spread`): a pearl a
  teammate head in view is strictly closer to is worth x0.5; an explore target within 3 of a
  teammate head x0.5; an explore target on the dragon's preferred side (id mod 4, rotating every
  60 rounds, so split siblings head different ways) x1.5. Explore value 0.35 (claudebot10 0.25),
  stale after 10 rounds (12).
- **Idle blind portals** (strategy, Brain._blind_idle_ok): after 3 turns in a row without a
  pearl target, a dragon <= 8 long of a team of >= 4 with no enemy head in view steps through a
  portal whose far side is out of view, or whose other end it has never seen (claudebot10 never
  does while another step is open). Before the merge only.
- **Sonar gossip** (cb/comms.py; protocol 3, cb/protocol.py reads the ECHOES line). One u64
  word: `type:2 | id:14 | length:12 | x:6 | y:6 | round:9 | facing:2 | spare:13`. Types:
  T_CHAMP (a champion claim), T_ENEMY (a big enemy sighting), T_DEAD (our champion seen dead).
  No tag or checksum (the enemy is assumed not to read or forge our rays); decode only drops
  words off the map, from the future, or shorter than 2. Every turn each dragon merges its inbox,
  claims the champion's place for itself when it is longer than the best claim it knows (ties:
  lower id; a newer record of the same id wins), offers teammates whose whole body is in view,
  records enemy dragons of >= 6 visible segments, and sends on its four rays: the champion claim
  twice, the two longest fresh enemy sightings (or the claim again), a fresh death notice in
  place of the second claim; the slots rotate by (id + round). Claims expire after
  comms_champ_stale rounds, sightings after 12. CPU: a few dozen bytecodes per word.
- **Coordinated attack**: sprint trades with looser gates (min gain 1, no enemy-head crowd limit,
  min 2 units; claudebot10: 2 / 3 heads / 3 units). Hunting (swarm.hunt_goal): a dragon short
  enough to sprint-trade (<= 16) in a team of >= 6 walks towards the longest fresh (<= 6 rounds)
  enemy sighting of >= max(10, own + 1) within 16 tiles; every dragon that heard of it
  converges and the first that can reach its head in one MOVE trades. Goals are walked with
  swarm.goal_target (the BFS tile closest to the goal) plus the usual end-of-path trap check; a
  visible pearl <= 2 steps away is eaten first.
- **Merge** (swarm.plan_turn; roles NORMAL / CHAMPION / FEEDER). The champion is the gossip's
  best claim. From merge_champion_round it plays safe (no trades, no voluntary split). From
  merge_start (400) every other dragon is a feeder: it walks to 2 tiles in front of the
  champion's head (seen, else gossiped) and, once the champion's head is in its window within 4
  tiles, moves into its own neck (swarm.feed_direction): a certain self-hit that turns its body
  into ceil(L/2) pearls, the first on its head tile, which is in the champion's window; the
  champion's ordinary pearl targeting eats them. Far feeders leave early (round + 1.5 x
  distance >= 400, not before 330). No feeding if round + distance + 2 > 499 or the team has <= 2
  dragons (the champion alone could be eliminated). During the merge a short feeder hunts an
  enemy sighting >= 0.75 x the champion's length instead. A champion seen dead (its fresh
  position in view, no segment of it there) is dropped and a T_DEAD notice spreads, so the next
  longest takes over.

  The champion also keeps its head out of every visible enemy head's sprint reach (visible
  length - 1, >= 5 when the enemy is not wholly in view, <= 8) when it has another survivable
  step, and feeding stops at 4 dragons (vs claudebot10 on devil a 4-long dragon sprint-traded a
  36-long champion at round 491 with our team down to 2).
- **Feeding rate** (merge_feed_pile, merge_reserve_radius): the champion eats at most one pearl a
  turn, so a feeder in range waits alive ("feed-wait") while it sees 4+ pearls within 4 of the
  champion's head, and no feeder targets pearls within 5 of it (targets.score_targets `forbid`).
  In the first runs 40 feeders dumped ~220 pearls a game for a ~31 gain (help: ~1000 pearls).

## Results

All runs plain (no --sandbox), local engine; the ladder differs, so these are a rough guide.
Opponents: botv3 (bots/ourbot/botv3), gptbot, claudebot10. "vs X a-b" is wins-losses.

**Final build** (feed gating, champion guard, reserve 12/48, blind portals from 4 units;
merge at 400; 9ad9b25, i.e. HEAD without merge_block_radius, which was adopted afterwards on
the A/B below), 14 official
maps x 2 colours x 2 repeats (`final-*`):

| opponent | W-L | win rate | claudebot10 (7598efa) in its own final run |
|---|---|---|---|
| botv3 | 42-14 | 75% | 37-19 (66%) |
| gptbot | 52-4 | 93% | 41-15 (73%) |
| claudebot10 | 38-18 | 68% | - |

Per map, losses: vs botv3 trauma 0/4, autarky 1/4, dilemma 1/4, stronghold 1/4, help 3/4;
vs gptbot trauma 1/4, devil 3/4; vs claudebot10 dilemma 0/4, Colosseum 1/4, default_small 1/4,
default 2/4, devil 2/4.

HEAD (0cf1f72, with merge_block_radius 2), 14 official maps x 2 colours x 1 repeat (`head-*`):
vs botv3 20-8, vs gptbot 27-1, vs claudebot10 18-10. No crashes (`LOG ERROR`) or stderr in any
run.

Bench maps (arena/bench g06_max_open, g07_max_maze, help, big_empty; 2 colours): vs botv3 6-2,
vs gptbot 8-0, vs claudebot10 6-2.

**Merge statistics** (final official runs, the 103 games that reached round 400): our longest
dragon went from 28.0 (mean, round 399) to 43.6 at the end and grew in 91 games; 28.5 feeders
died per game dropping 125 pearls (the champion eats at most one a turn, so ~12% of them reach
it; the rest feed later feeders, the enemy or nobody). Our longest at round 399 already beat
the enemy's final longest in 29 of the 103 games; after the merge it did in 73, and we won 73.
Typical cases: stronghold vs botv3 4 -> 52, autarky 4 -> 44, big_empty 61 -> 78; on help
(abundant pearls) the merge can hurt: a 240-long champion coiled in the pearl carpet and paid
116 segments in 2-segment emergency waits (see merge_max_champion below).

**Tuning runs** (big = the 11 non-small official maps):
- Baseline at 8bc5bfc-era code (merge 400, no gating), official x 2 colours: vs botv3 20-8,
  gptbot 26-2, claudebot10 17-11.
- merge_champion_round 250 + comms_champ_stale 40 (vB): 19-9 / 23-5 / 14-14; + merge 330 (vC):
  24-4 / 25-3 / 13-15; with the guard (vD): 23-5 / 23-5 / 14-14; merge 300 (vE): 21-7 / 24-4 /
  14-14. Big maps x 3 repeats: merge 400 (vP) vs claudebot10 45-21, vs botv3 43-23; merge 330
  + champion round 250 (vQ): 31-35 and 45-21. Kept 400 (an early merge leaves a lone champion
  that claudebot10's swarm trades off).
- Ablations, big maps x 2 repeats (vs claudebot10 / vs botv3): no hunting 27-17 / 28-16, no
  spread 30-14 / 30-14, no merge 27-17 / 28-16 (full: ~68% / ~65%). All within noise; kept.
- Refinements, 8 length-heavy maps (help, big_empty, stronghold, autarky, schooltime, default,
  devil, dilemma) x 2 colours x 3 repeats, vs botv3 / vs claudebot10: before 33-15 / 29-19;
  merge_block_radius 2 33-15 / 35-13 (adopted: a waiting feeder next to the champion's head
  only boxes it in); + merge_max_champion 100 34-14 / 24-24 (not adopted, stays 0).
- Small maps (arena, Colosseum, default_small x 4 repeats) with the swarm on or off there
  (swarm_small_maps): identical results, 13-11 vs claudebot10, 22-2 vs gptbot. Kept on.

## CPU

No sandboxed run was made for this version (the task asked for plain runs only). The swarm
adds, per turn: decoding a handful of sonar words, one champion offer and an enemy record per
dragon in view, 4 words encoded and ~120 bytes of SONAR lines (~0.5M points), spread tables
(<= 6 heads x 25 offsets and one w- or h-long list, ~1.5M), and for a dragon with a goal one
pass over the BFS order with two table lookups per tile (~5M, replacing most of the target
scoring). Everything runs after claudebot10's budgeted phases or is bounded by them. A
sandboxed check on help / big_empty / g06 / g07 (hidden restarts counted) is still owed before
this goes to the ladder.

## Known weaknesses

- trauma (0/4 vs botv3) and dilemma (0/4 vs claudebot10): food-poor maps where the team's whole
  length is ~20-40, so even a perfect merge (at most ~0.5-1 pearl a turn for the champion)
  cannot catch a single grower of 30-40.
- The merge costs ~50-88% of the dropped pearls (one pearl a turn is the champion's limit);
  on pearl-rich maps (help) the carpet can coil a giant champion into 2-segment emergency waits.
- A lone champion is a target for sprint-trading swarms (claudebot10): the guard only looks
  one step ahead and at visible heads.
- Election is by length only; two sub-swarms that cannot hear each other grow two champions.
- Local win rates are noisy (28-game runs moved by +-5) and the ladder differs.

## Sandbox timeout check (orchestrator, after the freeze)

`lab/cpucheck/out/sw1-vs-{botv3,gpt}`: 28 games on help, big_empty, stronghold, Colosseum, g06_max_open,
g07_max_maze, g22_crowded_small, both colours: **PASS** — max 54.1M per turn, 0 turns > 100M, 0 hidden
restarts.

## Bench (orchestrator, after the freeze)

`20260929-121415-sw1-bench`: 97 bench maps x 2 colours: **vs gptbot 181-13 (93.3%)**, **vs botv3 185-9
(95.4%)**. Losses to gptbot: tiny/small maps by elimination (g01/g02 tiny, g03 small portals, Colosseum)
plus g09 portal-heavy, g10, g13, queen_of_spades on length. Losses to botv3: g06_max_open x5, help,
g04_thin_tall, s3_g17_deadends, s3_g21 (length tiebreak: botv3's single giant).
