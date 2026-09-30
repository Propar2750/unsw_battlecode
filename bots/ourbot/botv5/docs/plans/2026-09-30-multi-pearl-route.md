# Multi-pearl routes and trap pockets: implementation plan

## What was asked (verbatim)

> alright approach 1. i need the debug outcomes. and no bugs and perfect behvaior. do it on a branch . And ask me if u need any other behavorial question.

> ok go ahead with it . also a good test map would be autarky

(The earlier messages are quoted at the top of the spec.)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** botv4 plans an order of up to 4 pearls instead of the nearest one. It may walk into a pocket worth ≥ 3 pearls, eat them all, then split its tail half out. Every escape failure is logged and measured.

**Architecture:**
- **`routes.py`** (new) lists candidate pearls from the existing head BFS, ranks every ordering by estimated pearls per step, and walks the best few with an exact simulated body.
- **`safety.escape_check`** models the planned split and the child's first turn.
- **`main.py`** keeps a per-process pocket tag, which skips the idle split while in a pocket and triggers the planned split.

**Tech stack:** Python 3 (the bot, stdlib only), pytest via `bots/ourbot/botv4/run_tests.sh`, the unswbc engine, `arena/tournament.py`, `lab/cpucheck/run.py`, `tools/replayview`.

**Spec:** `bots/ourbot/botv4/docs/specs/2026-09-30-multi-pearl-route-design.md`

## Global constraints

- **What changes.** Only `bots/ourbot/botv4` changes. Never touch comments that start with "Human:". Never commit `CLAUDE.md` (the user is editing it), `debug.flag`, or anything in `lab/`.
- **Git.** Branch `feat/multi-pearl-route` (the spec is already committed there). Make atomic commits ending with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Merge to main only after the user has seen the results.
- **CPU.** Every log sits behind `config.DEBUG`, since a LOG line costs about 2.5M points on the judge. Only `import`s of bot modules; no new dependencies.
- **`ROUTES = False`** must give today's moves exactly.
- **RAM.** At most 3 games at once (`--jobs 3`), one run at a time, and check `free -g` before each run. Kill processes by PID, never with `pkill -f`.
- **Target: 0 escape failures of each kind.** Report every failure with its replay and round.
- **CPU target** (cpucheck, sandboxed, DEBUG off, ladder maps):
  - warm-turn p99 no more than 10M above main's;
  - no turn over 90M;
  - 0 hidden restarts.

## Design refinements over the spec (tell the user; the spec is edited to match in Task 2)

1. **Legs are cached and ignore our body, with a retry that goes round it.**
   - Why: a BFS per leg per route costs ~1–2M, and 12 routes would cost 20M+.
   - Now: each pearl-to-pearl leg is one BFS that ignores our body, cached for the turn. The exact body walk still rejects any real collision. If a leg hits our body, it is recomputed round the body we'd have at that point.
2. **`ROUTE_CHECKS` counts distinct end states, and is 4, not 3.** A new `ROUTE_WALKS` = 12 caps the routes walked.
   - Why: a 3-pearl pocket has many orderings that end in the same body. Tracing the plan's tests, the 3 checks were used up on those before a better room route was reached. Duplicate end states now re-use the cached room check for free.

## Review focus

1. **A pocket whose orderings crowd out a better room route.** The room route must still win, by the net-value rule. Pinned by `test_plan_room_route_beats_a_poorer_pocket` (Task 2).
2. **A pearl on the path that isn't part of the route.** It must grow the body in the simulation, or a later step would be judged free when it isn't. Pinned by `test_walk_counts_a_pearl_passed_over` and `test_walk_rejects_hitting_our_grown_body` (Task 2).
3. **The idle split before round 350 while in a pocket.** It must not fire at length 4 mid-pocket. Pinned by the worked-example test (Task 3, round 3).
4. **A planned split that turns illegal (64-dragon limit).** The turn must still send a sane action and log `POCKET split blocked`. Pinned by `test_pocket_split_blocked_falls_through_to_the_usual_flow` (Task 3).
5. **A child whose first step, in `first_turn_dir`'s order, goes into a nook.** The escape check must fail, even though another direction is open. Pinned by `test_escape_models_first_turn_step_order` (Task 1).

---

### Task 1: `safety.escape_check` and a shared room search

**Files:**
- Modify: `bots/ourbot/botv4/safety.py` (`_safety`, lines 63–113; new `_turn_cache`, `_room_search`, `BLOCKED`, `escape_check`)
- Test: `bots/ourbot/botv4/tests/test_safety.py` (append)

**Interfaces:**
- Produces:
  - `safety.escape_check(m, final_tiles, now: int) -> bool`
  - `safety._room_search(m, vb, head: int, now: int) -> (code, count)`
  - `safety.BLOCKED` (int)

- [ ] **Step 1: Write the failing tests.** Append to `tests/test_safety.py`. Add any missing imports at the top of the file: `import safety`, `from mapping import pack_occ` (only if not present), and `from trapboard import blank, carve, see_all, tiles`.

```python
# --- escape_check (spec 2026-09-30 §4): the tail half, split off after the last bite, walks out ---

EN, EE, ES, EW = 0, 1, 2, 3


def _open_board():
    return see_all(blank(12, 12))


def _line():
    """Final body (tail first) straight up from (5,5): the child's head is (5,5), facing S."""
    return [(5, 5), (5, 4), (5, 3), (5, 2)]


def test_escape_open_board_passes():
    m = _open_board()
    assert safety.escape_check(m, tiles(m, _line()), 1) is True


def test_escape_needs_both_halves_at_least_two():
    m = _open_board()
    assert safety.escape_check(m, tiles(m, [(5, 5), (5, 4), (5, 3)]), 1) is False


def test_escape_unknown_child_head_fails():
    m = _open_board()
    assert safety.escape_check(m, tiles(m, [None, (5, 4), (5, 3), (5, 2)]), 1) is False


def test_escape_parent_tiles_block():
    # U shape: the child's head (5,5) touches the parent's head (6,5); past the parent is open water.
    m = blank(12, 12)
    carve(m, [(5, 5), (5, 6), (6, 6), (6, 5)] + [(x, y) for x in range(7, 12) for y in range(12)])
    assert safety.escape_check(m, tiles(m, [(5, 5), (5, 6), (6, 6), (6, 5)]), 1) is False


def test_escape_models_first_turn_step_order():
    m = _open_board()
    F = tiles(m, _line())
    assert safety.escape_check(m, F, 1) is True
    safety.clear_cache()
    for d in (EE, ES, EW):
        m.set_edge(m.idx(5, 6), d, 2, -1)      # (5,6), straight ahead of the child, is a 1-tile nook
    assert safety.escape_check(m, F, 1) is False   # first_turn_dir would step into it


def test_escape_fails_when_every_step_is_in_reach_of_an_enemy(monkeypatch):
    m = _open_board()
    monkeypatch.setattr(safety, "enemy_check", lambda *a: True)
    assert safety.escape_check(m, tiles(m, _line()), 1) is False
```

- [ ] **Step 2: Run them and check they fail.**
  - Run: `bots/ourbot/botv4/run_tests.sh -k escape`
  - Expected: FAIL with `AttributeError: module 'safety' has no attribute 'escape_check'`.

- [ ] **Step 3: Implement.** In `safety.py`, replace the body of `_safety`, from `global _safety_m, _safety_now` to `return res`, so it uses two new helpers, and add `escape_check` after `safe_check`:

