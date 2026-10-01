# Splitting strategy (botv5)

Date: 2026-10-01 (updated the same day with handwritten page 2 of 3)
Status: strategy only, not implemented.

## What the user said (verbatim)

> If I can figure out that my length is even though below the split in length but my offspring snake then go out and let a pearl in this round then I can split this fact of knowing whether my snake then let my child snake then let a pearl could be through vision, vision pearls and also probable pearls from memory. Create a strategy file and add this and that. So, the overall idea regarding splitting is that, we will split unconditionally till round 50, this is a hyperparameter. So, as soon as our snake's length is 4, we will split till round 50. After that, till round 350, we will only split when our snake's length is equal to or greater than 7. But even before that, between 4 and 7, if it is ever that our tail is near about to spawn pearl, then we will split. About to spawn pearl or already spawned pearl. Queen snake obviously will not split.

Handwritten note, page 2 of 3 (image: [notes/splitting-page2.jpg](notes/splitting-page2.jpg)), transcribed as written:

> The Pearls that you have seen in this or the PAST_FEW_ROUNDS. or that will Spawn soon. Basically we want to apply nearest_pearl finding for tail.
>
> by default it will split a smaller 2 length snake and remain the big snake.
>
> If our tail can reach a pearl faster than our head accounting for the fact that our head can sprint without losing length. And also accounting for the fact our tail if length ≥5 it can also sprint. The limit till where we search is same as find_nearest_pearl but ig lower max 3 tiles.

## The rule

Checked once per turn, before choosing a move. `L` is our length this turn (`ct.get_length()`), and `now` is the round number.

| # | Condition | Split? |
|---|---|---|
| 0 | We are the queen (`ct.get_id()` is 0 or 1) | **Never** |
| 1 | `now < SPLIT_FREE_UNTIL_ROUND` (50) and `L >= SPLIT_MIN_LEN_EARLY` (4) | Yes, unconditionally |
| 2 | `now < SPLIT_UNTIL_ROUND` (350) and `L >= SPLIT_MIN_LEN` (7) | Yes |
| 3 | `now < SPLIT_UNTIL_ROUND` (350), `SPLIT_MIN_LEN_EARLY <= L < SPLIT_MIN_LEN`, and the **tail wins a pearl** (below) | Yes |
| – | Anything else, including every round from 350 on | No |

Rules are checked in this order, and the first match wins. Every split also has to pass `ct.can_split(k)`. An illegal split kills the parent with "no valid action", so an illegal split is never sent.

### Split size

By default, `k = SPLIT_CHILD_LEN` (2) segments go to the child, and we stay the big dragon with `L - 2`. This applies to all three rules.

### Tail wins a pearl (rule 3)

The idea: the child's head is our old tail, and it takes its first turn later in this same round. If the tail is closer to a pearl than our head is, a small child should go for that pearl while we keep the length.

**1. Candidate pearls.** A tile `T` is a candidate if any one of these holds:
- **Seen recently:** a pearl was seen on `T` this round or within the last `PAST_FEW_ROUNDS` rounds (`m.pearl[T]` and `now - m.last_seen[T] <= PAST_FEW_ROUNDS`). This covers pearls in view and pearls remembered from memory; memory matters because the tail is often outside the 7x7 window.
- **Spawning soon:** `T`'s countdown says it spawns within `SPAWN_SOON` rounds (`0 < m.next_spawn[T] - now <= SPAWN_SOON`). This works from vision or memory. A remembered countdown is only trusted while it is still in the future; after a spawn attempt the countdown is redrawn at random.

**2. Nearest pearl from the tail.** Run the same nearest-pearl search we'll use for the head, but start it from the tail, `body.tail()`. Steps follow `m.nbr`, so they go through portals and are blocked by kelp. The search stops at `TAIL_PEARL_RADIUS` steps, with a maximum of 3 (the head's search goes further). This gives `d_tail`, the walking distance from the tail to the nearest candidate.

**3. Compare turns, counting free sprint steps.** Since unswbc 1.2.3, a dragon of length `n` gets `ceil(n/4)` free steps per turn.
- The head (length `L`) takes `ceil(d_head / ceil(L/4))` turns to reach `T`. `d_head` is the walking distance from our head to `T`.
- The child (length `k`) takes `ceil(d_tail / ceil(k/4))` turns. With the default `k = 2` that is 1 free step per turn, so the turns equal `d_tail`. A child of length ≥ 5 gets 2 free steps per turn, which is the "tail if length ≥ 5 can also sprint" case. It applies only if the split size is raised.

