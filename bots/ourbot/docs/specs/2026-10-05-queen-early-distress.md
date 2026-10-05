# Spec: queen calls distress the turn her move boxes her in

Date: 2026-10-05
Branch: `fix/queen-early-distress`
Follows: `2026-10-04-queen-ally-distress.md`, `2026-10-05-queen-escape-split.md`

## What the user said (verbatim)

> And what about the early distress call - if she is trapped this turn then before waiting for the next turn she should send out a distress call

Answers to the design questions:

- Q1 "What should trigger the early call?" (A: after her action this turn, if her body after it has no legal step
  next turn, call distress now naming the allies next to her new head) → **"A. i meant A"**
- Q2 "When predicting the box, what counts as a blocked side?" (A: everything seen this round blocks) →
  **"A, and i am planning to change the room check in such a way that if the friendly body is likely to move it will return a different code u can ask @bodytracking session for details."**
- Use that new code now, or later? → **"stay on A and change later"**
- Design approval → **"go ahea"**

## Why

Today `intel::board.call_distress` runs only when she is already boxed at the start of her turn (`movement::_trapped`
after a split, and `queen_turn` step 1b after a split). The queen (id 0/1) acts first, and sonar reaches dragons acting
later in the same round, so a named ally hears it that round and plays "distress-die". But when her move walks her into
a box, she finds out a turn later, spends a split, and only then calls. The Portals games 1056512 / 1056978 (v25): her
own first child blocked her only exit and she split down to 2 and died.

## Change

At the end of `queen_turn::execute_turn`, when the action sent this turn is a **move** (`actions::_sent` kind "move":
one step or a sprint, defense sprints included):

1. Her body after the move: one `safety::final_body(post, {nxt}, pearl[nxt] != 0)` per step through `m.nbr` from her
   head (`final_body`'s eat is one flag for the whole path, so it is called per step: a step onto a pearl keeps the
   tail, any other step drops it). New head = the last tile. A step onto `nbr < 0` (unknown exit): no call.
2. `movement::boxed_after(m, post_body, now)` (new): true iff every side of the new head is blocked:
   - `nbr < 0` (kelp/wall, an unknown portal exit),
   - a portal edge (`edge == 3`, she never crosses one),
   - a tile of `post_body` (her tail included),
   - a dragon seen this round (`occ != 0 && last_seen == now`), ally or enemy. (Our own old tiles have `occ = 0`; the
     post body covers what she still holds.)
3. If boxed: `intel::board.call_distress(ct, m, new_head, now)`, which names every ally next to the new head seen
   this round (not herself).

Q2's answer A: every dragon seen this round blocks, even one about to move. When the bodytracking room-check code lands
(a friendly body likely to move), this may switch to treat such a side as open (later change, not this one).

## Behaviour and edge cases

- No ally next to the new head (kelp, her body, enemies): `call_distress` gives `[]`, nothing is sent, her position
  goes out as usual.
- A side left open: no call.
- The ally does not hear it, or does not die: next turn she is boxed and today's split + distress runs.
- A distress replaces her position message that turn (`Intel::send`, unchanged).
- At most one distress per turn: a move turn never reaches the split-time calls.
- A split turn or a turn with no action: unchanged (no early call).
- Head unknown (`head < 0`) or no body tiles: no call.
- Not covered: she can still choose a move into a box (move choice unchanged).
- Normal dragons: unchanged.

## Testing

`run_tests.sh` is the gate. `pt_movement.cp` for `boxed_after`, `pt_queen_turn.cp` for the turn:
- a move into a pocket whose last open side is an ally → DISTRESS naming that ally;
- a move into a box of kelp/her body only → no distress, position sent;
- a move leaving a side free → no distress;
- a pearl eaten on the step → the tail stays and blocks;
- a sprint → the check uses the final head;
- a split turn → unchanged (exactly today's distress behaviour);
- `boxed_after`: portal edge and unknown exit block; a dragon seen this round blocks; her tail blocks.

## Commits

1. spec (this file)
2. `movement::boxed_after` + tests
3. `queen_turn` early distress + tests
