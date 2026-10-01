# Spec: free-step sprints along planned paths (botv5)

Date: 2026-10-01
Strategy: [../strategy/otherchanges.md](../strategy/otherchanges.md)
Status: implemented on branch `feat/botv5-free-step-sprint` (modules + tests; nothing wired into `main.py` yet)

## What the user said (verbatim)

> write a spec for otherchanges.md ask me for any behavorial discrepanicies and implement it .

Answers to the two questions asked before writing this spec:
- **Wiring:** "Modules + tests only". Planners and the sprint are implemented and unit-tested; `main.py` is not changed. They get wired into `normal_turn.py` / `queen_turn.py` later.
- **Pearls that haven't spawned yet:** "Pace". A pearl still counts if it spawns by the time we'd *walk* there, and a sprint never ends its turn on a target tile whose pearl hasn't spawned yet.

## Rule recap (unswbc 1.2.3)

A dragon of length `L` takes its first `ceil(L/4)` steps of a turn for free. `L` is fixed when the move starts. Sprints here **never use paid steps**: they never cost length.

## Changes

### 1. `pathfinding.py`: two helpers

- `free_steps(length) -> int`: `max(1, ceil(length / 4))`. One step is always free, even for a nonsense length (0 or less).
- `tiles_to_dirs(m, start, tiles) -> list | None`: directions from `start` along `tiles` (each tile one step from the one before, portals included, using `m.nbr`). Returns `None` if some tile isn't a neighbour of the one before.

### 2. `movement.py`: `sprint_steps` and `sprint`

`sprint_steps(m, body_tiles, head, dirs, now, targets=(), room_check=False) -> list`

This returns the prefix of `dirs` to send this turn: the longest one that passes every check below, at most `free_steps(len(body_tiles))` steps. An empty list means even the first step fails.

**Per step** (walking the steps in order, with our body simulated exactly the way the engine does it):
1. **Kelp** (`nbr == -1`): stop before it.
2. **Portal whose exit we haven't seen** (`nbr == -2`):
   - as the first step: allowed, but the sprint is then that one step, since where we land is unknown (the same as `movement.can_move` today);
   - later: stop before it.
3. **Unseen edge** (`m.edge[slot] == 0`) on step 2 or later: stop before it. `Map.nbr` assumes unseen edges are open, and a sprint can't back out of kelp. The first step follows today's one-step rules; the head's own edges are always in view anyway.
4. **Our own body:** the destination must not hold a segment of our simulated body, tail included (collisions are checked before the tail moves). After each step the head is added and the tail moves on, unless a pearl was on the tile (`m.pearl`). Body tiles we don't know (`-1`) never collide.
5. **Another dragon seen this round** on the destination (`occ != 0` and `last_seen == now`): stop before it. This includes heads, so a sprint never trades.

**Where the turn ends** (checked for each candidate length, longest first):
- **Enemy heads:** `safety.enemy_check` on the final tile, with the simulated body from just before the last step. That gives `enemy_check` exactly the body we'd have after the sprint.
- **Room** (only with `room_check=True`, which the explorer uses): `safety.safe_check` of the simulated final body must not be `NO_WAY_BACK`. That's the same test the explorer applies to its single step today.
- **Pacing:** the sprint must not end on a tile in `targets` that has no pearl now (`m.pearl == 0`). Standing on it at the start of the next round would block its spawn, so the sprint ends one step short instead.

**CPU cap:** at most `SPRINT_MAX_CHECKS` (new hyperparameter, 3) candidate lengths get the end checks, longest first. If none passes, the answer is the 1-step prefix if it passes the end checks, else `[]`. Without the cap, a long dragon (`ceil(L/4)` is up to 16) on a long explorer path could run 16 safety searches in one turn.

`sprint(ct, m, body_tiles, head, dirs, now, targets=(), room_check=False) -> list`

