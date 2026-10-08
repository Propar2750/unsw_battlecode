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
- **v42 (MERGE_ROUNDS 50), kept.** Same 10 opponents, games reaching r425: spawned pearls eaten r425-500 111 vs
  61 per game (p < 0.001), total length at r500 119 vs 84 (p = 0.03), eliminated after r425 1/40 vs 1/52. The
  merge mostly finishes (85% of merge suicides by +30 rounds). The longest non-queen at r500 is flat at 30-33 for
  50, 75 and 125: merges feed whichever longer ally is in view, not the longest, so the window length isn't what
  limits tiebreak 2. v44 (same bot code, 1 batch) repeated it: r425+ 15-11, total 109 vs 84. Pooled r425+ W-L
  37-29 (56%) vs v40 22-30 (42%). Report: ladder_replays/20006-v42/analysis/push-and-test/report.md.
- **Queen split, local self-play vs v40** (lab/tune/qsplit_analysis/REPORT.md, 42 queen games per run):
  - (ii) L >= 7 from r25 until r350: queen alive r100 67% vs 90% (p 0.021), length r200 -4.9, tiebreak-1 3 of 13.
    A queen of 5-7 draws length 2-3 trades and is too short for the endgame. Not uploaded; code stays on the
    unmerged branch feat/queen-split-gate.
  - (i) L >= 4 until r250: neutral (alive r100 81% vs 74%, tiebreak-1 5 of 11). Not uploaded.
  - (iii) split only before r25 (QUEEN_SPLIT_UNTIL_ROUND 25), 2 runs: tiebreak-1 20 of 27, alive r100 74% vs 82%.
    Uploaded as v43.
- **v43 (QUEEN_SPLIT_UNTIL_ROUND 25), reverted.** 120 games: queen alive r100 76% vs 60% (v42, p .013) but no gain
  after r100 (alive and length at r200-r500 unchanged: top teams ram her with length 2-4 dragons at any length);
  tiebreak-1 8-19 vs v42 13-9 (p .048). The local tiebreak prediction did not transfer. Reverted (a0920dd); v44 =
  v42's bot code re-uploaded. Report: ladder_replays/20101-v43/analysis/push-and-test/report.md.
- **Room check: no change** (lab/tune/room/REPORT.md). A tile goal of 60 would have refused the deciding move in
  17 of 3,319 no-legal-move deaths; A/B ROOM 60: NVA 1.94 vs 1.95 per 100 turns. 60% of deciding moves are
  fallback after every check failed; 1,396 of 1,400 dragons that closed a dying dragon's last exit were ours (76%
  in fallback). The one room lever: a fog pass into < 10 known tiles (lab fog10: NVA -9% n.s., births -10%).
- **Split check research** (lab/splitcheck/REPORT.md): `split_trapped` works as designed (1.8% of rule-1 children
  born boxed, all outside its view). Per child our newborns die young like the top teams' (21.8% vs 21.9% within 5
  rounds); the excess is ally-closed boxes (0.71 vs 0.33 per 100 dragon-turns) from crowding in 1-wide spaces and a
  higher split rate. Lab A/B (lab/tune/splitgate/REPORT.md): P1 crowd gate improved rule-1 child survival slightly
  but team deaths didn't move (held-back boxed dragons force-split instead); P2 SPLIT_MIN_LEN 6 on small maps cost
  9 dragons at r100. Neither recommended as specified.
- **Narrowed prototypes, lab only** (lab/tune/narrow/REPORT.md, 120 games each): p1n (split gate only when the
  parent has 2+ free sides, no young-parent clause) stops P1's leak (forced trapped split after a hold 23.6% →
  0.8%), forced trapped splits 4.8 vs 6.6 per game *, young deaths ≤5 −3.4 per game (n.s.), ally-closed unchanged;
  small and map-dependent, the user's call. fogn (fog < 10 tiles fails only on explore/task) has no effect: fallback
  and probable-pearl walks take the same small fog regions a turn later.

- **v44 batches 1-3 (v42 bot code, 110 same-opponent games, 61 reaching r425)** shrink merge 50's gain: r425+ W-L
  30-31 (49%); spawned pearls eaten r425-500 89 vs v40's 61 (v42: 111); total length at r500 100 vs 84; longest
  non-queen 30.6 vs 30.9; we were eliminated after r450 in 3 of 61 (v40 1 of 52). Pooled merge 50 (v42 + v44):
  r425+ 52-49 (51%) vs v40 22-30 (42%). Still kept: it eats more and costs nothing measurable, but the W-L gain is
  smaller and not significant. Tables: lab/tune/merge50_analysis/tables_same10_v44.md.

- **Room check false refusals** (user: "Room check should also consider how many false checks it gave which
  stopped the bot from exploring or doing what it was supposed to do"; lab/tune/room/REPORT.md Phase 3, 20 DEBUG
  games, 663,876 checks): normal dragons refuse 47.9% of checks, 7.6% of refusals are false on the true board, 95%
  of those because an ally counted as a wall later moved (acting on that = v26 / v39, both harmful; dragons that went
  onto a refused tile anyway died within 8 rounds 71% of the time). Costs: 4.6% of normal turns, pearls 93% eaten by
  us anyway, ~5.5 false explore blacklists per game. Queen: 43% false (fog at R3, allies at R2), ~10 turns per queen
  per game; a queen fog variant (qfog) shifted them instead of cutting them. Goal 30 / margin 5 would act on ~0.1%.
  No change.

## Open for the user

- Ally-closed boxes (allies in fallback closing each other's last exit) are the biggest measured excess and no
  prototype tonight touched them.
- The merge feeds whichever longer ally is in view, not the longest or the queen; that, not MERGE_ROUNDS, limits
  tiebreaks 1 and 2.
- The queen dies to rams by length 2-4 dragons in r100-350 whatever her length.
- p1n: ladder-test or drop.
