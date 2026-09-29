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
  pearl target, a dragon <= 8 long of a team of >= 12 with no enemy head in view steps through a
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

## Results

(filled in below as runs finish)
