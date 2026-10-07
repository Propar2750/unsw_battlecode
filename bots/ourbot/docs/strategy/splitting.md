# Splitting strategy (botv5)

Date: 2026-10-01 (updated the same day with handwritten page 2 of 3, then the six follow-ups below)
Status: implemented in `splitting.py` (decide) and used by `normal_turn.py`; spec [../specs/2026-10-02-splitting.md](../specs/2026-10-02-splitting.md).

**Superseded in part (2026-10-03, botv8):** split rule v2, spec [../specs/2026-10-03-split-rule-v2.md](../specs/2026-10-03-split-rule-v2.md). Split at length >= 4 until round 350, the >= 7 rule and the tail-pearl race are removed, rule E stays, and the queen's strategic split stops at round 75. The rules below are the botv5-botv7 history. **2026-10-07:** `SPLIT_UNTIL_ROUND` is 400 (was 350). The user's words: "tune the hyperparameter for unconditional split to be 400." **Then 360 (v34, 2026-10-07)**, after v33 (400) lost its round-limit games against the top 12. The user's words: "Try the next submission with split till round = 360 (take into account tht challenges have a 1 hour waiting period)" **Then 325 (v35, 2026-10-07)**, after the 350/360/400 ladder analysis (`ladder_replays/_analysis/split-until/report.md`) put the optimum at or below 350. The user's words: "Push and test 325 next" **Then back to 350 (2026-10-07)**: the 325/350/360/400 ladder runs were flat over 325-360 and worse at 400, and 350 had the best point estimate. The user's words: "Set it as 350 but dont push"

## What the user said (verbatim)

> If I can figure out that my length is even though below the split in length but my offspring snake then go out and let a pearl in this round then I can split this fact of knowing whether my snake then let my child snake then let a pearl could be through vision, vision pearls and also probable pearls from memory. Create a strategy file and add this and that. So, the overall idea regarding splitting is that, we will split unconditionally till round 50, this is a hyperparameter. So, as soon as our snake's length is 4, we will split till round 50. After that, till round 350, we will only split when our snake's length is equal to or greater than 7. But even before that, between 4 and 7, if it is ever that our tail is near about to spawn pearl, then we will split. About to spawn pearl or already spawned pearl. Queen snake obviously will not split.

Handwritten note, page 2 of 3 (image: [notes/splitting-page2.jpg](notes/splitting-page2.jpg)), transcribed as written:

> The Pearls that you have seen in this or the PAST_FEW_ROUNDS. or that will Spawn soon. Basically we want to apply nearest_pearl finding for tail.
>
> by default it will split a smaller 2 length snake and remain the big snake.
>
> If our tail can reach a pearl faster than our head accounting for the fact that our head can sprint without losing length. And also accounting for the fact our tail if length ≥5 it can also sprint. The limit till where we search is same as find_nearest_pearl but ig lower max 3 tiles.

Follow-up after page 2 (verbatim):

> Our tail has a default length of two, but it will not always be two. For any case that the tail sprint proves to be more useful, or required, not more useful, required, then we will have a tail of longer length.
> PAST_FEW_ROUNDS = 3 , The pearl should have spawned before the snake reaches it. By the time. Yeah, by the time the snake reaches it. Then we do not need the spawn soon hyperparameter, We want that we will reach the pearl the moment it spawns.

Second follow-up (verbatim):

> Yeah, we are aware about the conflict, it is alright, we are designing this in general so that later we can update and it would still function and we are not looking for the enemy reaching the pearl first for right now. That is something that we are deferring for later. And, yeah, currently, after its implementation, we do not expect that our snake would anytime be using the tail sprint thing, but we want it to be designed well, if we change the hyper parameter to be greater than equal to 9, then it should work well.

Third follow-up (verbatim), answering whether unseen spawns count:

> yes count probable pearls from memory too

Fourth follow-up (verbatim), after the probable-pearl check on botv4:

> yes move it to lab/probcheck and also in the splitting.md strategy include that we need to check if we should keep probable pearls that will spawn as a part of the splitting decision and note the number of around 60% that it will actually be there on that turn

Fifth follow-up (verbatim), on eating before splitting:

