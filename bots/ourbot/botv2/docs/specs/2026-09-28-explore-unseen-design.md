# Explore Unseen Territory Design

Replaced 2026-09-28 by the frontier explorer: see explorer.py (explore_dir) and 2026-09-28-frontier-explorer.md. Kept as history.

Date: 2026-09-28
Status: design agreed in chat, implemented on `feat/explore-unseen`, not merged.
One change: one branch, atomic commits, merged once after the user approves.

## Files (all in `bots/ourbot/botv1/`)

| File | Change |
|---|---|
| `hyperparameters.py` | new tunables: `EXPLORE`, `SECTOR_SIZE`, `PORTAL_RADIUS`, `ASTAR_MAX_NODES`, `MAX_GOAL_TRIES`, `GOAL_SLACK`, `RETRY_COOLDOWN` |
| `pathfinding.py` | `astar` returns `(code, path)` with `FOUND` / `UNREACHABLE` / `TOO_COSTLY` and takes `max_nodes`; `_portal_tiles` reads `m._portals` instead of scanning `m.nbr`; heap ties go to the deeper node |
| `decisions.py` | new class `Explorer` (sector states, blacklist, current goal) and its helpers |
| `main.py` | builds one `Explorer`; in the no-pearl, no-idle-split branch it tries the explorer before `fallback_dir` |
| `tests/test_pathfinding.py` | astar tests updated to the new return value; new tests for codes, portal list, tie-break |
| `tests/test_explore.py` | **new** |
| `tests/test_main.py` | explorer wiring tests; existing no-pearl tests pin `EXPLORE = False` where they test `fallback_dir` behaviour |

`mapping.py`, `movement.py`, `selfbody.py`, `actions.py`, `helper.py` are not changed.
Comments starting with `Human:` must not be edited or moved. The user's tuning in
`main.py` (`SPLIT_BEFORE_ROUND = 75`, `SPLIT_OVER_LENGTH = 4`) and
`hyperparameters.py` (`IDLE_SPLIT = True`) stays as it is.

## Problem

With no pearl target, `fallback_dir` only looks for room to keep moving. The
snake drifts around places it has already seen instead of finding new pearls.

## Goal

When there is no pearl target and the snake is not idle-splitting this turn,
head for territory it has never seen (`m.last_seen[idx] == -1`). When
everything is seen or blacklisted, behave exactly as today (`fallback_dir`).

## Decisions taken

1. "Unseen" means never seen (`last_seen == -1`). No revisiting of stale areas.
2. Goals are centres of coarse sectors (blocks of `SECTOR_SIZE` x `SECTOR_SIZE`).
3. A* reaches the goal; it reports unreachable and too-costly as separate codes. Both blacklist the goal.
4. Portals whose exit we haven't seen are goals too. Ranking rule C: a portal
   within `PORTAL_RADIUS` (torus distance) beats every sector; beyond that it
   ranks with sectors by torus distance.
5. Re-plan every turn (no stored path).
6. A* CPU fixes 1 (portal list from `m._portals`) and 3 (deeper node wins ties).
   Fix 2 (cheaper portal-aware heuristic) is out of scope.

## `hyperparameters.py` additions

```python
EXPLORE = True         # head for unseen sectors when there is no pearl target (main.py)
SECTOR_SIZE = 7        # sector side in tiles, about our 7x7 view
PORTAL_RADIUS = 10     # an unlinked portal this close (torus distance) beats any sector
ASTAR_MAX_NODES = 200  # A* expansions before a goal counts as TOO_COSTLY
MAX_GOAL_TRIES = 2     # A* calls per turn while choosing a goal
GOAL_SLACK = 10        # turn budget for a goal: 2 * first path length + GOAL_SLACK
RETRY_COOLDOWN = 100   # rounds before a TOO_COSTLY / TIMEOUT goal may be picked again
```

Read as `hyperparameters.X` at call time, like the existing ones.

## `pathfinding.py`

Constants `FOUND = 0`, `UNREACHABLE = 1`, `TOO_COSTLY = 2`.

