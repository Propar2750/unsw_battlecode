# Trap Avoidance Design

Date: 2026-09-26
Status: implemented on `fix/snake-trapped` (2026-09-26), with the two revisions marked *Revised* below. One fix, "snake getting trapped": one branch, merged once.

## Files (all in `bots/botv1/`)

| File | Change |
|---|---|
| `pathfinding.py` | `can_enter` and `bfs` accept a virtual body and a "known edges only" mode; `Search.path_tiles` |
| `decisions.py` | **new** `final_body`, `goal_is_safe`, `fallback_dir`; `find_nearest_pearl` only returns pearls it checked are safe |
| `main.py` | passes `body.tiles` to the planner; uses `fallback_dir` when no pearl is chosen |
| `tests/` | one test file per module, as today |

`helper.py`, `mapping.py`, `selfbody.py`, `actions.py` and `movement.py` are not changed.
`SelfBody` is only *read* (`body.tiles`): it is not used to simulate
hypothetical bodies.

Comments starting with `Human:` (e.g. in `decisions.py`) must not be edited or moved.

## Problem

In 16 test games against starterbot (8 maps × 2 seeds, 2026-09-26), every
`MOVE bad` line came with a `MOVE trapped` line, meaning all four directions
were blocked. In every game there were at least as many `MOVE trapped` lines
as wall and self deaths of ours: up to 3 per game on `dilemma` and 5 on
`autarky`. So the planner never sent an unsafe first step that had a safe
alternative. The snake
chases the nearest pearl into a pocket, eats it, and runs out of room a few
moves later. Checking only "is there one free neighbour after eating" would
not have caught these, because the pockets were several tiles deep.

## Goal

Before we move towards a pearl, show that the snake can keep moving forever
from the state it'll be in after eating it. Prefer proofs that use only
terrain we've actually seen. Keep the cost of each check down to about
the snake's length, whatever the map size.

## Game rules this relies on (official docs)

- Vision is the 7×7 square around the head. It doesn't see through portals.
- A dragon can't reverse: moving into its own neck, or its tail, is *hit
  self*. Collisions are checked before the tail moves (`movement.md`).
- Eating a pearl stops the tail for that step, so the body grows by one.

## Key ideas

### 1. The final body is a list, not a simulation

`body.tiles` is tail first, head last, with length L. For a path of t steps
(`path_tiles`, not counting the start) that ends by eating a pearl:

```
final = (body.tiles + path_tiles)[-(L + 1):]      # eat=True
final = (body.tiles + path_tiles)[-L:]            # eat=False (a plain step)
```

This assumes no pearl is eaten *before* the last step. The nearest-pearl BFS
ensures that for pearls we know about. A pearl that spawns on the path is
covered by the slack below.

### 2. "Can keep moving forever" has a cheap proof

Run a BFS from the final head using the final body (which frees over time,
as `can_enter` already models). It stops at the first of:

- **(a) Freed trail tile.** The search reaches a tile that holds final
  segment k ≥ 1, at step t, with a gap `g = (t − 1) − (L' − k) ≥ TRAIL_GAP`,
  where L' = len(final). From there the snake can follow its own old trail
  forever: each next trail tile emptied at least g steps earlier. The trail
  runs back to the final head position and then along the path we just
  searched, so it's a loop. `TRAIL_GAP = 1` allows one unexpected pearl on
  the loop (a pearl stops the tail, which shrinks the gap by 1).
  This only counts if final segments 0..k−1 are all known (no `-1` among
  them), since we can't follow tiles we don't know.
- **(b) A loop long enough to circle.** *Revised.* When the search steps
  from a tile to one it has already reached, two branches meet and close a
  loop. Its length is found by walking both branches back to where they
  split. A loop of at least `L' + CYCLE_SLACK` tiles (`CYCLE_SLACK = 2`) is
  one the snake can go round forever: its tail leaves each tile before the
  head comes back. The first draft used "reached `L' + AREA_SLACK` tiles"
  instead. That passed long 1-wide dead ends, which have plenty of tiles
  but nowhere to turn round (found in the `dilemma` test games). A dead
  end has no loop, however long it is.
- **Exhausted.** Neither happened before the search ran out of tiles, so the
  goal is unsafe. That's a pocket, and pockets are small, so this is cheap
  too.

Cost: the tiles within about L'/2 steps of the final head in open ground,
since that's where a long-enough loop first closes, and at most the
reachable area. Pockets stay cheap. This is more than the first draft's
"about L'" but still doesn't grow with map size for short snakes.

### 3. Pessimistic before committing

Every check runs in one of two modes:

| Mode | Unseen edges | Used for |
|---|---|---|
| **known** | treated as kelp (`m.edge[slot] == 0` skipped) | accepting a goal (tier 1) |
| **optimistic** | treated as open (as `bfs` does today) | fallback when no tier-1 goal exists (tier 2), and only if the first step passes the known check |

