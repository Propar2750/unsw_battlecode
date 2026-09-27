# Pearl Search Rework Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace botv1's pearl search and safety check with a simpler one: closest pearl within `PEARL_RADIUS` walking steps whose `safe_check` says `ROOM`, with every tunable number in `hyperparameters.py`.

**Architecture:** `decisions.py` keeps its three public planners (`find_nearest_pearl`, `fallback_dir`, `final_body`). `goal_is_safe` (bool, two modes, budget) is replaced by `safe_check` (three result codes, seen edges only, no budget, no loop proof). A new `hyperparameters.py` holds `PEARL_RADIUS`, `ROOM_TILES`, `TRAIL_GAP`, read at call time.

**Tech Stack:** Python 3.13 (`.venv`), pytest via `bots/ourbot/botv1/run_tests.sh`, arena harness `arena/tournament.py`.

**Spec:** `bots/ourbot/botv1/docs/specs/2026-09-27-pearl-search-rework-design.md`

## Global Constraints

- All changes are inside `bots/ourbot/botv1/` (paths below are relative to it unless they start with `arena/`).
- Branch: `feat/pearl-search-rework` (already exists, spec committed). One branch, atomic commits, one merge into `main` at the end.
- Never edit or move comments starting with `Human:`. In `decisions.py` the line `"""Human: it will firstly find the nearest pearl, ..."""` must stay verbatim, directly above `def find_nearest_pearl`.
- Modules read tunables as `hyperparameters.X` at call time (`import hyperparameters`), never `from hyperparameters import X`. Tests monkeypatch `hyperparameters`, not `decisions`.
- `main.py`, `pathfinding.py`, `mapping.py`, `movement.py`, `selfbody.py`, `actions.py`, `helper.py` are not changed.
- `find_nearest_pearl` returns `(idx, dist, first_dir)` or `None`; `fallback_dir` returns a direction int or `-1` (only when no direction is legal). Signatures unchanged.
- Run Python only as `env -u PYTHONPATH .venv/bin/python` (from repo root); run tests with `bots/ourbot/botv1/run_tests.sh`.
- Final values: `PEARL_RADIUS = 5`, `ROOM_TILES = 15`, `TRAIL_GAP = 1`.
- Every commit message ends with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

- A pearl one step away whose check is `UNKNOWN_NO_PATH` is never taken (its first step is the eat itself) — test in Task 2.
- Fallback with an unknown-fog side and a bigger fully-seen dead end must pick the fog side, not the one with more tiles — test in Task 2.
- Fallback must take a later `ROOM` direction over an earlier `UNKNOWN_NO_PATH` one — test in Task 2.
- `ROOM` must win when room is reached before any unseen edge matters, even though the area has unseen edges — test in Task 2 (`test_room_wins_over_unseen_edges`).
- Removing the budget must not put turns over the judge's CPU limit — measured in Task 4 (sandbox arena, over-limit count must be 0).

---

### Task 1: `hyperparameters.py` (pure move, no behaviour change)

**Files:**
- Create: `hyperparameters.py`
- Modify: `decisions.py` (constants block lines 17–23, uses of `PEARL_RADIUS`, `ROOM_TILES`, `TRAIL_GAP`)
- Modify: `tests/test_decisions.py`, `tests/test_safety.py` (references to those three names)

**Interfaces:**
- Produces: module `hyperparameters` with `PEARL_RADIUS: int`, `ROOM_TILES: int`, `TRAIL_GAP: int`.

- [ ] **Step 1: Create `hyperparameters.py`** with today's values (they change in Task 3):

```python
"""Every tunable number for botv1's planner, in one place.

Read as hyperparameters.X at call time (never `from hyperparameters import X`),
so tests and tuning can change a value in one place.
"""

PEARL_RADIUS = 7   # walking steps (no sprint) we look for pearls within
ROOM_TILES = 100   # tiles a safety search must reach to call it room to keep moving
TRAIL_GAP = 1      # spare steps when following our own trail; absorbs one surprise pearl
```

- [ ] **Step 2: Point `decisions.py` at it.** Delete the three lines `TRAIL_GAP = 1 ...`, `PEARL_RADIUS = 7 ...`, `ROOM_TILES = 100 ...` from the constants block (keep `CYCLE_SLACK`, `MAX_CANDIDATES`, `SAFETY_BUDGET`, `FALLBACK_RESERVE` for now). Add `import hyperparameters` next to the other imports. Replace every code use:
  - `max_dist=PEARL_RADIUS` → `max_dist=hyperparameters.PEARL_RADIUS`
  - in `_safety`: read `room = hyperparameters.ROOM_TILES` and `gap = hyperparameters.TRAIL_GAP` once near the top of the search setup, then use `room` wherever `ROOM_TILES` was used (`stop = ...`, `cut = count < ...`) and `gap` in place of `TRAIL_GAP` in `trail`.

