# Spec: explore keeps its target and blacklists dead-end targets

Date: 2026-10-05
Branch: `feat/explore-target`
Follows: `lab/explore_only/REPORT.md` (explore-only analysis), `2026-10-05-room-40.md` (separate branch)

## What the user said (verbatim)

> 4. repicking 2 in a 100 is also bad news for us.
> Yes build a blacklist like that

Answers to the design questions (2026-10-05):

- "Explore blacklist: when should a target tile be blacklisted, and for how long?" → **"Dead-end rejects, 20 rds"**:
  a candidate refused because the room check says no way back is blacklisted for this dragon for 20 rounds. Enemy and
  portal-probe refusals are not blacklisted.
- "Re-picking the target every turn ... What should change?" → **"Sticky unless much closer"**: keep last turn's
  target while it's still valid; switch when a new candidate is at least 3 steps closer.

This reverses the botv2 choice "re-pick every turn (no goal commitment)" (explorer-history).

## Why

Explore-only analysis, 46 `maps/` games: the queen spent ~22% of her turns walking toward the same unseen tile,
getting a `NO_WAY_BACK` refusal a few steps short, falling back, and re-picking it (weakhold 97%, maze 81%). The
target also flip-flops (returns to one used 2–10 turns earlier) 1.8 times per 100 consecutive explore turns, with 1.8%
first-step reversals.

## Today (explorer::explore_dir)

Candidates = (distance, first step d, tile idx, crossing dir or -1): an unlinked portal on the head tile, then never-seen
tiles and unlinked portals by BFS distance, collecting until `EXPLORE_TRIES` (7) or `EXPLORE_RADIUS` (20). They are
sorted by (distance [+ ally penalty], d != heading), then the first `tries` are tried in order. A direction d is
refused (and every later candidate with the same d skipped) unless: `can_move`, `!portal_check(d)`, and either
`nxt == -2` or (`!enemy_check`, `!friendly_check`, `safe_check != NO_WAY_BACK`).

## Change

New per-dragon state in `explorer` (each dragon is its own process, so namespace globals are per dragon):

- `blacklist`: candidate key → round it was blacklisted. Key = (tile idx, crossing dir), so a portal-crossing candidate
  and a plain one on the same tile are different keys.
- `target`: the key of the candidate returned last time, plus `target_round`, the round it was returned.

New hyperparameters: `EXPLORE_BLACKLIST_ROUNDS = 20` (0 = off), `EXPLORE_STICKY_MARGIN = 3` (0 = off).

### A. Blacklist

1. Rejection reason: a direction d is a **dead-end refusal** when `can_move`, `!portal_check(d)`, `nxt != -2`,
   `!enemy_check`, `!friendly_check` all pass and `safe_check == NO_WAY_BACK`.
2. When d gets a dead-end refusal, blacklist the candidate being tried **and every other candidate in this turn's list
   whose first step is d** (they share the refused first step). Store `now`.
3. A key is blacklisted while `now - since < EXPLORE_BLACKLIST_ROUNDS`, so a key added at round r is skipped on rounds
   r+1 … r+19 and is a candidate again from r+20.
4. Blacklisted keys are skipped when collecting: they don't count toward `tries`, so the BFS keeps going to find
   `tries` usable ones. The head-tile portal candidates (distance 1) are filtered the same way.
5. Entries older than the window may be dropped lazily. A tile that becomes seen stops being a candidate anyway.

### B. Sticky target

Applies only when `target_round == now - 1` (explore returned that target on the previous round), so a target from an
older explore turn (e.g. before a pearl/route detour in the full bot) is never kept.

1. Check the kept target T: it must still be a candidate (tile still never-seen; for a crossing key, that portal
   still unlinked), not blacklisted, and reachable within `EXPLORE_RADIUS` in this turn's BFS. If the collection
   stopped before reaching T, extend the same `Search` (e.g. `dist_to`, or don't stop collecting until T is reached
   or the radius runs out) to find out. Distance d_T = its BFS distance (+1 for a crossing), plus the ally penalty
   exactly as `_sort` would add it.
2. Let d_best = the distance key of the best candidate after the usual sort. If `d_best <= d_T - EXPLORE_STICKY_MARGIN`
   (a new candidate at least 3 steps closer), drop T and re-pick normally.
3. Otherwise try T first with the usual first-step checks. Passes → return T's path. Refused → drop T (blacklist it if
   it was a dead-end refusal, as in A), then try the sorted list as usual with T's direction counted as refused.
4. Whatever candidate is returned becomes the new `target` with `target_round = now`. Explore returning nothing leaves
   `target` unchanged, but it then fails the `now - 1` test next round.

## Behaviour and edge cases

- First explore turn, or any turn after a non-explore turn: no kept target, same choice as today (minus blacklisted
  keys).
- T becomes seen (it entered the 7x7 view): no longer a candidate, so re-pick. Straight walks still change target as
  each frontier tile is seen; stickiness stops switches to a different region while the old target is still valid.
- Sprint refusing the path after explore returned it: the target is still recorded for this round. Next round T is
  re-checked; if its first step is refused it is dropped.
- Blacklist only for dead-end refusals; enemy / friendly / probe / can_move refusals don't blacklist.
- All candidates blacklisted or none in radius: explore returns nothing, as with no candidates today.
- Both policies (queen and normal) use the same rules. The ally penalty still applies when ranking.
- DEBUG log lines: `EXPLORE black <round> <x,y> <cross> <n>` when keys are blacklisted (n = how many),
  `EXPLORE keep <round> <x,y> <d_T> <d_best>` when the kept target is chosen over a closer one, and
  `EXPLORE switch <round> <old x,y> -> <new x,y>` when T is dropped for the margin.

## Tests

`bots/ourbot/run_tests.sh` is the gate; existing pt_explore / test_explorer / pt_explore_ally_penalty expectations
change only where this behaviour explains it. New tests:

- dead-end refusal blacklists the candidate and same-direction candidates; enemy refusal does not; expiry at r+20;
- blacklisted keys don't use up `tries` (the 8th candidate is reached);
- sticky: T kept over a candidate 2 steps closer; dropped for one 3 steps closer; dropped when seen, blacklisted, out
  of radius, or when `target_round != now - 1`;
- T beyond the first 7 collected candidates is still found and kept;
- a refused T falls back to the sorted list with T's direction counted as refused.

## Lab results (2026-10-05, merged as is)

The user's answer to "merge as is / fix the portal edge case first / leave unmerged" (verbatim): "merge as is".

Explore-only self-play (lab/explore_only, 46 `maps/` + 22 genmap games per arm), room-40 alone vs room-40 + this:

| | room-40 | room-40 + explore-target |
|---|---|---|
| queen approach-loop turns (all dragon-turns) | 8.5% | 1.2% |
| queen flip-flops / 100 consecutive explore pairs | 1.75 | 0.19 |
| queen head oscillation / 100 explore turns | 12.3 | 3.4 |
| normal flip-flops / 100 pairs (maps / genmaps) | 0.35 / 0.73 | 0.16 / 1.50 |
| team coverage r100 (maps / genmaps) | 78.1 / 86.0% | 80.7 / 89.5% |
| queens died (maps) | 35/92 | 34/92 |

Known edge case: two adjacent unlinked-portal candidates whose final crossing step is refused with `portal` (portal
probe / why_not, not a dead end) are not blacklisted. The sticky target walks fully to one, gets refused, switches to
the other, and repeats every 4 rounds (genmap g07_max_maze, mirrored dragons A#4 / B#5, 100+ rounds). Not fixed.
