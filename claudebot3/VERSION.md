# claudebot3

Based on claudebot2 (frozen).

## Hypothesis

swarm (splits a 2-segment child whenever it is 4 long) beats claudebot2 14-4. claudebot2 never
splits except in its emergency split, which is off. With that one switch on (unit cap 8) it won
62 of 72 games against 39. A real splitting policy should win on numbers: when to split, how
long the child is, where it goes, and when to stop. The emergency split should also be on.

## Rules findings (what decides the policy)

Sources: `documentation/official/structure.md` (scoring; game-format.md is only about ranked
battles and ELO), `death.md`, `splitting.md`, `execution-order.md`, `protocol.md`, `timeouts.md`.

- **How a game is won.** If exactly one team is eliminated (no living dragon), the other wins at
  once; both in the same round is a draw. Otherwise, after round 500: (1) the team with the
  **longest single living dragon**, (2) then the greatest total length, (3) else a draw.
- **What actually decides games.** In cb2-selftrap (270 games) 239 ended by elimination, 29 on
  length, 1 on equal length, 1 both eliminated. claudebot2 lost to swarm by elimination in all
  14 losses. So staying alive decides about nine games in ten; the length tiebreak the rest.
- **Many short or a few long?** On length, only the longest dragon counts; total length is a
  second tiebreak. Many short dragons never win on length (swarm, which keeps everyone at 2-4
  while under 64 dragons, wins only by elimination). But numbers are what stops us being
  eliminated. So: many dragons for survival, and one dragon kept long for round 500. A split
  never makes the longest dragon longer, so late in the game it only costs.
- **Death drops pearls**: a dead dragon of length L leaves ceil(L/2) pearls (every second segment
  from the head). A split is not a death and drops nothing.
- **How a child spawns.** `SPLIT k` is the turn's action (the parent does not move that turn).
  The child is the parent's rear k segments in reverse: its head is on the parent's old tail and
  it faces away from the parent. Legal only if k >= 2, the parent keeps >= 2, and the team has
  fewer than `UNIT_LIMIT` (64 by default, sent in the init block) living dragons; otherwise the
  parent dies with "no valid action". The child gets the next unused id (so it is the highest id
  on the board), is appended to the turn list and **moves later in the same round**.
- **What a child inherits.** Its body only. It is a brand-new process with its own init block
  and no memory: its `WorldMap` starts empty (the map store is per process, never shared) and it
  learns the map only from its own 7x7 window from then on (sonar is the only channel, unused).
  With `flood_seen_only` the child's survival flood cannot expand past what it has seen, so a
  long child starts out seeing a small world and is judged trapped more often: children should be
  short.
- **Turn order and teammates.** Dragons move one at a time in ascending id. A lower-id teammate
  has already moved this round when we decide; a higher id (every child we make) moves after us.
  `movement.build_occupancy` makes the neighbours of higher-id heads risky and leaves lower-id
  ones alone, so the lower id yields. Every other head, teammates' included, is blocked.
- **CPU budget.** 100M points **per dragon per turn** (timeouts.md): each dragon is its own
  process in its own sandbox with its own meter, so the team's size does not add up against any
  one dragon. What grows with numbers is (a) the window contents a dragon parses (at most 49
  segments) and (b) the first turn of every child, which pays for interpreter setup, our imports
  and the `WorldMap` allocation like a round-0 turn does. Memory is 48 MB per dragon.

## Policy (cb/split.py; legality and child safety in cb/movement.py)

`strategy.Brain.decide` asks `split.choose_split` once the per-step trap check has run, and
`split.emergency_split` when every step is fatal. Neither ever emits a split that
`movement.split_legal` rejects.

**Voluntary split** (`choose_split`). Split off a 2-segment child when all of these hold (cheapest checks first):

| condition | config | value |
|---|---|---|
| policy on | `split_voluntary` | True |
| before the late game | `split_stop_round` | 400 |
| team below the cap (and below `UNIT_LIMIT`) | `split_max_units` | 16 |
| our length in [min, max]; a longer dragon is the champion and keeps growing | `split_min_length`, `split_max_length` | 4, 24 |
| rounds since this dragon last split (a new process waits too; round-0 dragons need not) | `split_cooldown` | 5 |
| we know our whole body (the child is built from the rear) | | |
| the parent has a survivable step this turn | | |
| no foreign head next to our head (the parent stands still for a turn) | | |
| the child has a SAFE first step whose flood holds k + margin | `split_child_exits`, `split_child_margin` | 1, 4 |
| child length: max(`split_child_length`, int(length x `split_child_ratio`)), at most length // 2 | | 2, 0.0 |