`astar(m, start, target, now, max_age=0, max_nodes=-1) -> (code, path)`

- `start < 0` or `target < 0`: `(UNREACHABLE, None)`.
- `start == target`: `(FOUND, [])`.
- `FOUND`: `path` is a list of direction ints, as today.
- `UNREACHABLE`: open set emptied; `path` is None.
- `TOO_COSTLY`: `max_nodes >= 0` and more than `max_nodes` nodes expanded
  (a node is expanded when it is popped and not already closed); `path` is None.
- Heap entries become `(f, -g, idx)` so equal-f ties pop the node furthest
  from the start first. Path lengths stay shortest (the heuristic is unchanged).
- Rules otherwise unchanged: `can_enter` with our body timing, `max_age`
  (the explorer passes `-1`: other dragons never block), unknown-exit portals
  (`nbr == -2`) and kelp never crossed.

`_portal_tiles(m)` returns the same `(entries, exits)` sets, built from
`m._portals`: for every pid with exactly two canonical slots (a linked pair),
each canonical slot `c` contributes tiles `c >> 2` and `m._geo_nbr[c]` to both
sets. Unlinked pids (one slot) contribute nothing. Cost is per known portal,
not per board slot (the old scan was ~25M points on 32x32, ~98M on 64x64 per call).

Update the module docstring and `astar` docstring to match.

## `decisions.py`: `Explorer`

```python
class Explorer:
    def __init__(self, m): ...
    def explore_dir(self, m, body_tiles, head, now, heading) -> int: ...
```

One per process (per dragon), built in `main()` next to `SelfBody`. A split
child is a new process, so it gets a fresh one.

### Sectors

Built once in `__init__` from `m.w`, `m.h` and `SECTOR_SIZE`. Along x, block
starts are `0, S, 2S, ...`; the last block is whatever is left (`w - start`,
possibly narrower than S, even 1 wide). Same along y. A block's centre is
`(x0 + bw // 2, y0 + bh // 2)`. Store the centre tile indices in a list.

A centre is **seen** once `m.last_seen[centre] >= 0` (checked lazily when
choosing, never scanned per turn). Keep a set of seen centres so they are
skipped cheaply after the first check.

### Portal goals

An **unlinked portal** is a pid in `m._portals` with exactly one canonical slot
`c`. It gives two candidate goals, one per side of the edge:

- tile `c >> 2`, crossing direction `c & 3`;
- tile `m._geo_nbr[c]`, crossing direction `(c & 3) ^ 2` (the opposite).

A portal goal is done when that pid has two slots (linked), whether we went
through it or saw its other end elsewhere.

### Blacklist

`blacklist: dict goal_key -> until_round`. The key is the centre tile for a
sector, or `("portal", tile, dir)` for a portal side.

- `UNREACHABLE`: `until = infinity`. All infinite entries are cleared when the
  number of linked pids in `m._portals` goes up since the last turn (a new link
  can open a route). Count linked pids once per `explore_dir` call.
- `TOO_COSTLY`, `TIMEOUT`: `until = now + RETRY_COOLDOWN`.
- A goal is blacklisted while `now < until`.

### Choosing a goal

Candidates: unseen, non-blacklisted sector centres, plus non-blacklisted
unlinked-portal sides. Key for ordering:

1. portal sides with `torus_dist(head, tile) <= PORTAL_RADIUS` first;
2. then everything by `torus_dist(head, tile)`;
3. ties: smaller `torus_dist(ahead, tile)` where `ahead = m._geo_nbr[head * 4 + heading]`;
4. then smaller tile index (deterministic).

### `explore_dir(m, body_tiles, head, now, heading) -> int`

Returns a direction int, or -1 meaning "use `fallback_dir`".