```python
def _turn_cache(m, now: int) -> dict:
    """_safety_cache, emptied first if the Map or the round changed since it was filled."""
    global _safety_m, _safety_now
    if _safety_m is not m or _safety_now != now:
        _safety_cache.clear()
        _safety_m = m
        _safety_now = now
    return _safety_cache


def _room_search(m, vb, head: int, now: int):
    """(code, tiles reached) of the room search from head for the body vb (see safe_check).

    Seen edges only. ROOM at the first trail tile or at ROOM_TILES tiles; else
    UNKNOWN_NO_PATH if an unseen edge was left out, else NO_WAY_BACK.
    """
    room = hyperparameters.ROOM_TILES
    gap = hyperparameters.TRAIL_GAP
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
    return code, count
```

The new `_safety` body, after its docstring:

```python
    if not body_tiles:
        return NO_WAY_BACK, 0
    final = final_body(body_tiles, path_tiles, eat)
    head = final[-1]
    if head < 0:
        return NO_WAY_BACK, 0
    cache = _turn_cache(m, now)
    key = tuple(final)
    hit = cache.get(key)
    if hit is not None:
        return hit
    res = cache[key] = _room_search(m, pathfinding.VirtualBody(final), head, now)
    return res
```

After `safe_check`:

```python
# Segment index given to the parent's tiles in escape_check's search: blen - BLOCKED is always
# more than the step, so the tile never frees (and the trail rule never counts it).
BLOCKED = -(1 << 30)


def escape_check(m, final_tiles, now: int) -> bool:
    """True if, after the planned split, the tail half has room to walk out (spec 2026-09-30 §4).

    final_tiles: our body (tail first) the turn after the last bite. The planned
    split keeps the 2 head segments (the parent) and splits the rest off as a
    child, whose head is our old tail final_tiles[0], facing away from
    final_tiles[1]. The child's first turn is fallback.first_turn_dir: of
    heading, right, left, back, the first step that is legal (movement.can_move:
    not kelp, not its own body, not the parent, not a dragon seen this round;
    an unlinked portal counts as legal) and not flagged by enemy_check. That
    step is modelled here, then the room search (_room_search) runs from the
    child's body after it, with the parent's 2 tiles blocked for good. Only
    ROOM passes.

    Cached for the turn by final body, like _safety.

    Edge cases: fewer than 4 tiles (a half would be under 2) -> False; the
    child's head unknown (-1) -> False; no legal step, or every legal step
    flagged by enemy_check (the child would split again) -> False; the step
    first_turn_dir would take is an unlinked portal (can't follow it) -> False.
    Heading: the direction from final_tiles[1] to final_tiles[0], or N if
    final_tiles[1] is unknown or not a neighbour.
    """
    L = len(final_tiles)
    if L < 4 or final_tiles[0] < 0:
        return False
    cache = _turn_cache(m, now)
    key = ("escape", tuple(final_tiles))
    hit = cache.get(key)
    if hit is not None:
        return hit
    ch = final_tiles[0]
    child = list(final_tiles[L - 3::-1])            # tail first; its head is our old tail
    child_set = set(child)
    parent = {t for t in final_tiles[L - 2:] if t >= 0}
    nbr, occ, last_seen, pearl = m.nbr, m.occ, m.last_seen, m.pearl
    neck = final_tiles[1]
    heading = 0
    if neck >= 0:
        for d in range(4):
            if nbr[neck * 4 + d] == ch:
                heading = d
                break
    res = False
    base = ch * 4
    for d in (heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3):
        nxt = nbr[base + d]
        if nxt == -1:
            continue                                # kelp
        if nxt == -2:
            break                                   # first_turn_dir takes an unlinked portal: can't follow
        if nxt in child_set or nxt in parent or (occ[nxt] and last_seen[nxt] == now):
            continue
        if enemy_check(m, nxt, now, child):
            continue
        after = final_body(child, [nxt], eat=bool(pearl[nxt]))
        vb = pathfinding.VirtualBody(after)
        for p in parent:
            vb.seg[p] = BLOCKED
        res = _room_search(m, vb, nxt, now)[0] == ROOM
        break
    cache[key] = res
    return res
```

- [ ] **Step 4: Run the whole suite.** Nothing old may break, since `_safety`'s behaviour is unchanged.
  - Run: `bots/ourbot/botv4/run_tests.sh`
  - Expected: all pass (371 + 6).

- [ ] **Step 5: Commit.**

```bash
git add bots/ourbot/botv4/safety.py bots/ourbot/botv4/tests/test_safety.py
git commit -m "safety: escape_check for the planned split-out, sharing the room search

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: `routes.py`, the route planner, plus hyperparameters and the spec edit

**Files:**
- Create: `bots/ourbot/botv4/routes.py`
- Modify: `bots/ourbot/botv4/hyperparameters.py` (append a block)
- Modify: `bots/ourbot/botv4/docs/specs/2026-09-30-multi-pearl-route-design.md` (§3 "Legs" and "Checks", §8 table)
- Test: `bots/ourbot/botv4/tests/test_routes.py` (new)

**Interfaces:**
- Consumes: `safety.escape_check(m, final_tiles, now) -> bool`, `safety.safe_check`, `safety.enemy_check`, `pathfinding.bfs`, `pathfinding.VirtualBody`, `pathfinding.torus_dist`.
- Produces:
  - `routes.plan(m, head, now, body_tiles, in_pocket: bool, can_split_later: bool) -> Route | None`
  - `routes.Route`, with `.first_dir` int, `.kind` (`routes.ROOM` = 0 / `routes.POCKET` = 1), `.pearls` int, `.steps` int, `.final` list, and `.score` float
  - the module ints `routes.checks` and `routes.escape_fails`, set by each `plan()` call
  - `routes.candidates(m, head, now, body_tiles) -> (Search, list)`
  - `routes.ranked(m, s, cands) -> list[(est, r, -rank, seq)]`
  - `routes.walk(m, s, seq, body_tiles, now, legs) -> (k, steps, final) | None`

- [ ] **Step 1: Add the hyperparameters.** They are needed for the tests to import. Append to `hyperparameters.py`:

```python

# Multi-pearl routes (routes.py; spec docs/specs/2026-09-30-multi-pearl-route-design.md)
ROUTES = True             # plan an order of pearls (routes.plan); False = only the greedy find_nearest_pearl
ROUTE_MAX_PEARLS = 4      # pearls in one route at most
ROUTE_CANDIDATES = 5      # nearest pearls (within PEARL_RADIUS) routes are built from
ROUTE_CHECKS = 4          # distinct end states room-checked per turn (a room check is ~1-5M points)
ROUTE_WALKS = 12          # routes walked with the simulated body per turn
ROUTE_LEG_SLACK = 4       # a leg may be this many steps longer than the Manhattan distance between its pearls
POCKET_MIN_PEARLS = 3     # pearls a route ending in a trap needs outside a pocket (the tail half splits out after)
```

- [ ] **Step 2: Write the failing tests** in `tests/test_routes.py`:

```python
import pytest

import hyperparameters
import pathfinding
import routes
import safety
from mapping import pack_occ
from trapboard import blank, carve, put_pearl, put_spawn, see_all, stamp_self, tiles

N, E, S, W = 0, 1, 2, 3
NORTH3 = [(5, 7), (5, 6), (5, 5)]          # length 3, head (5,5) facing N (tail first)


@pytest.fixture(autouse=True)
def fresh_caches():
    pathfinding.clear_cache()
    safety.clear_cache()
    yield
    pathfinding.clear_cache()
    safety.clear_cache()


def make():
    return see_all(blank(12, 12))


def body_at(m, xys_tail_first):
    b = tiles(m, xys_tail_first)
    stamp_self(m, b)
    return b


def pocket(pearls=((5, 4), (5, 3), (5, 2)), body=((5, 6), (5, 5))):
    """Open rows 5-11 plus a 1-wide dead end north of (5,5): (5,4), (5,3), (5,2)."""
    m = blank(12, 12)
    carve(m, [(x, y) for x in range(12) for y in range(5, 12)] + [(5, 4), (5, 3), (5, 2)])
    b = body_at(m, list(body))
    for xy in pearls:
        put_pearl(m, *xy)
    return m, b