> Also, the priority for splitting is that, if a snake, let's say the snake was greater than length 4, if it can eat 2 pearls, and the tail would, if we split, the tail would only eat 0 pearls, then we should first eat tand, those 2 pearls, and not split in that turn, and split after that basically. and if the head can eat three pearls and the tail will eat one pearl . then we will not split in that turn.
>   Basically, if the difference is greater than one,we dont split.  if the head is only eating one pearl and the tail is eating zero pearls, then we will split.

Sixth follow-up (verbatim), confirming rule E's horizon:

> yes, just this turn

## The rule

Checked once per turn, before choosing a move. `L` is our length this turn (`ct.get_length()`), and `now` is the round number.

| # | Condition | Split? |
|---|---|---|
| 0 | We are the queen (`ct.get_id()` is 0 or 1) | **Never** (only exception: the queen's trapped fallback, see [queen.md](queen.md)) |
| E | **Eat first:** `H - T > EAT_FIRST_MARGIN` (1), see below | **Not this turn**; eat, and the rules are checked again next turn |
| 1 | `now < SPLIT_FREE_UNTIL_ROUND` (125) and `L >= SPLIT_MIN_LEN_EARLY` (4) | Yes, unconditionally |
| 2 | `now < SPLIT_UNTIL_ROUND` (350) and `L >= SPLIT_MIN_LEN` (7) | Yes |
| 3 | `now < SPLIT_UNTIL_ROUND` (350), `SPLIT_MIN_LEN_EARLY <= L < SPLIT_MIN_LEN`, and the **tail wins a pearl** (below) | Yes |
| – | Anything else, including every round from 350 on | No |

Rules are checked in this order, and the first match wins. Every split also has to pass `ct.can_split(k)`. An illegal split kills the parent with "no valid action", so an illegal split is never sent.

### Eat first (rule E)

Before any split, compare what the head would eat against what the tail would eat. Both counts cover **this turn only** (confirmed):
- `H` is the number of pearls our head can eat **this turn** if we move instead of splitting. It counts the best path within our free sprint steps, `ceil(L/4)`, so the head sprints without losing length.
- `T` is the number of pearls the child would eat on its first turn, later this round, if we split now. It counts the best path from our tail within the child's free steps, `ceil(k/4)`, using the tail pearl candidates from rule 3. `T = 0` if no candidate is reachable this turn.

If `H - T > EAT_FIRST_MARGIN` (1), we don't split this turn. We move and eat those pearls, then all the rules are checked again next turn. Otherwise the split rules below decide as usual.

| Head eats `H` | Tail eats `T` | `H - T` | This turn |
|---|---|---|---|
| 2 | 0 | 2 | Eat, don't split |
| 3 | 1 | 2 | Eat, don't split |
| 1 | 0 | 1 | Split (if a rule says so) |
| 2 | 1 | 1 | Split (if a rule says so) |
| 0 | 0 | 0 | Split (if a rule says so) |

Rule E sits above rules 1–3, so it also delays rule 1's "unconditional" early split. That split comes one turn later, after the eating, by which point we are even longer.

### Split size

By default, `k = SPLIT_CHILD_LEN` (2) segments go to the child, and we stay the big dragon with `L - k`.

A longer child is used only when a sprint is **required**, never just because it would help. A child of length `k` gets `ceil(k/4)` free steps per turn, so lengths 2–4 get 1 step and lengths 5–8 get 2. If the length-2 child can't win the race in rule 3 (below) but a longer child could, we use the smallest `k` that wins. That is `k = 5`, the first length with 2 free steps. The parent must still keep at least 2 segments, so this needs `L >= 7`.

**Designed in general on purpose.** With the default hyperparameters, a longer child never happens. Rule 3 only applies when `L` is 4–6, so the child can be at most `L - 2 <= 4` long and always has 1 free step. This is expected, and the user is fine with it.

The implementation must not depend on those defaults:
- Try child lengths from `SPLIT_CHILD_LEN` up to `L - 2`, and take the smallest that wins the race.
- Get free steps from `ceil(k/4)`.
- Read the length band from `SPLIT_MIN_LEN_EARLY` and `SPLIT_MIN_LEN`.

No constant like 4, 5 or 7 should be hard-coded. Then raising `SPLIT_MIN_LEN` to 9 or more just works. For example, at `SPLIT_MIN_LEN = 9`, rule 3 covers `L` 4–8, and a dragon of length 7–8 can give a 5-long child 2 free steps per turn.

### Tail wins a pearl (rule 3)

The idea: the child's head is our old tail, and it takes its first turn later in this same round. If the tail is closer to a pearl than our head is, a small child should go for that pearl while we keep the length.

**Timing.** Let `t` be the number of turns a dragon needs to walk to `T`, counting its free sprint steps. A dragon of length `n` covers `ceil(n/4)` steps per turn, so `t = ceil(d / ceil(n/4))` for walking distance `d`.
- The child's first turn is this round, so it reaches `T` in round `now + t_child - 1`.
- Our head, if we moved instead of splitting, would reach `T` in round `now + t_head - 1`.

**1. Candidate pearls.** A tile `T` is a candidate if any one of these holds:
- **Seen recently:** a pearl was seen on `T` within the last `PAST_FEW_ROUNDS` (3) rounds (`m.pearl[T]` and `now - m.last_seen[T] <= PAST_FEW_ROUNDS`). This covers pearls in view and pearls remembered from memory; memory matters because the tail is often outside the 7x7 window.
- **Spawned by the time we arrive:** `T`'s countdown says it spawns no later than the child's arrival round: `0 < m.next_spawn[T] <= now + t_child - 1`. A tile shows countdown `c` in round `r` and spawns at the start of round `r + c`, which is what `m.next_spawn` stores. The aim is to arrive the moment it spawns, so the best case is equality. A remembered countdown is only trusted while it is still in the future; after a spawn attempt the countdown is redrawn at random.

- **Probable pearl from memory:** a spawn attempt on `T` happened while it was out of view, and we haven't seen `T` since: `0 < m.next_spawn[T] <= now` and `m.last_seen[T] < m.next_spawn[T]`. Measured on botv4: a pearl is actually there in that round only about **60%** of the time (see the Probable pearl check below). This is the unseen-spawn half of `m.probable_pearl(T, now)`. Don't call `m.probable_pearl` directly: it also returns true for a pearl seen any number of rounds ago, which would bypass the `PAST_FEW_ROUNDS` limit on seen pearls.

There is no "spawn soon" window any more: the child's own arrival time is the limit.

**2. Nearest pearl from the tail.** Run the same nearest-pearl search we'll use for the head, but start it from the tail, `body.tail()`. Steps follow `m.nbr`, so they go through portals and are blocked by kelp. The search stops at `TAIL_PEARL_RADIUS` steps, with a maximum of 3 (the head's search goes further). This gives `d_tail`, the walking distance from the tail to the nearest candidate.

