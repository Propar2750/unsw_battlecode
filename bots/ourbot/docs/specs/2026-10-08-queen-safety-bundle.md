# Spec: queen safety bundle — unsure +2, paid-step defense escapes, true sprint body in enemy_check, 3-ply move filter

Date: 2026-10-08
Branch: `feat/queen-safety-bundle` (worktree `../unsw_battlecode-queen-safety`), off main b4d1dde
Status: merged 64b5dd7 on the user's OK, shipped as v50 (sub 20987), REVERTED (ffef20c) after the ladder result below.

## What the user said (verbatim)

In this session, in order:

> reduce inflation . implement ply 3 . and go ahead with paid step escapes.
> Im hoping the bundled change would perform better . also do fix 2.  ( we plan to implement 3. later) and yeah

Answers to the follow-up questions: inflation = "Lower +4 to +2"; on where the 3-ply check runs: "defens eonly?
because can we even do 1? " — after the feasibility answer (gated, node-capped, falls back to her own move):

> yes do it and run local tests asw keep it all in a branch and would never get merged into main before my explicit reviewal show me queen related numbers and run A/B tests and recreate ladder games with what situations would improve and yeah.

Evidence: `lab/queensearch/REPORT.md` (305 ladder queen deaths v44-v47 vs a 3-ply search) and
`lab/queendiag/REPORT.md` (why the 1-ply check let 114 reproduced deaths through: 64 forced, 34 of them with a
paid-step escape defense never builds; 16 multi-step moves over-flagged by a one-step body; 24 flagged only by
inflated enemy length; 30 box/block). "Fix 3" (enemy split-child reach) is **out of scope**, planned later.

## Parts (one atomic commit each, in this order, plus tests)

### P1. Unsure enemy length: +4 -> +2