# --- candidates and ranking ---

def test_candidates_in_bfs_order_up_to_the_cap(monkeypatch):
    m = make()
    body = body_at(m, NORTH3)
    for xy in [(5, 3), (7, 5), (8, 5)]:
        put_pearl(m, *xy)
    assert routes.candidates(m, m.idx(5, 5), 1, body)[1] == tiles(m, [(5, 3), (7, 5), (8, 5)])
    monkeypatch.setattr(hyperparameters, "ROUTE_CANDIDATES", 2)
    pathfinding.clear_cache()
    assert routes.candidates(m, m.idx(5, 5), 1, body)[1] == tiles(m, [(5, 3), (7, 5)])


def test_ranked_scores_pearls_per_estimated_step():
    m = make()
    body = body_at(m, NORTH3)
    for xy in [(5, 3), (7, 5), (8, 5)]:
        put_pearl(m, *xy)
    s, cands = routes.candidates(m, m.idx(5, 5), 1, body)
    ranked = routes.ranked(m, s, cands)
    est, k, _, seq = ranked[0]
    assert seq == tuple(tiles(m, [(7, 5), (8, 5)])) and k == 2 and est == pytest.approx(2 / 3)
    assert len(ranked) == 3 + 6 + 6              # every ordering of 1, 2 and 3 of the 3


# --- the body walk ---

def test_walk_tail_stays_on_each_eat():
    m = make()
    body = body_at(m, NORTH3)
    put_pearl(m, 7, 5)
    put_pearl(m, 8, 5)
    s, _ = routes.candidates(m, m.idx(5, 5), 1, body)
    k, steps, final = routes.walk(m, s, tuple(tiles(m, [(7, 5), (8, 5)])), body, 1, {})
    assert (k, steps) == (2, 3)
    assert final == tiles(m, [(5, 6), (5, 5), (6, 5), (7, 5), (8, 5)])


def test_walk_counts_a_pearl_passed_over():
    m = make()
    body = body_at(m, NORTH3)
    put_pearl(m, 6, 5)
    put_pearl(m, 7, 5)
    s, _ = routes.candidates(m, m.idx(5, 5), 1, body)
    k, steps, final = routes.walk(m, s, (m.idx(7, 5),), body, 1, {})
    assert (k, steps) == (2, 2)
    assert final == tiles(m, NORTH3 + [(6, 5), (7, 5)])


@pytest.mark.parametrize("due, eaten", [(5, 2), (6, 1)])
def test_walk_eats_a_spawn_only_if_due_by_then(due, eaten):
    m = make()                                   # every tile last seen in round 1
    body = body_at(m, NORTH3)
    put_spawn(m, 6, 5, due)                      # passed over on step 1, in round 5
    put_pearl(m, 7, 5)
    s, _ = routes.candidates(m, m.idx(5, 5), 5, body)
    assert routes.walk(m, s, (m.idx(7, 5),), body, 5, {})[0] == eaten


def test_walk_rejects_hitting_our_grown_body():
    m = make()
    body = body_at(m, [(5, 6), (5, 5)])          # length 2: the tail is right behind the head
    for xy in [(6, 5), (6, 6), (5, 6)]:
        put_pearl(m, *xy)
    s, _ = routes.candidates(m, m.idx(5, 5), 1, body)
    # E, S, W round onto the old tail: two pearls on the way grow us, so the tail hasn't left
    assert s.path_tiles(m.idx(5, 6)) == tiles(m, [(6, 5), (6, 6), (5, 6)])
    assert routes.walk(m, s, (m.idx(5, 6),), body, 1, {}) is None


def test_walk_goes_round_our_body_when_the_direct_leg_hits_it():
    m = make()
    body = body_at(m, NORTH3)
    put_pearl(m, 6, 6)
    put_pearl(m, 4, 6)
    s, _ = routes.candidates(m, m.idx(5, 5), 1, body)
    k, steps, final = routes.walk(m, s, tuple(tiles(m, [(6, 6), (4, 6)])), body, 1, {})
    # the straight leg (6,6)->(5,6)->(4,6) crosses our old neck; round the south side is 4 steps
    assert (k, steps) == (2, 6) and final[-1] == m.idx(4, 6) and len(final) == 5


# --- plan: kinds and scores ---

def test_plan_bad_head_or_no_body_or_no_pearls():
    m, body = pocket()
    assert routes.plan(m, -1, 1, body, False, True) is None
    assert routes.plan(m, m.idx(5, 5), 1, [], False, True) is None
    m2, body2 = pocket(())
    assert routes.plan(m2, m2.idx(5, 5), 1, body2, False, True) is None


def test_plan_takes_a_pocket_worth_three_pearls():
    m, body = pocket()
    r = routes.plan(m, m.idx(5, 5), 1, body, False, True)
    assert (r.kind, r.pearls, r.steps, r.first_dir) == (routes.POCKET, 3, 3, N)
    assert r.score == pytest.approx(1 / 4)       # (3 - 2) / (3 + 1)
    assert r.final == tiles(m, [(5, 6), (5, 5), (5, 4), (5, 3), (5, 2)])


def test_plan_skips_a_pocket_of_two_unless_already_in_one():
    m, body = pocket(((5, 4), (5, 3)))
    assert routes.plan(m, m.idx(5, 5), 1, body, False, True) is None
    r = routes.plan(m, m.idx(5, 5), 1, body, True, True)
    assert (r.kind, r.pearls) == (routes.POCKET, 2)


def test_plan_in_a_pocket_takes_the_last_pearl():
    m, body = pocket(((5, 2),), ((5, 6), (5, 5), (5, 4), (5, 3)))
    r = routes.plan(m, m.idx(5, 3), 1, body, True, True)
    assert (r.kind, r.pearls, r.steps) == (routes.POCKET, 1, 1)
    assert r.score == pytest.approx(-0.5)        # still beats splitting now


def test_plan_no_pocket_at_the_unit_limit():
    m, body = pocket()
    assert routes.plan(m, m.idx(5, 5), 1, body, False, False) is None
    assert routes.escape_fails == 0


def test_plan_counts_a_pocket_lost_only_to_the_escape_check():
    m, body = pocket()
    for xy in [(5, 7), (4, 6), (6, 6)]:          # dragons round our old tail: the child has no first step
        m.occ[m.idx(*xy)] = pack_occ(1, 0, 0, 9)
    assert routes.plan(m, m.idx(5, 5), 1, body, False, True) is None
    assert routes.escape_fails == 1


def test_plan_room_route_beats_a_poorer_pocket():
    m, body = pocket()
    put_pearl(m, 7, 5)
    put_pearl(m, 8, 5)
    r = routes.plan(m, m.idx(5, 5), 1, body, False, True)
    # room 2/3 per step beats the pocket's (3-2)/(3+1); the pocket's orderings don't use up the checks
    assert (r.kind, r.pearls, r.first_dir) == (routes.ROOM, 2, E)
    assert routes.checks <= hyperparameters.ROUTE_CHECKS
