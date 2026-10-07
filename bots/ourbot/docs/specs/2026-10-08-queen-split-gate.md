# Spec: the queen's step-1b split gate (length 7 from round 25, until round 350)

Date: 2026-10-08
Branch: `feat/queen-split-gate`
Follows: `2026-10-03-split-rule-v2.md` (step 1b and `QUEEN_SPLIT_UNTIL_ROUND` 75)

## What the user said (verbatim)

> 1. test around 3 splitting strategies locally first before pushing 1. is just increasing queen split round to 250(i) and (ii) adding that the queen will only split after its length > 6and splits 2 length and splits till round 350 . in initial 25 rounds it splits at 4 as well. I think this would be the best. so test (ii) first.

This branch implements variant (ii) as the committed default. Variant (i) and today's rule are reachable by
hyperparameters alone (see "Variants").

## Today's behaviour

`queen_turn.cpp` `_chain`, after defense: if `now < QUEEN_SPLIT_UNTIL_ROUND` (75) it calls
`splitting::decide(ct, m, body, now, QUEEN)`. `decide` needs `now < SPLIT_UNTIL_ROUND` (350) and
`L >= SPLIT_MIN_LEN` (4), then runs the eat-first check, `actions::may_split` (the 64-cap reserve) and
`safety::split_trapped` (#28), and returns `k = SPLIT_CHILD_LEN` (2). A nonzero `k` that passes `_split_safe` is
split off.

## Change

Two new hyperparameters next to `QUEEN_SPLIT_UNTIL_ROUND` in `hyperparameters.hpp`:

| name | value | meaning |
|---|---|---|
| `QUEEN_SPLIT_MIN_LEN` | 7 | from `QUEEN_SPLIT_EARLY_ROUND` on, the queen's step-1b split needs length >= this |
| `QUEEN_SPLIT_EARLY_ROUND` | 25 | before this round the step-1b split needs only `SPLIT_MIN_LEN` (4), as before |

and `QUEEN_SPLIT_UNTIL_ROUND` goes 75 → 350.

The gate is a named helper, `queen_turn::queen_may_split(now, L)`:

```
now < QUEEN_SPLIT_UNTIL_ROUND && L >= (now < QUEEN_SPLIT_EARLY_ROUND ? SPLIT_MIN_LEN : QUEEN_SPLIT_MIN_LEN)
```

`L` is `ct.get_length()` (her length at the start of this turn). `_chain` calls `decide` and `_split_safe` only when
the gate is true; both are unchanged. The child is still `SPLIT_CHILD_LEN` (2) long, so a length-7 queen drops to 5
and must grow back to 7 before the next step-1b split (from round 25).

## Behaviour and edge cases

- **Round 24 vs 25.** Round 24 (`now < 25`): length 4 is enough, as before. Round 25: she needs length 7.
  So in the first 25 rounds she splits at 4, 5 or 6 as today.
- **Length 6 vs 7** (round >= 25): length 6 never asks `decide` (no `SPLIT ...` debug line); length 7 asks it and,
  if every check passes, splits 2 and keeps 5. "length > 6" in the request = `L >= 7`.
- **Round 349 vs 350.** Round 349 can split; round 350 never asks `decide`. `decide` itself also stops at
  `SPLIT_UNTIL_ROUND` (350), so both cutoffs agree. If `QUEEN_SPLIT_UNTIL_ROUND` were set above
  `SPLIT_UNTIL_ROUND`, `decide`'s own cutoff would still bind.
- **`decide`'s own length check** (`L >= SPLIT_MIN_LEN`) still applies: a `QUEEN_SPLIT_MIN_LEN` below 4 has no
  effect below 4.
- **Eat-first** (`decide`): unchanged. A length-7 queen with more pearls ahead of her head than at her tail
  (by more than `EAT_FIRST_MARGIN`) still eats first and does not split this turn.
- **64-cap reserve** (`actions::may_split` in `decide`): unchanged; a normal step-1b split never takes the queen's
  reserved last slot.
- **`split_trapped`** (#28, in `decide`) and **`_split_safe`** (queen_turn): unchanged; a child sure to be boxed in,
  or a split that leaves her unsafe, is still refused.
- **Defense** runs before the gate, as before: a defense turn never splits here.
- **Not affected: the trapped / fallback split.** `movement::trapped_split` (her boxed-in split,
  `QUEEN_FALLBACK_SPLIT`) is reached through `_fallback` → `movement::trapped`, not through step 1b. It keeps
  working at any round and any length it allowed before (e.g. a boxed length-4 queen at round 100 still splits 2).
- **Normal dragons**: unaffected; the gate is only in the queen's `_chain`.
- **Debug log**: when the gate is false, `decide` is not called, so no `SPLIT rule1` / `SPLIT eat-first` /
  `SPLIT trapped` line is printed for the queen that turn. The `QUEEN split <round> <k> <len>` line is unchanged.

## Variants (hyperparameters only)

| variant | `QUEEN_SPLIT_UNTIL_ROUND` | `QUEEN_SPLIT_MIN_LEN` | `QUEEN_SPLIT_EARLY_ROUND` |
|---|---|---|---|
| today (main before this branch) | 75 | 4 | any |
| (i) today's rule until r250 | 250 | 4 | any |
| (ii) this branch's default | 350 | 7 | 25 |

With `QUEEN_SPLIT_MIN_LEN = SPLIT_MIN_LEN = 4` the length part of the gate is the same before and after
`QUEEN_SPLIT_EARLY_ROUND` and adds nothing to `decide`'s own check, so only the round cutoff differs from today.

## Tests (`tests/pt_queen_turn.cp`)

- `queen_may_split` edges: round 24 at L=4 true, round 25 at L=6 false, L=7 true, round 349 at L=7 true,
  round 350 false; variant (i) hp: round 249 at L=4 true, round 250 false.
- `execute_turn`: a length-6 queen at round 25 does not ask `decide` (no `SPLIT ` log); a length-7 queen at
  round 25 splits 2 (`QUEEN split 25 2 7`); a length-4 queen at round 24 splits; a length-7 queen at round 350
  does not split.
- The boxed-in length-4 queen past the cutoff still splits through the fallback (existing test, now at round 350).
