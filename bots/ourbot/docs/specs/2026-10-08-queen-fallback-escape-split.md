# Queen fallback escape split (match 1470495)

The user's words, verbatim:

> game 1470495 our queen went into certain death instead of splitting - why ?

> the fallback should check for the definitively trapped condition and split if it is not met.

> The trap that is implemented in defense, can we implement that same one.. which would essentially be 1

> we have a smart splitting logic for the queen right, we will implement that

> at r441 it is definitively trapped and before taking the move it has a valid k to retunr

> yes go ahead and test it once on that exact scenario if it fixes it .

## The case

Ladder game 1470495 (Portals, Kaizen = B, queen #0). The ladder ran v48, and the debug re-run matches it move for move through r453.

From r434 to r449 every queen turn was fallback. The allies' bodies blocked the exit of the top-edge pocket from r433 to r439. At r441 she was at (14,0), length 13. Her only legal step was E to (15,0). That is the mouth of the 1-wide x=15 kelp corridor, so the tile is `safety::certain_death`. She took the step, ate down the corridor and reached the dead end (16,7) at r449. At r450 `trapped()` split off 19, but the queen keeps the head. She died at r451 with length 2.

Before that move, (14,1) below her was her own segment i=9. The child's head would be her tail (14,4), and its only step (14,5) was empty with no pearl. So `movement::escape_split` gave k = 13 - 9 = 4. Splitting 4 frees (14,1), and she can leave down the x=14 corridor.

## Rule (queen only)

The change is in `queen_turn::_fallback`, for a direction `d >= 0` from `fallback::fallback_dir`:

1. Let `t = m.nbr[head*4 + d]`. If `t < 0` (a portal step with an unknown exit) or `safety::certain_death(m, now)[t] == 0`, step `d` as today.
2. Otherwise compute `k = movement::escape_split(m, head, now, ct.get_length())`.
   - If `k > 0` and `actions::may_split(ct, k, true)`: call `actions::split(ct, k)`, then `intel::board.call_distress(ct, m, head, now)`. This is the same split and distress `movement::_trapped` sends.
   - DEBUG log: `QUEEN fallback escape <k> <L>`, where L is the length at the start of the turn.
   - The turn returns `"split"`.
3. Otherwise step `d` as today.

"Definitively trapped" means the tile she steps onto is a `safety::certain_death` tile. That is the defense R0.5 mask (spec 2026-10-06-defense-r05 §2). A tile is dead when kelp and enemy tiles seen this round seal it in. Her own body and allies count as open. The rule checks only this mask, whatever room code fallback's pick had.

"Smart split" means `movement::escape_split`, the queen escape split (spec 2026-10-05-queen-escape-split §B). It picks the largest own segment i, with 2 <= i <= L-2, on a side of her head. That segment becomes the child's tail, so the child's first step frees the tile. The `trapped_split` fallbacks (L - MIN_SIZE on certain death, `QUEEN_FALLBACK_SPLIT`) are **not** used here. When `escape_split` is 0, she steps.

## Unchanged

- Steps onto tiles that are not certain death.
- The enemy-flagged `fallback::SPLIT` / `_least_risky` ("risky") path.
- The no-legal-move path: `trapped_split` / `trapped()` and its `QUEEN fallback <now> split` log.
- Normal dragons, and `fallback.cpp` itself.

## Edge cases

| Case | Behaviour |
|---|---|
| Step onto an unknown portal exit (`t < 0`) | Not certain death, so she steps. |
| Certain-death step, `escape_split` = 0 (L < 4, no own segment 2..L-2 beside her, tail tile unknown, child has no free step or its free step holds a pearl) | She steps, as today. |
| Certain-death step, `may_split` false (dragon cap) | She steps. The queen may take the last slot (`last_slot = true`). |
| A sealed pocket big enough to read as ROOM | Still certain death, so she splits if a k exists. |
| The child steps elsewhere, or another dragon takes the freed tile | Not guaranteed. This is the same caveat as `escape_split`. Next turn the normal chain runs again. |
| The certain-death mask | It is computed once per turn over the whole map, O(4n), and only when fallback picked a step. |

## Tests (pt_queen_turn.cp)

1. A certain-death step with a valid escape k: `_fallback` returns "split", sends split k, and logs `QUEEN fallback escape k L`.
2. A certain-death step with `escape_split` = 0: she steps ("fallback").
3. A step that is not certain death: she steps ("fallback"), the same as today.
4. A certain-death step with a valid k but `may_split` false: she steps.

Gate: `run_tests.sh`. Scenario check: re-run 1470495 on the ladder re-run bench and confirm the split k=4 at r441, then see whether the queen gets out. The re-play is biased once play diverges, because the puppet can't react.
