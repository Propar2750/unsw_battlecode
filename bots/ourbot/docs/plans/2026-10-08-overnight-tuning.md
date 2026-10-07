# Overnight tuning plan (2026-10-08)

User (verbatim):

> 2. increase merge rounds to 125 and check how it holds up on the match where the game goes longer than 375 rounds since that is where games would change . then run the ladder check after push and test then think if this value makes sense or if you would like another test. would 2-3 hours since it takes time for leaderboard to free up
> 3. didnt we implement splitting check to make that number less ?
> 4. Yes check that locally and then after 2. also push and test. but i think a lot of insight would be getting from local testing only . /
> 1. test around 3 splitting strategies locally first before pushing 1. is just increasing queen split round to 250(i) and (ii) adding that the queen will only split after its length > 6and splits 2 length and splits till round 350 . in initial 25 rounds it splits at 4 as well. I think this would be the best. so test (ii) first.
>
> So in total maximum 5-6 uploads and a lot of local tests, you got 8 hours utilize it to the maximum
> For the uploading tests i recommed 2-3 for merge rounds,1-2 for room tiles related changes and  queen splitting (ii) and (i) if it seems worth it .
> Aside from this analysis on why split_check()is not working and how can we improve 3 . make a dedicated subagent research in depth on this

The numbers refer to the four knobs from the earlier answer: 1 = `QUEEN_SPLIT_UNTIL_ROUND`, 2 = `MERGE_ROUNDS`,
3 = `SPLIT_MIN_LEN` / `SPLIT_CHILD_LEN` (and the split check, `safety::split_trapped`), 4 = the room check
(`ROOM_TILES`, `QUEEN_ROOM_TILES`, `ROOM_LENGTH_MARGIN`).

## Budget

- 8 hours from 2026-10-07 21:00Z. At most 5-6 uploads. The ladder allows 60 ranked games an hour, so each upload's
  12-series test takes the whole hour.
- Uploads: 2-3 for `MERGE_ROUNDS`, 1-2 for the room check, 1 for queen split (ii), and 1 for queen split (i) only if
  the local test says it's worth it.
- Local tests run one at a time, at most 3 games at once (RAM limit).
- Every upload stacks on the one before. A rejected change is reverted on main before the next upload, so each
  upload differs from the previous one in one change.

## 2. `MERGE_ROUNDS` 75 → 125

`merge::merging(now)` is `now >= 500 - MERGE_ROUNDS`, so the endgame starts at r375 instead of r425.

Behaviour in the endgame (unchanged, only earlier):
- A normal dragon that hears a longer ally's STATUS within its 7x7 view kills itself (`merge-suicide`, first in
  `normal_turn::execute_turn` after a distress order), so its body becomes pearls next to the longer ally.
- Otherwise, when not on a pocket route, it walks toward the longest ally heard in the last 7 rounds
  (`merge-walk`, before the split, route, pearl and explore steps).
- Normal dragons send only STATUS. Enemy reports, pearl claims and queen relays stop for 125 rounds instead of 75.
  The queen still sends QUEEN_POS (or DISTRESS).

Edge cases:
- The queen sends no STATUS, so she is never a merge target. Merges still feed the longest non-queen dragon, which
  is tiebreak 2, not tiebreak 1. This plan does not change that.
- `SPLIT_UNTIL_ROUND` is 350, so no split happens inside the endgame at either value.
- Merge suicides lower our dragon count earlier. A team down to one or two dragons can now lose by elimination over a
  longer window (as in 1053589).

Measure: games that reach r375, split by end reason and by which r500 tiebreak decided them, on the same opponents
as v40. Locally: self-play `MERGE_ROUNDS` 125 against 75 on the ladder maps.

## 1. Queen split strategies

Today the queen runs the normal split rule (`splitting::decide`: L >= `SPLIT_MIN_LEN` 4, child of length
`SPLIT_CHILD_LEN` 2) only while `now < QUEEN_SPLIT_UNTIL_ROUND` (75).

- **(ii), tested first:** before r25 the queen splits at L >= 4, as today. From r25 to r349 she splits only at
  L >= 7 (length > 6), with a child of length 2, so she drops to 5. From r350 she doesn't split.
- **(i):** today's rule (L >= 4) until r250.

Both are gates in `queen_turn::_chain` before `splitting::decide`. The eat-first check, the 64-dragon reserve
(`actions::may_split`), `split_trapped` and `_split_safe` still apply after the gate.

## 4. Room check

Measure first. In local DEBUG games, tag every no-legal-move death by the turn reason of the move that led into it,
and count how many came from a room check that passed (ROOM_TILES 40, QUEEN_ROOM_TILES 40, margin 10). Then decide
whether a room change is worth an upload.

## 3. Split check research

A dedicated research agent works out why `safety::split_trapped` (#28) hasn't closed the newborn and no-legal-move
death gap that why41 found, and proposes improvements. It reports only; nothing is implemented without the user.

## Results log

- **v41 (MERGE_ROUNDS 125), rejected.** Same 10 opponents, games reaching r375: we were eliminated after r375 in
  8 of 30 against 1 of 52 for v40 (p = 0.001), and ate 61 spawned pearls after r375 against 131. The longest
  non-queen at r500 didn't move (30.3 vs 30.9). About 80% of merge suicides happen in the first 30 rounds of the
  window at either value, so a longer window only adds rounds as a ~4-dragon team. Report:
  ladder_replays/19973-v41/analysis/push-and-test/report.md.
- **v42 = MERGE_ROUNDS 50** (merge from r450), replacing 125: keeps ~22 eating dragons 25 rounds longer, with 30
  rounds left for the merge to finish. Edge case: a longest dragon still growing at r500 may end shorter than with
  75 (v40's longest was 21.5 at r450, 27.8 at r475).
