# Spec: room check with timed bodies (other dragons' cells open on their vacate round)

Date: 2026-10-05
Branch: `feat/room-timed-bodies`
**Status: REVERTED 2026-10-05 (issue #46).** On the ladder as v26 it made our own length-2/3 dragons gridlock
each other: a move that passes the room check only through timed bodies is followed by a no-valid-action death
within 10 rounds about twice as often (report `ladder_replays/17421-v26/analysis/why-worse/attribution.md`).
The user: "revert timed bodies and put a comment on the issue." Body tracking (8aac172) stays.

Builds on: body tracking (spec `2026-10-05-body-tracking.md`, merged 8aac172): `Map::vacate`.

## What the user said (verbatim)

> Alright now lets implement this in the room check so the basic idea is that if the room will open from the other dragons by the time u make the moves then it shdnt be considered blocked - how can we implement this ? (firstly js discuss with me )

Answer to "slack for eating" (1 no slack / 2 one round of slack / 3 slack only near pearls):

> 2.

Proposed choices left as stated (no objection): depth t = round `now + t` for every path; only open, never close;
opened cells count toward the room goal like any tile. Then:

> go ahead and build it

## 1. Today

`safety::_room_search` (`safety.cpp`) runs `pathfinding::Search` from the final body's head with `max_age 0`. In
`Search::run` a cell with `occ != 0 && now - last_seen <= max_age` is skipped at every depth: another dragon's cell
seen this round is a wall for the whole search, a visible tail included. Out-of-view cells never block.

Users of `_room_search` with max_age 0: `_raw` → `_safety` / `safe_check` / `trap_class` (movement's room check,
fallback, queen_turn, defense, normal_turn). `escape_check` and `split_trapped` use max_age -1 (other dragons never
block) and are not changed.

## 2. The rule

BFS depth t from the final head = our turn in round `now + t` (path timing: as if the final body exists at the end
of this turn; for a multi-round path the real round is later, so room is only ever under-counted).

With the new flag on, a cell that would block as a dragon cell (`occ != 0 && now - last_seen <= max_age`) is
**enterable at depth t when `vacate[cell] != 0 && now + t >= vacate[cell] + hp::BODY_VACATE_SLACK`**.
`BODY_VACATE_SLACK = 1` (user's answer 2: survives one eaten pearl).

- Tail seen this turn (`vacate = now + 1`): opens at depth 2 (slack 1); segment k from the tail at depth k + 2.
- Unlabelled dragon cells (`vacate == 0`): a wall, as today.
- Out-of-view cells: unchanged (they don't block today; labels never close anything).
- Opened cells count toward the room goal like any other tile.
- Our own body (self_seq / the VirtualBody seg) and `reserved` rules are unchanged; the reserved test still runs.

## 3. Code

- `hyperparameters.hpp`: `inline int BODY_VACATE_SLACK = 1;` with a comment citing this spec.
- `pathfinding::Search`: new member `bool timed_bodies = false;` and a matching constructor parameter appended
  last with default `false` (no existing caller changes). `Search::run`'s dragon test becomes: skip if the cell is
  a dragon cell by the max_age rule AND NOT (`timed_bodies && vacate != 0 && now + t >= vacate + SLACK`).
  `bfs()` (the cached Search) never sets it.
- `safety::_room_search`: constructs its Search with `timed_bodies = (max_age == 0)` — i.e. on for `_raw`'s call,
  irrelevant for max_age -1 (nothing blocks there anyway). Its comment cites this spec.
- Header comments on `Search` and `_room_search` state the rule and edge cases.

## 4. Tests and evaluation

- Tests (`tests/pt_safety.cp` / `tests/pt_pathfinding.cp` or a new `tests/test_room_timed.cp`):
  Search with the flag: labelled tail opens at depth 2, segment k at depth k + 2; unlabelled dragon cell still a
  wall; slack 0 vs 1 (set `hp::BODY_VACATE_SLACK` and restore); flag off = old result; `_raw` / `safe_check` on a
  board where a body boxes us in: NO_WAY_BACK with no labels, ROOM with labels that open in time, NO_WAY_BACK when
  they open too late for the need count; `escape_check` unchanged. Existing tests that assumed walls must keep
  passing (no Map in them has vacate set).
- Gate: `bots/ourbot/run_tests.sh`.
- Evaluation (behaviour change): flip counter (how often `_raw` goes NO_WAY_BACK → ROOM) on local games via a lab
  copy; sandboxed cpucheck (0 timeouts, 0 hidden restarts); local A/B vs main on ladder maps, >= 3 repeats per map
  and colour. The verdict is the ladder after upload.
