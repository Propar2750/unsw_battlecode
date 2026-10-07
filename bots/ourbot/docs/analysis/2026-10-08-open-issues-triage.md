# Open issues triage (2026-10-08)

> User request (verbatim): "ultracode launch a subagent to determine if an issue is valid and needs fixing what exactly is the intutional behavior behind each issue. and what is already implemented. and what will have a meaningful impact on the gameplay"

Method: 24 open GitHub issues; one investigator agent per issue (read-only, current main 08eedd5, memory + ladder/lab data), one skeptic verifier per issue, then a ranking pass. No games were run.

## Summary


- **What was triaged:** 24 open issues. By validity: 6 are valid (#62, #61, #51, #50, #44, #38), 12 are partly valid and 6 are obsolete (#57, #52, #49, #46, #41, #21). The verifier agreed with every verdict and corrected some details.
- **Fix status:** 15 might need a fix, and all 15 are waiting on the user's design or approval. 5 need no fix (#59, #54, #49, #39, #21). 4 are already done on main (#41, #52, #57, #46).
- **Declined:** only one idea is declined outright. #39's split cap was tested and rejected (a194daf). Several other issues touch declined ideas:
  - #40 and #44 overlap the declined queen sure-trap ranking from game 1056421.
  - #62 sits next to the declined 16x16 sent box.
  - #58 must not use a unit cap, since #39 was rejected.
- **No ladder-measured win effect exists for any open fix.** Most impact ratings are estimates or upper bounds. The why41 analysis found that games are decided by total length at round 324: 43-11 when we are level or ahead, 27-103 when behind. That length gap comes from deaths with no legal move and from our queen being rammed 1.65x as often as top teams' queens. Eating and exploring are at parity.
- **Issues most likely to change game results:**
  - **#25, queen paid sprint in defence (medium, upper bound).** It targets the named lever: short queens killed by equal-length rams before r100. It reverses a free-steps-only rule the user chose, and its effect on the current defence is unmeasured.
  - **#58, crowding (medium).** Our dragons boxing each other in ("an ally closed the exit": 0.30 vs 0.15 per 100 dragon-turns) is part of why41's top loss cause. Measure before designing anything.
  - **#40, the queen sealing herself in (medium for the wider self-box class).** About 15% of queen deaths on the v26 bench. It overlaps #44, #48, #55 and the pending lab/qstarter proposal, so these should be decided as one package.
  - **#51, the 5-step sprint cap (low, up to about 2-4 games in 198).** 8 v40 queen deaths came from enemy sprints of 6-7 steps, which the bot cannot see. Whether those deaths were avoidable is unmeasured.
  - **#38, last-turn play (low, at most 4 of 398 games).** Cheap polish with near-zero risk.
- **About 10 issues can be closed or folded now** (see "Close or merge").

## Ranked by gameplay impact

| Rank | # | Title (short) | needs_fix | Impact | Frequency | Recommendation |
|---|---|---|---|---|---|---|
| 1 | 25 | Queen sprint defence | maybe | medium (upper bound) | Unmeasured on current defence. v40: queen died in 73% of games, 41 head-on | Narrow to the paid-sprint half. The user decides first, since it reverses free-steps-only. Then measure on the v40 re-run bench |
| 2 | 58 | Strategy brainstorm (crowding, tail defence) | maybe | medium (from crowding) | Ally-closed-exit 0.30 vs 0.15 per 100 dragon-turns. Maze crowding and enemy tail attacks unmeasured | Close as tracking. Open separate measure-first issues for crowding and tail defence |
| 3 | 40 | Queen self-seals in a 1-wide lane | maybe | medium (wider class only) | 2 known games. Wider self-box class 8/52 queen deaths (v26 bench) | Measure first with boxed.py on v40 queen NVA deaths. Decide together with the qstarter package. Drop rule 3 |
| 4 | 61 | Child walker: own-body walls end the walk | maybe | unknown | WALL_SELF 370 of 450 walls (4-game local diagnostic) | Measure how many are loopable. If the user wants a fix, start with option 1 (WALL_SELF counts as blocked) |
| 5 | 60 | Room check relative to length | maybe | unknown | Unmeasured for the current 40-tile goal | Log refusals with L < count < need on ladder re-plays. Never use the literal `count <= length` rule |
| 6 | 47 | Turn priority order | maybe | unknown | No whole-order measurement. Fall-through 9.3% of normal turns (v30) | Read-only map of the order plus pre-emption counts, then bring the user 2-3 order questions |
| 7 | 51 | Remove SPRINT_ATTACK_MAX_STEPS | maybe | low | 24 of 4,289 rams on our dragons (8 on the queen) came from 6-12 step sprints | Check the 8 queen deaths on the re-run bench. The user designs the unknown-length rule |
| 8 | 38 | Last-turn special case | maybe | low | 201 of 398 games reach the last turn. At most 4 flips | Minimal last-turn version after confirming the final `now` |
| 9 | 44 | Queen fallback into a sure kelp pocket | maybe | low | 2 of 52 queen deaths (v26 bench), at most 4 in v40 | Narrow hold-and-distress fix, presented with its overlap with declined 1056421 |
| 10 | 48 | Safety check analysis | maybe | low | Strict room-check false passes about 1-2 of 52 queen deaths | Keep as tracking, or close as covered by #40/#44/#55/#60 |
| 11 | 55 | Room search ignores pearls on its paths | maybe | low | 2 of 21 queen deaths in local starterbot games. Ladder 0-1 of 52 | Logging-only flip counter on the re-play bench first |
| 12 | 37 | Defence vs aggressive enemies | maybe | low | About 78% of enemy rams fall in the case E1 ignores. The targeted sub-case is unmeasured | Narrow to the defence half and measure with h2h.py on v40 |
| 13 | 62 | Child walk reaches its target ~5% | maybe | low (closer to unmeasured) | 4.9-5.5% of walks reach the target. 55-58% of children die with the walk still open (local) | Keep as umbrella. The user decides on more child-task investment. Fold the wall part into #61 |
| 14 | 50 | escape_check tests one direction | maybe | low | About 0.08% of normal turns change their first move | Per-direction fix only if the user approves. File the dragon-blind issue separately |
| 15 | 42 | Move pacing out of sprint | maybe | low | 2,531 pacing refusals (v30 re-plays). 0.14% of deaths followed one | Update the issue text. Read-only producer split, then close or fold |
| 16 | 59 | Portal "seen going in" check | no | low | 2,538 portal deaths (4.6% of ours). The signal has no predictive value | Don't implement. Close, or reframe as the level-1 L≤3 question |
| 17 | 54 | Enemy check ignores ties | no | negligible | About 0.5 deaths per game. 1.27% of tie-exposed eats punished | Close as working-as-designed (#26 spec) |
| 18 | 39 | Split by dragons remaining | no (cap rejected) | low | 21% of v40 games reach 63. Those games are won 54% | Close. A mid-game merge would be a new issue if the user wants it |
| 19 | 21 | Exploration | no (obsolete) | negligible | Per-dragon exploring at parity (why41) | Close. Ask the collaborator about the unclear comment first |
| 20 | 49 | Early-push test maps | no (obsolete) | negligible | n/a (the push was reverted) | Close as obsolete |
| 21 | 57 | Queen counts allies as open | already-done | low | 4-5 ally-boxed queen deaths per ~65 games | Close as done (v40 tiers + targeted distress) |
| 22 | 41 | Sprint per-check levels | already-done | low | Touches 0.16% of normal turns | Close as done (2857048). Keep #42 |
| 23 | 52 | Queen R1/R2 same handling | already-done | negligible | 0.06% of queen turns changed | Close as done by #41 (46e5549) |
| 24 | 46 | Room timed bodies gridlock | already-done | negligible | 0% now (reverted) | Close as done (revert 6acb243) |

## Close or merge

**Close as done:**
- **#41.** Merged as 2857048 and live since v30. The S5 ROOM-route part was reverted in a5f654a at the user's request. #42 stays open as the follow-up.
- **#52.** Done by #41: commit 46e5549 removed the fog rewrite, live since v30. The user kept R2 for the queen's explore, idle and fallback on purpose.
- **#57.** Implemented in the narrowed form the user chose: ba791a6, eca7388, then 7b8972b/08eedd5 (live as v40). Tier 2 applies in fallback only, plus targeted distress. Don't re-widen it.
- **#46.** Option 1 (revert) is done: 4ed3172, merged as 6acb243. It shipped in v27b and is still in v40. Options 2-4 remain the user's choice.

**Close as obsolete:**
- **#49.** The early push was reverted (fbb5501 / 4ff0b53). The code survives only in tag v29.
- **#21.** Both concrete bugs are fixed:
  - pearl veto: 377834a + 0b1f6b5
  - first-turn planner: adc9652 (#9)
  - why41 shows per-dragon exploration is at parity.

  Ask rudraksh168 what the "tier two. Remember, Pearl" comment means before closing.

**Close as rejected or working-as-designed:**
- **#39.** The rule-1 cap was tested and rejected (a194daf). The reporter's pocket-route cap is live (429a5a6). The len-2 suicide idea was declined. A mid-game merge to free slots is the only untested idea; it would be a new issue, and only if the user wants it.
- **#54.** This is the #26 rule the user approved ("L = E, eats a pearl -> we still eat"). The cost is about 0.5 deaths per game.
- **#59.** The proposed signal predicts nothing (flagged crossings die at 6.2-8.9% vs 7.3-8.2% unflagged). The user can close it, or reframe it as a question about the level-1 rule for L≤3, which is the user's own earlier choice.

**Fold or narrow:**
- **#58:** close as tracking. Child sonar, tail attack and sector targets are done. Open separate issues for crowding, tail defence and, if wanted, portal info in a second TASK word.
- **#61 and #62:** fold the wall part of #62 into #61, and keep #62 as the umbrella for walk outcomes. Route #62's child-death finding to the why41 newborn / no-legal-move work.
- **#48:** close as covered by #40, #44, #55 and #60 (linking the existing analyses), or keep it as the tracking issue for that cluster.
- **#40, #44, #55 and the lab/qstarter proposal** overlap. The user should decide them as one package. Note that qstarter also deletes the 05ffaa3/9c6a5c8 rescue code, and that #44's fix is the narrow form of the declined 1056421 item.
- **#25:** narrow to the paid-sprint half. The distress half is done (9c6a5c8, 7b8972b), and #29 was closed as its duplicate.
- **#37:** narrow to the defence half. The attack half is done (c051072, tuned by 2c33b44).
- **#42:** if the read-only check shows pacing is negligible, close it or fold it into a caller-side spawn-timing issue together with the pearl-spawn-blocking ideas (a) and (b) and the mid-sprint crossing (F6b).

## Per-issue detail

### #25 Sprint Defense
**Intuition:** When the queen is chased, she should be willing to run past her free steps, paying one segment per extra step, to reach safety. Today her defence only considers free steps, ceil(L/4), while the enemy model assumes hunters pay for up to 5 steps. So a short queen (length 2-4) dodges one tile while an equal-length hunter covers 2-3. The issue also asks for a "death" sonar telling nearby allies, especially short ones, to clear the way.

The cited game, 934537, was not a paid-step case. The queen was length 12 and already had 3 free steps. Python v22's defence picked the wrong step.

**Valid?** Partly. The sprint half still holds on main:
- defense.cpp:66 sets depth to free_steps(length).
- end_tiles never drops a paid tail segment.
- safety::reach_steps does give enemy hunters paid steps.

The distress half is largely implemented. What is missing is preferring short allies and reaching allies that are not adjacent.

**Already implemented:** All on main:
- early distress (9c6a5c8)
- targeted distress (7b8972b): the named square was cleared in 86/86 calls, and 38/86 named allies survived
- defendqueen
- #34 trapped split (a81ced6) and escape split (05ffaa3)
- defence R0.5 (ba791a6), which removed DEFENSE_MAX_STEPS

Not covered: any paid step for the queen, or distress that picks an ally by length.

**User decisions:** Free-step-only defence is the user's explicit choice (R0.5 spec, 2026-10-06: "remove the hyper parameter of defense match step and tail depth as free steps only"). Adding paid steps reverses that, so the user must be asked first. #29 was closed by rudraksh168 as a duplicate of #25.

**Frequency:** Unmeasured on the current defence. The only numbers are from v30, before R0.5:
- Tier-1 games: a length 2-4 queen had 59 defence turns where every end was flagged and she moved 1 step. 25 of those (42%) were followed by her death within 5 rounds, against 7/78 when an unflagged end existed.
- Tier-2 games: 13 of 38 such turns (34%), against an 18% control.

v40: the queen died in 73% of games (41 head-on, 10 no_valid_action). She was dead by r100 in 16 games, inside the 14-16 per 50 baseline.

**Impact:** Medium, as an upper bound. It targets the named lever: equal-length rams on a small queen before r100. why41 links the queen death rate to about 14 R325 losses. Against that:
- The v30 lens put only about 0.7 flipped games out of 105 on paid steps, measured before R0.5.
- The long-queen ambush (about 2.5 games) is not fixed by paid steps.
- Paying costs queen length, which matters for the r500 tiebreak.

**Edge cases:**
- A length-2 queen cannot pay. A length-3 queen can pay once and is then stuck at 2.
- A pearl on a step restores a segment.
- end_tiles, flag_ends and the R3 check must all use the shortened body.
- Paid ends rank below free ends, used only as a tier when every free end is flagged or certain death.
- Fog near the edge of her view. No portal edges.
- CPU: cap paid steps (for example at 2).
- Distress by length needs ally lengths, and an ally can only respond if it moves after her.
- escape_split and trapped_split stay.

**Recommendation:** Keep open, narrowed to the paid-sprint half, and note on the issue that the distress half is done.
1. Put the conflict with the free-steps-only decision to the user before any code.
2. If they want it, measure on the v40 re-run bench: defence turns at length 3-8 where every free end was flagged, whether 1-2 paid steps would have reached an unflagged ROOM end, and how many of those queens died within 5 rounds.
3. Only then spec a minimal paid tier.

The short-ally distress tweak is low value (4 ally-boxed queen deaths in v40).

**Verifier corrections:** The v30 numbers predate R0.5. The 934537 counterfactual is a step-choice case: at r347 row 0 was empty, and a 3-free-step run west was available. #29 was closed by the collaborator, not the owner.

### #58 Problem/ Statergy Sabal
**Intuition:** A brainstorm list of six ideas:
1. Child sonar: the parent tells the newborn what it knows.
2. Tail attack: split off the tail so the child rams an enemy head.
3. Tail defence: treat an enemy's tail as a possible new head.
4. Wall trapping (empty).
5. Sector exploration.
6. Maze crowding: our dragons pile into small areas and box each other in.

**Valid?** Partly. Three ideas are built and on the ladder. Tail defence and crowding control are absent from main, and wall trapping has no content. Ladder data supports a softer form of crowding: "an ally closed the exit" deaths are 0.30 vs 0.15 per 100 dragon-turns. The maze-specific claim was never measured, and head clustering by itself "costs no view".

**Already implemented:**
- Child sonar: the TASK word (0966f73 and follow-ups, on the ladder since v31). It does not carry portal info.
- Tail attack: find_tail (43d1b42). It differs from the issue: normal dragons only, k from 2 to L-2 smallest first, no length gate, and no "always tail-attack the enemy queen" rule.
- Sector-style child targets: child-task memory (03c64b6, v37). There are no fixed sectors.
- Tail defence: nothing. It is not the #37 defence half.
- Crowding: nothing direct. Related pieces are explore_ally_penalty, friendly_check, POCKET_MAX_UNITS 60, #61 and #62.

**User decisions:**
- The child task was approved, and the ray gate was removed in v32.
- The tail-attack spec was approved.
- Keep the 8x8 sent box. The 16x16 box and next-cluster rule were declined.
- Explore radius 60 was a regression; the user is designing a new explore strategy.
- The #39 cap was rejected, so a cap cannot be the crowding fix.
- Tail defence, crowding and wall trapping are pending the user.

**Frequency:**
- Tail attack fires 0.3 per 1000 normal turns before r100 and 0.6 after, and changed play in 4 of 17 games.
- Child-task memory: 30% vs 29% win rate (neutral).
- Ally-closed-exit deaths: 0.30 vs 0.15. Self-inflicted deaths: 2.08 vs 1.49 per 100 dragon-turns.
- Maze crowding and enemy tail attacks are unmeasured.

**Impact:** Medium, carried by crowding. why41's top cause ("our dragons don't last") is worth about 24 (16-28) of 114 R325 losses. Ally-closed-exit is only 0.30 of 2.85 per 100 dragon-turns, so a fix would recover a fraction of that. Tail defence is unknown. The built parts showed no measurable ladder change.

**Edge cases:**
- Crowding: judge it from the 7x7 view plus sonar; use a deterministic leave rule (for example, the youngest dragon leaves); don't empty pearl-rich areas; leaving can itself box someone in; no unit cap.
- Tail defence: the child moves later in id order; its length k is unknown; avoid flooding enemy_check, which would push fallback above ~1%.
- Portal info: the TASK word has about 1 spare bit, so it needs a second word.
- "Always attack the enemy queen" would bypass the payoff gate and must still pass may_split and the queen-slot reserve.

**Recommendation:** Close as tracking. If the user wants the rest, open separate issues:
1. Crowding: tag ally-closed-exit and newborn deaths by local ally density on the v34+ DEBUG re-plays, then design.
2. Tail defence: count enemy split-children that ram our heads within a round of birth.
3. Portal pairs in a second TASK word (low priority).

Drop wall trapping unless the user writes it up.

**Verifier corrections:** Tail defence is not the #37 defence half. The loss count is 114, not 103. The self-death gap is 2.08 vs 1.49; the 6x label ratio overstates it. Clustering costs no view.

### #40 Queen walks into single-lane corridors beside her own body and seals herself in (match 1100647)
**Intuition:** In ladder game 1100647 the queen entered a 1-wide lane between her own body and kelp, with two pearls in a row. Eating the first pearl forced her onto the second, and her own body sealed the exit. We lost on tiebreak 1 (queen length 0) while leading 48-13 on longest dragon. The intended behaviour: before entering a lane she cannot turn round in, she looks ahead through the forced steps, including growth from pearls, and does not go in if they end with no room.

**Valid?** Partly. The model gaps are all on main (ace379d):
- body_after only grows for pearls on the planned path.
- can_enter has no pearl term.
- The trail goal uses TRAIL_GAP=1.
- No planner has a lane or forced-step concept.

But in the issue's own example the current room check already calls the fatal step DEAD_END. So the real failure was some planner taking a step its own check rejects; which planner is unknown, because v25 left no logs. The evidence is 1-2 games.

**Already implemented:** Nothing preventive; only the analysis doc (f6a9224). Adjacent work:
- #45 (path pearls grow the body)
- room-40
- escape_split (05ffaa3), which fixes the issue's related "max split wraps the child" problem
- early distress (9c6a5c8)
- tiers (7b8972b)

The closest design is the lab/qstarter proposal:
- an end-of-turn dead_end check
- a pearls-eaten count in Search::run
- deleting _early_distress, boxed_after, escape_split and certain_death

In logging form it caught 10 of 11 boxed queen deaths and changed 13 of 1641 queen turns (0.8%).

**User decisions:** The queen sure-trap change (1056421) was declined; rule 3 and "split 2 before a sure-trap step" overlap it. qstarter has been pending since 2026-10-05. #44 is open. room-40 was a deliberate user choice, and rule 3 pushes back toward the old strictness.

**Frequency:** The narrow pattern is unmeasured, with 2 known games (1100647, and 1113777 rounds 188-189). The wider class is 8 of 52 queen deaths on the v26 bench. In v40 (70 ranked games) the queen had 41 head-on and 10 no_valid_action deaths, not split further.

**Impact:** Medium for the wider self-box class (about 15% of queen deaths). The narrow mechanism alone would be low or unknown. Head-on rams on a small queen are the bigger lever. Rule 3 would also cost pearl intake.

**Edge cases:**
- The forced-step walk stops at forks, fog and unlinked portals; it adds probable pearl growth; it needs a step cap.
- defense.cpp:140 calls trap_class directly, so the rule must cover it.
- When every step is DEAD_END the rule only reorders counts; the real fix there is split 2 plus distress, which is the declined ranking.
- A per-path pearl count is needed in the search.
- escape_split returns 0 when the child's step holds a pearl.
- L≤3, -1 tails and the 64-dragon cap block splits.
- Multi-step sprints need the whole sent path checked.
- Applying it to normal dragons risks #46-style gridlock.

**Recommendation:** Keep open and measure first.
1. Run lab/qstarter/boxed.py over the v40 and hourly-batch queen no_valid_action deaths, to classify own-body/kelp boxes versus ally boxes and lane entries.
2. Use the ladder re-run bench to find which planner sent the fatal step.

Don't implement the 3 rules as written. Rules 1-2 are covered by qstarter, which the user must decide as a whole package because it deletes rescue code. Drop rule 3. Retitle the issue to its prevention part.

**Verifier corrections:** HEAD is ace379d. The trail rule cannot be the cause in 1100647. qstarter's scope includes deleting the rescue code. "Medium" applies only to the wider class.

### #61 Child task walker: own-body pocket walls end the walk (A* can't plan a loop through its start tile)
**Intuition:** A child is often born with its head in a small dead-end pocket and its own neck on the only exit. A short child can circle once, letting its body clear, and then leave. A* never revisits a tile and cannot wait, so it reports no path. The walk ends as "wall", and the child drops its target. Intended: recognise that the only blocker is its own moving body, and either keep the target for a few turns or plan the loop out.

**Valid?** Yes, and the gap is wider than the start tile. astar closes every tile on its first expansion (pathfinding.cpp:361/366), so it can never revisit any tile. The head frees at t ≥ L+1, so a loop exists only if the pocket gives at least L steps before returning to the head. wall_kind returns WALL_SELF, a retarget rarely finds a tile, and the walk calls finish("wall") at childtask.cpp:416. split_trapped does model the loop, so the child lives; only the walk is lost. probable.cpp has the same gap. Only trauma r317 is verified as loopable.

**Already implemented:** Child task (0966f73) and revision 3 (f29b317): wall_kind, one retarget within radius 5, and an unknown portal edge counted as blocked. Also the 2x time cap and child-task memory. Not covered: option 1 (WALL_SELF counts as blocked), option 2 (a time-aware search) and probable's gap.

**User decisions:** Pending. child-task.md lists "(a) WALL_SELF with no candidate counts as blocked" as open. #62's question "blocked or wall first?" is unanswered. Nothing is declined.

**Frequency:** Local DEBUG runs only.
- Revision-3 run (14 games), walk ends: blocked 1158, late 1095, wall 628, reached 138, time 50.
- Diagnostic (4 games): 370 WALL_SELF, 80 WALL_PORTAL, 0 true walls.
- #62 arms: wall ended 39% of logged walks (base) and 33% (memory).
- Retargets fired 6 times in 14 games.
- The share of loopable WALL_SELF ends is unmeasured.

**Impact:** Unknown, probably low to medium. For: v37 concluded "the walker is the lever, not the target". Against: exploration is at parity, a walled-out child survives and explores anyway, and rescued walks may just end "blocked" or "late" instead.

**Edge cases:**
- A correct search keys states by (tile, time) and models the body the planned path itself lays down.
- Pearls on the loop delay the tail.
- plan_turn, sprint and the check layer must accept a path that revisits tiles.
- astar has no node cap, so a time-expanded search needs a horizon.
- probable and astar_toward (merge.cpp:75) share the same design, so put any change behind a flag.
- Option 1 must coexist with TASK_BLOCKED_TURNS=5 and the deadline. Waiting can push the body deeper into the pocket. wall_kind also returns WALL_SELF for reserved tiles. The retarget recursion must stay bounded.

**Recommendation:** Keep open; don't implement without the user's go-ahead.
1. Answer #62's "blocked or wall" question first, and consider folding the two.
2. Measure how many WALL_SELF ends have a valid loop out.
3. If the user wants a fix, start with option 1 at childtask.cpp:416 and measure it with taskstats.py and cpucheck.
4. Option 2 only if option 1's rescued walks actually reach their targets.
5. Judge it on ladder proxies.

**Verifier corrections:** The gap is wider than the start tile. Impact was changed from low to unknown. v37 is a reason the walker could matter. astar_toward shares the design.

### #60 feat/improve room check
**Intuition:** A step counts as a dead end unless the search reaches max(40, L+10) tiles or reaches our own vacated trail. So a length-3 dragon refuses a 30-tile room it could circle in forever, especially one entered through a 1-wide door. The user wants "dead end" to mean the region is too small for the dragon (count ≤ length). The catch: a tile count ignores shape, so a 1-wide corridor longer than the dragon would pass and kill it.

**Valid?** Partly, and more valid than first stated. need = max(40, L+10) (safety.cpp:76). The trail rule only fires if the BFS reaches a vacated body tile, and the BFS never re-enters a tile. So rooms entered through a door, with the body trailing in the doorway, are refused today. The literal "count ≤ length" test is unsound, because it also accepts corridors and trees.

**Already implemented:** Nothing length-relative and no shape test. Related history:
- room-40 (29ac9a2): unmeasured, shipped confounded with other changes.
- Room timed bodies: reverted (6acb243, #46).
- Queen tiers and #45.

**User decisions:** Open, filed by the user on 2026-10-06, with no spec. The user chose max(40, L+10) on 2026-10-05. Standing rules: don't blindly lower thresholds, and ask before changing mechanisms the user chose. Nothing is declined.

**Frequency:** Unmeasured for the current 40-tile goal. Before room-40 (queen goal 75), local data had queen approach loops on about 22% of queen turns (6,653/30,640), with "noway" behind 78.6% of rejections.

**Impact:** Unknown.
- Upside: fewer refusals for short dragons. Our average length at r324 in big-map losses is 2.75, against the opponents' 3.98.
- Downside: accepting corridors would add to "walked into a dead end" deaths, which are near parity (0.33 vs 0.28). The excess deaths come from allies closing exits and the 64 cap, which this change does not touch.
- Both earlier loosenings of this check were either unmeasured or reverted.

**Edge cases:**
- A shape condition is needed (a cycle or a 2x2 area).
- Door-entered rooms are the main case where a looser goal is right.
- Fog: with need ≤ 25, QUEEN_FOG_TILES never passes, and the same goes for ESCAPE_FOG_TILES 8 when need ≤ 8. The fog rules need an explicit decision.
- A capped count loses resolution in fallback ranking.
- Off-by-one: is the head counted?
- Pearls eaten in the pocket grow the dragon.
- Children use their own length.
- The SafetyKey cache key.
- Long dragons are unchanged.

**Recommendation:** Keep open and measure first; do not implement the literal rule.
1. Logging only, on ladder re-plays: for each DEAD_END with L < count < need, record the producer, the region size, whether the region has a cycle or 2x2 area, and whether the dragon later died in a dead end.
2. If many refusals are loopable rooms, propose a shape-gated rule (ROOM when count ≥ L+k and a cycle or 2x2 exists). Keep fog rules on an uncapped count.

**Verifier corrections:** The trail rule does not cover door rooms. Correct why41 death breakdown. 2.75 is the average length in losses, not a median. Fog behaviour stated precisely.

### #47 revise/Priority order
**Intuition:** Each turn a dragon runs a fixed chain of behaviours (about 18 for normal dragons, about 7 for the queen) and does the first one that fires. The chain has grown one gate at a time, each with its own checks, so a higher step can take a turn that a lower step would have used better. The user wants an order chosen on purpose and a simpler, more uniform way to decide and check. The issue came out of a 2026-10-05 code walkthrough. That day the user also said: "we want a fix that decreases the current complexity of the code not just adding cases over the current code".

**Valid?** Partly. The order half applies even more now: distress obey, the tail-attack child order, find_tail and the child-task walk were all added since. The "simpler check" half overlaps #41, but #41 was filed 6 hours before #47, so #47 may mean something else. Checks still differ by step: chase uses none, portal-aside uses no_room, the queen's idle uses E4/R2.

**Already implemented:** No #47 work. Related: #41 and #45, plus the order choices the user made piecewise. Measured pre-emption:
- pocket tags pre-empted on 1.0% of 19,431 tagged turns (harmless)
- a tail split pre-empted a whole-body attack 2 times in 102

Not done: a whole-order review or a pre-emption measurement. #41 is still open on GitHub although it is merged.

**User decisions:** Piecewise order choices: the tail-attack order, chase with no end checks (Ruling 15), the S5 revert, the push revert, queen tiers in fallback only. Declined: sure-trap, loop leftovers, the find_attack >= revert, the #39 cap. Fallback should be about 1% of turns. Nothing is decided on #47.

**Frequency:** No whole-order measurement. #41 changed the TURN reason on 0.16% of normal turns, but play diverged in 54 of 64 games. Fall-through past every producer was 9.3% of normal turns (map-balanced, v30), against the ~1% target.

**Impact:** Unknown. No analysis names the order as a cause of losses. The one hypothesis (on Devil, explore runs before probable) was never checked against turn logs.

**Edge cases:**
- Distress obey stays first.
- The pocket tag countdown runs before attacks.
- Merge-suicide has no team-size check (1053589).
- Portal yield must run before any move.
- The tail-attack child obeys with no gates (about 59% of tail splits killed, local).
- Chase has no end checks.
- Split runs before route and pearl.
- The queen's split runs before route, with the slot reserve.
- The no_pearl short-circuit is only valid right after routes::plan.
- The pearl veto and explore blacklist must keep firing.
- CPU.
- Queen early distress must stay after the chain.

**Recommendation:** Keep open as a user design item.
1. Read-only map of the order (file:line, trigger and check level per step).
2. On the v40 re-run bench, count per step: how often it fires, deaths within 2 rounds, and how often a lower step had a passing plan.
3. Bring the user 2-3 concrete order questions from that data.

Also ask whether #41 covers "simpler check", and close #41. This ranks below the measured levers.

**Verifier corrections:** Provenance is the walkthrough session. #41 is not shown to deliver "simpler check". Tail hit rate is about 59% (local). 9.3% is all fall-through on v30, not only fallback. The 7/8 chase result is old and local.

### #51 fix/ Remove Sprint_attack_max_steps
**Intuition:** The engine has no sprint step limit: free steps, then one segment per paid step. The bot pretends every sprint is at most 5 steps (SPRINT_ATTACK_MAX_STEPS = 5). So tiles an enemy reaches in 6+ steps look safe, and we never try kills that need 6+ steps. Intended: reach is whatever the dragon can actually pay for.

**Valid?** Yes, on main 11a4477. The cap is read in attacking.cpp:30/209/225, safety.cpp:253/297/338/378 and defense.hpp:31. In v40, 24 enemy rams on our dragons landed on step 6-12, all on the move's final step, and 8 of those killed our queen. None of our 8,760 kills went past 5 steps.

**Already implemented:** Nothing. R0.5 removed DEFENSE_MAX_STEPS, but its flags still go through the capped reach_steps. The paying rules are already modelled, so dropping the cutoff leaves length as the natural limit.

**User decisions:** None on #51. Precedent: in R0.5 the user replaced an arbitrary cap with free_steps. ask-before-changing-mechanisms applies, including the unknown-enemy length (now 4×5 = 20).

**Frequency:** v40, 198 games:
- 1,608 of 2,122,170 enemy moves (0.08%) were longer than 5 steps.
- 24 of 4,289 rams (0.56%) on our dragons, in 17 games.
- 8 of 115 queen rams (7%), in 8 games; on step 6-7, by killers of length 6-13.

Unmeasured: whether those deaths were avoidable, and how many 6+ step kills we skipped.

**Impact:** Low. Even if every queen death were avoidable it is about 2-4 games out of 198, and avoidability is unmeasured. There is real downside: an unknown head assumed to be length 20 could reach about 23 steps and flag nearly every tile, raising fallback.

**Edge cases:**
- Decouple the unknown-enemy length from the cap.
- Change reach_steps and reach_set together.
- Natural-limit rules: free steps from the length at move start, paid steps only above length 2, +1 per pearl, kelp and unlinked portals stop the search.
- NO_REACH must become a large sentinel.
- Tail-attack CPU bounds.
- Attack-side `_sprint` and find_trade's payoff.
- CPU: run cpucheck.
- Tests that bake in the cap.
- A child split off in the same round (one of the 24 killers was one).

**Recommendation:** Keep open and measure first.
1. On the re-run bench, take the 8 queen deaths (1374597 r153, 1374706 r444, 1379044 r127, 1380091 r397, 1381230 r33, 1381236 r101, 1381291 r410, 1381679 r490). For each, check whether a payment-bounded reach would have flagged her chosen tile and whether an unflagged alternative existed.
2. Count the extra flags and fallbacks per 100 queen turns.

If the user wants the change, the minimal version is: drop only the `j == max_steps` cutoff, give the unknown length its own constant, make NO_REACH a large sentinel, and treat the attack side as a separate choice. Then run cpucheck and judge on the ladder.

**Verifier corrections:** The doc path is bots/ourbot/docs/strategy/attacking.md. Main is 11a4477. All 24 rams hit on the final step, and one killer was a child split off that same round.

### #38 A very special case for last turn
**Intuition:** On the final turn, getting trapped no longer matters. Only the queen's length and the longest dragon's length after the turn count (tiebreaks: queen, then longest dragon, then total). Today the bot skips dead-end pearls, keeps the queen inside her 1-tile bubble, and can even split on the last turn. The ask: on the final turn drop the way-back checks, eat as many pearls as free steps reach, and never split. A collaborator also suggested eating 2-3 pearls before any forced head split.

**Valid?** Yes, on main 11a4477. Nothing looks at the final round; MAX_ROUNDS is only used by merge, now over the last 125 rounds. A scan of 201 round-limit ladder games:
- Our queen was alive in 78 and missed reachable pearls in 35.
- Our longest dragon missed reachable pearls in 102.
- Our longest dragon split on the last turn in 12.

Game 1061224 was lost 65 vs 64 on the longest dragon.

**Already implemented:** Nothing for the last turn. Related: POCKET routes, the #36 early split and the endgame merge.

**User decisions:** None. Ask before switching off the user's room vetoes, even for one round. Sure-trap was declined and #39 rejected.

**Frequency:** 201 of 398 ranked games reach the last turn. There are 4 candidate flips (upper bound, about 1% of ranked games): 1285287, 1313982, 1328358 and 1328405, the last one a win on tiebreak 3 (total length). No game would flip on queen length; the margins were 2-31. The wider idea is unmeasured.

**Impact:** Low. At most about +1 point of win rate, with near-zero risk if enemy checks stay. The wider idea overlaps POCKET routes and risks a blocked follow-up split (6.4% of POCKET splits are blocked, and about 90% of those dragons die).

**Edge cases:**
- Confirm whether the final `now` is 499 or 500.
- Keep enemy checks (E1/E4).
- Lift the queen's bubble only on the last turn, within free steps.
- No split while any legal move exists.
- Decide which dragon is decisive; tiebreak 3 helps too.
- Contested pearls.
- Cap the DFS (free steps can reach about 19).
- The wider version needs a guaranteed next-turn split.

**Recommendation:** Keep open. With the user's go-ahead, build only the minimal last-turn version for the queen and the longest dragon: no split while a move exists, and a max-pearl sprint with enemy checks only. Confirm `now` from a DEBUG log first, and evaluate on ladder replays. It is cheap polish, not a priority. Track the "eat before a forced head split" idea separately and measure it first.

**Verifier corrections:** Main is 11a4477 and MERGE_ROUNDS is 125. Line cites updated. 4 flips, not 3, with 1328405 a win. Queen margins are 2-31. Round numbering stated precisely.

### #44 Queen fallback steps into a sure kelp pocket instead of holding + distress while an ally blocks (match 1113777)
**Intuition:** The queen's only legal step led into a 1-tile kelp pocket. Another side was blocked only by an ally's tail, which was about to move. Fallback took the step because it treats allies like kelp. She then did a maximum split and died. Her distress was sent from her new head inside the pocket, so it named nobody. Intended: hold (a small split passes the turn), send distress from her current head, and walk out next round.

**Valid?** Yes, on main (v40):
- `_fallback` steps on any legal direction.
- DEAD_END becomes a SPLIT only when an enemy is flagged.
- Tier 2 cannot make an ally-held side legal.
- Early distress uses the post-move head.

**Already implemented:** Nothing fixes this. Related: the #34 max split and escape split, early distress, the queen-slot reserve, targeted distress and tiers. The unmerged fix/queen-sure-trap spec (declined) is essentially this fix. qstarter's check flags 1113777 r190 and 1114339 r103.

**User decisions:** The user declined 1056421 on 2026-10-04 ("actually not going ahead with this change"). On 2026-10-05 the user asked for #44: "it should have sent the distress signal but it went into a for sure trap instead". That endorses the narrow hold-and-distress case, but no option has been chosen.

**Frequency:** v26 bench: 2 of 52 queen deaths (1113777 r190, 1114339 r103), which is the full count for that bench. The other 3 fallback self-boxes are #40-type corridors where split 2 is also dead. 1 local case. In v40 at most 4.

**Impact:** Low. About 2.6% of games. The max split already saves L-2 length in a child (28 of 30 in 1113777), so only the queen is lost, which matters for the round-limit tiebreak. We won 1113777. Well under 1 game per 100.

**Edge cases:**
- Sure trap means a max_age -1 room search returns NO_WAY_BACK; fog or an unknown portal is not sure.
- Hold only if another side is held by a dragon.
- Enemy blockers are already handled.
- Use may_split(ct, 2, true).
- Decide what to do when no split is possible.
- Targeted distress costs dragons: 52 of 86 named allies were dead within 2 rounds.
- `_least_risky` scope.
- No double distress.
- Cap repeated holds (each costs 2 length).

**Recommendation:** Keep open, pending the user. The smallest fix is queen-only, in `_fallback` before queen_turn.cpp:173-175: if the step is a sure trap, another side is dragon-held, and may_split succeeds, then split 2 and send distress from the current head. Present it as the narrow form of declined 1056421 item 3, now requested in the user's #44 wording. Offer qstarter as the alternative so the fix isn't built twice. Priority is below early head-on queen deaths.

**Verifier corrections:** 2 of 52 is the full bench count. The dragon-side condition is supported by the re-run logs.

### #48 Safety check analysis
**Intuition:** "Similar to #40": find moves that left a dragon, mainly the queen, with no legal move and no enemy involved, and name the blind spot that allowed each. Because it was filed 53 seconds after #47, it may also mean a design review of the whole safety-check suite.

**Valid?** Partly. The blind spots are on main: TRAIL_GAP=1, pearl-blind Search::run (#55), and none of #40's rules. Much of the analysis already exists (the #40 report, 1072691, #44, qstarter, the v24 nva.md, why41, #50), so this would largely repeat it.

**Already implemented:**
- #45, #41, room-40, #28, R0.5, the queen rescue mechanisms, tiers.
- Reverted: #46 and the queen's allies-open default.
- Documented but not built: #40, #55, #60, #44, qstarter, #50.
- Not done anywhere: systematic tagging of no-legal-move deaths by the turn reason and check that let the move through.

**User decisions:** Declined: sure-trap ranking, loop leftovers, the #39 cap, #46, the find_attack >= revert. Tier 3 was removed by the user. Pending: qstarter, #44, #40, #55, #50, #60. Nothing on #48 itself.

**Frequency:**
- v26 bench: 8 of 52 queen deaths were self-boxes (6 after fallback, 1 explore, 1 portal).
- v23+v24 (135 games): 27 queen no_valid_action deaths (6 in 1-wide dead ends, 9 at the 64 cap, about 12 boxed by dragons).
- v40: 10 queen no_valid_action deaths, not classified.
- Normal dragons walking into dead ends: 0.33 vs 0.28 (near parity).

**Impact:** Low. Most queen deaths are rams. 6 of the 8 bench self-boxes went through fallback (a ranking question), not room-check false passes; strict false passes are about 1-2 of 52. Game-level effects of the candidate fixes are unmeasured.

**Edge cases:**
- Separate the death classes: room-check pass, fallback pick, ally box, enemy box, 64 cap, merge suicide.
- Exclude local-map artifacts.
- Pearls on search paths.
- Forced steps.
- _room_search is shared by many callers.
- TRAIL_GAP is used up by a single pearl.
- The plan end is checked but only step 1 runs.
- -1 tails.
- Respect the declined ranking.

**Recommendation:** Keep as tracking, or close as covered by #40, #44, #55 and #60 with links to the existing analyses. Implement nothing under #48 itself. If the user asks for the analysis: on the re-run bench, tag every v40 queen no_valid_action death and a sample of normal dead ends by turn reason, room code and fallback, then count which fix would have prevented each.

**Verifier corrections:** v40's 10 deaths are unclassified. 6 of 8 bench self-boxes came through fallback. "1-3 games per 100" is a guess. The design-review reading was added.

### #55 Room search ignores pearls eaten on its own paths: own tail frees too early, tail chase can pass wrongly
**Intuition:** Eating a pearl stops the tail for a turn. The room search and the path planners assume the tail moves every step, so in tight pockets with pearls they free our own body tiles too early. That can report ROOM where the dragon will box itself in. Worse, the planner can route step 2 onto the tail right after eating on step 1. Intended: each searched tile carries its pearls-eaten count, and own-body tiles stay blocked that much longer. This extends the #45 rule.

**Valid?** Partly. Search::run never reads pearls; can_enter, A* and the trail goal have no pearl term. The issue's headline example is off by one: a single pearl at gap 1 leaves a margin of 0, which is legal and sustainable. A wrong tail-chase pass needs 2 or more pearls, or a pearl spawning on the trail. The tile over-count and the real-body planner case (step 2 onto the tail) do fail with one pearl; this was reproduced in local Tower Defense games.

**Already implemented:** Nothing. Related: #45's body_after, which grows the final body only; the sprint simulation, which does model eating; the qstarter proposal; #46 (reverted, a different mechanism).

**User decisions:** Nothing decided on #55. It is consistent with the #45 rule. Offer it separately from qstarter, whose end-of-turn check overlaps the declined sure-trap ranking.

**Frequency:**
- The room-search part is unmeasured.
- Real-body path case: 2 of 21 queen deaths in 138 local starterbot games.
- Ladder: 0 to 1 of 52 (1114351 is ambiguous).
- Upper bound for normal dragons: the dead-end deaths that are near parity.

**Impact:** Low. A correctness fix in the spirit of #45, not a measurable win-rate lever.

**Edge cases:**
- Per-node count = parent + probable_pearl(tile, now-1+t), taking the minimum over equal-distance parents.
- New block rule: L-k+P > t-1. New trail rule: (t-1)-(L-k)-P ≥ gap.
- Change the real branch, can_enter and A* too.
- BLOCKED parent tiles stay blocked.
- -1 tails.
- Fog undercounts P.
- Pearls eaten by others make the search pessimistic.
- A pearl on a portal exit counts.
- need keeps the starting L.
- The cache state belongs in the Search.
- This is the hottest loop: run cpucheck.
- pt_* tests need updating.

**Recommendation:** Keep open and measure first; correct the example on the issue.
1. Add a logging-only counter in a lab copy, on the re-play bench, counting how often _room_search's code and find_nearest_pearl's first step flip when pearls are tracked, split by queen and normal dragon.
2. Re-run the 2 qstarter games, and confirm 1114351.

If flips are non-trivial, do one branch after the user confirms, and judge it on the ladder.

**Verifier corrections:** Ladder evidence is 0-1 games, not 1. The off-by-one is stronger: one pearl never makes the tail chase wrong.

### #37 Defense from an agressive enemy having an attack strategy like us
**Intuition:** In a head-on collision both dragons die and the drops go to whoever eats them. Two parts:
- Attack: ram even when we are equal or longer, if an ally is near to eat the drops.
- Defence (the title): a lone dragon of ours should avoid a longer enemy whose ally is near.

Today normal dragons fear only strictly shorter enemies.

**Valid?** Partly. The attack half is done (find_trade). The defence half is missing: under E1, heads with our length ≤ theirs are skipped, unknown lengths are skipped, and nothing looks at enemy allies or our isolation. The queen uses E4.

**Already implemented:** find_trade (c051072, on the ladder from v25). v38's >= change was reverted to > 0 (2c33b44). find_tail reuses the payoff formula. Nothing for defence; E2 exists but is unused for normal dragons.

**User decisions:** The user picked "Both", attack first, defence deferred and still pending. The user reverted find_trade's >=, and declined a find_attack >= revert on 2026-10-08 (don't re-propose). The #26 tie rule is the user's design.

**Frequency:** v30 losses:
- Enemy rams per game: 39.0, 42.0 and 28.4 for tier-1, tier-2 and control.
- About 78% of rams are by equal or longer enemies, the case E1 ignores (about 21-31 per game).
- Capture per ram: -1.24 to -1.70. Their team eats 60-68% of the drops.
- Net pearls before r150 from their rams in elimination losses: -15.6 to -19.8.

The targeted sub-case (enemy ally near, our dragon alone) is unmeasured.

**Impact:** Low, with medium certainty. No estimate exists for this case. Collision deaths are near parity (0.85 vs 0.78). 94% of our turns are at length 2-3, so fearing equal or longer heads could cut eating and raise fallback.

**Edge cases:**
- Keep the gate narrow: reachable, enemy ally near, no ally of ours in view.
- Mirror the payoff from the enemy's side.
- Decide on unknown-length heads, and on sonar-reported or portal-hidden allies.
- Keep enemy_check and enemy_check_pre and their cache consistent.
- Leave the queen on E4.
- Fallback must stay at or below about 1%.
- Trades still run first.
- #26 tests must follow.
- Ties included or not is the user's call.
- Judge on the ladder only.

**Recommendation:** Keep open, narrowed to the defence half, and measure first. Extend lab/attack_ge/h2h.py on 19836-v40 to split enemy rams by length, by whether an enemy ally is within 7x7, and by whether our dragon has an ally in view, and record who eats the drops within 10-30 rounds. Only if the targeted case is large with clearly negative capture, ask the user to design a level between E1 and E2. It ranks below queen survival and feeding the queen.

**Verifier corrections:** C5 is the opposite case, so there is no estimate for #37's defence case. The issue comment says "longer" enemies; including ties is the investigator's extension.

### #62 Child task walk reaches its target only 12-13%, so v37's target memory doesn't move the children
**Intuition:** After a split, the parent sends the child a fog target so siblings spread out. v37 stopped sending siblings to the same box, but children rarely arrive. The walk ends as "wall" (own body), "blocked" (dragons for 5 turns) or "late", and it runs only when no split, route or pearl is available. Intended: children reach their targets or keep working toward them.

**Valid?** Yes, unchanged since v37. A re-parse of the DEBUG replays:
- mem2: 2113 walks; 103 reached (4.9%), 278 wall, 340 blocked (325 of them dragon cut-offs), 110 late, 1223 died with the walk open.
- base: 2391 walks; 5.5% reached.

The issue's 12-13% counts only walks that logged an end.

**Already implemented:** Child task (0966f73), r3 retarget and portal rule, the 2x time cap, the ray gate reverted in v32, memory (03c64b6). Not covered: the #61 loop, any blocked-handling change, logging the blocker's team, child survival.

**User decisions:** #62's questions are pending, and so is #61. Keep the 8x8 box; 16x16 and next-cluster were declined. The time cap is 2x. #46's gridlock lesson matters for any "wait for the sibling" fix.

**Frequency:** Local, 14 games per arm vs v34:
- mem2: 4.9% reached, 13% wall, 16% blocked, 5% late, 58% died with the walk open (median 8 rounds after hearing the target).
- base: 5.5% reached, 55% died open.
- Ladder proxies v36 vs v37: sibling distance 7 on both, siblings within 4 tiles 30% on both, r50 coverage +3.1 points for v37.

**Impact:** Low, closer to unmeasured. v37's coverage gain was win-neutral (30% vs 29%). The child task as a whole was part of the v31 bundle behind v32's jump (55% vs 36%), which cannot be separated from R0.5. v37 also had fewer early deaths (19.3 vs 24.9 per game). The mid-walk deaths point at child survival (why41's newborn / no-legal-move lever), not at the walker.

**Edge cases:**
- Own-body pocket (#61).
- 2-tile children end far walks as "late".
- Waiting for siblings can repeat the #46 gridlock.
- Pre-emption by routes and pearls while the deadline keeps counting.
- "Reached" means the target is in view.
- An unknown portal on the region edge stays "blocked".
- Retarget depth.
- Enemy-starter exclusion before r75.
- CPU, about 50M on split turns.

**Recommendation:** Keep as an umbrella; don't fix the walker on its own yet.
1. Correct the denominator on the issue: about 5% of all walks reach the target.
2. The user decides whether the child task deserves more investment.
3. If yes, the cheapest step is #61 option 1. Add a DEBUG field naming the blocker's team before designing any blocked fix.
4. Route the child-death finding to the why41 newborn work, and fold the wall part into #61.

**Verifier corrections:** Death timing is median 8 rounds after hearing the target. "Died while the walk was open" includes route and pearl turns (14,967 route turns vs 10,490 walk turns), so it is not evidence that walking kills children. Line cites updated. Ladder context added.

### #50 escape_check tests only one direction, so good pocket routes are dropped
**Intuition:** A POCKET route walks into a dead end, eats, then splits so the rear walks back out. escape_check tests only the first free direction from the old tail, and gives up at an unknown portal. If that one tile is a tiny dead end, the route is dropped even when a turn leads to open space. Intended: accept the route if any first step passes, as split_trapped does.

**Valid?** Yes. safety.cpp:156-206 runs one room search and then breaks unconditionally, and also breaks on -2. The only caller is routes.cpp:276. pt_safety.cp:1261 pins the current behaviour.

**Already implemented:** Nothing, only a measurement comment on the issue. split_trapped runs at splitting.cpp:31 and normal_turn.cpp:281-282, not at the final trapped POCKET split (normal_turn.cpp:259-263). Not filed: the reverse error (dragon-blind "can escape" answers) and the missing split_trapped at the final split.

**User decisions:** No decision on #50. The 2026-09-30 user decision says escape_check ignores other dragons on purpose, so any dragon-aware change needs approval. Nothing is declined.

**Frequency:** v27b re-run bench, 52 games:
- Wrong "can't escape" answers: 1,619 of 58,928 uncached calls (2.7%), which is 38% of all "can't escape" answers.
- The fix would change the route in 1.7% and the first move in 0.66% of about 27,156 plan() calls, so about 0.08% of normal turns.
- Reverse error: 18.6% of 1,792 POCKET children died within 10 rounds.

These numbers predate v31.

**Impact:** Low. Extra POCKET routes could add blocked splits (6.4% are blocked, about 90% of those die), so the net effect may be zero. The bigger nearby lever (dragon-blind answers plus the missing split_trapped, about 6 child deaths per game) is unmeasured and touches a user decision.

**Edge cases:**
- -2 portal: `continue` (conservative); make this a deliberate choice.
- Keep the body test on the back direction.
- neck < 0.
- Pass rule unchanged; R3 never reaches escape_check.
- L<4 and -1 tail guards stay.
- Grow the child for a pearl on its first step.
- Cache key unchanged.
- CPU: up to 3 searches per call.
- Don't use a union search (207 false yes answers).
- Rewrite the pinning test and add 4 new tests.
- Route ranking can flip from FOG to POCKET.

**Recommendation:** Keep open, low priority. If approved, do the per-direction fix on its own branch with the tests, and check that new POCKET children don't die above the 18.6% baseline. File the dragon-blind / split_trapped problem separately for the user's call.

**Verifier corrections:** split_trapped has two callers. The queen at R3 never reaches escape_check.

### #42 Sprint: move pacing (don't end on an unspawned target pearl) out of sprint into the callers
**Intuition:** Pacing stops a dragon ending its move on a target pearl tile before the pearl spawns, which would block the spawn. The user's comment: "Pacing should be ensured from where the the command was sent not here". This is an ownership change. Two nearby gaps: only the end tile is paced, and a blind portal end empties the plan instead of shortening it.

**Valid?** Partly. Pacing still lives in plan_turn (movement.cpp:346-347). Some of the issue text is stale: `_end_ok` and the dirs[0] override were removed by #41, and an empty plan now triggers a re-rank. Mid-sprint crossings are still unchecked. Through the blind portal end, pacing affects dragons of every length.

**Already implemented:** FAIL_PACING via #41 (v30). Not done: moving pacing to the callers, the mid-sprint crossing check (F6b), caller-side arrival timing, and the spawn-blocking ideas (a) and (b).

**User decisions:** The issue says no implementation until the user confirms a design. #41's choice kept #42 out of scope. Spawn-blocking fixes are pending.

**Frequency:** v30 re-plays:
- Route re-rank on 5.4 of every 1000 normal turns. Skipped-candidate lines: 3,581 room and 2,531 pacing.
- 38 pearl re-rank turns, all pacing.
- 19 of 13,992 deaths (0.14%) followed a pacing re-rank, 18 of them on the Portals map, all L2-3. Causation is not shown.
- Spawn blocking (v34): 10.5% of attempts, about 80 slow-tile blocks per game.

**Impact:** Low. A pure move changes no moves. Refusals just pick another option. Eating and blocking are at parity.

**Edge cases:**
- Multi-target routes need hold or trim at the first unspawned target, and must not count that pearl as eaten.
- The blind portal end.
- Stage B order.
- The queen's bubble and R3.
- Pearls that appear between planning and sending.
- Never-spawn tiles.
- A dragon cannot stand still, so a "hold" must be a detour or shorter sprint.
- The {} producers must not gain pacing by accident.
- Tests must move with the rule.

**Recommendation:** Keep open, low priority, and ask the user to update the issue text. Don't do a pure move. Read-only first: split the v30 pacing RERANK lines by producer, by blind portal end vs k≥2 shortening, and by queen vs normal. Check the Portals cluster (1258315, 1259809) for a real loop. If it is negligible, close the issue or fold it into a caller-side spawn-timing issue.

**Verifier corrections:** Pacing has been counted (it was not unmeasured). It reaches all lengths through the blind portal end.

### #59 Portal check
**Intuition:** If one of our dragons sees another dragon going into a portal, it should not take that portal, so dragons don't pile up on the far side. Our own body doesn't count. Today the bot judges portals only by the probe echo.

**Valid?** Partly. The premise holds: 2,538 portal deaths on v40 (4.6% of our deaths), and the signal is unused. But the signal does not predict deaths:
- K=1: flagged crossings die at 6.2% vs 8.2% unflagged.
- K=3: 7.8% vs 8.0%.
- K=10 over the whole portal pair: 8.9% vs 7.3%.

The probe separates well: 29% of level-1 crossings die vs 1.3% of level-0.

**Already implemented:** The portal probe (#30, 4a9ab63), the probe blacklist, the #41 blind-step rule; the queen crosses only as a last resort. Not covered: the "seen going in" signal, and level-1 step-aside for L≤3 (crossing there is the user's design).

**User decisions:** On 2026-10-03 the user chose "Dragons seen going in: c) (not used)". Filing #59 reopens that. Small dragons crossing on level 1 is the user's choice. #13 is shelved.

**Frequency:** 31,731 first-step crossings in 163 portal games; 2,538 deaths (12.8 per game); 92% at length 2-3; 71% hit an ally body on the exit tile. The real hole is level 1 at L≤3: 2,061 deaths against 4,803 safe crossings, a 30% death rate.

**Impact:** Low. The rule cuts deaths and safe crossings in proportion, so it is neutral to negative. Portal safety matters somewhat (probe local A/B 28-14), but the ladder link to wins is unmeasured.

**Edge cases:**
- The far side is invisible.
- Following a tail through the same edge is the safest crossing.
- Define "same portal".
- Sighting memory needs an expiry.
- Don't block the queen's last resort, level-2 suicides, or pocket and child-task portal paths.
- Keep the own-body exemption.
- Avoid livelock.
- Second-order crowding is unmeasured.

**Recommendation:** Don't implement as written. Show the user the numbers. They choose between closing #59 and turning it into a question about level 1 at L≤3 (2,061 deaths at 30%), measured on ladder re-runs. That rule is the user's own, so don't re-propose it unasked.

**Verifier corrections:** The queen can cross as a last resort, so "no queen portal deaths" is unverified. Crossings come from 163 games, and 5 of the 198 games were v39. Second-order crowding is unmeasured, which keeps confidence at medium.

### #54 weird behaviour from the enemy check
**Intuition:** In scrim 1201749 (v29) our length-3 dragon ate a pearl next to an equal-length enemy, became length 4, and was rammed next round; the enemy's ally ate the drops. The enemy check ignores ties, so eating next to a tied enemy is never blocked.

**Valid?** Partly; it works as designed. safety.cpp:495 and :547 skip heads where our length ≤ theirs (E1). This is exactly the case the user approved in the #26 spec. The queen (E4) is unaffected.

**Already implemented:** #26 (dd1655f) and #41 (E1/E4). #23 is the reverse failure: fearing ties caused circling with zero pearls.

**User decisions:** For #26 the user explicitly chose to keep eating at L = E ("yeah"). The issue was filed by rudraksh168 with no reply from the user. Changing the tie rule needs the user.

**Frequency:** v40, normal dragons:
- 99 deaths where we had become longer after a tie (81 after eating), 406 segments: about 0.5 deaths and 2 segments per game. 4 queen deaths.
- Tie-exposed eats happen about 22 times per game; only 1.27% are rammed, against 11.5-11.8% without eating.
- Ties that ended in a ram: about 1,470-1,490 in total.

**Impact:** Negligible.

**Edge cases:** Turn order, paid sprint reach, unknown lengths, multi-pearl sprints, opponents that ram ties anyway, #23 circling, the queen staying on E4, and the drops after a trade.

**Recommendation:** Close as working-as-designed, citing the #26 spec row and these numbers. Optionally re-check tie-exposed eats with a real reach check that includes kelp.

**Verifier corrections:** Main is 11a4477. The tie-ram total is 1,470-1,490, not 1575. The punished rate is 0.75% on the 40-game re-run.

### #39 Dragon splitting based on number of dragons remaining
**Intuition:** At 63 dragons no normal dragon can split, because the last slot is reserved for the queen. Long dragons in dead ends then die with no valid move. Suggestions: stop routine splitting at some team size, cap pocket routes at about 60, or merge dragons mid-game to free slots.

**Valid?** Partly. may_split refuses non-queen splits at 63, and rule-1 splitting is not capped by team size. v40: 2493 len4+ no_valid_action deaths at team 63+ vs 210 below. Caveats:
- The cited moment comes after rule 1 has already stopped.
- The deaths are mostly len 4-9 churn.
- The cap remedy was tested and lost.

**Already implemented:** SPLIT_UNIT_CAP 58 was merged and then reverted (a194daf); the code survives on feat/split-cap-39. POCKET_MAX_UNITS 60 is live since v33. The queen-slot reserve is kept. Not done: a mid-game merge, or a slot reservation for exit splits.

**User decisions:** The cap was REJECTED: "the results clearly show that it is not good to push this bot ; so we wont push it". The len-2 suicide rule was declined. The pocket cap applies only when planning a route, by user choice.

**Frequency:** v40:
- 41 of 198 games (21%) reach 63.
- 2493 len4+ deaths at 63+ vs 210 below, plus 3248 len2-3 deaths at 63+.
- By length: 1701 at len 4-5, 627 at 6-9, 157 at 10-19, 8 at 20+; average 5.6 length lost.
- Mostly in rounds 200-349.

**Impact:** Low. Games reaching 63 are won 22/41 (54%) vs 53/157 (34%), so reaching 63 is a sign of being ahead. r500 is decided by queen length. Locally every cap lost (pooled 77-103). The pocket cap showed no ladder win effect.

**Edge cases:** Conditional splits still fill the team to 63. Exit splits planned at 61-62 can be blocked. Keep the queen reserve. Freeing slots risks elimination (1053589). Count child deaths. capcount counts deaths, not blocked splits.

**Recommendation:** Close with a comment giving the rejection, the live pocket cap and the v40 numbers. A mid-game merge to free slots would be a new issue, possibly part of the feed-queen merge; that is the user's call.

**Verifier corrections:** v40 has now been measured. The win correlation was added. The recommendation was updated to match.

### #21 Exploration
**Intuition:** An umbrella issue from the botv5 era: "why our exploration is less". It names two concrete bugs: a dragon circling a pocket because two pearl finders disagreed (870468), and a blind first move (876987). A collaborator's comment ("tier two. Remember, Pearl") is unclear.

**Valid?** Obsolete.
- The circling is fixed by the pearl veto (377834a, 0b1f6b5), confirmed with no circling in a 2026-10-04 re-run.
- The blind first move is fixed by #9 (adc9652).
- why41 shows parity: 50% of the map seen at r41 vs r40, and territory within 0.4 points at equal dragon share.

**Already implemented:** Pearl veto, the first-turn planner, explore sticky target plus blacklists (d171d75, 1e618c3), probable pearl, the explore ally penalty. Not done: analysing 868662 (now obsolete evidence), the declined loop leftovers, the Portals follow-up A/B.

**User decisions:** Veto option 2 was chosen. Loop leftovers were declined ("im not doing this"). Radius 60 was a regression, and the user is designing a new strategy. The Devil centre-farm fix is pending. No decision on closing.

**Frequency:**
- Non-queen circling runs went from 128 to 68 after the veto (local).
- Loops are 0.81% of dragon-rounds (botv8).
- Queen explore loops: about 22% before room-40, and 8.5% → 1.2% with explore-target against room-40 (lab).

**Impact:** Negligible. why41 rates exploration "(0)". The only adjacent signal is r50 spawn territory (AUC 0.70, maybe about 3 R325 losses if causal), which is an opening question.

**Recommendation:** Close, linking the fixes and why41 §2. Ask rudraksh168 about the comment first. Future work belongs in a new issue tied to the Devil centre-farm decision and the user's own strategy.

**Verifier corrections:** The queen loop numbers were clarified (22% is pre-room-40). The death-rate wording was corrected.

### #49 Test maps for early push: wrap shortcut, walled centre, each symmetry, jams
**Intuition:** A request for small hand-made maps to test each rule of the planned "early push", where young dragons walk to their birth tile's mirror midpoint until r60.

**Valid?** Obsolete. The push shipped in v29 and was reverted (fbb5501 / 4ff0b53). The code exists only in tag v29, and the maps were never built.

**Already implemented:** The spec is marked REVERTED. The code is in v29 only. A lab/earlypush DEBUG check was done on real maps. The child-task walker reuses the push's crossing code.

**User decisions:** The user shipped the push, then reverted it on 2026-10-06: "we need a more robust strategy". Nothing on #49 itself was declined.

**Frequency:** n/a. The push did move heads closer to the centre (21.2 → 17.1 at r20-39).

**Impact:** Negligible. W-L was 38% for both versions. On centre-poor maps, spawn share fell 9.2 points and win rate 22.5 points. On Devil, 7 of 9 v29 queens died before r60.

**Recommendation:** Close as obsolete. Cases 5, 9, 10 and 11 could carry over to the child-task walker as a new issue, only with the user's go-ahead.

**Verifier corrections:** The spawn-share window is r<100, not r<40.

### #57 Feat/Queen considering friendly dragons to not block it
**Intuition:** The queen used to treat all allies as walls, so she saw no room among allies even though distress can clear them. Intended: treat ally tiles as room she can free, then clear them with distress.

**Valid?** Obsolete, done in the narrowed form the user chose:
- allies_open applies at tier 2 in fallback only (safety.cpp:129-135, fallback.cpp:36-45).
- R0.5's certain_death treats allies as open.
- Defence ranking stays at tier 0, as the user asked.

**Already implemented:** ba791a6, eca7388, 7b8972b + 08eedd5 (v40). Left out on purpose: defence ranking, idle, routes, pearls, explore.

**User decisions:** The user asked for it, then restricted it: "dont apply tiers on explore ... dont apply it in pearl finding and route finding" and "idw any change in defense asw so this is only used in fallback". Tier 3 was dropped. The v39 revert recommendation was retracted.

**Frequency:** Queen deaths with an ally beside her head: 5/42, 5/44 and 4/~51 for v38-v40. v40 distress: the named square was clear in 86/86 calls. Caveat: v40's boxed queen deaths rose from 5 to 10, and it is unknown whether tier 2 was involved.

**Impact:** Low. No significant W-L effect across v38-v40 (all p > 0.2). Head-on rams dominate queen deaths.

**Edge cases:** Unsure allies die instead of moving; pearl growth; the 64 cap; allies leaving on their own; the cache split; tier 2 must not leak into escape_check; named allies die (52 of 86).

**Recommendation:** Close as done; don't re-widen. Optional, if the user asks: count tier-2 fallback picks and check the 10 boxed v40 deaths.

**Verifier corrections:** The v40 boxed-death rise (5 → 10) is named as an open, unresolved signal.

### #41 Sprint: explicit per-check levels passed by the caller (enemy / friendly / room)
**Intuition:** Sprint end checks had hidden fixed strictness bundles, and a refused sprint still sent its first step. The user wanted named levels, an explicit choice per caller, and refused paths reported back so the producer moves to its next choice.

**Valid?** Obsolete. Done: the E0-E4, F0-F1 and R0-R3 levels, the presets, fail masks, plan_turn and verified sprints, the override deleted (d6dcda9), and re-ranking in every producer.

**Already implemented:** feat/sprint-checks-41, merged as 2857048 and live as v30. S5 was reverted in a5f654a. Not covered: #42 pacing, chase's blind portal step (kept), the unlinked-portal probe step, Ruling 16 cleanups, and the full §13 measurement.

**User decisions:** The design was approved and the levels set by user rulings. The pearl veto and chase's blind step were kept. S5 was reverted on 2026-10-07. Nothing declined.

**Frequency:** Before: stage B rejected every end in 0.4% of sprint calls. After: play changed in 54/64 games, but the turn reason changed on only 0.16% of normal turns. The old override had fired 12.0 times per 1000 sprint turns.

**Impact:** Low; a sound structural change with a mostly neutral effect. Removing the override was death-neutral. The queen ate 8.2 vs 9.8 pearls per 100 rounds (confounded). The queen was dead in 52/75 games (69%), first series only.

**Edge cases:** Chase's blind portal step; the unlinked probe step; queen R3 refusals must re-rank, never override; the pearl veto; consistency with #42; partial ROOM routes (why S5 was reverted).

**Recommendation:** Close as done. Keep #42 open. Optionally file the chase blind portal step as its own issue.

**Verifier corrections:** 52/75 is 69%, from the first series only.

### #52 fix/ Queen same handling of R1 and R2
**Intuition:** The room check returns 0 (room), 1 (fog) or 2 (dead end). For the queen, fog was quietly rewritten into a dead end (under 25 tiles) or room (25 or more). The user: "also make this change that queen also outputs r0r1andr2 . and doesnt forcefully put 1-->2 masking". Return raw codes and let each caller decide.

**Valid?** Obsolete. 46e5549 (#41) removed the rewrite. Raw codes are now returned for every dragon (safety.cpp:102-140). The old queen rule exists only as level R2 where a caller asks for it.

**Already implemented:** Merged as 2857048, live v30-v40. The queen uses R3 for routes and pearls, R2 for explore, idle and fallback. Leftover, kept on purpose by the user: fallback ranks fog under 25 tiles together with dead ends.

**User decisions:** decisions.md:12 (2aee39e). The #41 spec quote "make R2 ; R3 where r2 is passing 25 room tiles and is fog after that". Sure-trap was declined. #44 is pending.

**Frequency:** The TURN reason differed on 0.06% of queen turns. R3 was the first change in 8 of 54 changed games. 2,144 of 12,679 queen route turns had R3 lines, 73% of them dead ends the old rule refused too.

**Impact:** Negligible; already live. The leftover is unmeasured.

**Edge cases:** Only relevant if the leftover changes: both fallback tiers; R2 also feeds the pearl veto, explore blacklist and split gating, so ask the user before changing R2.

**Recommendation:** Close as done by #41, with a comment citing 46e5549/2857048, safety.cpp:102-104 and checks.cpp:69-85. A fallback fog preference would be a new issue, measured first.

**Verifier corrections:** The decisions line is from commit 2aee39e. The R3 figure is 8 of 54 changed games.

### #46 Room timed bodies: our own small dragons gridlock each other (v26)
**Intuition:** v26 counted other dragons' body tiles as open once their tails were due to leave. In crowds of our own short dragons, each assumed the others would clear, while those dragons were boxed too, so the space never opened. Intended: our own dragons stay walls unless the owner can really move.

**Valid?** Obsolete. Reverted in 4ed3172, merged as 6acb243. No timed-bodies code remains. bodytrack::update still runs every turn (main.cpp:69) with no reader.

**Already implemented:** The revert shipped in v27b and is still in v40. The spec is marked REVERTED. Body tracking is kept as groundwork. Options 2-4 have not been designed.

**User decisions:** The user asked to "revert timed bodies and put a comment on the issue", and that is done. Consumers of body tracking are to be wired one at a time by the user. Options 2-4 are pending, not declined.

**Frequency:** v26:
- 22,087 moves (4.7%) passed only because of timed bodies.
- No-valid-move death within 10 rounds roughly doubled: 27.4% vs 12.9% on route moves, 21.0% vs 6.5% on explore moves.
- An ally body was next to the head in 71.8% of box-ins.

Zero now.

**Impact:** Negligible now. When live, the cost was real but confounded: the queen was not hurt, and v26's 26-45 record was mostly opponents and noise (p = 0.27).

**Edge cases:** Only if it returns: boxed-in allies, mutual waiting, eat and split delays, unconfirmed tails, the no-wait BFS, the queen's allies_open tier, escape_check unchanged, the cache key.

**Recommendation:** Close as done, noting that the revert shipped in v27b. If the user later wants a body-tracking consumer, option 2 (enemy cells only) is narrowest; spec it first and judge it on the ladder. Mention to the user, without acting, that bodytrack::update runs with no reader.

**Verifier corrections:** The issue comment predates shipping and says "not pushed". Shipping in v27b comes from git ancestry, so the closing comment should add it.