- [ ] **Step 3: Update tests.** In both test files add `import hyperparameters` and replace:
  - `decisions.PEARL_RADIUS` → `hyperparameters.PEARL_RADIUS`
  - `decisions.ROOM_TILES` → `hyperparameters.ROOM_TILES`
  - `monkeypatch.setattr(decisions, "ROOM_TILES", ...)` → `monkeypatch.setattr(hyperparameters, "ROOM_TILES", ...)`

  Check with `grep -n "decisions\.\(PEARL_RADIUS\|ROOM_TILES\|TRAIL_GAP\)\|\"ROOM_TILES\"\|\"TRAIL_GAP\"\|\"PEARL_RADIUS\"" bots/ourbot/botv1/tests/*.py` — only `hyperparameters` forms may remain.

- [ ] **Step 4: Run the suite.** `bots/ourbot/botv1/run_tests.sh` → all pass (same count as before the task).

- [ ] **Step 5: Commit.**

```bash
git add bots/ourbot/botv1/hyperparameters.py bots/ourbot/botv1/decisions.py bots/ourbot/botv1/tests/test_decisions.py bots/ourbot/botv1/tests/test_safety.py
git commit -m "botv1: move PEARL_RADIUS, ROOM_TILES, TRAIL_GAP into hyperparameters.py

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: `safe_check` with three results; planners use it

**Files:**
- Modify (rewrite): `decisions.py`
- Modify (rewrite): `tests/test_safety.py`
- Modify: `tests/test_decisions.py`

**Interfaces:**
- Consumes: `hyperparameters.PEARL_RADIUS`, `.ROOM_TILES`, `.TRAIL_GAP` (Task 1); `pathfinding.bfs`, `pathfinding.Search(m, start, now, max_age, body, known_only)` with `.run(goal=...)`, `.found`, `.unseen_skipped`, `.path_tiles(idx)`, `.dist`, `.first`; `pathfinding.VirtualBody(tiles)` with `.length`, `.seg`, `.known_prefix`.
- Produces (in `decisions`): constants `ROOM = 0`, `UNKNOWN_NO_PATH = 1`, `NO_WAY_BACK = 2`; `safe_check(m, body_tiles, path_tiles, now, eat=True) -> int`; `_safety(m, body_tiles, path_tiles, now, eat=True) -> (code, tiles_reached)`; `clear_cache()`; unchanged `final_body`, `find_nearest_pearl`, `fallback_dir` signatures. Removed: `goal_is_safe`, `CYCLE_SLACK`, `MAX_CANDIDATES`, `SAFETY_BUDGET`, `FALLBACK_RESERVE`, `_safety_spent`, every `limit` / `known_only` parameter.

- [ ] **Step 1: Rewrite `tests/test_safety.py`** to this content:

```python
import decisions
import hyperparameters
from decisions import NO_WAY_BACK, ROOM, UNKNOWN_NO_PATH, final_body, safe_check
from mapping import pack_occ
from trapboard import blank, carve, see_all, tiles

N, E, S, W = 0, 1, 2, 3


# --- final_body ---

def test_final_body_plain_step_keeps_length():
    assert final_body([1, 2, 3], [4], eat=False) == [2, 3, 4]


def test_final_body_eat_grows_by_one():
    assert final_body([1, 2, 3], [4, 5]) == [2, 3, 4, 5]


def test_final_body_path_longer_than_body():
    assert final_body([1, 2], [3, 4, 5, 6]) == [4, 5, 6]


def test_final_body_path_through_tiles_body_has_left():
    # tail 1 has left by the time we return to it
    assert final_body([1, 2, 3], [4, 5, 1]) == [3, 4, 5, 1]
    assert final_body([1, 2, 3], [4, 5, 1], eat=False) == [4, 5, 1]


def test_final_body_empty():
    assert final_body([], []) == [] and final_body([], [], eat=False) == []


# --- safe_check: kelp traps ---

def dead_end_board():
    """Corridor y=5 from x=2 to x=7, then a 3-deep dead end turning south at x=8."""
    m = blank()
    carve(m, [(x, 5) for x in range(2, 9)] + [(8, 6), (8, 7)])
    return m


def test_fully_seen_dead_end_is_no_way_back():
    m = dead_end_board()
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5), (7, 5)])
    assert m.nbr[m.idx(7, 5) * 4 + E] == m.idx(8, 5)       # a free tile right after eating
    assert safe_check(m, body, path, 1) == NO_WAY_BACK


def test_open_ground_is_room():
    m = see_all(blank())
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5)])
    assert safe_check(m, body, path, 1) == ROOM


def ring(m, x0, y0, size):
    """Tiles on the border of a size x size square, clockwise from the top left."""
    top = [(x0 + i, y0) for i in range(size)]
    right = [(x0 + size - 1, y0 + i) for i in range(1, size)]
    bottom = [(x0 + i, y0 + size - 1) for i in range(size - 2, -1, -1)]
    left = [(x0, y0 + i) for i in range(size - 2, 0, -1)]
    return top + right + bottom + left