```

- [ ] **Step 3: Run them and check they fail.**
  - Run: `bots/ourbot/botv4/run_tests.sh tests/test_routes.py`
  - Expected: FAIL, collection error `ModuleNotFoundError: No module named 'routes'`.

- [ ] **Step 4: Implement.** Create `routes.py`:

```python
"""Routes: an order of pearls to eat, checked with the body we'd have along the way.

Spec: docs/specs/2026-09-30-multi-pearl-route-design.md. Nothing here sends an
action; main.py takes a Route's first step, or does the planned split.

plan() lists up to ROUTE_CANDIDATES pearls from the head BFS (as
pearls.find_nearest_pearl does), ranks every ordering of 1..ROUTE_MAX_PEARLS of
them by estimated pearls per step (plain arithmetic), and walks the best few
with a simulated body (walk). A route whose end state has room scores
pearls / steps. One whose end is a trap (a pocket) scores
(pearls - 2) / (steps + 1): the planned split leaves 2 segments behind and takes
a turn. It is allowed only with enough pearls, below the unit limit, and if
safety.escape_check passes.
"""
from itertools import permutations

import hyperparameters
import pathfinding
import safety

ROOM = 0     # Route.kind: the end state has room to keep moving
POCKET = 1   # Route.kind: the end state is (or may be) a trap; the tail half splits off after

checks = 0        # distinct end states room-checked by the last plan()
escape_fails = 0  # distinct pocket end states, enough pearls, rejected only by escape_check, last plan()

_NO_BODY = pathfinding.VirtualBody([])


class Route:
    __slots__ = ("first_dir", "kind", "pearls", "steps", "final", "score")

    def __init__(self, first_dir, kind, pearls, steps, final, score):
        self.first_dir = first_dir   # int N=0 E=1 S=2 W=3
        self.kind = kind             # ROOM or POCKET
        self.pearls = pearls         # pearls eaten, passed-over ones included
        self.steps = steps
        self.final = final           # our body (tail first) after the last step
        self.score = score


def candidates(m, head: int, now: int, body_tiles):
    """(head search, pearls) : up to ROUTE_CANDIDATES pearl tiles within PEARL_RADIUS, BFS order.

    The search is find_nearest_pearl's: first steps that safety.enemy_check
    flags are left out, and a tile at distance t counts if it has a pearl, or
    one is due by our t-th step (m.probable_pearl(idx, now + t - 1)).
    """
    hb = head * 4
    avoid = {n for n in m.nbr[hb:hb + 4] if safety.enemy_check(m, n, now, body_tiles)}
    s = pathfinding.bfs(m, head, now, max_dist=0, avoid_first=avoid)
    pearl_tiles, probable, base = m.pearl_tiles, m.probable_pearl, now - 1
    cap = hyperparameters.ROUTE_CANDIDATES
    cands = []

    def is_candidate(idx, t):
        if idx in pearl_tiles and probable(idx, base + t):
            cands.append(idx)
            return len(cands) >= cap
        return False

    s.run(goal=is_candidate, max_dist=hyperparameters.PEARL_RADIUS)
    return s, cands


def ranked(m, s, cands):
    """Every ordering of 1..ROUTE_MAX_PEARLS candidates as (est, pearls, -rank, seq), best first.

    est = pearls / estimated steps: the BFS distance to the first pearl plus
    the torus Manhattan distance between consecutive ones. Ties: more pearls,
    then the first pearl earlier in BFS order.
    """
    dist = s.dist
    td = pathfinding.torus_dist
    pair = {(a, b): td(m, a, b) for a in cands for b in cands if a != b}
    rank = {c: i for i, c in enumerate(cands)}
    out = []
    for r in range(1, min(hyperparameters.ROUTE_MAX_PEARLS, len(cands)) + 1):
        for seq in permutations(cands, r):
            steps = dist[seq[0]]
            for i in range(1, r):
                steps += pair[seq[i - 1], seq[i]]
            out.append((r / steps, r, -rank[seq[0]], seq))
    out.sort(reverse=True)
    return out


def _leg(m, a: int, b: int, now: int, legs, body_tiles=None):
    """Tiles of a shortest walk from a to b (a left out), at most torus_dist + ROUTE_LEG_SLACK steps, or None.

    body_tiles None: our body is ignored and the answer is cached in legs
    (a dict) by (a, b). With body_tiles, the walk goes round that body
    (a VirtualBody, which frees the tail as we move) and isn't cached.
    """
    if body_tiles is None:
        if (a, b) in legs:
            return legs[a, b]
        vb = _NO_BODY
    else:
        vb = pathfinding.VirtualBody(body_tiles)
    ls = pathfinding.bfs(m, a, now, goal=lambda idx, _t: idx == b,
                         max_dist=pathfinding.torus_dist(m, a, b) + hyperparameters.ROUTE_LEG_SLACK,
                         body=vb)
    path = ls.path_tiles(b) if ls.found == b else None
    if body_tiles is None:
        legs[a, b] = path
    return path


def _advance(m, body, eaten, path, t: int, now: int) -> int:
    """Walk path with body (tail first, edited in place), as the engine would. Returns steps so far, or -1.

    Each step: the new head tile must not hold any of our segments, the tail
    included (collisions are checked before anything moves), else -1. The
    head is added; a probable pearl there that we haven't eaten on this route
    (eaten, edited in place) is eaten and the tail stays, else the tail moves on.
    """
    probable = m.probable_pearl
    for idx in path:
        if idx in body:
            return -1
        t += 1
        body.append(idx)
        if idx not in eaten and probable(idx, now + t - 1):
            eaten.add(idx)
        else:
            del body[0]
    return t


def walk(m, s, seq, body_tiles, now: int, legs):
    """(pearls eaten, steps, final body) of walking the route seq from the head, or None.

    Leg 1 is the head search's path (s). Each later leg is the cached path that
    ignores our body (_leg); if walking it hits our body, the leg is searched
    again round the body we'd have then. Every step goes through _advance.

    None if: a leg can't be found (within its step cap) or still hits our
    body, or a planned pearl was already eaten earlier on the way (that route
    repeats a shorter one).
    """
    body = list(body_tiles)
    eaten = set()
    t = 0
    cur = -1
    for i, p in enumerate(seq):
        if p in eaten:
            return None
        if i == 0:
            t = _advance(m, body, eaten, s.path_tiles(p), t, now)
        else:
            nt = -1
            path = _leg(m, cur, p, now, legs)
            if path is not None:
                b2, e2 = body[:], set(eaten)
                nt = _advance(m, b2, e2, path, t, now)
            if nt < 0:
                path = _leg(m, cur, p, now, legs, body)
                if path is None:
                    return None
                b2, e2 = body[:], set(eaten)
                nt = _advance(m, b2, e2, path, t, now)
            body, eaten, t = b2, e2, nt
        if t < 0:
            return None
        cur = p
    return len(eaten), t, body


def plan(m, head: int, now: int, body_tiles, in_pocket: bool, can_split_later: bool):
    """The best route we can take this turn, or None (spec §3). Sets checks and escape_fails.

    Routes are walked in ranked() order, until ROUTE_WALKS walks,
    ROUTE_CHECKS distinct end states, or an estimate below the best real
    score. A route's end state (safe_check on its final body) is:
      ROOM:  a room route, score pearls / steps;
      else:  a pocket route if pearls >= POCKET_MIN_PEARLS (1 if in_pocket),
             can_split_later (our team below the unit limit) and
             safety.escape_check passes; score (pearls - 2) / (steps + 1).
             Rejected otherwise (counted in escape_fails when only
             escape_check said no).
    Best: highest score, then more pearls, then earliest in ranked order.

    Edge cases: head < 0, no body or no pearl tiles -> None. A duplicate
    end state (another ordering that ends in the same body) re-uses the
    turn's cached checks and doesn't count towards ROUTE_CHECKS. The early
    stop is a heuristic: a portal can make a real route shorter than its
    estimate.
    """
    global checks, escape_fails
    checks = escape_fails = 0
    if head < 0 or not body_tiles or not m.pearl_tiles:
        return None
    s, cands = candidates(m, head, now, body_tiles)
    if not cands:
        return None
    need = 1 if in_pocket else hyperparameters.POCKET_MIN_PEARLS
    max_checks, max_walks = hyperparameters.ROUTE_CHECKS, hyperparameters.ROUTE_WALKS
    legs, seen = {}, set()
    walks = 0
    best = None
    for est, _, _, seq in ranked(m, s, cands):
        if walks >= max_walks or checks >= max_checks or (best is not None and est < best.score):
            break
        walks += 1
        w = walk(m, s, seq, body_tiles, now, legs)
        if w is None:
            continue
        k, steps, final = w
        key = tuple(final)
        new = key not in seen
        if new:
            seen.add(key)
            checks += 1
        if safety.safe_check(m, final, [], now, eat=False) == safety.ROOM:
            kind, score = ROOM, k / steps
        elif k < need or not can_split_later:
            continue
        elif safety.escape_check(m, final, now):
            kind, score = POCKET, (k - 2) / (steps + 1)
        else:
            escape_fails += new
            continue
        if best is None or (score, k) > (best.score, best.pearls):
            best = Route(s.first[seq[0]], kind, k, steps, final, score)
    return best
