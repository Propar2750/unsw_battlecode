# claudebot2

Based on claudebot1 (frozen at 7220bcf).

## Hypothesis

claudebot1 dies mostly by hitting itself (76 of 123 deaths in the refbot smoke tournament). It
boxes itself in once the board fills with short enemy bodies. Fix the self-trap deaths first:
diagnose them from real traces, then extend the survival check beyond one step.
Splitting follows in the next iteration.

## Diagnosis

Method: a recorder bot (claudebot2 behind a stdin tee) saved every line the engine sent each
dragon; an offline replayer fed those lines to `Brain.decide` and printed the decision, the
per-direction `(tail reached, pearl-free room, reachable tiles)` and a map of the window,
round by round. 16 "hit itself" deaths were walked back to the turn where the dragon was
still safe, on arena, Colosseum, schooltime, default, big_empty and help, against swarm,
hunter, greedy and claudebot1. Then batches of 72 recorded games (claudebot2 against greedy,
hunter, swarm and claudebot1 on every map in both colours) were analysed: for each self-hit,
how many turns the dragon had been "all-trapped" before dying and what the last safe decision
looked like.

What the deaths have in common: almost none is a single bad step. The final move is into our
own body because all four steps are blocked, and the pocket was sealed 2 to 130 turns earlier.
The causes of that, in order of how many deaths they explained:

1. **Unseen space was assumed open (flood wrong).** Edges we have never seen are optimistic
   (open) everywhere, including in the survival flood. Kelp rooms full of pearls on schooltime
   (three of the dragons that hit themselves against hunter died in the same classroom at
   x 15..19, y 8..11), a portal into an unseen kelp room on
   default (round 296 vs claudebot1), a 1-wide gap between enemy bodies on big_empty (vs greedy,
   round 210): each time the flood counted the space behind the edge of the window as room,
   we went in, and the far wall appeared a turn or two later.
2. **A hidden segment was taken for a free tile (flood wrong).** A visible enemy segment's
   facing points at the next segment; when that tile is just outside the window it is certainly
   occupied, but was treated as empty. arena vs greedy, round 28: the enemy body left the window
   westwards at (1,1) facing W; the flood's way back to our tail ran through (0,1); we went W
   along the kelp-lined top row and hit ourselves at round 32.
3. **Long dragons could never be "safe" (flood capped).** The flood stops after 140 tiles.
   A dragon longer than about 130, or a shorter one in a field of pearls (help: every tile),
   can never find length + margin pearl-free tiles in 140, so every step was "all-trapped"
   and the fallback ate its way into its own coils (help vs greedy: 73 turns trapped, length
   114 to 187, then hit itself; claudebot1 had 27 self-hits in 8 help games).
4. **The trapped fallback ranked the wrong thing.** `_best_local` ordered SAFE over RISKY, then
   pearl-free room: schooltime vs hunter round 180 chose a tile with room 1 and nothing behind
   it over 23 reachable pearl tiles (room 0) and died next turn. And among safe options it
   preferred the larger count, which, when room is full, only means more pearls on the way:
   schooltime vs hunter round 72 wandered east into a pearl classroom (count 30 against 23).
5. **Growing inside a pocket (planner, not trap check).** The target BFS took pearls whose path
   ended where the grown body no longer fit; the one-step trap check only looked at the first
   tile. (Mostly the same schooltime classrooms as 1.)
6. **Spawned coiled (help round 0).** Two dragons per help game start coiled round their head:
   every first step is into their own body. Only a split survives this (see below).
7. **Enemy cut-offs and bodies that do not vacate (not fixed).** Colosseum vs hunter round 51:
   "safe" through a tail-reach path that the hunter's looping body and our own coil closed the
   next turn. arena vs swarm B round 45: the only exit was an enemy tail due to vacate; that
   enemy ate and its tail stayed. default vs greedy/swarm/hunter (15 deaths in 72 games): a
   2-wide corridor, an enemy enters from the far end, and our own zig-zag body blocks the
   U-turn. arena vs swarm A: a 24-long dragon on an 11x11 board with 20 swarm dragons, trapped
   13 turns before dying. A one-step check cannot see these, and neither could the extra
   checks tried below.

The budget fallback was never the cause: in every replayed death the trap check had run to
completion (local runs never trip the budget; under judge pricing the flood stops only past
the soft budget).

## Changes

- `dragons.hidden_segments` + `movement.build_occupancy`: the tile a visible segment's facing
  points at, when outside the window, blocks like a visible segment (vacate = pointer's + 1,
  or never when unknown; follows linked portals; skips unlinked ones and our own dragon).
- `movement.flood(report_open=True)` / `trap_rank`: a flood that stops at its node cap with
  tiles still queued is open space, so safe (fixes 3).
- `Occupancy.seen_only` / `flood` (config `flood_seen_only = True`): a tile never seen is
  counted but not expanded; room behind the edge of what we have seen no longer makes a pocket
  safe. Pathing BFS stays optimistic so exploration is unchanged (fixes 1).
- `movement.after_path` + `pathing.path_to`, used by `strategy` for the best
  `target_checks = 3` targets: a target is taken only if, at the end of its path, with the
  body and the length we would have there (pearls on the path eaten, other segments aged by the
  path length, unknown ones never), the flood is still safe; otherwise the next target, then
  the most survivable safe step ("targets-trap") (fixes 5).
