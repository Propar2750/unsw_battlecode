# Spec: queen safety bundle — unsure +2, paid-step defense escapes, true sprint body in enemy_check, 3-ply move filter

Date: 2026-10-08
Branch: `feat/queen-safety-bundle` (worktree `../unsw_battlecode-queen-safety`), off main b4d1dde
Status: approved by the user in chat. **Never merge into main without the user's explicit review.**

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