def test_tight_loop_is_room_by_following_the_trail():
    m = blank()
    r = ring(m, 2, 2, 4)                                     # 12-tile 1-wide loop
    carve(m, r)
    body = tiles(m, r[0:5])                                  # tail first, moving clockwise
    path = tiles(m, [r[5]])
    assert safe_check(m, body, path, 1) == ROOM


def test_unknown_body_tile_blocks_trail_proof_beyond_it():
    m = blank()
    r = ring(m, 2, 2, 4)
    carve(m, r)
    body = tiles(m, r[0:4] + [None])                         # final segment 1 unknown
    path = tiles(m, [r[5]])
    assert safe_check(m, body, path, 1) == NO_WAY_BACK


def test_dead_end_with_unseen_exit_is_unknown():
    m = blank()
    # dead-end board, but the edge out of the far end is unseen
    carve(m, [(x, 5) for x in range(2, 9)] + [(8, 6), (8, 7)], unseen=[(8, 7, S)])
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5), (7, 5)])
    assert safe_check(m, body, path, 1) == UNKNOWN_NO_PATH


def test_room_wins_over_unseen_edges():
    # 6 x 12 seen room (72 tiles) with one unseen edge out of its corner:
    # room is proved before the unseen edge matters
    m = blank()
    carve(m, [(x, y) for x in range(6) for y in range(12)], unseen=[(5, 11, E)])
    body = tiles(m, [(0, 5), (1, 5), (2, 5)])
    decisions.clear_cache()
    assert safe_check(m, body, [], 1, eat=False) == ROOM


def test_empty_body_or_unknown_head_is_no_way_back():
    m = see_all(blank())
    assert safe_check(m, [], tiles(m, [(1, 1)]), 1) == NO_WAY_BACK
    assert safe_check(m, tiles(m, [(1, 1), None]), [], 1) == NO_WAY_BACK


# --- safe_check: traps made of other dragons ---

LINE = [(1, 1), (2, 1), (3, 1)]
AROUND = [(0, 1), (4, 1), (1, 0), (2, 0), (3, 0), (1, 2), (2, 2), (3, 2)]


def dragon_box(m, now, walls, team=1, seen=None):
    seen = now if seen is None else seen
    for x, y in walls:
        i = m.idx(x, y)
        m.occ[i] = pack_occ(team, 0, 0, 9)
        m.last_seen[i] = seen


def test_open_ground_closed_off_by_enemies_is_no_way_back():
    m = see_all(blank(now=5))
    dragon_box(m, 5, AROUND)
    body = tiles(m, LINE[:2])
    path = tiles(m, LINE[2:])
    assert safe_check(m, body, path, 5) == NO_WAY_BACK


def test_enemies_seen_last_round_do_not_block():
    m = see_all(blank(now=5))
    dragon_box(m, 5, AROUND, seen=4)
    body = tiles(m, LINE[:2])
    path = tiles(m, LINE[2:])
    assert safe_check(m, body, path, 5) == ROOM


def test_pocket_of_kelp_and_friendly_body_is_no_way_back():
    m = see_all(blank(now=5))
    m.my_team = 0
    dragon_box(m, 5, AROUND[:4], team=0)                    # friendly on the left and top
    for x, y in AROUND[4:]:                                  # kelp between the line and the rest
        for d in range(4):
            if m._geo_nbr[m.idx(x, y) * 4 + d] in {m.idx(*p) for p in LINE}:
                m.set_edge(m.idx(x, y), d, 2, -1)
    body = tiles(m, LINE[:2])
    path = tiles(m, LINE[2:])
    assert safe_check(m, body, path, 5) == NO_WAY_BACK


def test_long_dead_end_is_no_way_back():
    m = blank(20, 20)
    carve(m, [(x, 5) for x in range(2, 18)])               # 16-tile 1-wide dead end both ways
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5)])
    assert safe_check(m, body, path, 1) == NO_WAY_BACK


def test_two_wide_pocket_is_room_by_trail():
    m = blank(20, 20)
    pocket = [(x, y) for x in range(2, 12) for y in (5, 6)]
    carve(m, pocket)
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5)])
    assert safe_check(m, body, path, 1) == ROOM


def test_small_loop_is_not_enough_for_a_long_snake():
    m = blank(20, 20)
    box = [(x, y) for x in range(2, 5) for y in (5, 6)]      # 3 x 2: loop of 6
    carve(m, box)
    body = tiles(m, [(2, 6), (2, 5), (3, 5)])                # eats -> 4: tail frees in time
    assert safe_check(m, body, tiles(m, [(4, 5)]), 1) == ROOM
    long_body = tiles(m, [(3, 6), (2, 6), (2, 5), (3, 5)])  # eats -> 5: no spare step
    assert safe_check(m, long_body, tiles(m, [(4, 5)]), 1) == NO_WAY_BACK


# --- per-turn cache ---

import pathfinding  # noqa: E402


