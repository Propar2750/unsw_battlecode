# Queen boxed in by an ally calls distress again

> "restore the distress call." (user, 2026-10-04, verbatim; answering: "The queen boxed in by an ally on her first turn now splits without calling for help, where v22 called distress. Keep that, or restore the distress call?")

Branch: `fix/queen-ally-distress`, off `main` dc61292.

## Problem
Since #9 every queen turn runs the same chain. A queen of length >= 4 before round 75 with no legal step
takes step 1b (the strategic split from `splitting::decide`) and returns. She never reaches
`movement::trapped`, the only place that calls `intel::board.call_distress`. So a queen boxed in by an
ally splits but never asks that ally to die and free a tile. v22 called distress here on her first turn.

## Change
In `queen_turn::execute_turn` step 1b: after the split, if she has no legal step
(`movement::first_safe(m, head, heading, now, POL) < 0`, i.e. `can_move` is false in all four
directions), call `intel::board.call_distress(ct, m, head, now)`, the same call with the same arguments
as `movement::trapped`. This is a rule for every turn, not a first-turn branch.

Why this and not "skip 1b when boxed in, let `movement::trapped` run": that would change the split
itself (size `QUEEN_FALLBACK_SPLIT` instead of `decide`'s k, no `_split_safe` guard, the DEBUG log
"QUEEN fallback" instead of "QUEEN split"). Adding the call keeps every action the same and only adds
the sonar message.

## Behaviour and edge cases
- With head >= 0 and body tiles known, "no legal step" is exactly when the rest of the chain could
  only end in `movement::trapped` (via `_fallback`, or via `movement::step` when it finds no step).
- **Boxed in, ally next to her:** SPLIT k (from `decide`), distress = ids of every adjacent allied
  dragon seen this round (not herself, no duplicates). `Intel::send` then sends DISTRESS instead of
  her position; a named ally that hears it plays "distress-die".
- **Boxed in by enemies, kelp or her own body only:** `call_distress` finds no ally and sets distress
  to `[]`, which it already is (`Intel::update` clears it each turn). Same as now: split, position sent.
- **Has a legal step:** no call; unchanged.
- **Step 1b does not split** (`decide` says 0, `_split_safe` false, or round >= 75): unchanged; the
  chain goes on and `movement::trapped` calls distress as before.
- **Distress is called at most once per turn:** step 1b returns "split" right after, so
  `movement::trapped` is not reached on that turn.
- **Defense acted:** step 1b is not reached; unchanged.
- **Head unknown or no body tiles:** step 1b is skipped; unchanged.
