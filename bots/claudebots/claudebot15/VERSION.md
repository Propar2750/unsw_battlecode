# claudebot15

## What the user asked (verbatim)

> do it autnomously over the night u dont need my permission to imrpove the claudebotseries and generate more diverse variety of bots. no changes in any other bots though.

Task as relayed: build claudebot15 from claudebot14; diagnose claudebot14's losses on trauma,
schooltime and slithery_fight against claudeswarm4 and botv4; fix the biggest causes one commit
at a time, each measured; try a better opening economy on Devil, Schooltime and Trophy while
watching longest-at-r300; keep CPU at 0 hidden restarts and < 70M per turn. Mid-task the
orchestrator added: look at "fountain" tiles (a pearl every round, mostly in 1-wide dead ends),
measuring fountain pearls and length lost to stubs along with W-L.

## What it is

A copy of `bots/claudebots/claudebot14` at c3e2ac6 (itself botv4 at 8559e13 plus fixes, see
claudebot14/VERSION.md), changed only here. Every other bot is untouched.

- Tests: `bots/claudebots/claudebot15/run_tests.sh`.

## How it was measured

- `arena/tournament.py <snapshot> <opponent> --mapdir arena/ladder --maps all --repeats 2`,
  once against `bots/claudebots/claudeswarm4` and once against `bots/ourbot/botv4`: 80 games per
  build, both colours, no sandbox, `--replays`. Each build ran from a frozen copy.
- Metrics from the replays (scripts in the session scratchpad, `c15/m15.py`,
  `portaldeaths.py`, `nva.py`, `childdeaths.py`, `fount.py`): deaths per game by cause
  (`they_h2h` = an enemy moved into our head, `we_h2h` = we moved into theirs), units at r100,
  pearls eaten in the first 100 rounds, longest at r300, final longest, pearls eaten on
  fountain tiles (spawn window 1-1), and length lost to stubs (a split parent of <= 3 dying
  within 3 rounds).
- **Noise.** Two runs of the unchanged copy went 49-31 and 47-33. Per map, 8 games swing a lot:
  Devil (no portals, so identical play for two builds that differ only in portal code) went
  6-2 in one run and 3-5 in the next. So a W-L change under ~9 games in 80 is not a result, and
  the decisions below lean on the mechanism metrics.

### Baseline (claudebot14 as copied), 80 games

| run | vs claudeswarm4 | vs botv4 | all | longest r300 us/them | final longest us/them |
|---|---|---|---|---|---|
| base | 29-11 | 20-20 | 49-31 | 16.9 / 13.0 | 29.1 / 25.3 |
| base2 (same code, later) | 26-14 | 21-19 | 47-33 | 16.0 / 12.3 | 23.3 / 21.4 |

Per map (base, both opponents, 8 games each): Autarky 6-2, Default 5-3, Devil 2-6, Portals
4-4, Prisoners Dilemma 7-1, Queen Of Spades 6-2, Schooltime 3-5, Slithery Fight 4-4, Trauma
5-3, Trophy 7-1.

## Diagnosis (claudebot14's losses)

Where the length goes, per game (base, 80 games):

| cause | deaths / game | segments / game |
|---|---|---|
| trapped-split stubs (the 2 kept at the head die) | 105 | 222 |
| boxed in with no free neighbour at turn start ("jams", mostly 2-3 long) | 47 | 127 |
| blind portal step into a body (the far side is never in view) | 10.4 | 48.7 |
| endgame merge suicides (on purpose) | 14 | 72 |
| idle-split children dead within 3 rounds | 23 | 54 |

- **Schooltime vs claudeswarm4** (1-3 in base): 12 of our 10+ long dragons per game were traded,
  most by 3-5 step sprints from 3-7 long swarm dragons (enemy_check covers 1-2 steps, 3 in grower
  mode).
- **Blind portal steps.** 5% of a long dragon's blind portal steps and 9% of a short one's
  ended in a death. In one Schooltime game a 55-long leader stepped through a portal onto a
  teammate's body.