Split if the child's turn count is **strictly less** than the head's for the tail's nearest candidate. If the head is at least as fast, we keep going for the pearl with the head instead.

## Hyperparameters

| Name | Default | Meaning |
|---|---|---|
| `SPLIT_FREE_UNTIL_ROUND` | 50 | Before this round, split as soon as `L >= SPLIT_MIN_LEN_EARLY` |
| `SPLIT_MIN_LEN_EARLY` | 4 | Smallest length that splits (4 is also the smallest legal: 2 + 2) |
| `SPLIT_UNTIL_ROUND` | 350 | No splits from this round on |
| `SPLIT_MIN_LEN` | 7 | Length that splits without a tail pearl (rounds 50–349) |
| `SPLIT_CHILD_LEN` | 2 | Segments the child gets; the parent stays the big dragon |
| `PAST_FEW_ROUNDS` | (to choose) | How old a pearl sighting can be and still count |
| `SPAWN_SOON` | (to choose) | How many rounds ahead a countdown counts as "will spawn soon" |
| `TAIL_PEARL_RADIUS` | 3 (max) | Search depth from the tail, in walking steps; lower than the head's search radius |

For reference, botv4's head search (`find_nearest_pearl`) used `PEARL_RADIUS = 5`. botv5 has no pearl search yet.

## Edge cases

- **Queen:** dragons 0 and 1 are the two queens (one per team), so our queen is whichever of them is ours. A dead queen counts as length 0 and loses the game's first tiebreak, so the queen never gives away length. Children always get new ids of 2 or higher, so they are never queens.
- **Lengths 5–6 before round 50:** rule 1 still splits off 2, so we keep 3–4 and may split again the next time we reach 4.
- **Length 2–3:** never splits. The child and the parent both need at least 2 segments, so 4 is the minimum.
- **64-dragon cap:** `ct.can_split` returns false when the team already has 64 dragons. Then no split is sent and we just move as normal.
- **The parent doesn't move on the turn it splits.** Splitting is the whole action for that turn, so the parent can't eat the pearl before the child does. The head's turn count in the comparison describes what would happen if we moved instead.
- **No pearl near the tail:** no candidate within `TAIL_PEARL_RADIUS` means rule 3 doesn't split.
- **Head can't reach `T`:** if `T` is beyond the head's search radius or unreachable, the tail wins whenever it can reach `T` itself.
- **The child moves after everyone else.** It moves after every dragon that already exists, enemies included. An enemy, or a teammate with a lower id, can take the pearl or block the tile first. A length-2 child is also the easiest dragon to kill (see open question 3).
- **Spawning-soon timing:** a spawn only succeeds if the tile is empty at the start of the round. If the child is standing on `T` at that moment, the pearl doesn't spawn and the countdown resets. The child can't wait, because it has to move every turn. So it has to circle near `T` and step onto it after the pearl appears.
- **The child has no memory of why it was born.** It is a brand-new process with an empty map. It only goes for `T` if its own pearl search sees the pearl (or the countdown) in its 7x7 view and chooses it. `T` is within 3 steps of its head, so it is in view unless it lies through a portal. This depends on the head pearl search, which botv5 doesn't have yet, counting "spawning soon" tiles.
- **Unknown tail tile:** if `body.tail()` is -1 (a fresh process, or a gap in the tracked body), rule 3 can't be checked and gives no split. Rules 1 and 2 don't need the tail.
- **Rounds 350 and later:** no splits at all, not even for a tail pearl (as written: "till round 350").

## Open questions

1. **Values for `PAST_FEW_ROUNDS` and `SPAWN_SOON`.**
2. **Unseen spawn tiles:** should a tile whose spawn attempt happened while we weren't looking (`m.probable_pearl`) count as a candidate too? The note only names pearls seen in the past few rounds and pearls about to spawn.
3. **Enemy nearby:** should rule 3 skip a pearl that an enemy head can reach first?
4. **Pages 1 and 3** of the handwritten notes aren't added yet.