```

- [ ] **Step 5: Run them and check they pass.**
  - Run: `bots/ourbot/botv4/run_tests.sh`
  - Expected: all pass.
  - If a hand-traced expectation fails, work out which of the test or the code is wrong from the BFS order (N, E, S, W; `pathfinding.Search`) before changing either. Never loosen an assertion only to make it pass.

- [ ] **Step 6: Edit the spec to match the refinements.**
  - In §3 "Legs", the leg-BFS bullet becomes: "Leg i+1 is a BFS from pearl i to pearl i+1 that ignores our body, cached for the turn and capped at torus distance + `ROUTE_LEG_SLACK` steps. If walking it hits our body, the leg is searched again round the body we'd have then (`VirtualBody`)."
  - The sentence "Checks run in sorted order, at most `ROUTE_CHECKS` per turn." becomes: "Routes are walked in sorted order, at most `ROUTE_WALKS` per turn. At most `ROUTE_CHECKS` *distinct* end states are room-checked. Another ordering ending in the same body re-uses the cached check for free."
  - In the §8 table: `ROUTE_CHECKS` becomes 4, "distinct end states room-checked per turn". Add a row: `ROUTE_WALKS` | 12 | routes walked with the simulated body per turn.
  - In the CPU section: "`ROUTE_CHECKS` = 3 caps the added cost at about 35M" becomes "`ROUTE_CHECKS` = 4 and `ROUTE_WALKS` = 12 cap the added cost at about 30M".

- [ ] **Step 7: Commit.**

```bash
git add bots/ourbot/botv4/routes.py bots/ourbot/botv4/hyperparameters.py bots/ourbot/botv4/tests/test_routes.py bots/ourbot/botv4/docs/specs/2026-09-30-multi-pearl-route-design.md
git commit -m "routes: plan an order of pearls, walked with the exact body; pocket routes with an escape check

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: main: the route target, the pocket tag and the planned split

**Files:**
- Modify: `bots/ourbot/botv4/main.py` (imports, globals, `execute_turn` docstring and body, new `plan_route`, `pocket_split`)
- Modify: `bots/ourbot/botv4/tests/conftest.py` (`FakeCt.get_unit_count`)
- Test: `bots/ourbot/botv4/tests/test_main.py` (`setup` resets the tag; new tests)

**Interfaces:**
- Consumes: `routes.plan`, `routes.POCKET`, `routes.checks`, `routes.escape_fails`, `Route.first_dir/.kind/.pearls/.steps/.score`, `hyperparameters.ROUTES`.
- Produces:
  - `main.pocket_left` (int), `main.pocket_start_len` (int)
  - `main.plan_route(now, head, length, in_pocket) -> Route | None`
  - `main.pocket_split(now, length) -> bool`
  - the log lines `ROUTE`, `ESCAPE fail plan`, `ESCAPE fail pocket`, `POCKET split`, `POCKET split blocked`

- [ ] **Step 1: Test setup.**
  - In `tests/conftest.py`, add this to `FakeCt`, after `get_length`:

```python
    def get_unit_count(self):
        return self.unit_count
```

  - In `tests/test_main.py`:
    - add `main.pocket_left = 0` as the last line of `setup(ct)`;
    - add `import pytest` to the imports;
    - change `from conftest import FakeCt` to `from conftest import OFF, FakeCt`.

- [ ] **Step 2: Write the failing tests.** Append to `tests/test_main.py`:

```python
# --- multi-pearl routes and pockets (spec 2026-09-30) ---

def _apply(ct, xys):
    """The engine's side of our last command: one step (growing onto a pearl), or a split."""
    cmd = ct.sent[-1]
    if cmd.startswith("SPLIT "):
        xys = xys[:len(xys) - int(cmd[6:])]
    else:
        dx, dy = OFF["NESW".index(cmd[5])]
        head = ((xys[0][0] + dx) % ct.w, (xys[0][1] + dy) % ct.h)
        xys = [head] + (xys if head in ct.pearls else xys[:-1])
        ct.pearls.discard(head)
    ct.set_body(xys)
    ct.sent.clear()
    return xys


def _pocket_ct():
    """A 1-wide dead end north of (5,5) holding pearls (5,4) (5,3) (5,2); head (5,5) facing N, length 2."""
    ct = FakeCt(12, 12, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5), (5, 6)])
    for y in (2, 3, 4):
        ct.kelp.add((5, y, 1))
        ct.kelp.add((5, y, 3))
        ct.pearls.add((5, y))
    ct.kelp.add((5, 2, 0))
    setup(ct)
    return ct


def test_pocket_eats_every_pearl_then_splits_the_tail_half_out(monkeypatch):
    import config
    monkeypatch.setattr(config, "DEBUG", True)
    monkeypatch.setattr(hyperparameters, "IDLE_SPLIT", True)
    ct = _pocket_ct()
    xys = [(5, 5), (5, 6)]
    run_turn(ct, 1)                               # 3 pearls, 3 steps: the tag covers them plus the split turn
    assert ct.sent == ["MOVE N"] and main.pocket_left == 4
    assert any(line.startswith("ROUTE 1 pocket 3 3 0.250") for line in ct.logs)
    xys = _apply(ct, xys)
    run_turn(ct, 2)                               # re-plan in the pocket: 2 left
    assert ct.sent == ["MOVE N"] and main.pocket_left == 3
    xys = _apply(ct, xys)
    run_turn(ct, 3)                               # length 4 before round 350: no idle split in a pocket
    assert ct.sent == ["MOVE N"] and main.pocket_left == 2
    xys = _apply(ct, xys)
    run_turn(ct, 4)                               # nothing left to eat: the planned split
    assert ct.sent == ["SPLIT 3"] and main.pocket_left == 0
    assert "POCKET split 4 eaten=3 3" in ct.logs


def test_room_route_in_a_pocket_clears_the_tag():
    ct = FakeCt(10, 10, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.pearls.add((7, 5))
    setup(ct)
    main.pocket_left = 3
    run_turn(ct, 1)
    assert ct.sent == ["MOVE E"] and main.pocket_left == 0


def test_pocket_split_blocked_falls_through_to_the_usual_flow(monkeypatch):
    import config
    monkeypatch.setattr(config, "DEBUG", True)
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)
    ct = FakeCt(12, 12, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5 + i) for i in range(4)])
    ct.unit_count = ct.unit_limit                 # the team is full: no split is legal
    setup(ct)
    main.pocket_left = 2
    run_turn(ct, 1)                               # length 4 in round 1, but in a pocket: no idle split either
    assert ct.sent == ["MOVE N"]
    assert "POCKET split blocked 1 2" in ct.logs


@pytest.mark.parametrize("on, move", [(True, "MOVE E"), (False, "MOVE N")])
def test_routes_take_the_pair_over_the_nearest_single_pearl(monkeypatch, on, move):
    monkeypatch.setattr(hyperparameters, "ROUTES", on)
    ct = FakeCt(12, 12, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.pearls |= {(5, 3), (7, 5), (8, 5)}         # N: 1 pearl in 2 steps; E: 2 pearls in 3
    setup(ct)
    run_turn(ct, 1)
    assert ct.sent == [move]
```