The child check is `movement.split_child_viable`. It builds the child's occupancy
(`movement.child_occupancy`) as the child will see it on its first move, later this round:
- child segment j vacates at k - j;
- the parent does not move this round, so its segment i vacates at P - i and its head blocks;
- enemy risky tiles stay risky.

It then runs `classify_step` and `trap_rank` on the child's three possible first steps. A
split never creates a child whose first move is illegal or trapped as far as the parent can see.

**Emergency split** (`emergency_split`, now on). When every step is fatal, it splits so that
a segment of ours next to the head becomes the child's tail. That tile frees when the child
moves, and the parent survives the turn. It applies while the team is below
`emergency_split_max_units` = 8. The cap sweep found no gain from 16 or 64.

**Late game.** No voluntary split from round 400, and none by a dragon longer than 24, so the
longest dragon is not cut down for the round-500 tiebreak. The emergency split stays on to the
end, because a dead dragon counts for nothing on length.

**Teammates.** Children get the highest id, so the parent yields to them and they see the
parent as already moved (`build_occupancy`, unchanged).

**The map store.** Every dragon has its own `WorldMap`; a child starts empty.

### Other changes this iteration (needed by the policy, each with tests)

- **`dragons.OwnBody.update` keeps a partial body.** A partly known body is a prefix of the
  true one and stays one as we move, so a dragon longer than its window now learns its whole
  body after `length` moves. Before, it was rebuilt from the 7x7 window every turn, so a long
  dragon never knew its own tail. That disabled the tail-reach survival rule for it, and it
  could never be allowed a voluntary split. A split trims a partial list by the true length.
- **`movement.fallback_direction` ranks a teammate's head last** (after kelp). It uses the
  new `Occupancy.team_heads`, filled by `build_occupancy`. Before, an all-blocked dragon took
  "the foreign head" in front of it, which was often a teammate's, and two of our dragons
  died. Against claudebot2 on three maps, all 50 of our head-to-head deaths were such
  teammate pairs; after the fix there were none.

### Tests

Run with `CB_BOT=claudebot3 ./run_tests.sh`; it passes, and `CB_BOT=claudebot2` still
passes because the new tests skip on older bots.

- `tests/test_split_policy.py`: `child_length`, every `choose_split` guard, the legality of
  every emergency split, and the Brain wiring (the split, the body after it, the cooldown for
  fresh processes).
- `tests/test_movement_split.py`: `split_legal`, `child_occupancy`, `split_child_viable`
  (open space, kelp box, the only exit next to an enemy head, a pocket too small, exits,
  illegal k).
- `tests/test_dragons.py`: a long body becomes complete.
- `tests/test_regressions.py`: the teammate-head fallback regression. The r296 replay
  assertion now also accepts a split.

## Sweeps (dev runner, 72 games: claudebot3 variant vs swarm, hunter, greedy, claudebot2, 9 maps, both colours)

Games are deterministic under the same load. The same config gave 64 and 67 once when the
machine was loaded differently, so take about +-3 games as noise.

- **Baselines.** claudebot2: 28 of 54 against the three refbots, 4-14 vs swarm, 0.44
  self-hits per dragon. claudebot2 with only the emergency split (cap 8): 61 of 72.
- **Policy v0** (min 8, child 3, 16 units): 65-67 of 72, swarm 14-4. Varying it moved
  nothing beyond noise: unit caps 8/32/64 gave 62-67, emergency caps 16/64 gave 65-66, and
  child 2/5 gave 64-65.
- **What those runs showed.** The same four swarm games were lost by every variant:
  - Colosseum, by elimination: our dragons never reached length 8 on a board that swarm eats
    bare, so they never split.
  - schooltime, on length: swarm sits at 64 dragons, stops splitting and grows to 18-27,
    while all of ours kept splitting back down to 8.
- **Two fixes followed.** The minimum length went down and a maximum length was added (the
  champion is left to grow).
- **Minimum length with child 2 and max 24.**

  | min length | won of 72 | vs swarm |
  |---|---|---|
  | 6 | 62 | |
  | 5 | 62 | |
  | **4** | **69** | **16-2** |

  With min 4, other unit caps gave 65 (8), 66 (24), 68 (12) and 64 (64).
- **Around min 4, child 2** (69 of 72): these variants scored 63-68 of 72:
  - max length 16 or 40;
  - cooldown 2 or 10;
  - emergency cap 16;
  - stop round 300, 450 or 500;
  - child margin 8.

  None beat 69, so the shipped values are min 4, child 2, max 24, 16 units, stop at 400,
  cooldown 5, emergency cap 8.