- `hp::QUEEN_UNSURE_EXTRA` 4 -> 2. Nothing else (v47's sonar word / reported-length changes are NOT re-applied).
- Behaviour: every place that reads it (safety.cpp reach_length with fear_all, intel.cpp sonar reach) now adds 2
  to an unsure enemy length. Sure records are unchanged; enemies with no record still get the
  4 * SPRINT_ATTACK_MAX_STEPS "unknown" length.

### P2. True body after a sprint in enemy_check ("fix 2")

Today `checks::checks` (checks.cpp:42) calls `safety::enemy_check(m, end, now, before, level)`, and enemy_check
builds its blocking set with `post_set_of` = `final_body(before, {end})`: the body after ONE step onto `end`.
For a multi-step path her own neck (tiles she walked through) is not a wall, and old tail tiles still are.

- Add one helper (movement or pathfinding, wherever the other body simulations live; reuse one if it already
  exists) that returns the engine-true body after a path: per step the head moves on; a pearl on the step stops
  the tail advancing; each step after the first ceil(L/4) (L = length at move start) removes one more tail
  segment. Unknown (-1) tiles are kept as -1 and left out of sets, as today.
- enemy_check / enemy_check_pre get a way to take that post body (e.g. an overload or optional parameter taking
  the post set); `checks::checks` passes the true after-path body. Single-step callers keep identical results
  (for one free step the new body equals final_body(before, {end})).
- The room check in checks() is unchanged (still uses `after` as given).
- Edge cases: path of length 1 -> identical to today; a pearl on a paid step keeps the length (tail advance
  cancelled, extra segment still removed); paths that would cost the queen below length 2 are never generated
  by callers, but the helper must not crash (clamp at length 1 body and let callers' legality checks decide).
- defense's `flag_ends` already simulates the true body: unchanged except it now also covers paid ends (P3).

### P3. Paid-step escape ends in defense

defense-r05 §1 ("free steps only") gets one exception:

- `defend` builds the free-step ends as today and runs the same pipeline (flag_ends, trigger on reached_by_head,
  certain_death drop, choose).
- **Only if the chosen end is flagged** (every live free-step end is flagged), defense also builds paid ends:
  end tiles of paths with free_steps(L)+1 .. free_steps(L)+2 steps (up to 2 paid steps), same BFS rules as
  end_tiles (seen this round, no portal, unknown edge only on the first step, not her own body as it stands
  before that step, not occupied), each paid step needs length > 2 before it, and the after-body is the
  engine-true body (P2 helper: an extra tail segment per paid step). First (shortest) path per tile wins; tiles
  already ends keep their free path.
- The paid ends go through the same flag_ends (true body), certain_death drop, and are ranked together with the
  free ends by the same choose key. Since `flagged` is the first key element, an unflagged paid end beats any
  flagged free end; among unflagged ends the existing key decides (room code, reached, -dist, steps, order).
- If no paid end is unflagged, defense keeps today's choice (best flagged free end) — never a flagged paid end
  over a flagged free end (paying length for no safety gain). Implement this by only adding paid ends that are
  unflagged and not certain-death.
- DEBUG: the DEFENSE line gains `paid=<number of paid steps in the chosen path>` and `paid_ends=<n built>`.
- Edge cases: length 2 -> no paid ends (can't pay); length 3 -> one paid step max (3 -> 2); a pearl on a paid
  step keeps her length; NO_REACH and dist semantics unchanged.

### P4. 3-ply move filter for the queen (every queen move)

A final check on the move the queen chain sent, in `queen_turn::execute_turn`, after `_chain` and BEFORE
`_early_distress` (so distress and SelfBody.predict see the final move). New module `plysearch.{hpp,cpp}`
(one concern: the 3-ply search), called from queen_turn.

**Gate (cheap exits, keep her move):** the sent action is not a move (split, none); no enemy head seen this
round in `m.enemy_view`; head unknown or empty body.

**Model (queen's own knowledge only):** the map as it is (seen tiles; kelp/portal edges known; fog tiles count
as open floor); enemy heads seen this round, each with length `safety::reach_length(m, h, E4)` (table length,
+QUEEN_UNSURE_EXTRA when unsure); every occupied tile seen this round is an obstacle (allies and enemy bodies
stand still except the one enemy replying); her body simulated with the P2 helper.

**check(path) — does her move survive 3 plies:**
1. Ply 1: simulate her body after `path` (P2 helper). Illegal / fatal on the known board -> fail.
2. Ply 2 RAM: if any seen enemy head reaches her new head (`safety::reach_steps` semantics, its reach length,
   her post body as walls) -> fail (RAM).
3. Ply 2 BLOCK: for each seen enemy head within Chebyshev 6 of her new head, one at a time (others stand still),
   enumerate its replies: the null reply (nobody moves, tested once) plus every simple path of
   1..min(4, its free steps + paid steps it can pay) steps that it survives on the known board; apply the reply
   to that enemy's body (its tail: as engine rules, unknown tail tiles stay). For each reply, ply 3 must find a
   good move, else fail (BLOCK).
4. Ply 3: some queen path of 1..free_steps(L') steps (L' = her length after ply 1; no paid steps at ply 3) that
   she survives, whose end no seen enemy head (the replying one from its new head, the rest from where they are)
   reaches, and whose end has room: a flood fill from her end head through non-obstacle tiles reaching
   >= her length tiles (stop counting at her length). None -> this reply kills -> fail (BLOCK).
5. Pass otherwise.

**Filter:**
- If check(sent path) passes -> keep. (Most turns stop here.)
- Else generate candidates: every queen path of 1..free_steps(L) steps, then (only if none of those pass)
  paths of free+1..free+2 paid steps (length > 2 before each paid step), BFS order, first path per end tile.
  Same move rules as defense::end_tiles plus fog tiles allowed on the first step only (as today's movement).
  Skip `safety::certain_death` ends.
- Run check on each; among passing candidates pick the smallest key
  (paid steps, room code of `safety::trap_class(..., R3)` as defense uses it, -reached, steps, BFS order).
  Send it with actions::move / actions::moves (last MOVE wins in the engine and actions::_sent is overwritten).
- No candidate passes, or the node cap is hit -> keep her original move.
- **Node cap** `hp::QUEEN_PLY3_MAX_NODES` (start 20000): count ply-3 move evaluations + reply enumerations
  across the whole filter for this turn; when exceeded stop and keep her original move (`cap`).
- DEBUG: `PLY3 <now> <keep|swap|none|cap> orig=<dirs> new=<dirs or -> fail=<RAM|BLOCK|-> nodes=<n>`;
  nothing is printed on a gated-out turn.

**Edge cases to handle and test:** wrap-around; portals (her path never crosses a portal, as defense; enemy
reach follows reach_steps' portal rules); pearls on her path (growth) and on enemy reply paths (growth);
her own tail tile is blocked for the step that enters it (engine rule) but free on later steps of the same
sprint once vacated; an enemy reply that rams one of our other dragons is just a legal enemy move; enemy head
adjacent to her head at turn start (ply-2 RAM must catch it); a length-2 queen (no paid steps anywhere);
queen with unknown tail tiles (-1) in her body.

## Implementation notes (2026-10-08, from the implementation; readings of ambiguous points)

- **P1.** `QUEEN_UNSURE_EXTRA` is read by `safety::reach_length` (E2+): enemy_check E2+, defense `flag_ends`,
  `defendqueen`. intel.cpp's sonar code does not read it directly.
- **P2 premise.** For today's producers the change is behaviour-neutral: `plan_turn` already passes `before` = her
  body after k-1 steps, so `final_body(before, {end})` == `after` (free steps only). The 16 "one-step body" flags in
  lab/queendiag came from the diagnostic calling `enemy_check` with her start body. The helper matters for paid paths
  (P3, P4). Only change for an existing caller: distress (E1) now walls with its own `body_after` (probable_pearl on the
  end) instead of `m.pearl` on the end.
- **P2 helper** is `safety::sprint_body` (next to `final_body` / `body_after`, where the body simulations live). Its
  pearl is `m.pearl`, eaten once per tile per path. `enemy_check` / `enemy_check_pre` take an optional trailing
  `const std::vector<int>* post_body`; the cache key gets a `post` flag.
- **P3.** `defense::sprint_ends(..., paid_max)` generalises `end_tiles` (= `sprint_ends(..., 0)`); `paid_ends` =
  its paths with 1-2 paid steps. Every live free end dead -> defense still passes as today (no paid ends built).
  `paid_ends=` in the DEFENSE line counts the paid ends the BFS built, before the dead / flag drops (0 when not built).
  `checked=` counts the ends of the last `choose` (free + kept paid ends). Paid ends outside an enemy head's 7x7 box
  are unflagged (defense-r05's box rule), so they can win over flagged free ends that only a full-reach head reaches.
- **P4 fail reason ILLEGAL** (not in the spec's format): her sent path is itself illegal / fatal on the known board
  (e.g. the trapped ladder's deliberate ram into an adjacent head). Candidates are still tried; usually `none`.
- **P4 gate** also skips a sent move whose step has no known tile (nbr < 0, e.g. an unknown portal exit): nothing
  printed.
- **P4 candidates** reuse `defense::sprint_ends(..., 2)`. Her four neighbours are always inside her 7x7 view and portal
  edges are skipped, so "fog allowed on the first step" never differs from end_tiles' rule.
- **P4 ranking** mirrors defense: `code == ROOM ? 0 : -reached` (a ROOM search stops early).
- **P4 ply 3** takes the first path per end tile (BFS order), as end_tiles; another path to the same tile is not tried.
  Room is a plain flood (no portal edges) through tiles that are neither obstacles nor her body after ply 3.
- **P4 enemy bodies**: walked from each head as enemy_length does; `reach length - seen chain` unknown (-1) tail
  segments go in front, so a reply frees its seen tiles only once those are paid for. A reply may end by ramming one of
  our heads (spec edge case); the enemy then counts as standing on its reply body (the dead dragons are not removed).
- **P4 cost**: a terrain-only reach superset per head skips exact reach searches for far ends; ply-3 paths that worked
  are re-tried first on later replies. Native -O2 timing on synthetic crowded boards: ~0.2-0.6 us per node, so the
  20000-node cap is roughly 4-12 ms native; typical keep turns use 30-300 nodes. Sandboxed CPU points not measured.

## Tests (run_tests.sh is the gate)

- pt tests for each part in the matching pt_<module>.cp: P1 reach_length unsure +2; P2 the helper (pearl, paid
  steps, pearl on a paid step, single step == final_body) and enemy_check with a 2-step path through her neck
  (1448647-shaped board: unflagged now); P3 a 1448646-shaped board (both free ends flagged by a len-2 head,
  `SS` chosen), length-2 queen gets no paid ends, a flagged-only paid end never replaces a flagged free end;
  P4 keep / swap (adjacent len-2 enemy, swap to a 2-step escape) / none / cap / gate cases, a BLOCK case (single
  exit that an enemy reply closes), and a RAM case.
- Existing tests whose behaviour legitimately changes are updated in the same commit, with a one-line reason.

## Measurement (after implementation; separate from the code commits)

- CPU: lab/cpucheck sandboxed, heaviest maps (help, around_unsw, australia, schooltime, stronghold) both
  colours: 0 hidden restarts, max points/turn, queen-turn max with the filter; worst-case node counts.
- Local A/B: branch vs main, all local maps, both colours, >= 3 seeds each, no --sandbox. Queen numbers:
  queen deaths and ram deaths per 100 queen-turns, survival curve, queen length at r200/r350/end, pearls eaten
  per 100 queen-turns, PLY3 keep/swap/none/cap rates, paid escapes taken and segments paid, W-L with CI.
- Ladder re-run: rerun bench with the branch's DEBUG build on the 114 reproducible death games (lab/queendiag)
  plus all v47 games: at each old mistake turn, does the branch move differently, which part caused it
  (P1/P2/P3/P4), and is the new move ORACLE-safe (lab/queensearch model); queen death round before/after
  (biased counterfactual: the puppet can't react — report as "situations that change", not a win rate); also
  list games where the branch's queen now dies EARLIER than on the ladder (regressions).

## Ladder result and revert (2026-10-08)

User (verbatim): "i think there is a definite regression check the current games and if there is revert the change"

v50 = v48 + this bundle. 12 ranked series vs the top 12, compared on the 13 opponents both versions played
(`ladder_replays/20987-v50/analysis/push-and-test/compare.md`):

| metric | v48 | v50 |
|---|---|---|
| games | 120 | 65 |
| W-L | 46-74 (38%) | 17-48 (26%) |
| queen died | 68% | 75% |
| queen died by r100 | 26% | 28% |
| our dragons at r100 | 21.8 | 19.8 |

The target metric (queen deaths) went the wrong way and so did W-L (two-proportion p about 0.09). Reverted
on main; the code stays on branch feat/queen-safety-bundle. Local evidence that did not carry to the ladder:
lab/queensafety_eval/REPORT.md (partial self-play A/B queen deaths 0.36 vs 0.44 per 100 queen-turns, n.s.).
