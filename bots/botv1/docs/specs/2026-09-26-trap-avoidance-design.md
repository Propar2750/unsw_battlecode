# Trap Avoidance Design

Date: 2026-09-26
Status: spec, not implemented.

## Files (all in `bots/botv1/`)

| File | Change |
|---|---|
| `pathfinding.py` | `can_enter` and `bfs` accept a virtual body and a "known edges only" mode; `Search.path_tiles` |
| `decisions.py` | **new** `final_body`, `goal_is_safe`, `fallback_dir`; `find_nearest_pearl` only returns pearls it checked are safe |
| `mapping.py` | map symmetry detection and mirroring (phase 3); dead-end pockets (phase 4) |
| `main.py` | passes `body.tiles` to the planner; uses `fallback_dir` when no pearl is chosen |
| `tests/` | one test file per module, as today |

`helper.py`, `selfbody.py`, `actions.py` and `movement.py` are not changed.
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
- Every map is symmetric: mirrored left-to-right (x ↦ w−1−x), top-to-bottom
  (y ↦ h−1−y), or rotated 180°. A tile and its mirror share a pearl
  countdown (`map-info.md`, `pearls.md`).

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
- **(b) Enough room.** The search has reached `L' + AREA_SLACK` tiles. This
  is a heuristic rather than a proof: there's room to manoeuvre. It stops
  open-space searches after about L' tiles.
- **Exhausted.** Neither happened before the search ran out of tiles, so the
  goal is unsafe. That's a pocket, and pockets are small, so this is cheap
  too.

Cost: about L' + AREA_SLACK tiles in the worst case, and far fewer in
pockets. It doesn't depend on map size.

### 3. Pessimistic before committing

Every check runs in one of two modes:

| Mode | Unseen edges | Used for |
|---|---|---|
| **known** | treated as kelp (`m.edge[slot] == 0` skipped) | accepting a goal (tier 1) |
| **optimistic** | treated as open (as `bfs` does today) | fallback when no tier-1 goal exists (tier 2) |

Everything behind the snake is already mapped, so the known mode passes
easily in explored terrain. It fails exactly when the only way out after
eating goes through unseen terrain, i.e. an unmapped corridor or pocket.
The effect is "enter a 1-wide corridor only once we've seen its exit",
without any code that detects corridors. We re-plan every turn, so taking
a tier-2 goal only commits the next step. As the snake gets closer, more
of the terrain is seen and the goal gets re-checked.

### 4. Symmetry doubles what we know (phase 3)

Three candidate symmetries are kept in a bitmask. Every edge the snake sees
for the first time is compared with the edge at its mirror position, if
that one is known. A mismatch between kelp, open and portal removes that
candidate. So does a mismatch between "never spawns" and "spawns". Once
exactly one candidate is left, every known edge is copied to its mirror
position, as are all edges seen later. Portal ids are not mirrored: the
mirror of a portal stays unknown. If all three candidates are ruled out,
that's a bug or a misread: log it under `DEBUG` and stop mirroring.

### 5. Dead-end pockets (phase 4)

Treat unseen edges and portals as open, then repeatedly remove tiles with
at most one open neighbour that hasn't already been removed. Removed tiles
form tree-shaped dead ends: a snake that walks into one away from the rest
of the map must eventually hit a leaf, and it can't turn round. Unseen
edges were treated as open, so a removed tile is a dead end in the best
case too, and rejecting it is always correct. Seeing new kelp only lowers
counts, so the removal continues from the affected tiles. It never has to
be undone or rerun from scratch.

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
AREA_SLACK = 2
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
   Tiles in a pocket are skipped when the head isn't in one (phase 4).
   The goal returns True once the list is full.
3. Return the first candidate that passes `goal_is_safe(known_only=True)`,
   else the first that passes `goal_is_safe(known_only=False)`, else None.

`fallback_dir` (no pearl chosen): for each direction `movement.first_safe`
would accept, take one step without eating (`eat=False`) and check it.
Take the first direction whose step passes the known check, then the
optimistic check. Failing both, take the direction whose optimistic search
reaches the most tiles (still capped at L + AREA_SLACK), and failing that,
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

### `mapping.py` (phases 3–4)