- [ ] **Step 3: Run them and check they fail.**
  - Run: `bots/ourbot/botv4/run_tests.sh tests/test_main.py`
  - Expected: the new tests FAIL, with `main` missing `pocket_left` and the moves taken greedily. The old tests still pass.

- [ ] **Step 4: Implement `main.py`.**

  1. **Imports.** Add `import routes` after `import pearls`.

  2. **Globals.** After `first_turn = True ...`, add:

```python
pocket_left = 0       # pocket tag (spec 2026-09-30 §5): turns left on a pocket route, the split turn included
pocket_start_len = 0  # our length when we walked into the pocket (for the POCKET split log)
```

  3. **Docstring.** In `execute_turn`, add this paragraph before "Endgame merge (last MERGE_ROUNDS rounds)":

```
    Pearl target: routes.plan (spec docs/specs/2026-09-30-multi-pearl-route-design.md)
    picks an order of up to ROUTE_MAX_PEARLS pearls and we take its first step.
    With no route, find_nearest_pearl then find_remembered_pearl, as before.
    A pocket route (its end is a trap, >= POCKET_MIN_PEARLS pearls, the tail
    half can walk out: safety.escape_check) sets pocket_left to its steps + 1.
    Every turn starts by counting it down; while it was set, the merge walk and
    the idle split wait, we re-plan with 1 pearl enough, and once no route is
    left we split off all but 2 segments (the planned split). If that split
    isn't legal, the turn goes on as below with no route. A room route clears
    the tag.
```

  4. **Tag countdown.** In `execute_turn`, change `global first_turn` to `global first_turn, pocket_left`. Right after `first_turn = False`, add:

```python
    in_pocket = pocket_left > 0
    if in_pocket:
        pocket_left -= 1
```

  5. **The `else:` branch.** Replace everything from `length = ct.get_length()` down to the end of the `fallback_dir` block, just before the `if d < 0:` TRAPPED block, with:

```python
        length = ct.get_length()
        d = -1
        if in_pocket:
            # In a pocket: keep eating while the tail half can still walk out; then split it off.
            route = plan_route(now, head, length, True)
            if route:
                d = route.first_dir
            elif pocket_split(now, length):
                return
        else:
            # Endgame: walk towards a longer ally we heard, so we die where it can eat us.
            if merging(now):
                t = communication.merge_target.get(now, length)
                if t:
                    d = merge_walk_dir(m, body.tiles, head, now, t[0], t[1])
                    if d >= 0:
                        if config.DEBUG:
                            ct.output_log("MERGE walk", now, t[0], t[1], d)
                        movement.step(ct, m, head, d, now)
                        return
                    d = -1
            # Early on, a long enough dragon splits first; the pearl search waits until next turn.
            if (hyperparameters.IDLE_SPLIT and now < hyperparameters.SPLIT_BEFORE_ROUND
                    and length >= hyperparameters.SPLIT_MIN_LENGTH and ct.can_split(length // 2)):
                if config.DEBUG:
                    ct.output_log("IDLE split", now, length // 2)
                actions.split(ct, length // 2)
                return
            route = plan_route(now, head, length, False)
            if route:
                d = route.first_dir
        if d < 0:
            target = (pearls.find_nearest_pearl(m, head, now, body.tiles)
                      or pearls.find_remembered_pearl(m, head, now, body.tiles))
            if target:
                d = target[2]
            else:
                if hyperparameters.EXPLORE:
                    d = explorer.explore_dir(m, body.tiles, head, now, heading)
                if d < 0:
                    # No pearl worth taking, so no planner bug to report: quietly pick a way to keep moving.
                    d = fallback.fallback_dir(m, body.tiles, head, now, heading)
                    if d == fallback.SPLIT:
                        child_size = ct.get_length() - 2
                        if ct.can_split(child_size):
                            if config.DEBUG:
                                ct.output_log("HEAD split", now, child_size)
                            actions.split(ct, child_size)
                            return
                        d = fallback.fallback_dir(m, body.tiles, head, now, heading, avoid_heads=False)
```

  (The `d = -1` after the merge walk keeps today's behaviour: `merge_walk_dir` answers −1 or a step, and a −1 falls through to the pearl search.)

  6. **New functions.** Add after `execute_turn`:

```python
def plan_route(now: int, head: int, length: int, in_pocket: bool):
    """This turn's routes.plan (None if ROUTES is off or nothing passes); sets the pocket tag and logs.

    A pocket route sets pocket_left to its steps + 1 (and, on the way in,
    remembers our length for the log); a room route clears it.
    """
    global pocket_left, pocket_start_len
    if not hyperparameters.ROUTES:
        return None
    r = routes.plan(m, head, now, body.tiles, in_pocket,
                    ct.get_unit_count() < game.get_unit_limit())
    if config.DEBUG and routes.escape_fails and not in_pocket:
        ct.output_log("ESCAPE fail plan", now, routes.escape_fails)
    if r is None:
        return None
    if r.kind == routes.POCKET:
        if not in_pocket:
            pocket_start_len = length
        pocket_left = r.steps + 1
    else:
        pocket_left = 0
    if config.DEBUG and (r.pearls >= 2 or r.kind == routes.POCKET):
        ct.output_log("ROUTE", now, "pocket" if r.kind == routes.POCKET else "room",
                      r.pearls, r.steps, f"{r.score:.3f}", routes.checks)
    return r


def pocket_split(now: int, length: int) -> bool:
    """The planned split (spec §5): split off all but 2 segments. Clears the tag.

    Returns False (and logs POCKET split blocked) if the split isn't legal.
    Logs ESCAPE fail pocket first if pearls were in reach but every route
    to them failed the escape check (so we split early).
    """
    global pocket_left
    pocket_left = 0
    child = length - 2
    if config.DEBUG and routes.escape_fails:
        ct.output_log("ESCAPE fail pocket", now, routes.escape_fails)
    if ct.can_split(child):
        if config.DEBUG:
            ct.output_log("POCKET split", now, f"eaten={length - pocket_start_len}", child)
        actions.split(ct, child)
        return True
    if config.DEBUG:
        ct.output_log("POCKET split blocked", now, child)
    return False
```

- [ ] **Step 5: Run the whole suite.**
  - Run: `bots/ourbot/botv4/run_tests.sh`
  - Expected: all pass. If an old `test_main` test now picks a different pearl, read its board. It is only acceptable if the new move is what the pearls-per-step rule says; say so in the commit message. Otherwise it's a bug.

- [ ] **Step 6: Commit.**

```bash
git add bots/ourbot/botv4/main.py bots/ourbot/botv4/tests/conftest.py bots/ourbot/botv4/tests/test_main.py
git commit -m "main: take routes, pocket tag skips the idle split, planned split after the last bite

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Measurement tools (in `lab/`, git-ignored, never committed)

**Files:**
- Create:
  - `lab/routes/mainsnap/`: main's botv4
  - `lab/routes/offsnap/`: this branch with `ROUTES = False`
- Create: `lab/routes/analyze.py`, `lab/routes/cpu.py`, `lab/routes/replay1171.py`
- Modify: `lab/cpucheck/instrument.py`, adding a warm-turn histogram

- [ ] **Step 1: Snapshots.**

```bash
cd /data/College/Competitions/unsw_battlecode
mkdir -p lab/routes && rm -rf lab/routes/mainsnap lab/routes/offsnap
git archive main bots/ourbot/botv4 | tar -x -C lab/routes && mv lab/routes/bots/ourbot/botv4 lab/routes/mainsnap && rm -rf lab/routes/bots
cp -r bots/ourbot/botv4 lab/routes/offsnap && rm -rf lab/routes/offsnap/.unswbc-build lab/routes/offsnap/debug.flag
sed -i 's/^ROUTES = True /ROUTES = False/' lab/routes/offsnap/hyperparameters.py && grep -n "^ROUTES" lab/routes/offsnap/hyperparameters.py
```

  Expected: `ROUTES = False` printed.

- [ ] **Step 2: Warm-turn histogram in cpucheck.**
  - In `lab/cpucheck/instrument.py` `_stats`, add `"warm_hist": {},` next to `"warm_max": 0,`.
  - In `_ask`, replace:

```python
        elif pts > st["warm_max"]:
            st["warm_max"], st["warm_max_at"] = pts, at
```

  with:

```python
        else:
            b = pts // 1_000_000
            st["warm_hist"][b] = st["warm_hist"].get(b, 0) + 1
            if pts > st["warm_max"]:
                st["warm_max"], st["warm_max_at"] = pts, at
```

- [ ] **Step 3: `lab/routes/cpu.py`.**

```python
"""Warm-turn CPU per bot for a cpucheck tag: python lab/routes/cpu.py TAG

p50/p90/p99 from the 1M-point histogram (lab/cpucheck/instrument.py warm_hist), max, turns over
90M and 100M, and hidden restarts (the engine's silent restart of a dragon over 100M).
"""
import glob
import json
import sys
from collections import Counter
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "cpucheck" / "out"
per = {}
for f in sorted(glob.glob(str(OUT / sys.argv[1] / "*-s*.json"))):
    rec = json.load(open(f))
    for team in ("A", "B"):
        t = rec["teams"].get(team)
        if not t:
            continue
        p = per.setdefault(rec[team], {"hist": Counter(), "max": 0, "hidden": [], "turns": 0})
        p["hist"].update({int(k): v for k, v in t.get("warm_hist", {}).items()})
        p["max"] = max(p["max"], t["max"])
        p["turns"] += t["turns"]
        p["hidden"] += [(Path(f).stem, h["round"], h["id"]) for h in t.get("hidden", [])]
for bot, p in per.items():
    n = sum(p["hist"].values())
    acc, q = 0, {}
    for b in sorted(p["hist"]):
        acc += p["hist"][b]
        for name, frac in (("p50", .5), ("p90", .9), ("p99", .99)):
            if name not in q and acc >= frac * n:
                q[name] = b
    over90 = sum(v for b, v in p["hist"].items() if b >= 90)
    print(f"{bot}: warm n={n} p50 {q.get('p50')}M p90 {q.get('p90')}M p99 {q.get('p99')}M "
          f"max(all turns) {p['max'] / 1e6:.1f}M  warm>=90M {over90}  hidden {len(p['hidden'])} {p['hidden'][:5]}")
```

- [ ] **Step 4: `lab/routes/analyze.py`.**

```python
"""Debug outcomes of the multi-pearl routes (spec 2026-09-30) from replays of games with DEBUG on.

    env -u PYTHONPATH .venv/bin/python lab/routes/analyze.py DIR [DIR ...] [--team ourbot/botv4]

Tallies ROUTE lines by kind and pearls, and pockets by pearls eaten. Lists every escape failure:
  ESCAPE fail plan / ESCAPE fail pocket / POCKET split blocked (logged by the bot), and
  a POCKET split whose child died, or split again (TRAPPED / FIRST / HEAD), within 5 rounds.
Also prints pearls eaten per game by each side. Exit code 1 if any failure.
"""
import argparse
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PY = str(ROOT / ".venv" / "bin" / "python")
ENV = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
LOG = re.compile(r"^round (\d+) log .*?#(\d+): (.*)$")
SPLIT = re.compile(r"^round (\d+) split .*?#(\d+) -> #(\d+) ")
DEATH = re.compile(r"^round (\d+) death .*?#(\d+) reason (\S+)")
PEARL = re.compile(r"^round \d+ pearl (.*) #\d+ ate")
WINDOW = 5
LOGGED_FAILS = ("ESCAPE fail plan", "ESCAPE fail pocket", "POCKET split blocked")
BAD_CHILD = ("TRAPPED", "FIRST split", "HEAD split")


def events(replay, team=None):
    cmd = [PY, "-m", "tools.replayview", "events", str(replay)] + (["--team", team] if team else [])
    return subprocess.run(cmd, cwd=ROOT, env=ENV, capture_output=True, text=True, check=True).stdout.splitlines()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--team", default="ourbot/botv4")
    a = ap.parse_args()
    tally, fails, pearls = Counter(), [], defaultdict(list)
    replays = sorted(p for d in a.dirs for p in Path(d).glob("*.replay"))
    for rp in replays:
        per_side = Counter(m[1] for m in map(PEARL.match, events(rp)) if m)
        for side, n in per_side.items():
            pearls[side].append(n)
        logs, splits, deaths, by = [], {}, {}, defaultdict(list)
        for ln in events(rp, a.team):
            if m := LOG.match(ln):
                r, i, text = int(m[1]), int(m[2]), m[3]
                logs.append((r, i, text))
                by[i].append((r, text))
            elif m := SPLIT.match(ln):
                splits[int(m[1]), int(m[2])] = int(m[3])
            elif m := DEATH.match(ln):
                deaths[int(m[2])] = (int(m[1]), m[3])
        for r, i, text in logs:
            if text.startswith("ROUTE "):
                w = text.split()
                tally[f"route {w[2]} k={w[3]}"] += 1
            elif text.startswith(LOGGED_FAILS):
                tally[" ".join(text.split()[:3])] += 1
                fails.append((rp.name, r, i, text))
            elif text.startswith("POCKET split"):
                tally["pocket " + text.split()[3]] += 1           # eaten=N
                child = splits.get((r, i))
                if child is None:
                    fails.append((rp.name, r, i, "POCKET split logged but no split event"))
                    continue
                d = deaths.get(child)
                bad = [t for rr, t in by[child] if rr <= r + WINDOW and t.startswith(BAD_CHILD)]
                if d and d[0] <= r + WINDOW:
                    fails.append((rp.name, r, i, f"child #{child} died round {d[0]} ({d[1]})"))
                elif bad:
                    fails.append((rp.name, r, i, f"child #{child}: {bad[0]}"))
                else:
                    tally["pocket child escaped"] += 1
    print(f"{len(replays)} replays")
    for k in sorted(tally):
        print(f"  {k}: {tally[k]}")
    for side, ns in sorted(pearls.items()):
        print(f"  pearls/game {side}: {sum(ns) / len(ns):.1f} over {len(ns)} games")
    print(f"ESCAPE FAILURES: {len(fails)}")
    for f in fails:
        print("  ", *f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 5: `lab/routes/replay1171.py`.** One botv4 turn on dragon #1171's view of the M608645 pocket:

```python
"""#1171 check: one turn of a bot on the board of replays/ladder/1/M608645.replay before round R.

    env -u PYTHONPATH .venv/bin/python lab/routes/replay1171.py [R ...] [--bot bots/ourbot/botv4]

Builds a FakeCt (tests/conftest.py) from the replay: every dragon, pearl, kelp edge and portal,
the unit count and limit. Runs one turn with DEBUG on, on a fresh Map (like a fresh process,
but with no memory), and prints what the bot sent and logged.
"""
import argparse
import gzip
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser()
ap.add_argument("rounds", nargs="*", type=int, default=[415])
ap.add_argument("--bot", default="bots/ourbot/botv4")
ap.add_argument("--id", type=int, default=1171)
a = ap.parse_args()
BOT = ROOT / a.bot
sys.path[:0] = [str(BOT), str(BOT / "tests"), str(ROOT)]

import config  # noqa: E402
config.DEBUG = True
import communication, enemy_length, main, pathfinding, safety  # noqa: E402,E401
from conftest import FakeCt  # noqa: E402
from helper import Direction, Game, Team  # noqa: E402
from mapping import Map  # noqa: E402
from selfbody import SelfBody  # noqa: E402
from tools.replayview.decode import decode  # noqa: E402
from tools.replayview.state import snapshot_at  # noqa: E402

FACE = {"N": Direction.NORTH, "E": Direction.EAST, "S": Direction.SOUTH, "W": Direction.WEST}
raw = (ROOT / "replays/ladder/1/M608645.replay").read_bytes()
match = decode(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
W, H = match.map.width, match.map.height
for R in a.rounds:
    snap = snapshot_at(match, R, "before")
    me = snap.dragon(a.id)
    if me is None:
        print(f"round {R}: #{a.id} not alive")
        continue
    team = lambda t: Team.A if str(t).endswith("A") else Team.B  # noqa: E731
    ct = FakeCt(W, H, head=me.body[0], dragon_id=me.id, team=team(me.team), pearl_time=-1)
    for d in snap.dragons:
        if d.id != me.id:
            for i, xy in enumerate(d.body):
                ct.parts[tuple(xy)] = (d.id, team(d.team), FACE[d.facing], i == 0)
    ct.set_body([tuple(p) for p in me.body], heading=FACE[me.facing])
    ct.pearls = {tuple(p) for p in snap.pearls}
    for e in match.map.kelp_edges:
        ct.kelp.add((e.x, e.y, 0 if e.side == "N" else 3))
    for p in match.map.portals:
        for e in p.ends:
            ct.portals[(e.x, e.y, 0 if e.side == "N" else 3)] = p.id
    ct.unit_limit = match.map.unit_limit or 64
    ct.unit_count = sum(1 for d in snap.dragons if d.team == me.team)
    pathfinding.clear_cache()
    safety.clear_cache()
    main.m, main.body = Map(W, H), SelfBody()
    enemy_length.enemies.table.clear()
    main.enemies = enemy_length.enemies
    communication.merge_target = communication.MergeTarget()
    main.first_turn = False
    if hasattr(main, "pocket_left"):
        main.pocket_left = 0
    main.ct, main.game = ct, Game(W, H, ct.unit_limit)
    main.game.round_num = R
    main.m.update(ct, R)
    main.body.update(ct, main.m)
    main.enemies.update(ct, main.m)
    main.execute_turn()
    print(f"round {R}: len {len(me.body)} head {me.body[0]} units {ct.unit_count}/{ct.unit_limit}"
          f" pearls near {sorted(p for p in ct.pearls if abs(p[0] - me.body[0][0]) <= 3 and abs(p[1] - me.body[0][1]) <= 3)}")
    print("  sent:", ct.sent)
    for line in ct.logs:
        if not line.startswith("ENEMY LEN"):
            print("  log:", line)
```

- [ ] **Step 6: Smoke-test the tools.**

```bash
env -u PYTHONPATH .venv/bin/python lab/routes/replay1171.py 415 420 430
env -u PYTHONPATH .venv/bin/python lab/routes/replay1171.py 415 420 430 --bot lab/routes/mainsnap
```

  - Expected: both run, and each prints `sent:` for every round. If the team strings, facings or map fields differ from what the script assumes, fix the script by reading `tools/replayview/model.py`.
  - Nothing is committed in this task.

---

### Task 5: Verification runs and the report

Run these one at a time. Check `free -g` before each run and use `--jobs 3`. Start each long run in the background, and wait on it with a Monitor until-loop (never a foreground sleep).

- [ ] **Step 1: `ROUTES = False` gives the same moves as main.**
  - For each of the 10 `arena/ladder/*.map`, run both games with seed 1:
    - `unswbc run --seed 1 -o lab/routes/id/off-<map>.replay arena/ladder/<map>.map lab/routes/offsnap bots/gptbot`
    - the same with `lab/routes/mainsnap` into `main-<map>.replay`
  - Run at most 3 games at once.
  - Compare their `tools.replayview events` output, with both bot paths replaced by `X` (`sed`).
  - Expected: identical for every map. Any difference is a bug in Task 3's restructuring. Stop and fix it before going on.

- [ ] **Step 2: #1171.**
  - Run `lab/routes/replay1171.py 405 410 415 420 425 430 435 440` on both the branch and mainsnap.
  - Record what each sends: a pocket route (`ROUTE ... pocket 4`) vs main circling, or `ESCAPE fail plan`, and why.
  - The result is reported as it is. A pocket rejected by the escape check is a real finding, not something to tune away.

- [ ] **Step 3: Debug arenas.** `touch bots/ourbot/botv4/debug.flag`, then run in sequence:

```bash
env -u PYTHONPATH .venv/bin/python arena/tournament.py bots/ourbot/botv4 lab/routes/mainsnap --mapdir arena/ladder --maps all --repeats 2 --jobs 3 --replays --tag routes-vs-main
env -u PYTHONPATH .venv/bin/python arena/tournament.py bots/ourbot/botv4 lab/routes/mainsnap --mapdir arena/ladder --maps autarky --repeats 4 --jobs 3 --replays --tag routes-autarky
env -u PYTHONPATH .venv/bin/python arena/tournament.py bots/ourbot/botv4 bots/gptbot --mapdir arena/ladder --maps all --jobs 3 --replays --tag routes-vs-gpt
env -u PYTHONPATH .venv/bin/python arena/tournament.py lab/routes/mainsnap bots/gptbot --mapdir arena/ladder --maps all --jobs 3 --tag main-vs-gpt
```

  - Then `rm bots/ourbot/botv4/debug.flag`, and run `lab/routes/analyze.py` on each `arena/results/*-routes-*-replays` folder.
  - Expected: `ESCAPE FAILURES: 0`. Every failure is listed with its replay and round, and each one is looked at in `tools.replayview show --dragon`.

- [ ] **Step 4: CPU.** Only with `debug.flag` removed:

```bash
env -u PYTHONPATH .venv/bin/python lab/cpucheck/run.py bots/ourbot/botv4 lab/routes/mainsnap --maps arena/ladder/*.map --seeds 1 --jobs 3 --tag routes-cpu
env -u PYTHONPATH .venv/bin/python lab/routes/cpu.py routes-cpu
```

  - Expected:
    - branch warm p99 no more than 10M above mainsnap's;
    - no turn at or above 90M;
    - 0 hidden restarts.
  - If not, lower `ROUTE_WALKS` or `ROUTE_CANDIDATES`, re-run the tests, commit (as "routes: lower ... for CPU"), and re-run Step 4. Report the trade.

- [ ] **Step 5: Report and wrap up.**
  - Report to the user:
    - the escape outcomes (all 3 logged kinds plus the child outcome, and every failure);
    - routes by kind and k, and pocket counts;
    - pearls per game vs main;
    - arena results vs main, on Autarky, and vs gptbot (with main vs gptbot as the baseline);
    - CPU p50/p99/max vs main, and hidden restarts;
    - the #1171 result;
    - the two design refinements.
  - Update the memory files: a new `multi-pearl-routes` memory, and the `botv4-working-bot` line.
  - Check `git status` shows no `debug.flag` and no `CLAUDE.md` staged.
  - Kill any finished shells.
  - **Do not merge.** Ask the user.