1. `head < 0` or no `body_tiles`: return -1.
2. Update the linked-portal count (clear `UNREACHABLE` entries on growth).
3. If the current goal is done (sector centre seen, or portal linked), drop it.
4. If there is a goal and its turn budget is used up, blacklist it `TIMEOUT` and drop it.
5. Up to `MAX_GOAL_TRIES` A* calls this turn:
   - if there is no goal, pick the best candidate (none left: return -1);
   - for a portal goal where `head` already is the portal tile: go to step 7;
   - `code, path = pathfinding.astar(m, head, target, now, max_age=-1, max_nodes=ASTAR_MAX_NODES)`;
   - `FOUND`: stop trying. If this is a new goal, set its budget to
     `2 * len(path) + GOAL_SLACK`;
   - `UNREACHABLE` / `TOO_COSTLY`: blacklist, drop, try the next candidate.
   If the tries run out without `FOUND`, return -1 (untried candidates wait for next turn).
6. Step towards the goal: `d = path[0]`, `nxt = m.nbr[head * 4 + d]`. Take it
   only if `movement.can_move(m, head, d, now)` and
   `safe_check(m, body_tiles, [nxt], now, eat=False) == ROOM`. Otherwise return
   -1 and **keep** the goal (a blocked step is usually temporary).
