# Spec: a cheaper first turn — lazy map, cheaper edge reads, lazy imports (botv6)

Date: 2026-10-02
Status: implemented on branch `feat/botv6-lazy-map` (§2 and §4; §3 measured and dropped, see §8)

## What the user said (verbatim)

> I want to implement lazy loading of map so that we dont exceed time in first time , i am exceeding just setting up in 2 maps right now, all my bots die on turn 1

> ive also downloaded the replays if it gives u any clue. and update the maps we have by running some unswbc command

> yeah go ahead with 1+2+3

("1+2+3" = §2, §3 and §4 below.)

## 1. The problem, measured

Ladder battle M868127 (replays in `replays/ladder/battle-M868127-replays.zip`): on the
two 64x64 maps, Around UNSW (M868129) and Australia (M868131), every one of our dragons
dies in round 0 with `no_valid_action`: its first turn hit the judge's 100M points.
On the other maps every fresh process (the dragons the game starts with, and every split
child) already costs 85-95M on the judge (Queen of Spades median 85.8M, Slithery Fight
90.5M, Islands 93.0M, max 94.9M).

The judge charges about 4.5M more than the local sandbox (Queen of Spades round 0:
81.3M local, 85.8M judge). Local sandbox, help.map (64x64), round 0, botv6 at b2d4a86:

