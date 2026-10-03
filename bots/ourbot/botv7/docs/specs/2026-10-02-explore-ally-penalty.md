# Spec: explore ally penalty — leave fog an ally is closer to (botv7, Phase 2 of issue #16)

Date: 2026-10-02
Branch: `feat/botv7-explore-ally-penalty` (worktree `../unsw_battlecode-explore`), off main 435e756 (friendly_check + pearl veto merged).
Issue: #16. Phase 1 (friendly_check) is merged: docs/specs/2026-10-02-friendly-check.md.
Status: implemented and merged into botv7 (user, 2026-10-03: "merge both into botv7"); results in §9.

## What the user said (verbatim)

> Okay lets implement this in phases with a full arena regression test in between each of the changes
> 1. friendly_check LEvel 1 implementation. (gets its full spec behavior questions etc.)
> 2. The exploration gets slightly penalized if you are going towards your friendly bots (also full spec and behavior analysis before implementing)
> Deffered for later :- Pearl target communication , Portal Collisions. (Also raise a github issue for portal collisions)

> start writing the phase 2 explore penalty spec and merge as is.

Earlier, about this idea (shape A3 "spread away from allies"): "3. i like this idea."

Answers to the questions asked before this spec:
- **What counts as "towards a friendly bot":** "The exploration target nearer an ally. this is only for exploration for now."
- **Size of "slightly":** "+3 steps (Recommended)".
- **Candidates:** "Keep 7, just re-sort (Recommended)".
- **Queen:** "No, queen untouched (Recommended)".

## Why (measurement, `lab/allycomm`, 2026-10-02)

- On about 78% of normal-dragon turns at least one ally head is in our 7x7 view, about 2.3 of them on average.
- Two of our dragons had explore targets within 2 tiles of each other about 24,000 times in 40 games vs botv4 (counted once per round per pair). That is duplicated work.
- Head-on stand-offs (two of our heads facing each other for 3+ rounds) happen about 5 times per 1,000 turns. friendly_check raised them by 7% (Phase 1 results §10).

## 1. The rule

`explorer.explore_dir` collects up to `EXPLORE_TRIES` (7) candidates and sorts them by `(distance, first step != heading)`. The change is to the sort only.