- `strategy._best_local`: tail reached, then reachable tiles capped at need, then SAFE over
  RISKY, then pearl-free room capped at need, then fewer pearls when room is full (else more
  tiles), then facing (fixes 4).
- `trap_fill_margin` 4 -> 8 (need = length + 8). Chosen by a sweep, see below.
- `split.emergency_split` (config `emergency_split`, **off** in claudebot2): when every step is
  fatal, split so that one of our own segments next to the head becomes the child's tail
  (it frees when the child moves); the head does not move, so the parent survives the turn
  (fixes 6 and many "all-blocked" ends). See the results for why it ships off.

Tried and dropped: an enemy-reach horizon in the survival flood (tiles a foreign head reaches
within 2, 3 or 5 moves no later than us are not room; 94, 95 and 104 self-hits against 91
without, and fewer wins) and a length-proportional margin (+length/4: 86 self-hits, fewer wins).

Margin sweep (72 recorded games each, claudebot2 without split vs greedy, hunter, swarm and
claudebot1, all maps, both colours; W = games won, self = our "hit itself" deaths):
margin 2: W35 self 83; 4: W36 self 84; 8: W40 self 75; 12: W33 self 73; 16: W30 self 76
(run before the last `_best_local` change; the final build at margin 8: W39 self 79).

## Results (2026-09-23, not committed)

Tournament `arena/results/20260923-193312-cb2-selftrap.md` (claudebot2, claudebot1, swarm,
hunter, greedy, mybot; all 9 maps, both colours, 270 games):

| # | bot | W-D-L | points | as A | as B |
|---|---|---|---|---|---|
| 1 | swarm | 83-0-7 | 83 | 43 | 40 |
| 2 | claudebot2 | 56-0-34 | 56 | 29 | 27 |
| 3 | hunter | 54-0-36 | 54 | 27 | 27 |
| 4 | claudebot1 | 43-2-45 | 44 | 22.5 | 21.5 |
| 5 | greedy | 25-2-63 | 26 | 14.5 | 11.5 |
| 6 | mybot | 7-0-83 | 7 | 3 | 4 |

- claudebot2 vs claudebot1: 11-0-7 (5-4 as A, 6-3 as B). vs swarm 4-14 (claudebot1 1-17),
  vs hunter 10-8 (5-13), vs greedy 14-4 (12-2-4), vs mybot 17-1 (18-0).
- Deaths (all games): claudebot2 hit itself 85, hit another dragon 33, lost a head-to-head 28,
  hit a wall 0, total 146; claudebot1 97 / 38 / 23 / 0, total 158. Ten of each bot's self-hits
  are the coiled help spawns at round 0 (fixable only by a split): without those 75 against 87.
- In the games between the two: claudebot2 hit itself 16 times (2 of them at round 0), claudebot1 21.
- Sandbox (`arena/results/20260923-193258-cb2-sandbox.md`, vs mybot on big_empty and help):
  max 39.0M points per turn, mean 28.3M (claudebot1: 38.6M / 25.9M). Limit 100M, target < 45M.
- Tests: `CB_BOT=claudebot2 ./run_tests.sh` passes (unit tests for every new function, six
  replayed regressions from real matches in tests/fixtures).

Promotion rule: more points than claudebot1 in both colours, yes. Zero hit-itself deaths
against claudebot1, no (16). Self-hits fell by about 12% overall (14% without the round-0
spawns), not by a large margin. Most of what is left is class 7 above (enemy cut-offs, 2-wide
corridors, crowded boards) and help, where every tile is a pearl and every dragon grows each
move until the board is full.

Emergency split (config `emergency_split = True`, cap 8 dragons), same build otherwise, in
72 recorded games against greedy, hunter, swarm and claudebot1 (all maps, both colours):

| build | won | hit itself | all deaths | dragons that played |
|---|---|---|---|---|
| emergency split off (shipped) | 39 | 79 | 135 | 192 |
| emergency split on, cap 8 | 62 | 175 | 713 | 1037 |
| emergency split on, no cap (earlier build) | 65 | 432 | 5927 | (not counted) |

It wins far more (18-0 and 16-2 against claudebot1 in two runs, 11-7 vs swarm instead of
4-14), but a split turns one death now into two dragons that can die later, so every death
count goes up; per dragon, self-hits fall from 0.41 to 0.17. It ships off because this
version's metric is self-hit deaths and splitting is the next iteration's subject; turning it
on is one line in config.py and it is tested (tests/test_split.py, the help round-0 regression).

## Next

- claudebot3: turn the emergency split on and design the split policy around it.
- Symmetry inference + mirror fill (docs/superpowers/specs/2026-09-21-map-storage-design.md):
  unseen kelp is the largest self-trap cause, and seen_only now treats unseen space as a wall.
- Corridor awareness: a long dragon entering a 2-wide corridor can be sealed by one enemy.

## Promotion (orchestrator, 2026-09-23)

Promoted over claudebot1 and frozen at this commit. It beats claudebot1 11-0-7 in both colours and
scores 56 points against claudebot1's 44 in cb2-selftrap. The strict "zero hit-itself deaths" part of
the rule is not met, and claudebot1 does not meet it either. With splitting on, self-hit counts scale
with the number of dragons, so from claudebot3 on the death bar is "no more self-hits per dragon
spawned than the previous version", alongside the points rule.