Everything behind the snake is already mapped, so the known mode passes
easily in explored terrain. It fails exactly when the only way out after
eating goes through unseen terrain, i.e. an unmapped corridor or pocket.
The effect is "enter a 1-wide corridor only once we've seen its exit",
without any code that detects corridors. We re-plan every turn, so taking
a tier-2 goal only commits the next step. As the snake gets closer, more
of the terrain is seen and the goal gets re-checked.

*Revised:* the first draft took any tier-2 goal that passed the optimistic
check. In the `dilemma` games that let the snake follow pearls up a corridor
whose end was one row out of view. A tier-2 goal is now taken only if the
state after its **first step** (`eat` only if that step is the pearl) passes
the known check. The snake approaches the goal one known-safe step at a
time, and backs off as soon as the next step would leave it no known way out.

## Interfaces

### `pathfinding.py`

```python
def can_enter(m, idx, t, now, max_age=0, body=None) -> bool
```
`body=None` uses the Map's self layer, as now. Otherwise `body` is a
`VirtualBody`, and segment k of it blocks idx while `body.length - k > t - 1`.

```python
class VirtualBody:
    __slots__ = ("tiles", "length", "seg", "known_prefix")
    def __init__(self, tiles_tail_first): ...
    # seg: dict idx -> k (0 = head); built tail to head so a tile visited twice keeps its newest k
    # known_prefix: number of head-side segments before the first -1 (L if none)
```

```python
def bfs(m, start, now, goal=None, max_dist=-1, max_age=0, body=None, known_only=False) -> Search
```
A call with `body` or `known_only` gets a fresh, uncached `Search`. The
per-turn cache only holds searches over the real map, since virtual ones
aren't reused. `Search` keeps `body` and `known_only`. `run()` skips slot
`base + d` when `known_only and m.edge[base + d] == 0`.

```python
Search.path_tiles(idx) -> list[int] | None   # tiles after start, ending at idx
```

### `decisions.py`

```python
TRAIL_GAP = 1
CYCLE_SLACK = 2
MAX_CANDIDATES = 4

def final_body(body_tiles, path_tiles, eat=True) -> list[int]
def goal_is_safe(m, body_tiles, path_tiles, now, known_only, eat=True) -> bool
def find_nearest_pearl(m, head, now, body_tiles)   # -> (idx, dist, first_dir) | None
def fallback_dir(m, body_tiles, head, now) -> int  # -1 only if no step is safe
```

`find_nearest_pearl`:
1. `s = pathfinding.bfs(m, head, now, max_dist=0)` gets the turn's cached
   search without expanding it.
2. `s.run(goal=...)` collects up to `MAX_CANDIDATES` pearl tiles in BFS
   order, using the same `probable_pearl(idx, now + t − 1)` test as today.
   The goal returns True once the list is full.
3. Return the first candidate that passes `goal_is_safe(known_only=True)`,
   else the first that passes `goal_is_safe(known_only=False)` *and* whose
   first step passes `goal_is_safe(path[:1], known_only=True)`, else None.

`fallback_dir` (no pearl chosen): for each direction `movement.first_safe`
would accept, take one step without eating (`eat=False`) and check it.
Take the first direction whose step passes the known check, then the
optimistic check. Failing both, take the direction whose optimistic search
reaches the most tiles, and failing that,
`movement.first_safe`. The snake stalls safely until a safe pearl appears.
Pearls respawn, so waiting is cheap.

### `main.py`

```python
target = decisions.find_nearest_pearl(m, head, now, body.tiles)
d = target[2] if target else decisions.fallback_dir(m, body.tiles, head, now)
if d < 0:
    d = movement.DIR_INT[ct.get_dir()]
movement.step(ct, m, head, d, now)
```
`movement.step` stays as the last safety check, unchanged. Any
`MOVE bad` it logs still means the planner let through something it
shouldn't have.

## Edge cases

| Case | Handling |
|---|---|
| `body_tiles` empty (first turn before `update`) or head unknown | `find_nearest_pearl` returns None; `fallback_dir` falls back to `first_safe` |
| `-1` tiles in the body (unknown portal exit, fresh start) | they block nothing; freed-trail proofs only use segments within `known_prefix` |
| Path revisits a tile the old body has already left | handled by the list slice; `seg` keeps the newest index |
| A pearl spawns on the path, so we grow early | the snake re-plans next turn; `TRAIL_GAP` absorbs one on the loop |
| Candidate reached only through unseen edges | fails the known check and is tier 2 at best |
| Fewer than `MAX_CANDIDATES` pearls on the map | BFS explores everything reachable, as today |
| Every candidate unsafe | `fallback_dir` |
| Every direction unsafe | `movement.step` logs `MOVE trapped` and sends anyway (unchanged) |
| Other dragons seen this round | block their tiles for the whole safety search, like kelp. A space walled in by enemy or friendly bodies is a trap, the same as one walled in by kelp |
| Other dragons moving into our loop | not modelled; only this round's sightings block (`max_age = 0`), as today |

## Cost