7. Portal crossing (head is on the portal tile): take the crossing direction if
   `movement.can_move(m, head, d, now)` and
   `safe_check(m, body_tiles, [], now, eat=False) == ROOM` (room where we
   stand; the far side can't be checked, a deliberate gamble). Otherwise -1,
   goal kept.
8. Every call that ends with a goal still held (steps 6 or 7, taken or not)
   uses one turn of that goal's budget. Turns on which `explore_dir` is not
   called (pearl chasing, idle split, split child's first turn) cost nothing,
   so pearls pause the goal without any extra call from `main`.

### Edge cases

- Map fully seen or every candidate blacklisted: -1 each turn, like today.
- Our own body is in the A* (real body timing), other dragons are not.
- A centre with a dragon on it: irrelevant, we only need to see it.
- The first goal at game start is usually a neighbouring sector (our own
  sector's centre is normally in view on round 0).
- Parent and split child may pick the same sector; spreading teammates apart is out of scope.

## `main.py`

- New global `explorer`, built in `main()` as `decisions.Explorer(m)` after `body`.
- In `execute_turn`, the no-pearl branch after the idle-split block becomes:

```python
d = -1
if hyperparameters.EXPLORE:
    d = explorer.explore_dir(m, body.tiles, head, now, heading)
if d < 0:
    # No pearl worth taking, so no planner bug to report: quietly pick a way to keep moving.
    d = decisions.fallback_dir(m, body.tiles, head, now, heading)
```

- Split child's first turn (`fresh`) and the trapped split are unchanged.
- Update the `execute_turn` docstring by one sentence.

## Testing

`tests/test_pathfinding.py`
- Codes: `FOUND` with a path; `UNREACHABLE` on a walled target; `TOO_COSTLY` when
  `max_nodes` is too small; `start == target` gives `(FOUND, [])`; negative start
  or target gives `(UNREACHABLE, None)`.
- `_portal_tiles` equals the old full-scan version (kept in the test file as the
  reference) on random boards with linked and unlinked portals.
- Tie-break: on an open 32x32 board, A* to the far corner is `FOUND` with
  `max_nodes = path length + 1`.
- Existing checks (matches BFS length on random boards, respects own body,
  portal shortcut) keep passing with the new return value.
- `max_age=-1` ignores a dragon seen this round.

`tests/test_explore.py`
- Sectors: 11x11 gives blocks 7 and 4 per axis; 64x64 gives nine 7-wide and one
  1-wide; centres correct.
- Goal choice: nearest unseen centre by torus distance; heading tie-break; a
  seen centre is dropped and skipped.
- Ranking C: an unlinked portal within `PORTAL_RADIUS` beats a nearer sector;
  beyond it, ranks by distance.
- Blacklist: `UNREACHABLE` blacklists and the next goal is tried the same turn;
  at most `MAX_GOAL_TRIES` A* calls per turn; `TOO_COSTLY` / `TIMEOUT` return
  after `RETRY_COOLDOWN`; a new portal link clears `UNREACHABLE`.
- Timeout: budget `2 * first path length + GOAL_SLACK`, counted only on
  `explore_dir` calls.
- Safety: first step not ROOM (or not `can_move`) gives -1 and keeps the goal.
- Portal: A* to the portal tile; on it, the crossing direction is returned only
  with ROOM where we stand; goal done once linked.
- -1 for unknown head, empty body, everything seen or blacklisted.

`tests/test_main.py`
- No pearl, `EXPLORE` on: the explorer's direction is sent.
- Explorer -1 or `EXPLORE` off: `fallback_dir` as today.
- Split child's first turn unchanged.
- Existing tests that check `fallback_dir` behaviour pin `EXPLORE = False`.

Run with `bots/ourbot/botv1/run_tests.sh`.

## Evaluation

Tournament (`arena/tournament.py`, `--sandbox`, all maps, `FORCE_COLOR` unset):
branch botv1 vs `lab/botv1_prev` (main at 2e07238) vs claudebot9 vs gptbot.
Report win rates, head-to-head against the previous version, over-limit CPU events
and max/mean CPU points. The user decides on merging from this.

## Delivery

Branch `feat/explore-unseen`, atomic commits in this order:
1. this spec;
2. `pathfinding.astar`: result codes and `max_nodes` (tests updated);
3. `pathfinding`: portal list from `m._portals`, deeper node wins ties (tests);
4. `hyperparameters.py` + `decisions.Explorer` (tests/test_explore.py);
5. `main.py` wiring (tests/test_main.py).

Merge only after the user approves.

## Out of scope

- Fix 2: cheaper portal-aware A* heuristic.
- Storing the path between turns.
- Revisiting least-recently-seen areas once everything is seen.
- Spreading teammates across different sectors.
- Coverage metrics.

## Changes after testing (branch `fix/explore-overnight`, 2026-09-28)

Traced games (per-turn bytecodes per phase, every explorer decision) of botv2
against botv1 on the official maps and the generated portal maps showed where
the design above went wrong. What the explorer does now:

1. **A\* heuristic is plain torus distance.** The portal-aware heuristic cost
   ~3000 bytecodes per node on portal-heavy maps, over 100M points per call
   (this was "fix 2"). Paths through a portal shortcut may be longer than
   the shortest; UNREACHABLE is unchanged.
2. **A goal gets its turn budget when picked**: 2 * torus distance +
   GOAL_SLACK, one per explore_dir call. It is dropped when seen or linked,
   and blacklisted for RETRY_COOLDOWN when the budget runs out.
3. **UNREACHABLE keeps the goal** (the call returns -1). Nearly every
   UNREACHABLE (all but 4 of ~4000) meant our own body boxed us in, e.g. the
   head at the end of a dead-end corridor, not that the goal was walled off.
   Blacklisting then threw away good goals. The budget ends goals that
   really are walled off. TOO_COSTLY is still blacklisted at once.
4. **A dragon in view blocks A\*'s first step** (collisions are checked
   before anything moves). Further steps still ignore dragons.
5. **The first step may lead into the unknown**: refused only if safe_check
   says NO_WAY_BACK. Requiring ROOM refused 43% of explore calls, since
   stepping towards unseen edges rarely proves room.
6. **Unlinked portals count as unseen edges in the safety search**, not
   kelp, so a pocket ending in a portal is UNKNOWN_NO_PATH rather than a
   certain trap and the explorer can reach the portal.
7. **On the portal tile the explorer always crosses.** Requiring ROOM where
   we stand blocked 102 of 239 crossings, mostly in pockets where crossing
   is the only way on.

Measured (traced, seed 1, 34 games against botv1), before -> after 2-7:
explorer steps taken 11.4k -> 16.3k, goals blacklisted 4.5k -> 0.8k,
coverage by round 300 0.69 -> 0.75, portal crossings 176 -> 243. The
explorer's own CPU is at most ~19M points per turn.

Known risk: about 1 crossing in 10 on the generated portal mazes (1.5% on
the official maps) lands on a dragon and dies. The exit of an unlinked
portal can't be seen before crossing.