- **Trauma** is decided on a thin margin at r500 (final longest ~20 both sides). Our fountain
  intake there is already higher than both opponents' (103 vs 74 per game); the losses are length
  lost to jams and stubs among ~35 small dragons in a maze.
- **Devil vs botv4**: botv4 ate more by r100 in most runs (p100 124-129 vs 153-189), but a
  botv4-equivalent build (reject window, round-0 split, budget and grower all reverted) also went
  2-6, and botv4 against a renamed copy of itself went 5-3. So no code difference was found;
  Devil is mostly snowball noise locally.
- **Fountains.** Locally claudebot14 already eats the fountains on Trauma (103/game vs 74).
  The opponents' big fountain numbers (botv4 800 in one Slithery game) come from a zero-sum mill:
  a 6-long dragon in a U-shaped 1-wide pocket eats 2, splits off a 2-long stub at the dead end,
  and repeats every 2 rounds, so its length never grows.

## Changes

| # | change | commit | vs claudeswarm4 | vs botv4 | mechanism | kept |
|---|---|---|---|---|---|---|
| 1 | Portal probe | (this commit) | 26-14 | 20-20 | blind portal body deaths 10.4 -> 5.1 per game, 48.7 -> 20.1 segments; 10+ long 90 -> 32 per 80 games | yes |

### 1. Portal probe (last turn's portal warning echoes)

**Problem.** Vision never shows the far side of a portal. 10.4 of our dragons per game (48.7
segments) died stepping through a portal onto a body there, 90 of them 10+ long in 80 games.

**Fix.** The portal warning (claudebot14 change 1) already sends a sonar through every portal
edge of the head tile after each move. A sonar passes through the portal and stops at the first
dragon part or kelp, and its echo counts arrive at the start of the next turn, which is exactly
when the dragon, still on that tile, would cross. `main.read_probe` turns an echo that hit a
dragon (ally or enemy, body or head) into `Map.portal_hit`, the probed edges. Echoes do not say
how far the ray went, so the planners only prefer other steps:
- pearl searches leave that first step out (like a warned ally head);
- the explorer skips it;
- `fallback_dir` drops it while any other step is legal.

**Result (80 games vs base2 at the same time).**
- Blind portal steps into a body: 10.4 -> 5.1 deaths per game, 48.7 -> 20.1 segments.
- 10+ long dragons lost that way: 90 -> 32. Head-ons through portals: 1.4 -> 0.8 per game.
- Portal steps taken barely changed (long dragons 22.3 -> 20.8 per game, short 124 -> 120).
- W-L 46-34 (26-14, 20-20) against base2's 47-33: flat. Longest at r300 14.8 vs 16.0,
  final 22.6 vs 23.3, within the run-to-run spread above.

## Tried and not kept (each against the base run)

| change | vs claudeswarm4 | vs botv4 | mechanism | why not |
|---|---|---|---|---|
| Long-sprint reach in grower mode (a 5+ long enemy's sprint of up to length-1 steps, cap 5) | 27-13 | 18-22 | 10+ long traded by enemies vs claudeswarm4 78 -> 61, but 10+ long into bodies 52 -> 78 | W-L down, the saved dragons died another way |
| Fountain farming (take a certain trap whose path eats 4+ pearls, split out) | 30-10 | 18-22 | fountain pearls 63 -> 62 per game; longest r300 16.9 -> 14.8 | the rule hardly fired; fountains were already eaten |
| Idle split only if the child is not in a certain trap | 28-11-1 | 25-15 | idle children dead within 3 rounds unchanged (~20% of idle splits) | a second 48-game run on Devil/Schooltime/Trophy: 19-29 vs base's 25-23 |
| No blanket block of unlinked portals when a named ally head is out of view | 29-11 | 23-17 | friendly head-ons 0.9 -> 8.3 per game | W-L within noise, 9x the head-ons |