| part | points |
|---|---|
| imports | ~55M (helper 14.8, policy 5.1, heapq+__future__ 3.9, ~1-2.4M for each of our other modules) |
| `Map(64, 64)` | 10.2M: the geometric-neighbour table `_geo_nbr` 9.1M, the flat lists 0.3M, `nbr = geo[:]` 0.5M |
| first `Map.update` | 26.3M: `ct.get_tiles()` (helper's lazy parse) 15.5M, the 196 new edges 8.9M, rest 2M |
| the planner's cheap `first_turn` | 0.4M |

Not the cause: compiling our source (shipping `.pyc` files changes nothing), and numpy
(importing it costs 5.9M and `.tolist()` of the table another 5.9M).

Goal: a fresh process's turn on a 64x64 map at or under ~75M locally (~80M on the judge),
and no new hidden restarts on later turns.

## 2. Lazy map (`mapping.py`, `main.py`)

### 2.1 `Map(w, h, lazy=False)`

- `lazy=False` (the default; every test and tool that builds a Map): behaves exactly as now,
  with `nbr` fully built.
- `lazy=True` (only `main.py`): the flat lists are allocated, but `nbr` starts as
  `[-1] * (4 * n)` and no row is built.
- The `_geo_nbr` table is removed in both modes. A method `geo(slot) -> int` returns the
  geometric neighbour by arithmetic: the tile one step in direction `slot & 3` from tile
  `slot >> 2`, wrapping. `set_edge` and `_link_portal_pair` use it, and so do the tests
  that used `m._geo_nbr[...]`.
- The eager build of `nbr` must stay at least as cheap as now: reuse the slice-based build,
  then copy it into nbr; no per-tile Python loop.

### 2.2 Rows

A row `y` is *built* when all 4·w of its `nbr` slots hold their geometric neighbours,
overwritten by any edge `set_edge` has written for that row since.
`Map` keeps a per-row built flag (a bytearray of h, or similar).

- `build_rows(y, r)`: builds rows `y-r .. y+r`, wrapped mod h, skipping rows already built.
  If `2r+1 >= h`, this builds every row.
- `build_all()`: builds every row not built yet. Afterwards `complete` is True.
- `complete`: True when every row is built. It is True from the start when `lazy=False`.

### 2.3 Building a row never loses an edge

`set_edge` (and portal linking) may write the slots of a tile in a row that isn't built
yet. Before writing, it builds that row (and the row of the other tile of the same edge).
This keeps the order "geometric first, edges on top", so a later `build_all` never
overwrites kelp (-1) or portal links/unknown exits (-2).

### 2.4 `main.py`

- `m = Map(w, h, lazy=True)`.
- On a process's first turn, right after `unswbc.update` and before `m.update`:
  `m.build_rows(head_y, FIRST_TURN_ROWS)` with `FIRST_TURN_ROWS = 5` (vision radius 3, plus
  2 for an enemy head's sprint, which the first turn's `enemy_check` looks at). This is a
  constant in `hyperparameters.py`.
- On every later turn, if not `m.complete`, call `m.build_all()` first. This normally
  happens on the process's second turn.

### 2.5 Behaviour and edge cases

- On the first turn, slots in unbuilt rows read -1 (blocked). Consumers already handle -1
  (kelp). The cheap first turn (`normal_turn.first_turn`, `queen_turn.first_turn`,
  `movement.trapped`) only looks at tiles within 5 rows of the head, which are built.
- A sonar-reported far-away queen: `intel.board.update` may compute her ring from slots in
  unbuilt rows on the first turn. It gets -1 for those and skips them, as it does for kelp.
  The ring next to *us* is inside the band.
- Small maps (h <= 11): the first turn builds every row, the same as before.
- Map wrap: the band wraps around the top/bottom edge.
- Portals on the first turn: both ends of a linked portal were seen this turn, so they lie
  in the band; §2.3 covers any write outside it anyway.
- Expected saving: about 8.5M on turn 1 on 64x64 (~4M on 63x27 / 56x40), moved to turn 2.

## 3. Cheaper edge reading in `Map.update`

Writing the 196 new edges of the first turn costs 8.9M, about 45k points each. Much of
this is dict lookups keyed by Enum members (`_EDGE_MAP[edge.get_edge_type()]`,
`_DIR_MAP[dragon.get_dir()]`): Enum's `__hash__` is Python code, so every lookup is a
Python call. Replace these lookups in `Map.update` with ones that hash no Enum member,
for example keyed by the member's `_value_` or `_name_` (both plain instance attributes).
Don't change `helper.py`. The values written must not change: the tests in
`test_mapping_*.py` keep passing, plus a test pinning EMPTY->1, KELP->2, PORTAL->3 and the
four directions. Measure before/after with the sandbox profile (§6) and keep the change
only if it saves at least 3M on the first turn.

## 4. Lazy imports (`normal_turn.py`, `queen_turn.py`)

The fresh turn imports only what it uses. These modules are imported on the process's
second turn, at the top of `execute_turn` when it is not the first turn:

- `normal_turn`: attacking, defendqueen, explorer, fallback, pearls, routes, splitting
- `queen_turn`: defense, explorer, fallback, patrol, pearls, routes, splitting

They are not used on the first turn, including by its distress, merge-suicide and
first_turn paths (the implementer verifies this; if one is, keep it eager). Use a single
`_load_rest()` per planner that does the imports and binds the module globals, called once.
Tests that reach these names through `normal_turn.<module>` / `queen_turn.<module>` call
`_load_rest()` (via a fixture), or patch the module itself. Modules that `intel`/`merge`/
`movement`/`safety` already import stay eager (no gain).

Edge cases:
- Distress or merge-suicide on the second turn returns before planning: `_load_rest()`
  still runs at the top of `execute_turn`, so the third turn doesn't pay twice. Order:
  the fresh check first, then `_load_rest()` when not fresh.
- Expected saving: ~9-10M on turn 1, moved to turn 2. Turn 2 then pays imports
  (~10M) + `build_all` (~8.5M on 64x64) + its full planning. Warm turns on the ladder:
  median ~26M, max 73M. §6 measures turn 2.

## 5. Out of scope

- Slithery Fight (M868127): 1168 deaths, many `no_valid_action` in rounds 2-6 on turns
  that did not hit the limit. Something else sends no action. That gets its own branch.
- `policy`'s NamedTuple (5.1M), helper's parse (15.5M per turn), merging modules.

## 6. Testing

- Unit tests (`tests/test_mapping_lazy.py`): `build_rows` builds exactly the wrapped band;
  `build_rows` then `build_all` on a lazy map gives the same `nbr` as an eager map, with and
  without edges written in between (kelp, open, a linked portal pair, an unknown-exit
  portal), including a `set_edge` into an unbuilt row; `2r+1 >= h` builds everything;
  `geo()` equals the old table for several sizes (the reference loop in
  `test_mapping_cost.py`).
- The full suite: `bots/ourbot/botv6/run_tests.sh`.
- Sandbox (orchestrator): `lab/cpucheck/run.py` uncapped on help, big_empty, plus a ladder
  64x64 map. Measure the points of round 0 and of every fresh process's first and second
  turn, plus hidden restarts. Compare with b2d4a86.

## 7. Delivery

One branch, `feat/botv6-lazy-map`, atomic commits:

1. this spec;
2. `mapping`: `geo()` replaces `_geo_nbr` (tests updated), then the lazy mode with rows +
   `test_mapping_lazy.py`;
3. `main`: lazy Map + `FIRST_TURN_ROWS`;
4. `mapping`: edge reads without Enum hashing (+ test);
5. `normal_turn`/`queen_turn`: lazy imports (+ test fixture updates).

## 8. Results (local sandbox, uncapped; the judge charges ~4.5M more)

Deviations from §2-§4:
- §3 (edge reads without Enum hashing) is not committed. It saved 0.9M, below the 3M rule.
  Most of the "edges 8.9M" was a cyclic-GC pass of ~10M that happened to run inside the first
  `m.update`. With fewer imports on turn 1 that pass now runs on turn 2 (inside `_load_rest`).
  With `gc.disable()` (probe only) turn 2 drops by ~10M and turn 1 is unchanged.
- `build_all` shares one `list(range(n))` across rows (7.7M instead of 10.8M on 64x64). The
  11-row band costs 2.2-2.5M on 64x64 (~0.2M a row).
- `normal_turn` uses up its first-turn flag before the distress check.

help.map, seed 1, botv6 vs botv4, the same game turn for turn (b2d4a86 vs this branch):

| | main | branch |
|---|---|---|
| first turns (2397): median / max | 98.6 / 104.0M | 72.1 / 77.6M |
| first turns over 100M | 221 | 0 |
| second turns (2265): median / p99 / max | 26.8 / 88.1 / 190.5M | 53.9 / 115.2 / 217.3M |
| second turns over 100M | 16 | 45 |
| later turns over 100M | 47 | 47 |
| hidden restarts | 0 | 0 |

The other 64x64 maps on this branch (big_empty, and Australia and Around UNSW taken from the
ladder replays): first turn max 74.1 / 70.7 / 71.3M, second turn max 77.6 / 65.8 / 62.4M,
no turn over 100M, no hidden restarts. Round 0 on help: 97.3M -> 70.5M (normal), 97.8M ->
71.0M (queen).

Open: the second turn now carries ~27M of overhead (`build_all` 7.7M, imports 9M, the GC
pass 10M), so on help a second turn whose planning is heavy goes over 100M more often (16 ->
45). Options for a follow-up: `gc.freeze()` after imports, or one more cheap turn before
full planning.