- A child of half the parent (ratio 0.5) and `split_child_exits = 2` could not be judged.
  Their runs were hit by a runner artefact: `unswbc run` rebuilds `.unswbc-build` in the bot
  folder for every match, so parallel first matches of a fresh folder can start a
  half-copied bot, and every dragon dies at round 1 ("no valid action"). The runner now
  staggers its first batch. The final tournament had no round-1 deaths.

## Results (2026-09-23, not committed)

Tournament `arena/results/20260923-205339-cb3-split.md` (claudebot3, claudebot2, swarm, hunter,
greedy, mybot; all 9 maps, both colours, 270 games, 0 errors):

| # | bot | W-D-L | points | as A | as B |
|---|---|---|---|---|---|
| 1 | claudebot3 | 87-0-3 | 87 | 43 | 44 |
| 2 | swarm | 68-0-22 | 68 | 35 | 33 |
| 3 | claudebot2 | 45-0-45 | 45 | 24 | 21 |
| 4 | hunter | 41-0-49 | 41 | 20 | 21 |
| 5 | greedy | 22-0-68 | 22 | 12 | 10 |
| 6 | mybot | 7-0-83 | 7 | 3 | 4 |

- **Head to head.** vs claudebot2 18-0 (9-0 as A, 9-0 as B); vs swarm 16-2 (claudebot2:
  4-14); vs hunter 18-0; vs greedy 17-1; vs mybot 18-0.
- **The three losses.** swarm on Colosseum (as A, by elimination at round 177); swarm on
  schooltime (as B, on length); greedy on default (as A, on length).
- **Deaths.** hit a wall 0, no valid action 0, timeouts / CPU events 0; hit itself 967, hit
  another dragon 1,287, head-to-head 328.
- **Self-hits per dragon spawned** (the dev runner, the same 90 games per bot, dragons
  counted from `-v`): claudebot3 967 / 3,675 = **0.263**; claudebot2 91 / 240 = **0.379**.
  The runner reproduces the tournament's claudebot3 numbers exactly.
- **Sandbox** (`arena/results/20260923-204720-cb3-sandbox.md`, vs mybot on big_empty and help):
  max **41.6M** points per turn, mean 27.5M. Those games end early, so claudebot3 vs swarm was
  also priced (500 rounds each, logs not kept).

  | map | our dragons | steady turns, mean | steady turns, max | child first turns, max |
  |---|---|---|---|---|
  | big_empty | up to 23 | 25-27M | 30.8M | 39.1M (33 processes) |
  | help | up to 23 | 25-27M | 39.1M | 42.9M (243 processes) |

  Cost does not grow with the number of our dragons: each dragon is metered alone, and
  what it pays for is its own window. It stays under the 45M target; the limit is 100M.

**Promotion bar:**

| requirement | met |
|---|---|
| more points than claudebot2 (87 against 45) | yes |
| wins the head-to-head in both colours (9-0 and 9-0) | yes |
| self-hits per dragon at most claudebot2's (0.263 against 0.379) | yes |
| zero wall, no-valid-action and timeout deaths | yes |
| winning record against swarm (16-2) | yes |

## Next weaknesses

- **Swarm on small, crowded boards** (Colosseum, arena) is where we still lose by elimination.
  Swarm fields about 40 dragons against our 2-5, and our dragons rarely eat there.
- **Round-500 length.**
  - Against swarm at 64 dragons (schooltime), swarm's growers outgrow our champion.
  - Against greedy on default, a single greedy dragon outgrows ours.
  - Only the longest dragon counts, and nothing yet tells a dragon whether it is our longest.
    Sonar could carry lengths.
- **Remaining teammate head-ons.** 18 pairs in 90 games; most are against swarm. The rest
  are not from the fallback: possibly blind portal steps or ties in crowds.
- **Self-hits.** 967 in absolute terms; most are short children in crowds and
  all-blocked dragons under length 4 that cannot split. The per-dragon rate is down.
- **Unseen kelp.** Symmetry inference and mirror fill (from claudebot2's list) are still
  open; so are cheaper floods.

## Promotion (orchestrator, 2026-09-23)

Promoted over claudebot2 and frozen at 7fe99c4. It meets every part of the bar: 87 points against 45,
18-0 head to head (9-0 in each colour), self-hits per dragon 0.263 against 0.379, no wall,
no-valid-action or timeout deaths, and 16-2 against swarm. It is the current submission candidate
(not submitted: that waits for the user's go-ahead).
