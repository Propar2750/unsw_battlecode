# claudebot13

Based on claudebot12 (frozen, merged to main): claudebot12 + claudeswarm1's sonar gossip and late-game
champion merge (feeders die in front of the champion so it eats their pearls). Branch feat/c13-merge.
None of the swarm's split rush, exploration spread, hunting or idle blind portals: growth and attack are
claudebot12's.

## Changes

- **Sonar gossip** (`cb/comms.py`, verbatim from claudeswarm1; `cb/protocol.py` reads protocol 3's
  ECHOES line and replies `PROTOCOL 3`). One u64 word `type:2 | id:14 | len:12 | x:6 | y:6 | round:9 |
  facing:2`: champion claims, big-enemy sightings (sent, not used here), champion-dead notices. We assume
  the enemy never reads or forges our rays. `Brain.decide` merges the inbox, offers every teammate seen
  whole, then **offers itself last** (claudeswarm1 offered itself first: a champion that had just
  decoy-split was then seen at 2 segments and a longer dragon next to it could feed it), and sends the
  gossip on its four rays (`Decision.sonar`, printed as `SONAR` lines by main.py).
- **The merge** (`cb/merge.py`, from claudeswarm1's swarm.py; `Plan`/roles consumed by strategy.py).
  From `merge_start` (**380**) every dragon but the gossip's champion (longest claim, ties to the lower id)
  walks to 2 tiles in front of the champion's head and, with that head in view within 4, steps into its
  own neck: ceil(L/2) pearls where the champion sees them. Feeders wait alive while 4+ pearls lie within
  4 of the champion's head (unless within 2 of it), never target pearls within 5 of it, travel early when
  far (round + 1.5 x distance >= start, not before 310), and stop feeding when the pearls could not be
  eaten by round 499 or the team has <= 4 dragons. A champion seen dead is announced (T_DEAD) and the
  next longest takes over.
- **Champion safety** (strategy.py + `cb/threat.py`): from `merge_champion_round` (380) the champion never
  trades, never splits voluntarily, never explores blind portals, and runs claudebot12's long-dragon
  sprint defence from length `merge_champion_threat_length` 4 instead of 20 (`defence_threats(...,
  min_length)`: RISKY marking of shorter enemies' sprint reach, no split while in reach; the decoy split
  still needs 20). Feeders never split voluntarily or explore blind portals.
- Config: `Config()` is still the plain bot (older tests pin it); main.py calls `apply_merge_profile`,
  which turns `comms_enabled` and `merge_enabled` on while `merge_profile` is set (variant
  `merge_profile=False` = claudebot12 plus the protocol-3 reply). `targets.score_targets(forbid=...)`.
- Tests: tests/test_c13_merge.py (20; skipped without cb/merge.py); tests/test_swarm_comms.py now runs
  on this bot too.

## Results

All plain runs, 14 official maps x 2 colours, local engine (the ladder differs). c13base = claudebot13
before this branch (claudebot12's behaviour). Wins-losses(-draws).

**merge_start sweep** (repeats 1; 400 run twice: before/after the self-offer fix):

| start | vs c13base | vs botv3 | vs gptbot | vs claudeswarm1 | total /112 |
|---|---|---|---|---|---|
| 380 (champion round 380, travel 310) | 19-7-2 | 22-6 | 24-4 | 11-17 | **76** |
| 400 | 17-9-2 / 16-10-2 | 19-9 / 19-9 | 25-3 / 22-6 | 11-17 / 10-18 | 72 / 67 |
| 420 (champion round 400) | 15-11-2 | 20-8 | 23-5 | 11-17 | 69 |

Kept 380 (differences are near the noise; the champion eats one pearl a turn, so more rounds help).

**Final** (380, repeats 2, 56 games per pair), with c13base against the same opponents:

| opponent | claudebot13 (merge) | c13base |
|---|---|---|
| c13base | 31-21-4 (55%) | - |
| botv3 | 39-17 (70%) | 39-17 (70%) |
| gptbot | 46-10 (82%) | 41-15 (73%) |
| claudeswarm1 | 21-35 (38%) | 20-36 (36%) |

Losses, merge: vs base devil 0-4, schooltime 0-4, trophy 1-3, arena 1-3 (in the sweep runs devil and
schooltime were 2-0 / 1-1 for the merge: noise-sized); vs botv3 stronghold 0-4 and dilemma 0-4 (base
1-3 and 0-4: botv3 grows a 100+ dragon on stronghold); vs claudeswarm1 big_empty, schooltime, trophy 0-4.

**Merge statistics** (the final's 224 games; 159 reached round 400; replays, feeders = our deaths into
our own neck from round 330): our longest **33.4 at round 399 -> 45.5 at the end** (grew in 117 of 159;
c13base in its 154: 28.4 -> 30.7). 17.9 feeders per game dropping 63.3 pearls. Our end longest beat the
enemy's end longest in 85 of 159 games (c13base: 61 of 154). Per opponent: vs gptbot 37.3 -> 51.0, vs
botv3 59.8 -> 71.8, vs claudeswarm1 19.2 -> 32.7 (its merge reaches 45.3), vs c13base 27.5 -> 36.6.
(Round 399 is already 19 rounds into the merge.)

## CPU

Sandboxed timeout check of the final build (`lab/cpucheck/out/c13-cpu`, copy `lab/c13merge_final` in the
main repo; help, big_empty, g06_max_open, g07_max_maze x both colours vs gptbot, 8 games, 163k turns):
**PASS** — max 55.2M per turn (help r419, a first turn), warm max 48.5M, 0 turns > 100M (or > 80M),
0 hidden restarts. (claudebot12: max 50.7M.)

## Known weaknesses

- The champion eats at most one pearl a turn: most dropped pearls feed later feeders, the enemy or nobody.
- On help (pearl carpet) a 150+ champion can still coil and die in a trapped / decoy split (seen once in
  the smoke run: 161 -> 82); merge_max_champion (off) would stop feeding a giant.
- Election is by length only; teams in separate rooms (autarky, portal maps) grow two champions.
- A decoy split hands the bulk to a new-id child; the gossip catches up within a turn or two.

## Status

Frozen here (2026-09-29): claudebot12 + sonar gossip + late-game champion merge (start 380).
Final run (14 official maps x 2 colours x 2 repeats): vs its base 31-21-4, vs botv3 39-17 (base 39-17),
vs gptbot 46-10 (base 41-15), vs claudeswarm1 21-35. The swarm line (claudeswarm1: bench 93% vs gptbot,
95% vs botv3) is ahead of the claudebot line locally. Sandbox check: max 55.2M, 0 hidden restarts.