Per turn, in the worst case: one cached BFS to find the candidates (same as
today), plus at most 2 × `MAX_CANDIDATES` safety searches, plus up to 6
fallback searches. Each safety search stops at its first proof. In open
ground that's about the tiles within L'/2 steps. Check with
`unswbc run --sandbox` that no game comes near the judge's per-turn budget.

**Measured 2026-09-26 (sandbox, seed 1, vs starterbot):** the budget was
already exceeded before this fix. The pearl search explores the whole
reachable map when no pearl is known, which alone costs about 76M points on
a 64×64 map. It's worst on the first turn, which also pays for imports and
setup. This fix raises the median turn cost (e.g. 18M → 30M on `devil`),
and more games now lose a dragon on turn 1 (`default`, `queen_of_spades`).
Fixing the pearl search's cost is a separate change.

## Delivery

One fix, one branch (`fix/snake-trapped`), atomic commits, merged into
`main` once when the whole change is done and tested. Suggested commit order:

1. `pathfinding`: `VirtualBody`, `body=` / `known_only=` on `can_enter` /
   `bfs`, `Search.path_tiles`, and the cache skipping virtual searches.
   Then its tests.
2. `decisions`: `final_body` and `goal_is_safe`, then their tests.
3. `decisions`: the new `find_nearest_pearl` and `fallback_dir`, then their tests.
4. `main.py` wiring and its tests.

## Out of scope

Planned as later, separate changes:

- **Map symmetry.** Every map is mirrored left-to-right, mirrored
  top-to-bottom, or rotated 180°, and a tile shares its pearl countdown with
  its mirror (`map-info.md`, `pearls.md`). Work out which symmetry this map
  has from the edges we've seen, then copy every mapped edge to its mirror.
  That gives the known-only check twice the terrain.
- **Dead-end pockets.** Repeatedly remove tiles with at most one open
  neighbour, treating unseen edges as open. The removed tiles are dead ends
  even in the best case, so pearls in them can be rejected without a search.
  Seeing new kelp only removes more tiles, so this can update as the map
  fills in.

Not planned yet:

- Splitting off the tail when doomed, to keep segments that would
  otherwise drop as pearls. This is the natural next step once
  `fallback_dir` can report "no safe move".
- Room sizes and bottlenecks (Tarjan's algorithm). They'd let most checks
  be skipped. The sandbox numbers above suggest cost work is needed, but the
  pearl search is the bigger cost, so start there.
- Predicting other dragons, head-to-head fights, sprinting.
- Picking pearls by value (the richest cluster) rather than by distance.

## Testing

`tests/test_pathfinding.py`, `tests/test_decisions.py`, `tests/test_main.py`.

"Trapped" means no way to keep moving, whatever the cause: kelp, our own
body, or other dragons (enemy or friendly) seen this round. Each trap test
below has a variant where some or all of the walls are dragon bodies.

1. `VirtualBody`: `seg` keeps the newest index on revisits; `known_prefix`
   stops at the first `-1`; `can_enter` with a virtual body matches the Map
   self layer for the same body.
2. `known_only`: an unseen edge isn't crossed; a seen open edge and a linked
   portal are.
3. Virtual and `known_only` searches don't touch or reuse the per-turn cache.
4. `final_body`: plain step, eating, a path through tiles the body has
   left, and a path longer than L.
5. `goal_is_safe`:
   - a pearl at the end of a 1-wide dead end fails, even with free
     neighbours at arrival;
   - a pearl in open ground passes via exit (b), the loop;
   - a long 1-wide dead end fails however many tiles it has; a 2-wide
     pocket with a long enough loop passes; a loop shorter than
     L' + CYCLE_SLACK fails;
   - a pearl whose tail is reachable in a tight loop passes via exit (a);
   - a pearl behind an unseen corridor fails the known check and passes
     the optimistic one;
   - `-1` in the body blocks exit (a) beyond `known_prefix`;
   - a pearl in open ground that enemy bodies seen this round close off
     into a space with no long enough loop fails;
   - the same enemy bodies seen *last* round don't block (`max_age = 0`);
   - a pocket made partly of kelp and partly of a friendly body fails.
6. `find_nearest_pearl`: skips a nearer trap pearl for a farther safe one;
   prefers tier 1 over a nearer tier 2; stops after `MAX_CANDIDATES`;
   takes a tier-2 pearl only when its first step stays known-safe (refused
   when the first step enters a corridor whose end is out of view).
7. `fallback_dir`: turns away from a pocket mouth when heading straight in
   would be fatal, including a pocket formed by enemy bodies.
8. Smoke test: the same 16 games as the problem statement (both teams,
   seeds 1–2) with `debug.flag`. `MOVE trapped` lines and trap deaths
   should drop from the baseline, with no `MOVE bad` lines apart from
   trapped ones. A trap death is a wall, self or "hit another dragon" death
   that follows a `MOVE trapped`. `MOVE trapped` counts every trap,
   including ones caused by other dragons (`why_not` reason `dragon`).
   Head-to-head losses don't count. Run once with `--sandbox` to check the
   time budget.