**3. Race.** Split if the child eats `T` strictly earlier than our head could:
- The child eats in round `now + t_child - 1`, since `T` is a candidate only if it has spawned by then.
- The head eats in round `max(now + t_head - 1, m.next_spawn[T])`, since it may have to wait for the spawn.

A tie goes to the head, and we don't split.

## Hyperparameters

| Name | Default | Meaning |
|---|---|---|
| `SPLIT_FREE_UNTIL_ROUND` | 125 (was 50, issue #18) | Before this round, split as soon as `L >= SPLIT_MIN_LEN_EARLY` |
| `SPLIT_MIN_LEN_EARLY` | 4 | Smallest length that splits (4 is also the smallest legal: 2 + 2) |
| `SPLIT_UNTIL_ROUND` | 350 | No splits from this round on |
| `SPLIT_MIN_LEN` | 7 | Length that splits without a tail pearl (rounds 125–349) |
| `EAT_FIRST_MARGIN` | 1 | Don't split this turn if the head would eat more than this many pearls more than the tail |
| `SPLIT_CHILD_LEN` | 2 | Default segments for the child; longer (smallest length that wins, 5) only when a sprint is required |
| `PAST_FEW_ROUNDS` | 3 | How old a pearl sighting can be and still count |
| `TAIL_PEARL_RADIUS` | 3 (max) | Search depth from the tail, in walking steps; lower than the head's search radius |

For reference, botv4's head search (`find_nearest_pearl`) used `PEARL_RADIUS = 5`. botv5 has no pearl search yet.

## Edge cases

- **Queen:** dragons 0 and 1 are the two queens (one per team), so our queen is whichever of them is ours. A dead queen counts as length 0 and loses the game's first tiebreak, so the queen never gives away length. Children always get new ids of 2 or higher, so they are never queens.
- **Lengths 5–6 before round 125:** rule 1 still splits off 2, so we keep 3–4 and may split again the next time we reach 4.
- **Length 2–3:** never splits. The child and the parent both need at least 2 segments, so 4 is the minimum.
- **64-dragon cap:** `ct.can_split` returns false when the team already has 64 dragons. Then no split is sent and we just move as normal.
- **The parent doesn't move on the turn it splits.** Splitting is the whole action for that turn, so the parent can't eat the pearl before the child does. The head's turn count in the comparison describes what would happen if we moved instead.
- **No pearl near the tail:** no candidate within `TAIL_PEARL_RADIUS` means rule 3 doesn't split.
- **Head can't reach `T`:** if `T` is beyond the head's search radius or unreachable, the tail wins whenever it can reach `T` itself.
- **The child moves after everyone else.** It moves after every dragon that already exists, enemies included. An enemy, or a teammate with a lower id, can take the pearl or block the tile first. A length-2 child is also the easiest dragon to kill. Handling enemies that can reach the pearl first is **deferred** (see Deferred).
- **Spawn timing:** a spawn only succeeds if the tile is empty at the start of the round. If the child arrives on `T` before its spawn round, it would stand there when the round starts and block the spawn, and the countdown resets. That's why a candidate must spawn no later than the child's arrival. Arriving in the spawn round itself is fine: the pearl appears at the start of the round, before any dragon moves.
- **A probable pearl may not be there.** The spawn attempt fails if a dragon or a pearl was on the tile at that moment, and someone may have eaten the pearl since. Like a stale sighting, we accept the risk for now. It fails often, about 40% of the time; see the Probable pearl check.
- **Pearl seen up to 3 rounds ago may be gone:** another dragon may have eaten it since. We accept that risk; if the child gets there and finds nothing, its own pearl search simply moves on.
- **The child has no memory of why it was born.** It is a brand-new process with an empty map. It only goes for `T` if its own pearl search sees the pearl (or the countdown) in its 7x7 view and chooses it. `T` is within 3 steps of its head, so it is in view unless it lies through a portal. This depends on the head pearl search, which botv5 doesn't have yet, counting tiles that spawn by the time it arrives.
- **Unknown tail tile:** if `body.tail()` is -1 (a fresh process, or a gap in the tracked body), rule 3 can't be checked and gives no split. Rules 1 and 2 don't need the tail.
- **Rounds 350 and later:** no splits at all, not even for a tail pearl (as written: "till round 350").

## Open questions

1. **Should probable pearls stay in the split decision?** This means pearls we predict will spawn, or have spawned, on a tile out of view. Measured on botv4, such a pearl is there in that round only about 60% of the time, so a split made for it often wastes the child's length. This needs testing once rule 3 is implemented: compare splitting with and without the "probable pearl from memory" source, and check how often the child really eats `T`.
2. **Pages 1 and 3** of the handwritten notes aren't added yet.

## Probable pearl check (botv4, 2026-10-01)

Tool and full results: `lab/probcheck/` (local only, since `lab/` is gitignored). See its README for how to re-run it.

- **Setup:** botv4 against itself, one game per map on the 14 maps in `maps/`, unswbc 1.2.2. Every time a dragon's spawn round came due on a tile it hadn't seen since reading the countdown, the dragon logged it. The log was then checked against the replay.
- **Timing is exact:** 0 of 273,762 predictions named the wrong round.
- **Is a pearl there in that round?** About 60% overall; a single figure, but it depends on the map:
  - 66% per unique (tile, round), and 72% per dragon prediction, leaving out the `help` game. That one game produced 70% of all predictions, ran 500 rounds, and ended at lengths 167 to 154.
  - Including `help`: 51% unique and 53% per prediction.
  - By map: from 54% (`dilemma`) to 89% (`big_empty`). The crowded, long `help` game gave 45%.
- **Every miss had the same cause:** a dragon was standing on the tile when the round started, so the spawn failed and the countdown reset.
- **Not measured yet:** whether the pearl is still there when the child arrives, and whether the child eats it. That needs rule 3 in botv5.


## Deferred

- **Enemy reaching the pearl first.** Rule 3 doesn't check whether an enemy head can reach `T` before the child. This will be added later.