def count_searches(monkeypatch):
    """Patch pathfinding.Search to count constructions; returns the running count list."""
    made = []
    real = pathfinding.Search

    def counting(*args, **kwargs):
        made.append(args)
        return real(*args, **kwargs)

    monkeypatch.setattr(pathfinding, "Search", counting)
    return made


def test_same_state_twice_runs_one_search(monkeypatch):
    m = see_all(blank())
    decisions.clear_cache()
    made = count_searches(monkeypatch)
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5)])
    first = decisions._safety(m, body, path, 1)
    assert decisions._safety(m, body, path, 1) == first
    assert safe_check(m, body, path, 1) == first[0]
    assert len(made) == 1


def test_same_final_body_by_another_route_shares_the_result(monkeypatch):
    # the key is the final body, not the arguments that led to it
    m = see_all(blank())
    decisions.clear_cache()
    made = count_searches(monkeypatch)
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    step = tiles(m, [(5, 5)])
    a = decisions._safety(m, body, step, 1, eat=True)                     # grows to 4
    b = decisions._safety(m, tiles(m, [(1, 5)]) + body, step, 1, eat=False)
    assert a == b and len(made) == 1


def test_any_change_of_state_runs_a_new_search(monkeypatch):
    m = see_all(blank())
    decisions.clear_cache()
    made = count_searches(monkeypatch)
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5)])
    safe_check(m, body, path, 1)
    safe_check(m, body, path, 1, eat=False)                            # other final body
    safe_check(m, body, tiles(m, [(4, 4)]), 1)                         # other final body
    safe_check(m, body, path, 2)                                       # now
    safe_check(m, body, path, 2)                                       # (cached)
    safe_check(see_all(blank()), body, path, 2)                        # Map
    assert len(made) == 5
    decisions.clear_cache()
    safe_check(m, body, path, 1)
    assert len(made) == 6