This sends the prefix from `sprint_steps`:
- 1 step: `movement.step`, which keeps today's one-step safety net and its replacement step;
- 2 or more steps: `actions.moves`, so `SelfBody.predict` replays the sprint.

If the prefix is empty, it falls back to `movement.step(dirs[0])`, which picks a safe replacement or the last resort, as today. It returns the directions actually sent, or `[]` if nothing was sent.

### 3. `pearls.py`: whole paths, and the remembered-pearl budget in turns

- `find_nearest_pearl` returns `(idx, dist, path)`. `path` is the full list of directions to the pearl, from `Search.path(idx)`. The pearl choice is unchanged, including walking-time spawn timing (pace).
- `find_remembered_pearl` returns `(idx, dist, path)` the same way. Its budget, "steps + rounds since we last saw the tile `<= MEMORY_PEARL_BUDGET`", now counts **turns**: `ceil(steps / free_steps(len(body_tiles))) + (now - last_seen)`. With lengths 2–4 this is exactly today's rule.

### 4. `explorer.py`: whole path

`explore_dir` returns the full path (a list of directions), or `None` when there's nothing to explore. The candidates, their order and the first-step checks are unchanged.
- For an unseen tile: `Search.path(idx)`.
- For an unlinked portal reached at `idx`: `Search.path(idx)` plus the crossing direction.
- For an unlinked portal on the head tile: `[d]`.

Callers send it with `movement.sprint(..., room_check=True)`.

### 5. `routes.py`: whole route

`Route` gains:
- `path`: directions for the whole route, from the head through every leg as walked (`tiles_to_dirs`);
- `targets`: the route's pearl tiles.

`first_dir` stays (it is `path[0]`). Callers send it with `movement.sprint(..., targets=route.targets)`.

Route scoring stays per **step**. Within a turn every route shares the same `ceil(L/4)`, so pearls per turn would rank them the same, apart from rounding.

## Behaviour and edge cases

- **Lengths 2–4:** 1 free step, so exactly today's behaviour. The prefix is the first step, sent through `movement.step`.
- **Path shorter than the free steps:** the whole path is sent; nothing is added beyond it.
- **A pearl eaten partway:** the tail stays put on that step. The number of free steps doesn't change (`L` is fixed at the start). The body simulation accounts for it, so a tile the tail would have left but didn't is still blocked.
- **Several pearls on one sprint** (a route): each one eaten keeps the tail where it is. Pacing applies only to the last tile the sprint lands on.
- **Pacing at distance 1** never triggers: a tile next to the head is in view, so `m.pearl` is exact, and the walking timing only counts it if its pearl is there now.
- **First step fails** (only possible if the board changed since the planner ran): `sprint` falls back to `movement.step`.
- **Enemy check on a shorter sprint:** each candidate length is checked with its own end tile and body, so a 3-step sprint that ends next to an enemy head may become a 2-step one.
- **Unknown body tiles (`-1`):** never collide in the simulation. This is the same assumption `attacking.simulate` makes.
- **Turn timing elsewhere:** pocket tags (`pocket_left = steps + 1` in botv4's main) and anything else that turns steps into rounds must divide by `free_steps` when the turn code is written. That isn't done here, because there's no turn code yet.

## Hyperparameters

| Name | Default | Meaning |
|---|---|---|
| `SPRINT_MAX_CHECKS` | 3 | Candidate sprint lengths given the end checks per turn, longest first |

## Tests

New tests:
- `free_steps` and `tiles_to_dirs`;
- `sprint_steps`: the free-step cap at lengths 4, 5 and 9; stopping before kelp, our body, a tail that stays after a pearl, another dragon, an unseen edge, and an unlinked portal (allowed as the first step only); the enemy check shortening the sprint; the room check shortening it; pacing; the CPU cap; an empty path;
- `pearls`, `explorer` and `routes` return whole paths;
- the remembered-pearl budget in turns.

Existing tests are updated wherever they read the old return values (a direction instead of a path).