A candidate is **penalised** if its **target tile** is strictly closer to some **ally head in view** than to our head:
- **Target tile:** for a never-seen tile, that tile. For an unlinked portal side, the tile the portal is on (the crossing's start). For a crossing from our head tile, our head, so it is never penalised.
- **Ally head in view:** `m.ally_heads` (Phase 1: ally heads seen this round, ours excluded), **minus our queen** (an ally with id 0 or 1). She stays inside her 3x3 bubble and doesn't explore that fog for us.
- **Closer:** wrapped Chebyshev distance (dx and dy each counted round the board). `cheb(ally, target) < cheb(our head, target)`. A tie is not penalised.

A penalised candidate's distance gets `+ pol.explore_ally_penalty` (3 for NORMAL, 0 for the queen), once per candidate however many allies are closer.

The new sort key is `(distance + penalty, first step != heading)`. Everything else in `explore_dir` stays as it is today:
- the BFS and its stop at 7 collected;
- the `[:tries]` cut after sorting;
- the first-step checks (`can_move`, `enemy_check`, `friendly_check`, `safe_check`);
- the `rejected` set.

## 2. Policy field and hyperparameter

- **hyperparameters.py:** `EXPLORE_ALLY_PENALTY = 3`, the steps added to a candidate whose target an ally head in view is closer to (0 = off).
- **Policy:** a new field `explore_ally_penalty: int`, `hp.EXPLORE_ALLY_PENALTY` for NORMAL and 0 for QUEEN.
- With 0, or with no ally head in view (`m.ally_heads` empty, or only our queen), the sort is exactly today's and no distances are computed.

## 3. Behaviour walkthrough (what changes, what doesn't)

**Exploring (normal dragons): changes, only in which candidate is tried first.**
- **Two of our dragons near the same fog:** each now prefers the fog it is closer to, so they split the work instead of walking into the same area. That matters most in the turns right after a split, when parent and child stand next to each other.
- **A penalised candidate still wins** over unpenalised ones that are 4+ steps farther. "Slightly" means it re-orders near choices; it never sends a dragon across the map.
- **All 7 candidates penalised:** they keep their order among themselves (all +3), so the choice is today's.
- **An ally exactly as close to the target as we are** (e.g. a head right next to ours): tie, not penalised, today's choice.
- **The penalty never changes whether explore finds something.** The same 7 candidates are tried and the same first steps rejected, just in a different order. So explore returns None (→ fallback) exactly when it does today on the same board. Fallback share can only move through the game playing out differently.
- **Re-picking every turn:** the explorer has no goal memory (user's choice in the frontier-explorer design). An ally that moves can flip which candidate is penalised from one turn to the next, so a dragon could switch targets. That is the dithering risk to measure (§6: stand-offs, explore turns per tile newly seen).
- **Portal candidates:** the target is the portal's tile on our side. An ally closer to that tile makes us prefer other fog. Where the crossing leads is unknown and plays no part.
- **The sprint along the chosen explore path** is unchanged (`movement.sprint(room_check=True)`, with friendly_check on its end).

**Ally heads we can't see:** no penalty; the rule only knows allies in view this round.

**Not changed:**
- pearls, routes, pocket routes, the pearl veto;
- attacks, the chase, defendqueen;
- friendly_check;
- first turn, fallback;
- splitting, merge, distress, sonar;
- the queen (her policy's penalty is 0, so her sort is byte for byte today's).

**CPU:** only when at least one ally head (not the queen) is in view. Per candidate (at most ~7, a few more when the last BFS depth collects several portals) and per ally head (~2.3): 2 wrapped Chebyshev distances, a few dozen bytecodes each. That is about 30 distance computations at most, no search, no change to the BFS.

## 4. Edge cases

- **Our head unknown (`head < 0`) or no body:** `explore_dir` returns None before sorting, as today.
- **More than 7 candidates collected** (several portals at the last depth): all are sorted with the new key, then cut to 7, as today. A penalised one can fall off the end where today it would have made the cut.
- **An ally head on the target tile itself:** distance 0 < ours, so penalised. The tile is in view anyway, so it is never a "never seen" target; only possible for a portal tile.
- **Our queen in view:** ignored for the penalty (§1).
- **An enemy head closer to the target:** no penalty; only allies count.
- **Boards narrower than 7 (wrap):** wrapped Chebyshev handles it, as elsewhere.

## 5. Debug and logs

Under `config.DEBUG` only, once per turn when the penalty changed the first candidate tried: `EXPLORE ally <round> <old target x,y> -> <new target x,y>`. Same mechanism as friendly_check's DEBUG log (a list main.py prints), or a direct log if `ct` is reachable. The implementer picks the one that fits.

## 6. Tests (`bots/ourbot/botv7/tests/`)

- a candidate whose target an ally head is closer to loses to an unpenalised one up to 3 steps farther, and beats one 4+ steps farther;
- a tie (ally exactly as close) is not penalised;
- our queen as the only ally head: no penalty;
- several allies closer: still +3 once;
- all candidates penalised: today's order;
- QUEEN policy and `EXPLORE_ALLY_PENALTY = 0`: today's order, byte for byte;
- the crossing from our own head tile is never penalised;
- the same first steps are rejected either way (explore returns None in the same cases).

The whole suite passes.

## 7. Regression (same as Phase 1; user's choice)

All plain (no `--sandbox`), at most 3 games at once, one run at a time on the machine (check with any other session first).
1. **A/B:** branch vs botv7 main (435e756 or the main it branched from) on the 16 maps × both colours × 2 repeats = 64 games.
2. **vs botv5:** 16 maps × both colours = 32 games.
3. **Replay readout** (`lab/allycomm/analyze.py`, both sides): deaths, box events, ally-closed deaths, head-on stand-offs (≥3 and ≥6 rounds), ally portal collisions, all per 1,000 turns.
4. **Logged run, 16 games** (8 maps × both colours, as in Phase 1; ALLY-logged copies of both). Report:
   - the mode mix and fallback share;
   - **B2 explore overlap:** rounds where two of our dragons' explore targets are within 2 tiles;
   - **B4:** share of turns with an ally head in view;
   - **map seen by round 100 / 200 / 300:** union of tiles any of our dragons has seen, from the replay.
5. **Australia CPU test:** `lab/cpucheck/run.py` sandboxed, branch vs main, australia + help, seed 1, both colours, jobs 3. Report hidden restarts and max points per turn.

**Success:**
- the A/B is not worse than main;
- explore overlap drops and map seen per round doesn't drop;
- stand-offs and the fallback share don't rise noticeably;
- hidden restarts are no worse than main's.

Merging is the user's call.

## 8. Commits (atomic, on the branch)

1. this spec;
2. `EXPLORE_ALLY_PENALTY` + Policy field;
3. `explorer.explore_dir` sort + its docstring + tests;
4. DEBUG log;
5. results + spec status.

## 9. Results (2026-10-03) and decision

Regression by §7 on fbc24c9 vs botv7 main 435e756. Results: `arena/results/20261002-230059-ex-ab.md`, `20261002-230944-ex-v5.md`, `20261002-231636-ex-log.md`, `20261002-234602-ex-dbg.md`, CPU `lab/cpucheck/out/ex-australia/summary.md`, analysis `lab/ex/` (lab is local only).

| | branch | main |
|---|---|---|
| A/B, 64 games | 37-0-27 (57.8%, CI 46–69%) | |
| vs botv5, 32 games | 19-13 (59.4%) | – |
| deaths per 1k dragon-turns | 38.4 | 40.3 |
| box events / ally-closed deaths per 1k | 9.43 / 6.07 | 9.82 / 6.28 |
| stand-offs ≥3 / ≥6 rounds per 1k | 4.52 / 0.36 | 4.87 / 0.52 |
| fallback share (16 logged games) | 10.12% | 10.80% |
| explore overlap pairs per 1k explore turns (all / heads within 3 and target nearer the other) | 345 / 89.4 | 335 / 99.0 |
| map seen r100 / r200 (A/B) | 87.4% / 92.0% | 86.5% / 90.8% |
| hidden restarts (australia + help) | 422 (australia 0) | 505 (australia 0) |

- **Met:** the A/B is not worse; stand-offs, fallback share and CPU are no worse.
- **Not met:** explore overlap. It fell about 10% in the cases the penalty can see, but two-thirds of the overlapping pairs have their heads outside each other's view.
- **The penalty's reach:** it changed the first candidate on 13.5% of explore turns (DEBUG run).
- **Caveats:**
  - Team A won 41 of 64 A/B games, and most of the branch's edge came from playing as A.
  - Portals went 0/4 for the branch. The queen doesn't use the penalty, so this is indirect or noise.

Decision (user, verbatim): "merge both into botv7". Merged.