def test_cached_results_match_uncached_on_random_states():
    import random
    rng = random.Random(2)
    for _ in range(100):
        m = blank(rng.randrange(6, 14), rng.randrange(6, 14))
        if rng.random() < 0.5:
            see_all(m)
        for _ in range(rng.randrange(m.n // 2)):
            m.set_edge(rng.randrange(m.n), rng.randrange(4), 2, -1)
        for _ in range(rng.randrange(m.n // 6)):
            i = rng.randrange(m.n)
            m.occ[i] = pack_occ(1, 0, 0, 9)
            m.last_seen[i] = 1
        body = [rng.randrange(m.n)]
        for _ in range(rng.randrange(1, 8)):
            body.insert(0, m._geo_nbr[body[0] * 4 + rng.randrange(4)])
        queries = []
        for _ in range(12):
            path = [m._geo_nbr[body[-1] * 4 + rng.randrange(4)]]
            queries.append((path, rng.random() < 0.5))
        queries += queries                                   # every state asked twice
        rng.shuffle(queries)
        decisions.clear_cache()
        cached = [decisions._safety(m, body, p, 1, e) for p, e in queries]
        fresh = []
        for p, e in queries:
            decisions.clear_cache()
            fresh.append(decisions._safety(m, body, p, 1, e))
        assert cached == fresh


# --- the ROOM_TILES rule ---

def snake_board(length=210, w=40, h=40):
    """Open, fully seen board with a snake laid in rows from (0, 0), tail first, head last.

    Returns (m, body). The tail is rows away from the head, so the trail proof
    can't close within ROOM_TILES tiles.
    """
    m = see_all(blank(w, h))
    xys = []
    for i in range(length):
        y, x = divmod(i, w)
        xys.append((x if y % 2 == 0 else w - 1 - x, y))
    return m, tiles(m, xys)


def test_big_open_region_is_room_and_stops_at_room_tiles(monkeypatch):
    m, body = snake_board()
    head = body[-1]
    step = m.nbr[head * 4 + S]
    decisions.clear_cache()
    code, count = decisions._safety(m, body, [step], 1, eat=False)
    assert code == ROOM and count == hyperparameters.ROOM_TILES
    # without the rule the same state needs many more tiles before the trail proves it
    monkeypatch.setattr(hyperparameters, "ROOM_TILES", 10 ** 9)
    decisions.clear_cache()
    code, count = decisions._safety(m, body, [step], 1, eat=False)
    assert count > 200


def corridor_board(free, w=150, seen=True):
    """1-wide dead-end corridor on y=1 from x=0: a 3-tile body at x=0..2 (head at 2, facing
    east) then `free` tiles. Kelp on every side of the corridor. seen=False leaves the
    edges between the free tiles beyond x=5 unseen. Returns (m, body)."""
    m = blank(w, 3)
    xs = range(0, 3 + free)
    open_idx = {m.idx(x, 1) for x in xs}
    for x in xs:
        idx = m.idx(x, 1)
        for d in range(4):
            nb = m._geo_nbr[idx * 4 + d]
            if nb in open_idx:
                beyond = (d == E and x >= 5) or (d == W and x >= 6)   # one physical edge
                if seen or not beyond:
                    m.set_edge(idx, d, 1, -1)
            else:
                m.set_edge(idx, d, 2, -1)
    return m, tiles(m, [(0, 1), (1, 1), (2, 1)])


def test_pocket_under_room_tiles_is_no_way_back(monkeypatch):
    monkeypatch.setattr(hyperparameters, "ROOM_TILES", 100)
    m, body = corridor_board(90)
    decisions.clear_cache()
    code, count = decisions._safety(m, body, [], 1, eat=False)
    assert code == NO_WAY_BACK and count == 90


def test_room_exactly_at_room_tiles(monkeypatch):
    m, body = corridor_board(90)                             # exactly 90 tiles reachable
    monkeypatch.setattr(hyperparameters, "ROOM_TILES", 90)
    decisions.clear_cache()
    assert decisions._safety(m, body, [], 1, eat=False) == (ROOM, 90)
    monkeypatch.setattr(hyperparameters, "ROOM_TILES", 91)
    decisions.clear_cache()
    assert decisions._safety(m, body, [], 1, eat=False) == (NO_WAY_BACK, 90)


def test_room_behind_unseen_edges_is_unknown():
    m, body = corridor_board(120, seen=False)
    decisions.clear_cache()
    code, count = decisions._safety(m, body, [], 1, eat=False)
    assert code == UNKNOWN_NO_PATH and count < 10            # only the seen stub counts


def test_same_room_fully_seen_is_room():
    m, body = corridor_board(120)
    decisions.clear_cache()
    assert safe_check(m, body, [], 1, eat=False) == ROOM     # known risk: a long dead end passes
```

- [ ] **Step 2: Update `tests/test_decisions.py`.**
  1. Imports: `from decisions import NO_WAY_BACK, fallback_dir, find_nearest_pearl` and `import hyperparameters` (keep the others).
  2. Replace `test_pearl_exactly_radius_steps_away_is_found` with a radius-generic version:

```python
def test_pearl_exactly_radius_steps_away_is_found():
    m = make(20, 20)
    r = hyperparameters.PEARL_RADIUS
    put_pearl(m, 5 + r, 5)
    got = find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL))
    assert got == (m.idx(5 + r, 5), r, E)
```

  3. Delete `test_stops_after_max_candidates`.
  4. Rename `test_prefers_farther_tier1_over_nearer_tier2` → `test_prefers_farther_room_pearl_over_nearer_unknown` (body unchanged).
  5. Replace `test_takes_tier2_when_first_step_stays_known_safe` with (head moved to 5 steps so it stays inside the Task 3 radius):

```python
def test_takes_unknown_pearl_when_first_step_is_room():
    m = room_and_corridor()
    put_pearl(m, 8, 5)
    got = find_nearest_pearl(m, m.idx(3, 5), 1, body_at(m, [(1, 5), (2, 5), (3, 5)]))
    assert got == (m.idx(8, 5), 5, E)
```

  6. Rename `test_tier2_refused_when_first_step_enters_unseen_corridor` → `test_unknown_pearl_refused_when_first_step_enters_unseen_corridor` (body unchanged).
  7. Add after it:

```python
def test_unknown_pearl_one_step_away_is_never_taken():
    m = room_and_corridor()
    put_pearl(m, 8, 5)
    # the only step is the eat itself, which leaves no known room
    assert find_nearest_pearl(m, m.idx(7, 5), 1, body_at(m, [(5, 5), (6, 5), (7, 5)])) is None
```

  8. In `test_fallback_nothing_passes_picks_roomiest_under_room_tiles` add `monkeypatch` as a parameter, add `monkeypatch.setattr(hyperparameters, "ROOM_TILES", 100)` as its first line, and replace the loop body with:

```python
        code, room = decisions._safety(m, body, [m.nbr[h * 4 + d]], 1, eat=False)
        assert code == NO_WAY_BACK and room < hyperparameters.ROOM_TILES
```

  9. Delete the whole `# --- the per-turn safety budget ...` section (`budget_corridor`, `small_budget` and the three tests after them).
  10. Add at the end:

```python
# --- fallback_dir: ROOM, then UNKNOWN_NO_PATH, then most tiles ---

def junction(west, east, unseen_end=None):
    """1-wide corridor on y=1 of a 30 x 5 board, head (10, 1) facing north into kelp, body
    from the south. `west` tiles run west of the head, `east` tiles east. unseen_end 'W' or
    'E' leaves that far end's outward edge unseen. A step west reaches west - 1 new tiles
    (east likewise). Returns (m, body, head)."""
    m = blank(30, 5)
    xy = [(x, 1) for x in range(10 - west, 11 + east)] + [(10, 2), (10, 3)]
    unseen = []
    if unseen_end == "W":
        unseen = [(10 - west, 1, W)]
    elif unseen_end == "E":
        unseen = [(10 + east, 1, E)]
    carve(m, xy, unseen=unseen)
    body = body_at(m, [(10, 3), (10, 2), (10, 1)])
    return m, body, m.idx(10, 1)


def test_fallback_prefers_unknown_over_bigger_certain_trap(monkeypatch):
    monkeypatch.setattr(hyperparameters, "ROOM_TILES", 100)
    m, body, h = junction(west=8, east=10, unseen_end="W")   # east first in order, more tiles
    decisions.clear_cache()
    assert fallback_dir(m, body, h, 1, N) == W


def test_fallback_takes_later_room_over_earlier_unknown(monkeypatch):
    monkeypatch.setattr(hyperparameters, "ROOM_TILES", 9)
    m, body, h = junction(west=10, east=8, unseen_end="E")   # east: 7 tiles then fog; west: 9
    decisions.clear_cache()
    assert fallback_dir(m, body, h, 1, N) == W
```

- [ ] **Step 3: Run the tests to see them fail.** `bots/ourbot/botv1/run_tests.sh` (from repo root; it always runs the whole `tests/` dir). Expected: `test_safety.py` and `test_decisions.py` fail to import `safe_check` / `ROOM` / `NO_WAY_BACK`; other files pass.

- [ ] **Step 4: Rewrite `decisions.py`** to this content (the `Human:` line is copied verbatim):

```python
"""Decision helpers: small planners that read the Map and pick a target.

Nothing here sends an action; callers pass the result to actions.py.

Safety (spec: docs/specs/2026-09-27-pearl-search-rework-design.md): a goal is
only worth taking if, from the body we'll have when we get there, the snake has
room to keep moving. safe_check answers with one of three codes:
  ROOM            ROOM_TILES tiles reached, or a way back along our own trail;
  UNKNOWN_NO_PATH no room through seen edges, but some edge was unseen;
  NO_WAY_BACK     no room, and every edge met was seen: a certain trap.
A snake trapped after all can still split its way out (main.py), so the check
only asks for a little room, not room for the whole body. Tunable numbers
live in hyperparameters.py.
"""
import hyperparameters
import movement
import pathfinding

ROOM = 0
UNKNOWN_NO_PATH = 1
NO_WAY_BACK = 2

"""Human: it will firstly find the nearest pearl, and it will also take into account if the snake can reach a pearl that is about to spawn before it reaches there ( assuming the snake doesnt sprint) . """
def find_nearest_pearl(m, head: int, now: int, body_tiles):
    """Closest pearl we can walk to without sprinting, one step per turn, with room after eating.

    A BFS from `head` (pathfinding.bfs, which holds the movement rules), at
    most PEARL_RADIUS steps deep. Distance is walking distance, so a pearl
    through a portal or round kelp counts by its real step count. Only tiles
    in m.pearl_tiles (a pearl seen, or a spawn tile) are tested. A tile at
    distance t counts if it has a pearl now, or one is due to spawn by the
    time we step onto it. Our t-th step happens in round now + t - 1, and
    countdowns tick at the start of a round, so the pearl must spawn by
    then: m.probable_pearl(idx, now + t - 1).

    Candidates are checked closest first with safe_check along their BFS
    path; the first ROOM is returned. If none is ROOM, the closest
    UNKNOWN_NO_PATH pearl is returned only if its *first step* is ROOM: we
    re-plan every turn, so this approaches it one step at a time and backs
    off once the next step would leave no known room (e.g. a corridor whose
    end we can't see yet). NO_WAY_BACK pearls are never taken.

    body_tiles: our body, tail first, head last (SelfBody.tiles).

    Returns (idx, dist, first_dir) with first_dir an int N=0 E=1 S=2 W=3,
    or None if no pearl qualifies.

    Edge cases (beyond pathfinding's):
      - head < 0 (body tracker lost the head) or no body_tiles: None;
      - m.pearl_tiles empty: None before any search;
      - no pearl within PEARL_RADIUS steps: None (main falls back to fallback_dir);
      - an UNKNOWN_NO_PATH pearl one step away is never taken: its first step is the eat;
      - other dragons block only if seen this round (older sightings have moved);
      - spawns can fail on an occupied tile; that is ignored.
    """
    if head < 0 or not body_tiles:
        return None
    pearl_tiles = m.pearl_tiles
    if not pearl_tiles:
        return None
    s = pathfinding.bfs(m, head, now, max_dist=0)      # this turn's search, no new work yet
    cands = []
    probable = m.probable_pearl
    base = now - 1

    def is_candidate(idx, t):
        if idx in pearl_tiles and probable(idx, base + t):
            cands.append(idx)
        return False

    s.run(goal=is_candidate, max_dist=hyperparameters.PEARL_RADIUS)
    unknown = None
    for idx in cands:
        path = s.path_tiles(idx)
        code = safe_check(m, body_tiles, path, now)
        if code == ROOM:
            return idx, s.dist[idx], s.first[idx]
        if code == UNKNOWN_NO_PATH and unknown is None:
            unknown = idx, path
    if unknown is not None:
        idx, path = unknown
        if safe_check(m, body_tiles, path[:1], now, eat=len(path) == 1) == ROOM:
            return idx, s.dist[idx], s.first[idx]
    return None


def fallback_dir(m, body_tiles, head: int, now: int, heading: int = 0) -> int:
    """A direction to step in when no pearl is worth taking: somewhere we can keep moving.

    Tries the directions movement.can_move accepts, starting from heading and
    then right, left, back, checking one step (no eating) with safe_check.
    Takes the first ROOM; failing that the first UNKNOWN_NO_PATH (the fog may
    open up); failing that (all NO_WAY_BACK) the one whose search reached the
    most tiles, so a trapped snake still heads for the roomiest side.
    Returns -1 only if no direction is legal (main then splits).

    Edge cases: a step through a portal with an unknown exit can't be
    simulated, so it's only taken if nothing else was checked. No body_tiles:
    the first legal direction.
    """
    if head < 0:
        return -1
    dirs = [d for d in (heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3)
            if movement.can_move(m, head, d, now)]
    if not dirs:
        return -1
    if not body_tiles:
        return dirs[0]
    unknown = -1
    best, best_room = dirs[0], -1
    for d in dirs:
        nxt = m.nbr[head * 4 + d]
        if nxt < 0:
            continue
        code, room = _safety(m, body_tiles, [nxt], now, eat=False)
        if code == ROOM:
            return d
        if code == UNKNOWN_NO_PATH:
            if unknown < 0:
                unknown = d
        elif room > best_room:
            best, best_room = d, room
    return unknown if unknown >= 0 else best


def final_body(body_tiles, path_tiles, eat: bool = True) -> list:
    """Our body (tail first) after walking path_tiles, eating a pearl on the last step if eat.

    Assumes nothing is eaten earlier on the path. Without eating the length
    stays len(body_tiles); eating adds one.
    """
    keep = len(body_tiles) + (1 if eat else 0)
    tiles = list(body_tiles) + list(path_tiles)
    return tiles[-keep:] if keep else []


# This turn's _safety results, keyed by final body. A result depends only on
# the Map, the round and the final body, and some checks repeat within a turn
# (find_nearest_pearl's first-step check and fallback_dir's one-step check
# often test the same state). Reset whenever the Map or the round changes,
# like pathfinding's search cache.
_safety_cache: dict = {}
_safety_m = None
_safety_now = None


def clear_cache() -> None:
    """Forget cached safety results.

    Needed only if the Map is edited mid-turn after a check (and in tests).
    """
    global _safety_m, _safety_now
    _safety_cache.clear()
    _safety_m = None
    _safety_now = None


def _safety(m, body_tiles, path_tiles, now: int, eat: bool = True):
    """(code, tiles reached) for the state after walking path_tiles. See safe_check.

    Cached for the turn: asking again about the same final body gives the
    stored answer without searching.
    """
    if not body_tiles:
        return NO_WAY_BACK, 0
    final = final_body(body_tiles, path_tiles, eat)
    head = final[-1]
    if head < 0:
        return NO_WAY_BACK, 0
    global _safety_m, _safety_now
    if _safety_m is not m or _safety_now != now:
        _safety_cache.clear()
        _safety_m = m
        _safety_now = now
    key = tuple(final)
    hit = _safety_cache.get(key)
    if hit is not None:
        return hit
    room = hyperparameters.ROOM_TILES
    gap = hyperparameters.TRAIL_GAP
    vb = pathfinding.VirtualBody(final)
    length = vb.length
    seg = vb.seg
    known = vb.known_prefix
    count = 0

    def trail(idx, t):
        # a trail tile our body has already left, with spare steps: follow the trail back round
        # or ROOM_TILES tiles reached: room to keep moving
        nonlocal count
        count += 1
        k = seg.get(idx)
        if k is not None and 1 <= k <= known and (t - 1) - (length - k) >= gap:
            return True
        return count >= room

    search = pathfinding.Search(m, head, now, 0, vb, True)
    search.run(goal=trail)
    if search.found >= 0:
        code = ROOM
    elif search.unseen_skipped:
        code = UNKNOWN_NO_PATH
    else:
        code = NO_WAY_BACK
    res = _safety_cache[key] = (code, count)
    return res


def safe_check(m, body_tiles, path_tiles, now: int, eat: bool = True) -> int:
    """ROOM, UNKNOWN_NO_PATH or NO_WAY_BACK for the state after walking path_tiles.

    The body after the walk (final_body, eating at the end if eat) becomes a
    pathfinding.VirtualBody, so the tail frees its tiles as the head moves
    on. A BFS from its head over seen edges only (unseen edges count as kelp)
    returns ROOM at the first of:
      - trail: a tile holding final segment k >= 1, reached at step t with
        (t - 1) - (L' - k) >= TRAIL_GAP, segments 0..k-1 all known. From
        there the snake can follow its old trail back round;
      - room: ROOM_TILES tiles reached (the start tile not counted).
    Running out of tiles first gives UNKNOWN_NO_PATH if the search left out
    an unseen edge, else NO_WAY_BACK. Blocked tiles include other dragons
    seen this round, so a space closed off by other dragons is a trap, the
    same as kelp. Cost: at most ROOM_TILES tiles per check.

    Known risk: a 1-wide dead end longer than ROOM_TILES counts as ROOM;
    splitting is the way out if the snake does get trapped.

    Edge cases: empty body_tiles or an unknown final head -> NO_WAY_BACK.
    An empty path checks the current state.
    """
    return _safety(m, body_tiles, path_tiles, now, eat)[0]
```

- [ ] **Step 5: Check nothing else uses the removed names.** `grep -rn "goal_is_safe\|SAFETY_BUDGET\|FALLBACK_RESERVE\|MAX_CANDIDATES\|CYCLE_SLACK\|_safety_spent\|known_only=" bots/ourbot/botv1 --include=*.py | grep -v "pathfinding.py\|test_pathfinding.py"` → no output. (pathfinding's own `known_only` stays.)

- [ ] **Step 6: Run the whole suite.** `bots/ourbot/botv1/run_tests.sh` → all pass. If an existing test in another file (e.g. `test_main.py`) fails, read it: fix only if it asserts removed behaviour, and report what changed.

- [ ] **Step 7: Commit.**

```bash
git add bots/ourbot/botv1/decisions.py bots/ourbot/botv1/tests/test_safety.py bots/ourbot/botv1/tests/test_decisions.py
git commit -m "botv1: safe_check with ROOM / UNKNOWN_NO_PATH / NO_WAY_BACK; drop loop proof, optimistic mode, budget, MAX_CANDIDATES

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: final values `PEARL_RADIUS = 5`, `ROOM_TILES = 15`

**Files:**
- Modify: `hyperparameters.py`
- Modify: `tests/test_decisions.py` (one comment)

**Interfaces:**
- Consumes: everything from Task 2. Produces: nothing new.

- [ ] **Step 1: Set the values** in `hyperparameters.py`: `PEARL_RADIUS = 5`, `ROOM_TILES = 15` (comments unchanged).

- [ ] **Step 2: Fix the stale comment** in `test_own_neck_blocks_but_tail_frees`: `put_pearl(m, 2, 2)` is now 6 steps, outside the radius. Change its comment to `# 6 steps: outside PEARL_RADIUS, a distractor only`.

- [ ] **Step 3: Run the suite.** `bots/ourbot/botv1/run_tests.sh` → all pass. Tests that depend on the values pin them with monkeypatch (Task 2), so a failure here means a test depends on the old values without saying so: pin the value in that test, and report which test and why.

- [ ] **Step 4: Commit.**

```bash
git add bots/ourbot/botv1/hyperparameters.py bots/ourbot/botv1/tests/test_decisions.py
git commit -m "botv1: PEARL_RADIUS 5, ROOM_TILES 15

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: arena check against main's botv1, then merge

**Files:**
- Create (temporary, not committed): `bots/ourbot/botv1_main/` — main's botv1
- Create: `arena/results/<timestamp>-pearl-rework.md` and `.json` (committed)

- [ ] **Step 1: Export main's botv1** (from repo root):

```bash
mkdir -p bots/ourbot/botv1_main && git archive main bots/ourbot/botv1 | tar -x --strip-components=3 -C bots/ourbot/botv1_main
ls bots/ourbot/botv1_main/decisions.py bots/ourbot/botv1_main/bot.toml
```

- [ ] **Step 2: Sandbox tournament**, all maps, 2 repeats, with `bots/starterbot` as a common opponent:

```bash
env -u PYTHONPATH .venv/bin/python arena/tournament.py bots/ourbot/botv1 bots/ourbot/botv1_main bots/starterbot \
    --maps all --repeats 2 --sandbox --jobs 8 --tag pearl-rework
```

- [ ] **Step 3: Read the results md.** Record: win rate of each, head to head, max/mean CPU points per turn, count of `exceeded CPU limit` events (grep the json `events`), death reasons. Pass criteria: 0 over-limit events for `botv1`; mean CPU per turn not higher than `botv1_main`. Win rate is reported, not gated.

- [ ] **Step 4: Remove the temporary copy.** `rm -rf bots/ourbot/botv1_main` (confirm the path first; it is untracked).

- [ ] **Step 5: Commit the results** (only the two new results files):

```bash
git add arena/results/*-pearl-rework.md arena/results/*-pearl-rework.json
git commit -m "arena: pearl search rework vs main botv1 (sandbox, all maps x2)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

- [ ] **Step 6: Report to the user and wait.** Present the numbers. Merge into `main` (`git checkout main && git merge --no-ff feat/pearl-search-rework`) only after the user says so.
