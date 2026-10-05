# Queen eats into a lane, then her split wraps the child around her (match 1100647)

User's requests (verbatim):

> look up this game and figure out why did our queen did a stupid move to die in the game 1100647

> yes write the 1100647 report and push it

Related reports: [match 1074028, queen boxed by enemy heads](2026-10-05-queen-enemy-box-1074028.md) (has the escape-split proposal), [match 1072691, queen self-trap and portal](2026-10-05-queen-self-trap-portal-1072691.md), [match 1061224, unit cap traps](2026-10-04-match-1061224-traps.md).

## The game

| | |
|---|---|
| Game | 1100647 (Portals, 32 x 16, portals) |
| Teams | A = Kaizen (us, replay label `16871`) vs B = horse. **Our queen is #1** |
| Result | **B won.** End `round_limit`. Our queen died in round 191 (`no_valid_action`, length 2), so our queen length was 0. Their queen #0 finished at 11. Our longest dragon was 48 to their 13, but tiebreak 1 is queen length |

Source: the ladder replay, with **no bot logs**. Inferred points are marked **(inferred)**.

## Summary

1. **Rounds 187-189:** the queen ate her way into a lane one tile wide, with her own body at x=16 and kelp at x=18. Pearls at (17,4) and (17,5) kept her tail from moving, and her own body closed the lane.
2. **Round 190:** every blocked direction was kelp or her own body, so `certain_death` was true and `trapped_split` took the **maximum split: child 9, queen keeps 2**. The tiles next to her head became the **child's** body, near the child's head end, so the box stayed shut.
3. **Rounds 190-191:** the child #548 didn't move. It split, twice (`splitting::decide`), and a split leaves the head where it is.
4. **Round 191:** the queen had no legal step and died.

