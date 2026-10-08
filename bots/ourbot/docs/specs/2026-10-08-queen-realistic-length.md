# Spec: the queen assumes realistic enemy lengths

Date: 2026-10-08
Branch: `feat/queen-realistic-length`

## What the user said (verbatim)

> Queen currently assumes opp snake to be very long right now which effects both enemy_check and defense . change it to
> assume a much more reasonable length lik est_length+2 . so that its decisions are more sensible and not extreme .

On "which heads should she fear" the user answered: "it should fear them if they can reach her head realistically ,
since the priority order for the enemy is clear if their bot can ram us it . but we are currently overestimating their
length and hence remain scared a lot".

On sonar reports / portal sides: "Sonar reports should include their est_length in E3 and E4 remains as it is".

On the bit budget the user chose: "2 heads + length (Recommended)".

## Why the length matters (reach, not incentive)

A head-on collision kills both dragons whatever their lengths, so the queen keeps fearing **every** head that can
reach her (fear-all at E2+ stays). The length only sets how far a head can sprint in `SPRINT_ATTACK_MAX_STEPS` (5):
ceil(L/4) free steps, then 1 segment per step while length > 2.

| assumed length | 2 | 3 | 4 | 5+ |
|---|---|---|---|---|
| steps it can reach (no pearls) | 1 | 2 | 3 | 5 |

Today the queen assumes:

- an enemy in view of unsure length: seen + `QUEEN_UNSURE_EXTRA` (4), so 1-2 tiles seen = full reach;
- a sonar-reported enemy (E3, `reported_danger`): 20, always full reach. Top teams run swarms of length 2-4 dragons, so
  this is where the overestimate bites.

## Changes

### 1. `QUEEN_UNSURE_EXTRA` 4 → 2 (`hyperparameters.hpp`)

`reach_length` (`safety.cpp`) is unchanged: sure = table length, unsure = table length + `QUEEN_UNSURE_EXTRA` (E2+).
Callers that see it: queen `enemy_check` / `enemy_reaches` (E4), defense `flag_ends` (E4), and allies' `defendqueen`
threat test (E2). The last one is the same knob, so allies judge threats to the queen with the same length she does.

The no-record branch (`4 * SPRINT_ATTACK_MAX_STEPS`) stays: every head in view gets a record in `main.cpp` before the
turn runs, so it never fires live.

### 2. ENEMIES sonar word carries a length per head (`communication`)

`MAX_REPORTED` 3 → 2. Layout, from bit 59 down (54 payload bits, all used):

| field | bits |
|---|---|
| count (n-1) | 2 |
| per slot i in 0..1: x, y, length, sure | 6, 6, 5, 1 |
| report round (rnd mod 4) | 2 |
| qx, qy, queen round | 6, 6, 2 |

2 + 2·18 + 2 + 14 = 54. `length` is the sender's `enemy_length` table length for that head's id, capped at 31; `sure`
is the table's sure flag. Unused slot: all zero. `EnemiesMsg` gains the per-slot `(length, sure)`.

Decode: n = count + 1; n > 2 rejects the word (an empty list's -1 masks to 3, as today). The checksum is unchanged.

### 3. Sender (`intel.cpp`, `enemies_near_queen` / `send`)

Picks the same heads as today (seen this round, Chebyshev ≤ `ENEMY_REPORT_RADIUS` from the queen, nearest first) and
keeps the first 2. Each head's length/sure comes from `enemy_length::enemies.table` by id (`occ >> 5`).

### 4. Queen receiver (`intel.cpp`) and `reported_danger` (`safety.cpp`)

`intel::board` keeps `reported` (tiles, first-heard order, as today) and gains a parallel `reported_len`: the reach
length for each tile = reported length + (`sure` ? 0 : `QUEEN_UNSURE_EXTRA`). The same tile heard twice keeps the
larger reach length.

`reported_danger` uses `reported_len[i]` in place of `4 * SPRINT_ATTACK_MAX_STEPS` for tile `reported[i]`. If
`reported_len` has no entry for i (tests that set only `reported`), it falls back to `4 * SPRINT_ATTACK_MAX_STEPS`
(today's behaviour).

Defense (`flag_ends`) calls `reported_danger`, so it gets the new lengths too. E4 (portal-side tiles) is unchanged.

## Behaviour and edge cases

- **Sure enemy in view:** exact length, as today.
- **Unsure enemy in view, 1 tile seen:** 3 → reach 2 (was 5 → reach 5). 2 seen: 4 → reach 3 (was 6 → 5). 3+ seen:
  5+ → reach 5, no change.
- **Reported enemy of length 2/3/4 (sure):** reach 1/2/3 (was 5). Unsure length 2: 4 → reach 3.
- **Reported enemy of length ≥ 32:** sent as 31; reach is full either way.
- **3rd-nearest head near the queen:** no longer reported. If the queen can't see it herself, she doesn't know about it.
- **Pearls on the enemy's path** still add length during `_can_reach`, as today.
- **Report age:** a report up to `ENEMY_REPORT_MAX_AGE` (1) rounds old uses the length as sent; the enemy may have
  eaten a pearl since. This is accepted, since a pearl adds at most 1 per step and `_can_reach` already counts pearls
  on the path.
- **Fear rule unchanged:** at E2+ every head that can reach is still feared, whatever its length vs hers.

## Not in scope

- E4 portal-side flags (user: "remains as it is").
- The no-record 20 in `reach_length` (dead live).
- Feeding reported lengths into the queen's `enemy_length` table (reports carry no id).

## Tests

- `pt_communication`: ENEMIES round trip with lengths/sure, 2 slots, n > 2 rejected, length cap 31.
- `pt_intel`: sender fills length/sure from the table; receiver builds `reported_len` with +`QUEEN_UNSURE_EXTRA` for
  unsure, max on duplicates.
- `pt_safety` / `pt_defense`: `reported_danger` with a short reported enemy no longer flags a tile 3+ steps away;
  missing `reported_len` falls back to full reach.
- Tests that hard-code 4 (`5 + hp::QUEEN_UNSURE_EXTRA` style) keep reading the knob; any that hard-code the number or
  `MAX_REPORTED == 3` follow the change.
- Gate: `bots/ourbot/run_tests.sh`.

## Ladder result (2026-10-08): reverted

Shipped in v47 (sub 20691) together with route now-pearls ranking and ally-closer pearls. Against v46 on the same 11
opponents (55 vs 55 games): queen dead by r100 12% → 31% map-weighted (p .03; raw 12 → 18), head-on deaths by r100
8 → 16, queen length at r200 12.0 → 8.8 (p .05). Not proven to be this change (confounded, map mix), so it was
reverted for v48 to test v47 without it. Analysis: `ladder_replays/20691-v47/analysis/push-and-test/per-change.md`.
