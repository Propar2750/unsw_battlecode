# Spec: don't split off a child that is sure to be trapped (issue #28)

Date: 2026-10-04
Issue: #28 (fix/Split_Trap)
Branch: `feat/split-trap`

## What the user said (verbatim)

> For the regular splitting Before splitting, ensure that your splitted part is not getting trapped otherwise do not split that turn. Issue #28

Answer to "What should count as the split-off child being trapped?":

> No room only, and that like for sure no room in first turn.

On the design below:

> alright go ahead

After the arena check found children still boxed in by an ally's tail (§Revision), asked "How should split_trapped
treat dragons?":

> Block first step (Recommended)

## Why

On the 2026-10-04 ladder re-run of matches 870468 and 876987 with #9 (first turn runs the normal planner), a child
just born from a split (length 4-5, tail still in a pocket or dead end) split again on its first turn, and the
2-long grandchild spawned trapped and died the same round: 5 cases across the two re-runs, 0 on main before #9.
`splitting::decide` never looked at the child's way out, on any turn.

## 1. `safety::split_trapped(m, tiles, k, now, pol) -> bool`

In `safety.cpp`, next to `escape_check` (both are room checks on a split child). True only when the child of size
`k` is **sure** to have no room on its first turn.

- **The child:** its head is our tail `tiles[0]`; its body, tail first, is `tiles[k-1], ..., tiles[0]`.
- **The parent:** `tiles[k:]` (the `>= 0` ones). It is held still and blocks the child (`vb.seg[p] = BLOCKED`, as in
  `escape_check`).
- **First steps:** every direction `d` in 0..3 from the child's head, `nxt = m.nbr[head*4 + d]`:
  - `nxt == -1` (kelp / wall): skipped.
  - `nxt == -2` (portal with an unknown exit): **not a sure trap**, return false.
  - `nxt` in the child's body or the parent: skipped.
  - `nxt` holds a dragon seen this round (`m.occ[nxt]` and `m.last_seen[nxt] == now`): skipped. It blocks the
    child's first step (the bot's pathfinding rule for a first step); see §Revision.
  - otherwise: `after = final_body(child, {nxt}, m.pearl[nxt] != 0)`, a `VirtualBody(after)` with the parent's
    tiles set to `BLOCKED`, then `_room_search(m, vb, nxt, now, -1, pol.room_tiles, pol.cross_portals)`. Any code
    other than `NO_WAY_BACK` (`ROOM`, or fog `UNKNOWN_NO_PATH`) means the child has a way out: return false.
- **Every step skipped or `NO_WAY_BACK`:** return true.
- `max_age = -1` in the room search: past the first step, other dragons never block (they move), as in
  `escape_check`.
- Unlike `escape_check`, it tries **every** first step, not just the first in the old blind first-turn order: since
  #9 the child's first turn runs the normal planner, so one exit is enough.
- Not cached (it runs only on turns that would split; at most 4 room searches of `pol.room_tiles` tiles).

## 2. `splitting::decide`

A last gate after rule E and `ct.can_split(k)`:

```
if (safety::split_trapped(m, tiles, k, now, pol)) {
    if (config::DEBUG) ct.output_log("SPLIT trapped", now, k);
    return 0;
}
```

The turn goes on as with any other `0`: routes, pearls, explore, fallback. `decide` runs again next turn.

## Edge cases

| Case | Behaviour |
|---|---|
| Unknown tail (`tiles[0] < 0`) or `tiles` empty | can't check: false (no block) |
| `-1` tiles inside the child's body or the parent | skipped (not blocked, not body) |
| Only exit is fog (unseen tiles) | `UNKNOWN_NO_PATH`: room, split allowed |
| Only exit is a portal with an unknown exit | not sure: split allowed |
| Only exit has a pearl on it | the child grows by one in the room search (`eat = true`), as on the real step |
| First step onto a dragon seen this round (ally or enemy) | blocked: that step is skipped |
| A dragon further along the way out | ignored: split allowed |
| Child's head boxed by kelp + its own body + the parent | true: no split this turn |
| The queen (calls `decide` before round 75) | same gate on her strategic split, on top of `_split_safe` (which protects her, not the child) |

**Not covered (out of scope):** the "split off all but 2" in `fallback` / `movement::trapped`. The parent is already
trapped there and the split is the escape. `escape_check` (pocket routes) is unchanged.

## Revision (2026-10-04): a dragon seen this round blocks the first step

The first version ignored every other dragon. Arena check (portals, maze, slithery_fight, Colosseum × 3, both
colours, against `lab/ft9cpp/ft_base` = 3c3c238): children that die `no_valid_action` on their birth round, whose
parent was itself born at most 1 round earlier, were 498 with #9 alone, 400 with this gate, and 35 on the baseline.
A DEBUG re-run of slithery_fight: in 87 of 90 such deaths after a `SPLIT rule1`, the child's head had kelp on two
sides, its own body behind, and an ally's tail on the only exit. That ally had already acted this round (often the
grandparent, which had just split), so the tail stays put for the child's first turn. Fix: a dragon seen this round
blocks the child's first step. It can over-block when that dragon's tail would leave before the child acts; the
cost is a split one turn later.

## Tests

`tests/test_splitting.cp` (hand tests):

- `split_trapped`: a tail in a sealed dead end → true; the same with one open exit → false; a dragon seen this round
  on the only first step → true (seen last round → false; further along → false); only exit fogged → false;
  only exit an unknown portal → false; pearl on the only exit; unknown tail → false; the parent's tiles block.
- `decide` returns 0 with a sealed tail and `k` with an open one.

Gate: `bots/ourbot/run_tests.sh`. Check on the ladder re-run of 870468 and 876987: count of len-2 children dying the
round they spawn (target 0). That's a direct check of the fix, not a win-rate comparison (the re-run bench is biased
for counterfactuals once play diverges).
