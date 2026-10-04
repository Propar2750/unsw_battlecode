# Spec: keep the last unit slot for the queen's emergency split

Date: 2026-10-04
Branch: `feat/queen-slot`

## What the user said (verbatim)

> https://game.battlecode.au/visualiser?match=1016646 in this match in game 2 u can see that our queen died, when it ideally should have split , why did the split not happen?

After the diagnosis (the team was at the 64-dragon cap, so `can_split` was false) and two proposed fixes:

> implement 1.

Fix 1, as proposed: "Reserve a slot for the queen: other dragons stop splitting at 63 while the queen is somewhere she may be forced to split, like a closed pocket or boxed in. Simplest option, and it only costs one dragon."

Answers to the design questions:

- "When should non-queen dragons keep the last slot free?" → **Always (Recommended)**
- "Which non-queen splits must respect the reserve?" → **All of them (Recommended)**
- "Should the queen's own voluntary splits (before round 75) also leave the last slot free, so only her boxed-in split may take it?" → **Yes, leave it (Recommended)**

## Why

Ladder match 1016646 (v23, Schooltime, game 2 of series 1016645). The queen starts in a 2x2 pocket that kelp closes
off on every side. She circles it at length 3 until round 263. Then a pearl spawns on her only free tile, she has to
eat it, and she fills the pocket at length 4. On round 264 her only legal action is a split. `movement::_trapped`
calls `ct.can_split(2)`, and it is false because `unit_count < unit_limit` fails: we had 64 dragons. She sends
nothing and dies (`no_valid_action`). A DEBUG re-run matched all 500 ladder rounds; her log is `TURN 264 QUEEN none`.
The enemy queen sits in the mirrored pocket and survives by splitting, because they had 59-60 dragons. The queen
benchmark (lab/queenbench) found the same thing in 8 of 17 boxed queen deaths on the botv8 ladder.

## 1. `actions::may_split(ct, k, last_slot) -> bool`

In `actions.cpp` / `actions.hpp`, next to `split`. This is the one split-permission check for the whole bot.

```
return ct.can_split(k) && (last_slot || ct.get_unit_count() < ct.unit_limit - 1);
```

- `last_slot` is true **only** for the queen's emergency split in `movement::_trapped`. Every other split passes
  false.
- `ct.can_split(k)` still checks the engine rules: child and parent both at least `MIN_SIZE`, and
  `unit_count < unit_limit`.
- **Invariant:** a split with `last_slot = false` never takes the team above `unit_limit - 1`. Only the queen's
  emergency split can fill the last slot.

## 2. Call sites

| Where | Today | After |
|---|---|---|
| `splitting::decide` (`splitting.cpp:27`): rule splits for normal dragons, and the queen's split before round 75 | `ct.can_split(k)` | `actions::may_split(ct, k, false)` |
| `movement::_trapped` (`movement.cpp:110`): boxed-in split, queen `QUEEN_FALLBACK_SPLIT` or normal `length - 2` | `ct.can_split(k)` | `actions::may_split(ct, k, queen)`, where `queen` is the flag already computed there |
| `normal_turn::_in_pocket` (`normal_turn.cpp:197`): POCKET split | `ct.can_split(child)` | `actions::may_split(ct, child, false)` |
| `normal_turn::_fallback` (`normal_turn.cpp:229`): HEAD split | `ct.can_split(child)` | `actions::may_split(ct, child, false)` |
| `normal_turn::_below_limit` (`normal_turn.cpp:31`): pocket routes are planned only if the dragon can split out later | `get_unit_count() < unit_limit` | `get_unit_count() < unit_limit - 1` |

Nothing else changes: the order of checks, the logs, and what happens when a split is refused all stay the same. Each
site already has a "can't split" path (the next rule, `POCKET split blocked`, the non-split fallback,
portal/last-resort, or no pocket route), and that path now also runs when the only obstacle is the reserved slot.

## Behaviour and edge cases

- **Normal play:** the team grows to at most 63 dragons (`unit_limit - 1`), not 64. Slot 64 is filled only when the
  queen is boxed in and splits.
- **Queen boxed in at the cap:** with 63 dragons she can split on her turn. Whichever dragon moves earlier in a round,
  allies can never reach 64 on their own (invariant above).
- **After the queen's emergency split:** the team is at 64. If the child dies at birth (the usual case in a closed
  pocket), the slot comes back that round. If the child lives, the team stays at 64: allies can't split until a
  dragon dies, and if the queen is boxed again before that, she can't split. This is accepted.
- **Queen dead:** the slot stays empty for the rest of the game (other dragons can't tell she died). Accepted.
- **Queen boxed at length < 4:** a split is illegal at any count; the reserve doesn't help.
- **Non-queen boxed in at 63:** its POCKET, HEAD and trapped splits are refused. It falls through to its usual
  no-split path and may die where it would have split before. This is the cost the user chose ("All of them").
- **The queen's voluntary split before round 75:** stops at 63 too, so the slot is still there if she's boxed in
  right afterwards.
- **`unit_limit <= 1`:** a non-queen never splits (`unit_count >= 1 >= unit_limit - 1`). At 1, no split was possible
  before either.
- **`unit_limit == 0`** (`normal_turn::unit_limit` not set by main): `_below_limit` is false, as before (no pocket
  routes).
- **`unit_count`** comes from the engine's `UNIT_COUNT` at the start of this dragon's turn. Assumption to check in the
  arena: it includes children born earlier in the same round, so the cap holds within a round.

## Tests

- New `may_split` cases in the pt suite: count `limit - 2` (allowed), `limit - 1` (refused without `last_slot`,
  allowed with it), `limit` (refused both ways), and a parent too short (refused both ways).
- Existing pt / test_ cases that split at `unit_count == unit_limit - 1` now expect no split, or move the count down
  one. Each change follows from this spec. No other expectations change.
- Gate: `bots/ourbot/run_tests.sh`.

## Verification (orchestrator, after merge prep)

1. `run_tests.sh` passes.
2. Ladder re-run bench on 1016646 with the branch build: the queen splits on round 264. This only checks the
   mechanism; counterfactuals on the bench are biased.
3. Arena: a few local games. Our team count never goes above 63 except on a queen `_trapped` split. Watch for
   timeouts.

## Delivery

One branch, `feat/queen-slot`, with atomic commits, merged into main:
1. spec (this file)
2. `actions::may_split` + its tests
3. call sites + `_below_limit`
4. existing tests follow the reserve (only if any break)

## Out of scope

- Telling allies whether the queen is alive or boxed in (a conditional reserve). The user chose "Always".
- Predicting the queen's forced eat, or anything else in the closed-pocket queen behaviour.