```python
Map.sym            # bitmask of candidates: 1 = mirror x, 2 = mirror y, 4 = rotate 180; starts 7
Map.mirror(idx) -> int          # -1 unless exactly one candidate remains
Map.pocket         # list[int]: 1 = tile is in a dead-end pocket
```
Symmetry checks and mirroring happen inside `set_edge` when an edge is
first written, and in `update` for `spawns`. Once symmetry is known,
mirroring `next_spawn` into tiles we haven't seen is behind a
`config.MIRROR_SPAWNS` flag, default off. It makes the snake chase pearls
it has never seen, which an enemy may already have eaten.

## Edge cases

| Case | Handling |
|---|---|
| `body_tiles` empty (first turn before `update`) or head unknown | `find_nearest_pearl` returns None; `fallback_dir` falls back to `first_safe` |
| `-1` tiles in the body (unknown portal exit, fresh start) | they block nothing; freed-trail proofs only use segments within `known_prefix` |
| Path revisits a tile the old body has already left | handled by the list slice; `seg` keeps the newest index |
| A pearl spawns on the path, so we grow early | the snake re-plans next turn; `TRAIL_GAP` absorbs one on the loop |
| Candidate reached only through unseen edges | fails the known check and is tier 2 at best |
| Fewer than `MAX_CANDIDATES` pearls on the map | BFS explores everything reachable, as today |
| Head already in a pocket | pocket skipping is off; `goal_is_safe` decides |
| Every candidate unsafe | `fallback_dir` |
| Every direction unsafe | `movement.step` logs `MOVE trapped` and sends anyway (unchanged) |
| Symmetry contradiction | log under `DEBUG`, set `sym = 0`, stop mirroring |
| Other dragons moving into our loop | not modelled; `max_age = 0` for them, as today |

## Cost

Per turn, in the worst case: one cached BFS to find the candidates (same as
today), plus at most 2 × `MAX_CANDIDATES` safety searches, plus up to 6
fallback searches. Each safety search is capped at about L + AREA_SLACK
tiles by exit (b). Symmetry and pockets only do work when a new edge is
seen. Check with `unswbc run --sandbox` that no game comes near the judge's
per-turn budget.

## Phases (each on its own branch, atomic commits, merged into `main`)

1. `pathfinding`: `VirtualBody`, `body=` and `known_only=` on
   `can_enter` / `bfs`, `Search.path_tiles`, and the cache skipping
   virtual searches.
2. `decisions`: `final_body`, `goal_is_safe`, the new
   `find_nearest_pearl`, `fallback_dir`, and the `main.py` wiring. Phases 1
   and 2 fix the deaths we saw.
3. `mapping`: symmetry detection and edge mirroring.
4. `mapping`: dead-end pockets, and the pocket skip in `find_nearest_pearl`.

## Out of scope

- Splitting off the tail when doomed, to keep segments that would
  otherwise drop as pearls. This is the natural next step once
  `fallback_dir` can report "no safe move".
- Room sizes and bottlenecks (Tarjan's algorithm). They'd let most checks
  be skipped, but exit (b) already caps the cost, so add them only if the
  sandbox shows we need them.
- Predicting other dragons, head-to-head fights, sprinting.
- Picking pearls by value (the richest cluster) rather than by distance.

## Testing

`tests/test_pathfinding.py`, `tests/test_decisions.py`, `tests/test_mapping_*.py`,
`tests/test_main.py`:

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
   - a pearl in open ground passes via exit (b);
   - a pearl whose tail is reachable in a tight loop passes via exit (a);
   - a pearl behind an unseen corridor fails the known check and passes
     the optimistic one;
   - `-1` in the body blocks exit (a) beyond `known_prefix`.
6. `find_nearest_pearl`: skips a nearer trap pearl for a farther safe one;
   prefers tier 1 over a nearer tier 2; stops after `MAX_CANDIDATES`.
7. `fallback_dir`: turns away from a pocket mouth when heading straight in
   would be fatal.
8. Symmetry: each of the three candidates is identified from a handful of
   edges; a contradiction logs and turns mirroring off; mirrored edges
   match the real map on every file in `maps/`.
9. Pockets: a 1-wide dead end is fully removed; a 2-wide dead end isn't;
   seeing new kelp extends the pocket; a portal counts as an open edge.
10. Smoke test: the same 16 games as the problem statement (both teams,
    seeds 1–2) with `debug.flag`. `MOVE trapped` and wall/self deaths
    should drop from the baseline, with no `MOVE bad` lines apart from
    trapped ones. Run once with `--sandbox` to check the time budget.