**A box made of her own body is not certain death.** A 2-segment split would very likely have saved her at length 9 (see [the right split](#the-right-split-confirmed-reasoning-inferred-outcome)).

## Round by round

"Room" is a flood fill using the bot's rule for when her own tail frees a tile (`pathfinding::can_enter`: segment k, counted from the head, frees at step t when length - k <= t - 1). Other dragons count as walls and the portal counts as a wall, as the queen does.

| Round (before) | Length | Head | Her choices (room) | Sent |
|---|---|---|---|---|
| 187 | 9 | (16,2) | N to (16,1): 44; E to (17,2): 44 (her rule wants 75) | **E,S** to (17,3), alongside her own body |
| 188 | 9 | (17,3) | E to (18,3): 2 (allies and a portal edge in the way); **S to the pearl at (17,4): 1** | **S**, eats, length 10 |
| 189 | 10 | (17,4) | only S, to the pearl at (17,5): 0 | S, eats, length 11 |
| **190** | 11 | (17,5) | N (17,4) her neck; E kelp; **S (17,6) her segment 9**; **W (16,5) her segment 7** | **split 9, keeps 2** |
| 191 | 2 | (17,5) | N her neck; E kelp; **S and W the child's body** | nothing: `no_valid_action` |

Her body before round 190, head first:

```text
(17,5) (17,4) (17,3) (17,2) (16,2) (16,3) (16,4) (16,5) (16,6) (17,6) (18,6)
  0      1      2      3      4      5      6      7      8      9     10
```

## Mistake 1: eating into the lane (rounds 187-189)

- **The lane:** column x=17, between her own body (x=16, which she had just walked up) and the kelp on the east side of (17,4) and (17,5). It is one tile wide and had two pearls in a row.
- **Each pearl stops her tail:** eating means the tail stays put that turn. After (17,4), her only step was onto (17,5), another pearl. After that, her own body closed every exit.
- **The room check doesn't see the second pearl:** it counts growth along the planned path only. Pearls she'll be forced to eat afterwards, here (17,5), aren't counted.
- **The area was crowded with our own small dragons.** Room was 44 or less everywhere around her in round 187, below her 75-tile rule. **(Inferred:)** a check passed in round 187 or 188 only through the rule that treats reaching her own trail as room, or the planner ran out of safe options and fell back. Which code chose the move is not known without logs.

## Mistake 2: the maximum split wrapped the child around her (round 190, confirmed)

- **Why the maximum:** `movement::certain_death` (`movement.cpp:105`) is false only if some direction's reason is empty or `"dragon"`. Here they were `"self"` (N, S, W) and `"kelp"` (E), so it returned true and `movement::trapped_split` returned `length - MIN_SIZE` = 9.
- **What the split did (replay `dragon_split` event):**
  - parent (queen): `(17,5) (17,4)`
  - child #548: `(18,6) (17,6) (16,6) (16,5) (16,4) (16,3) (16,2) (17,2) (17,3)`. Head (18,6), tail (17,3).
- **A split never moves the parent's head,** and the child is her rear segments reversed. So the tiles next to her head, (17,6) and (16,5), are the child's segments 1 and 3. They would free only after the child moved 8 and 6 times.
- **So the split freed nothing around her,** while the rule assumed she was sure to die anyway.

## Mistake 3: the child split instead of moving (rounds 190-191, confirmed)

| Round | #548 sent | Result |
|---|---|---|
| 190 (its first turn, later in the round) | split 2, child #554 = (17,3), (17,2) | parent keeps (18,6) ... (16,2). (17,6) and (16,5) are still taken |
| 191 | split 2, child #557 = (16,2), (16,3) | parent keeps (18,6) ... (16,4). Still taken. The queen is already dead |

- **Why it split:** the normal splitting rule (`splitting::decide`: length >= 4, split off 2) runs before the planners. Nothing tells a dragon that its body is boxing in our queen.
- **Her distress call didn't reach it:**
  - Round 190: she calls distress right after her split. The call lists allies next to her head, but the child didn't exist yet, and her own tiles are excluded.
  - Round 191: at length 2 she couldn't split, and the distress call only follows a split.

## The right split (confirmed reasoning, inferred outcome)

A split of **2** makes the child just `(18,6) (17,6)`, with head (18,6) and **tail (17,6), the tile directly south of her head**.
- **The child must move or die:** at length 2 it can't split. If it moves without eating, (17,6) frees during round 190. If it can't move, it dies.
- **The queen gets out:** in round 191 she steps S at length 9, and her tail starts freeing the lane.
- **Risk:** (18,5), next to the child's head, held a pearl. If the child goes there and eats, its tail stays on (17,6) for a turn.
- **Other risk:** this assumes a dead dragon's tiles free up. The replay doesn't show that.

The general rule: if a tile next to her head is her own segment *i* (not the neck), split *L - i*. The child's tail is then that tile, and it frees on the child's first move. Pick the *i* closest to her tail (the smallest split), with both parts at least 2. Here: *i* = 9 gives 11 - 9 = 2; *i* = 7 would give 4.

## Fix options (none implemented)

| # | Change | Behaviour and edge cases |
|---|---|---|
| 1 | **A box made of her own body: split so the blocking tile becomes the child's tail.** In `trapped_split`, if some non-neck neighbour of her head is her own segment *i*, return *L - i* (largest such *i* with both parts at least 2), not the maximum | Keeps most of her length and opens a tile when the child first moves. The maximum split stays for boxes made only of kelp, enemies or portals (but see the portal fix in the [1072691 report](2026-10-05-queen-self-trap-portal-1072691.md)). If the child eats on its first move, the tile frees a turn later |
| 2 | **A dragon whose body touches our queen's head moves, it doesn't split.** Skip `splitting::decide` (and early pocket splits) when one of its body tiles is next to the queen's head and it has a legal step | Gives her a way out the turn after any split. Needs her current position: from her sonar word, or simply a queen head seen next to it this turn |
| 3 | **Distress after the split:** the turn after a trapped split, she sends distress again (or keeps sending while boxed), so the new child next to her is told to free the tile | Also covers a queen too short to split. Costs one sonar word that turn instead of her position update |
| 4 | **Room check counts forced pearl eats:** when the end of a path leaves her one way forward onto a pearl, count that growth too (queen only, or her room checks for tiles bordered by her own body) | Would have rejected S at round 188 and probably the E,S at round 187. A bit more cautious about pearl lanes |

Recommended: **1 and 2 together.** Fix 1 is small (one function), and fix 2 makes sure the freed tile appears on time. This also fits the escape split in the [1074028 report](2026-10-05-queen-enemy-box-1074028.md#proposal-escape-split): both are about choosing the split size by what it frees around her head, not just by how much length it saves.

## Reproduce

```bash
python3 -c "import sys; sys.path.insert(0,'.claude/skills/ladder-pull'); import pull; pull.get_game('<dir>','1100647')"
python3 -m tools.replayview show <dir>/1100647.raw.replay --round 186 --to 191 --dragon 1 --radius 4
python3 -m tools.replayview deaths <dir>/1100647.raw.replay --team 16871 --before 3   # the #1 entry, round 191
```

The `dragon_split` and `dragon_action` events for #1 and #548 in rounds 190-191 come from `tools.replayview.decode` (`Round.events`).
