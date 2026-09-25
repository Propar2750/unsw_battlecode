# lab/guard

Based on claudebot7 (frozen at b16a28a). Version string `lab-guard`. Time box 60 minutes.

**Verdict: negative.** The defence cuts head-on deaths of our long dragons against trader by
~14% and is +3 of 62 vs trader, 62-0 vs hunter (same as claudebot7), but loses the bench to
claudebot7 **88-106** (-18 from even, ~2.5 sigma). Do not merge with the defaults below; the
switch `guard_enabled=False` restores claudebot7 exactly.

## Measurements (claudebot7, before any change)

Scratch tools (session scratchpad `guard/tools/`, not in the repo): lab/hunt's `rec.py` /
`batch.py` / `score.py` plus a new `longdeaths.py`, which classifies every death of one of our
dragons of length >= 8: we moved onto an enemy head, an enemy head moved onto ours (`h2h_hit`,
the killer found by its last move landing on our head tile), we moved onto an enemy body, other.
For `h2h_hit` it records the killer's distance from our head at the start of our last turn (d0)
and after our move (d1).

claudebot7 vs trader, 9 standard maps + 22 genmaps, both colours (62 games): 55-7.

| per game (our dragons of length >= 8) | vs trader (62 games) | claudebot7 mirror (9 std maps, per side) |
|---|---|---|
| long deaths | 117.5 | 50.1 |
| killed by an enemy head moving onto ours (`h2h_hit`) | **19.9** | 2.3 |
| ... of which enemy at distance 2 at our turn start, and we stepped next to it (d0=2, d1=1) | **17.9 (90%)** | 2.2 (95%) |
| ... killer not visible at our turn start | 1.9 | 0.1 |
| ... killed by a sprint (multi-step move) | 0 | 0 |
| we moved onto an enemy head | 1.2 | 1.0 |
| we moved onto an enemy body with an enemy head within 2 | 1.0 | 0.7 |
| hit itself | 38.2 | 19.6 |

- The killers are length 2-4 (trader's traders; in the mirror about half are claudebot7's
  short traders, the rest long dragons in all-blocked turns).
- There is exactly one way it happens: an enemy head two tiles away (diagonal in ~40%) and our
  step onto a tile next to it, a RISKY step in movement.py's terms. Every dragon moves once
  between two of our turns, so the hunter always gets its move. Nobody sprints.
- Our current rule already prefers SAFE steps, but only among steps that pass the trap check,
  and the survival flood blocks every tile next to a foreign head, so in crowds of short enemies
  the SAFE steps are "pockets" and the RISKY one is taken. A crude check (free, non-risky
  neighbour tile, ignoring pockets) finds an alternative in ~60% of the cases.
- After the change (debug copy logging each hunted step still taken, 3 games vs trader): of 37,
  20 were "all-trapped" with every unhunted step a pocket of 1-2 tiles, 17 "target" with the
  hunted step the only open step (or the other one a pocket of 1-2). These are forced:
  the dragon was already cornered when the hunter arrived.

## What changed (all behind `guard_enabled`)

- **`cb/guard.py` (new): `hunted_tiles(world, snap, dragons, cfg)`**: for a dragon of ours at
  least `guard_min_length` (5) long, the tiles next to the head of every enemy dragon with at
  most `guard_enemy_max_len` (4) segments in view and fewer than our length. Teammates never
  count; portals via `WorldMap.nbr`.
- **`cb/strategy.py`**, after the voluntary split: (a) hunted steps are dropped from the
  trap-checked steps while an unhunted one passes; (b) if every trap-checked step is hunted, the
  most survivable unhunted open step whose pocket holds >= `guard_min_count` (3) tiles is taken
  (reason "guard"); (c) on an all-trapped turn the same unhunted pockets are preferred.
  claudebot7's own trades (length <= 4) run before this and are untouched.
- **`cb/config.py`**: `guard_enabled=True`, `guard_min_length=5`, `guard_enemy_max_len=4`,
  `guard_min_count=3`. **`main.py`**: `guard` preloaded.
- **Tests**: `tests/test_guard_hunters.py` (skips without `cb/guard.py`): hunted tiles, short
  dragon / disabled / long enemy / teammate / equal-length cases, Brain takes a 3-tile pocket
  over the hunted step (and the hunted step with guard off or `guard_min_count=4`), short
  dragons still trade. `CB_BOT=lab/guard ./run_tests.sh`: 508 passed, 10 skipped. Default
  (claudebot7): the new file skips.

## Results

| run | lab/guard | claudebot7 | file |
|---|---|---|---|
| **bench vs claudebot7 (194)** | **88-106** (as A 39, as B 49) | - | `arena/results/20260924-174745-guard-v1.md` |
| vs trader, std + genmaps (62) | 58-4 | 55-7 | scratch `rec_g1`, `rec_trader` |
| long h2h_hit deaths / game vs trader | 17.1 | 19.9 | same |
| long deaths / game vs trader | 118.6 | 117.5 | same |
| vs hunter, std + genmaps (62) | 62-0 | 62-0 | scratch `rec_g1`, `rec_c7h` |
| final longest / total vs trader | 49.4 / 485 | 49.8 / 486 | |

- vs trader: +3 games, inside the noise of 62 games; the head-on deaths fell 14% but total
  long deaths did not fall (the dragons that dodge the head die in the pocket instead, or
  later).
- Bench: clearly worse. Likely cause: the hunted filter changes normal target choices of mid-
  length dragons (5-7) whenever a short enemy is near, which is constant on crowded maps, and
  against claudebot7 that costs food/room more than the head-ons it saves (the mirror has only
  2.3 such deaths per side per game).

## Variant (partial, time box)

`guard_min_length=12` (only dragons of length >= 12 guard; scratch copy `snap2/guard12`, not the
lab default) on the bench: **71-59 after 130 of 194 games** at the deadline (v1 was 60-71 at the
same point). Still running when this was written; the final count will be in
`arena/results/*-guard-v2-len12.md`. If it ends >= ~+10 over even it is the build to take:
set `guard_min_length = 12` in `cb/config.py` (the only difference).

## Next (if anyone picks this up)

- The avoidable cases are rare; the forced ones need earlier action: steer long dragons away
  from tiles within 2 of short enemy heads in target scoring (a penalty, not a filter), or
  keep two exits when a short enemy head is within 3.
- Guard only for our team's longest dragon (the tiebreak one), which needs sonar or a team
  length estimate.
