# Spec: friendly check level 2, the shared last exit (rerank only)

Date: 2026-10-08
Branch: `feat/friendly-shared-exit`
Follows: `2026-10-02-friendly-check.md` (level 1, #16), `2026-10-06-sprint-checks-41.md` (turn plans and checks)
Evidence: `ladder_replays/_analysis/why41/nva_reasons/report.md` ("Follow-up: how the jams form") and `jam.md`

## What the user said (verbatim)

> alright, yes i want to implement this a second level of friendly check; which would never act as a strict check it
> will only be used to rerank the options. it would be used in routes pearl and explore.

On the queen ("Should the queen's routes, pearl and explore turns also use the shared-last-exit rerank?"), the user
chose: "Normal dragons only (Recommended)" ("Same scope as level 1: the queen's turns are unchanged").

After the detailed design, on (A) "should an unflagged fog pearl beat a flagged ROOM pearl?" and (B) "should the flag
outrank everything in the route key?":

> A yes B not everything in the route only the first step or sprint should get this flag and then it shd outrank
> everything .

## Why

On the v34 ladder re-plays, 63% of the boxes our own dragons close on each other pass through one state, the
**shared last exit**: a dragon ends its turn with one free side, and that tile is also the only free side of a
team-mate's head. Every other dragon moves once before this dragon's next turn, so the team-mate steps into that tile
(boxing it) or dies. When the turn had a choice (it started with 2+ free sides), the dragon that made the shared exit
dies boxed within 3 rounds 48% of the time, against 5.3% after an ordinary single-exit end. We make 3.6 of these per
1000 normal turns, the top teams 1.9.

## The flag

New `safety::shared_exit(const mapping::Map& m, const std::vector<int>& after, int now) -> bool`. `after` is our body
when the move ends, tail first, head last (as `safety::body_after` returns it). True when both hold:

1. **Our end has exactly one open side X**, with X a real tile (`X >= 0`). A side of our end head is open by the rule
   level 1 uses for an ally head's sides (`safety::_ally_heads`): `nbr != -1` (not kelp, not an edge never seen), not
   a dragon seen this round (`occ != 0 && last_seen == now`), and not a tile of `after`. Our own tiles that the move
   vacated are open (the self layer is not in `occ`). An unlinked portal (`nbr == -2`) is an open side but never X:
   one open side that is `-2` gives false.
2. **Some ally head has X as its only open side** after our move: for some `(h, open_)` of `_ally_heads(m, now)`
   (heads seen this round, the queen's ring rule included, the same per-round cache as `friendly_check`), `open_`
   minus the tiles of `after` is exactly `{X}`.

False when `after` is empty or its head is negative, when no ally head is seen this round, and when the ally's
remaining open sides are empty (that is level 1's box, already strict) or two or more.

New `movement::plan_shared_exit(m, body_tiles, head, plan, now, pol) -> bool`: the flag at the end of a non-empty turn
plan. The end body is `safety::body_after(m, body_tiles, <the plan's step tiles>, now)` (every pearl on the way keeps
the tail). It is false, without any search, when `plan.steps` is empty, when `checks::fog_ok(pol).friendly != F1` (the
queen) or when `!hp::FRIENDLY_CHECK`. It never sets a `checks` fail bit, and `plan_turn` never reads it: no sprint is
shortened or refused because of it.

## Rerank: where it is used

Only in `routes::plan`, `pearls::find_nearest_pearl`, `pearls::find_remembered_pearl` and `explorer::explore_dir`.
Each of these looks at its options in today's order and today returns the first acceptable one (routes: the best by
its key). The rule:

> **Return the first option today's order would accept that is not flagged. If every option it would accept is
> flagged, return exactly today's answer.**

So a producer that answers today still answers, with the same kind of move, and the turn never falls through to the
next producer because of the flag. A flagged option only loses to an unflagged option of the same producer.

- **find_nearest_pearl.** Today's order: the ROOM candidates in BFS order (the first whose plan passes), then the
  normal dragon's fog candidate (the first fog candidate whose plan passes, taken only if its first step is ROOM).
  New: the first ROOM pass that is not flagged; else the fog candidate if it is taken and not flagged; else the first
  flagged ROOM pass if any (today's answer); else the fog candidate as today.
- **find_remembered_pearl.** The candidates in order, the first whose plan passes and is not flagged; else the first
  flagged pass (today's answer).
- **routes::plan.** The flag is read only on this turn's move: the end of the route's turn plan (`TurnPlan.steps`,
  one step or this turn's sprint), never on the route's later steps, its pearls or its final end state. The
  comparison key gets that flag in front: `(not flagged, kind != FOG, score, pearls)`, highest
  wins, so any unflagged route that passes beats any flagged one, and among equals today's key decides. The early
  stop (`best->kind != FOG && est < best->score`) only applies when `best` is not flagged. The "not better: no turn
  plan needed" skip compares on today's key only when `best` is not flagged; while `best` is flagged, a candidate that
  loses on today's key still gets its turn plan, and wins if it passes and is not flagged. The budgets
  (`ROUTE_WALKS`, `ROUTE_CHECKS`) are unchanged. The `Route` gets a `shared` field (the flag of its turn plan).
- **explorer::explore_dir.** Today's order: the kept target (spec B), then the list. New: the first of these whose
  `_try` plan passes and is not flagged; else the first flagged pass (today's answer). `_record` (the explore target
  of this round) is called only for the candidate returned.

**Side effects stay as today.** Options are looked at past today's answer only to find an unflagged one, and those
looks change nothing. Once a producer is holding a flagged answer:
- pearls: no `veto.set` for later candidates (vetoes fire exactly for the candidates before today's answer);
- explore: no `_blacklist_dir` for later candidates (blacklists exactly as today), and the `rejected` set is still
  updated, since it only steers this turn's list;
- routes: the `checks` / `escape_fails` counters may count more end states (DEBUG and pocket bookkeeping only).

**Not changed:** `checks::checks`, `plan_turn`, level 1 and its callers, the child task (`childtask::act`), the
fallback, probable pearls, every queen turn, the order of the producers in `normal_turn`.

## DEBUG

Under `config::DEBUG` only, one line when the flag changes or meets an answer:
- `SHARED <producer> <round> <x,y> skip`: a flagged option today's order would have taken was passed over for an
  unflagged one (x,y = its target: the pearl, the route's first pearl, the explore tile);
- `SHARED <producer> <round> <x,y> take`: every acceptable option was flagged and today's answer was taken.

`<producer>` is `route`, `pearl`, `remembered` or `explore`. Routes and pearls use `checks::log`, explore uses
`explorer::ally_log`, as their RERANK lines do.

## Edge cases

- One acceptable option, flagged: taken, as today (`take`).
- No acceptable option today: none now (nothing new is accepted).
- The flag is read on the end of this turn's sprint (the plan's steps), not on the route's or path's last tile.
- The ally whose only exit X is may be our queen: it counts (her head is in `_ally_heads`).
- Two team-mates around X: true if either has X as its only open side.
- An ally head seen in an earlier round is not in `_ally_heads`: never a reason to flag.
- Our end with zero open sides is not flagged (the room checks handle boxes); with two or more, not flagged.
- A pocket-tagged dragon's route re-plan (`in_pocket`) uses the same rule (it is a normal dragon's route plan).
- CPU: one flag per accepted plan (four sides and the cached ally heads); extra plans only on turns whose first answer
  is flagged.

## Tests (`tests/pt_friendly_check.cp`, a "level 2" section)

`safety::shared_exit`:
1. Our end keeps one open side X, which is an ally head's only open side: true.
2. The ally head has a second open side: false.
3. Our end keeps two open sides: false. Zero open sides: false.
4. Our end covers the ally's only open side (level 1's box): false.
5. The ally head was seen in an earlier round: false.
6. A dragon seen this round on our other side blocks it (true); one seen in an earlier round does not (false).
7. A tile our move vacated counts as open for us (false when it is a second open side).
8. Our one open side is an unlinked portal (`-2`): false.
9. The ally is our queen: true.

`movement::plan_shared_exit`: empty plan false; the queen's policy false; `FRIENDLY_CHECK` off false; eating on the
plan's last step keeps the tail in the end body.

Producers (normal dragon unless named):
10. find_nearest_pearl: the nearer pearl's plan is flagged, the farther's not: the farther. Both flagged: the nearer
    (today's answer). The queen: the nearer. A candidate after today's answer is not vetoed while the producer holds a
    flagged answer.
11. find_remembered_pearl: the same first two cases.
12. routes::plan: the best-scoring route is flagged and a lower one is not: the lower one. All flagged: today's best.
    The early stop does not end the search while the best is flagged.
13. explore_dir: the first candidate's plan is flagged, the second's not: the second, and the recorded target is the
    second. Both flagged: the first. No blacklist entry from a candidate after today's answer.
14. Every existing test passes unchanged (level 1 and its callers are untouched).

## Delivery

One branch, atomic commits: this spec; `safety::shared_exit` + `movement::plan_shared_exit` + their tests; the rerank
in pearls + tests; in routes + tests; in explore + tests. Gate: `bots/ourbot/run_tests.sh`. Merged into main with
`--no-ff`; no upload unless the user asks.

Out of scope: the queen, the child task and the fallback; forced shared exits (an earlier move set them up); making
the flag strict.

## Result: reverted (2026-10-08)

Shipped as v45 (sub 20514, main 894b624). User after the analysis: "Revert this change ." Reverted on main; the code
stays in tag v45.

- Ladder, same 11 opponents: shared last exits made with a choice 3.56 vs 3.56 per 1000 normal turns (v44 vs v45),
  ally-closed boxes 0.77 vs 0.80 per 100 dragon-turns. W-L 43-87 vs 17-38.
- DEBUG re-plays (lab/ladder_review/sharedexit, 72 games each): 97 skips and 820 takes. In 8 of 9 flagged calls every
  acceptable option shared the flagged move. After a skip the dragon died boxed within 3 rounds 0-7% of the time, after
  a take 45-50%. 85% of the unflagged route/pearl/explore shared exits were across portals.
- No producer got measurably worse against the v44 control (bootstrap over games; 22.2 vs 22.1 deaths per 1000 turns).
- Adding fallback was measured and not built: about 2.4 real alternatives a game, about 1-2 dragons saved, too small
  to show in a 60-game test. Reports: ladder_replays/20514-v45/analysis/push-and-test/report.md.
