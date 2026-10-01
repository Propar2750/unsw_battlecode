# Splitting strategy (botv5)

Date: 2026-10-01
Status: strategy only, not implemented.

## What the user said (verbatim)

> If I can figure out that my length is even though below the split in length but my offspring snake then go out and let a pearl in this round then I can split this fact of knowing whether my snake then let my child snake then let a pearl could be through vision, vision pearls and also probable pearls from memory. Create a strategy file and add this and that. So, the overall idea regarding splitting is that, we will split unconditionally till round 50, this is a hyperparameter. So, as soon as our snake's length is 4, we will split till round 50. After that, till round 350, we will only split when our snake's length is equal to or greater than 7. But even before that, between 4 and 7, if it is ever that our tail is near about to spawn pearl, then we will split. About to spawn pearl or already spawned pearl. Queen snake obviously will not split.

## The rule

Checked once per turn, before choosing a move. `L` is our length this turn (`ct.get_length()`), and `now` is the round number.

| # | Condition | Split? |
|---|---|---|
| 0 | We are the queen (`ct.get_id()` is 0 or 1) | **Never** |
| 1 | `now < SPLIT_FREE_UNTIL_ROUND` (50) and `L >= SPLIT_MIN_LEN_EARLY` (4) | Yes, unconditionally |
| 2 | `now < SPLIT_UNTIL_ROUND` (350) and `L >= SPLIT_MIN_LEN` (7) | Yes |
| 3 | `now < SPLIT_UNTIL_ROUND` (350), `SPLIT_MIN_LEN_EARLY <= L < SPLIT_MIN_LEN`, and there is a **tail pearl** (below) | Yes |
| – | Anything else, including every round from 350 on | No |

Rules are checked in this order, and the first match wins. Every split also has to pass `ct.can_split(k)`. An illegal split kills the parent with "no valid action", so an illegal split is never sent.

### Tail pearl (rule 3)

The idea: the child's head is our old tail, and it takes its first turn later in this same round. If a pearl is sitting near our tail, or is about to spawn there, the child can eat it straight away. That makes the split worthwhile even though we are shorter than 7.

A tile `T` counts as a tail pearl when both of these hold:

- **Near the tail:** `T` is within `TAIL_PEARL_MAX_DIST` steps of our tail. Steps follow `m.nbr`, so they go through portals and are blocked by kelp. `T` must not be one of our own body tiles or a tile another dragon occupies now.
- **A pearl there, or one coming soon.** Any one of these sources counts:
  1. **Pearl in view:** `m.pearl[T]` is set and `T` was seen this turn.
  2. **About to spawn, from vision:** `T` is in view, and its countdown is between 1 and `TAIL_PEARL_MAX_COUNTDOWN` (`0 < m.next_spawn[T] - now <= TAIL_PEARL_MAX_COUNTDOWN`).
  3. **Pearl from memory:** `T` is out of view and `m.probable_pearl(T, now)` is true. That means a pearl was seen there, or a spawn attempt has happened since we last looked.
  4. **About to spawn, from memory:** `T` is out of view, and its remembered countdown says it spawns within `TAIL_PEARL_MAX_COUNTDOWN` rounds. Only use this if the countdown was seen after the tile's last spawn attempt; after an attempt the countdown is redrawn at random, so the remembered value is no longer known.

Memory matters here because the tail is often outside the 7x7 window. A straight dragon of length 6 has its tail 5 tiles from its head, and vision only reaches 3.

## Hyperparameters

| Name | Default | Meaning |
|---|---|---|
| `SPLIT_FREE_UNTIL_ROUND` | 50 | Before this round, split as soon as `L >= SPLIT_MIN_LEN_EARLY` |
| `SPLIT_MIN_LEN_EARLY` | 4 | Smallest length that splits (4 is also the smallest legal: 2 + 2) |
| `SPLIT_UNTIL_ROUND` | 350 | No splits from this round on |
| `SPLIT_MIN_LEN` | 7 | Length that splits without a tail pearl (rounds 50–349) |
| `TAIL_PEARL_MAX_DIST` | 1 (proposed) | How far from our tail `T` may be, in steps |
| `TAIL_PEARL_MAX_COUNTDOWN` | 2 (proposed) | How soon a pearl must be due to count as "about to spawn" |

## Edge cases

- **Queen:** dragons 0 and 1 are the two queens (one per team), so our queen is whichever of them is ours. A dead queen counts as length 0 and loses the game's first tiebreak, so the queen never gives away length. Children always get new ids of 2 or higher, so they are never queens.
- **Lengths 5–6 before round 50:** rule 1 also covers dragons that grew past 4 in one turn (for example, by eating during a sprint).
- **Length 2–3:** never splits. The child and the parent both need at least 2 segments, so 4 is the minimum.
- **64-dragon cap:** `ct.can_split` returns false when the team already has 64 dragons. Rule 1 then sends no split and we just move as normal.
- **The parent doesn't move on the turn it splits.** Splitting is the whole action for that turn, so the parent can't eat the tail pearl before the child does.
- **Who reaches the pearl first:** the child moves after every dragon that already exists, enemies included. An enemy, or a teammate with a lower id, can eat the pearl or block the tile first. A length-2 child is also the easiest dragon to kill, so an enemy head near `T` is a risk. Whether rule 3 should skip that case is an open question.
- **About-to-spawn timing:** a spawn only succeeds if the tile is empty at the start of the round. If the child is standing on `T` at that moment, the pearl doesn't spawn and the countdown resets. The child also can't wait, because it has to move every turn. So the child's own pearl logic has to circle near `T` and step onto it after the pearl appears. For a length-2 child that usually takes a round or two.
- **The child has no memory of why it was born.** It is a brand-new process with an empty map. It only goes for `T` if its own pearl logic sees the pearl (or the countdown) in its 7x7 view and chooses it. `T` is next to its head, so it is always in view. This strategy therefore depends on the pearl logic, which doesn't exist yet in botv5, valuing pearls that are about to spawn.
- **Kelp and portals around the tail:** distances follow `m.nbr`. A tile behind kelp doesn't count. A tile through a portal counts only if we know where that portal comes out (`nbr >= 0`).
- **Unknown tail tile:** if `body.tail()` is -1 (a fresh process, or a gap in the tracked body), rule 3 can't be checked and gives no split. Rules 1 and 2 don't need the tail.
- **Rounds 350 and later:** no splits at all, not even for a tail pearl (as written: "till round 350").

## Open questions

1. **Split size `k`** (segments given to the child): not specified yet. A proposal:
   - Rule 1: `k = 2` at L = 4. Above that, half the body, rounded down.
   - Rule 2: half, rounded down.
   - Rule 3: `k = 2`. The child only needs to reach a pearl next to it, and the parent keeps more length.
2. **Does rule 3 apply after round 350, or before round 50?** It is moot before round 50, because rule 1 already splits at 4. As written, it stops at 350 like rule 2.
3. **Should rule 3 skip a tail pearl that an enemy head is within reach of?**
4. **Defaults** for `TAIL_PEARL_MAX_DIST` and `TAIL_PEARL_MAX_COUNTDOWN`.
