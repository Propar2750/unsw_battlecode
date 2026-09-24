# lab/selfhit

Based on claudebot8 (frozen). Version string `lab-selfhit`. **No code change** (time box cut to
~35 min by the orchestrator's deadline): this is a diagnosis only. The code is claudebot8's; see
claudebot8/VERSION.md for its history.

## Method

Scratch instrumented copy (not in the repo): one `LOG D` line per turn with the strategy reason,
per-direction step status and blocker class (o = own body, t = teammate body, e = enemy body,
k = kelp/edge, h/H = enemy/team head), per-direction trap basis (R = room >= need, T = tail
reachable, O = open at cap), pearl on each step, process age, length, team size, after_path results
and whether the target check was skipped for budget. A parser pairs each engine death line with the
dying dragon's log and walks back over the all-trapped / emergency-split / all-blocked turns to the
last "free" decision (target, targets-trap, wander, split, budget-*).

Sample: lab copy vs claudebot8, 8 bench maps (arena, default, Colosseum, g08_rooms,
g14_many_dragons, g13_rich_pearls, s1_g06_max_open, s2_g10_corridors), one game each, our side
only: 9344 deaths (6190 hit another dragon, 1963 hit itself, 1191 head-on).

## Findings

1. **"Hit itself" vs "hit another dragon" is not a meaningful split.** Almost every such death is
   an all-blocked turn, and which fatal tile is taken is fallback_direction's tie-break (own body
   and other body rank equally, then facing). A length-2 dragon whose other steps are kelp and
   teammate bodies "hits itself" by reversing into its neck. Count all-blocked deaths instead.
2. **66% of deaths (6183 of 9344, 17.9k of 36k length lost) are "born doomed"**: processes that
   never had a free turn, every turn all-trapped / all-blocked / emergency-split from age 0. They
   are the children of emergency splits (3620 deaths have an emergency split in their chain; 2494
   die on their very first turn, all-blocked). g13_rich_pearls alone gives 4103 of them (4532 deaths
   in one game): a long dragon boxed in waits by splitting off 2 segments per turn (emergency_wait)
   and each 2-segment child dies at once. These deaths are the deliberate price of the emergency
   split (bench: emergency cap 64 beat 32), so they inflate the per-dragon death rate without being
   a mistake. Possible follow-up: on a wait split with no free neighbour for the child, the child's
   death is certain; measuring whether "wait" should split off the child only when its head tile
   (our tail) has an open step would need a bench.
3. **The avoidable class: a target step judged safe by room, closed by teammates 2-6 turns later.**
   Excluding g13 (4812 deaths): 1909 are "from-target" (the last free decision was a target whose
   first step passed trap_rank and whose path end passed after_path), 175 "from-targets-trap".
   Of the from-target deaths: basis R (room >= length + margin) 1655 (87%), T (tail) 244 (13%), open-at-cap 10
   (<1%); the step ate no pearl in 70%; the dragon was an old process (age > 3) in 86%; death came
   2-6 turns after that step (median 4); at the death turn the blocking tiles include a **teammate
   body or head in 1600 of 1909 (84%)** (top blocker sets: k+o+t 428, o+t 419, team-head+o+t 237,
   team-head+k+o+t 150; an enemy body or head in 476, 25%). So the pocket counted as `need` tiles was filled
   by our own dragons, which the flood only counts as moving away (their vacate times) and never as
   moving in: only the tiles next to a lower-id teammate's head are withheld (contested).
   This is a crowd/split-density problem (g14_many_dragons, corridors, rooms) rather than a
   trap-check tail/margin bug: the margin logic, pearl-eating and budget skips are not implicated
   (budget-cutoff chains: 14 deaths; unchecked targets: 0 in the sample).
4. Deaths on a step judged open: 157 target (mostly head-on: an enemy/teammate head took the same
   tile), 214 all-trapped (head-ons on RISKY steps in a pocket). Trades: 234 (deliberate).

## Negative / not done

- No fix benched. Candidate for the next lab: count teammate heads' reach in the survival flood
  (block tiles within 1-2 steps of any teammate head whose own free area is small, not only lower-id
  ones), or fewer units in dense regions (split density), which overlaps lab/sweep2.
