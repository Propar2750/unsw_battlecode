# Self-Body Tracking Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give `bots/botv1` exact knowledge of where its own body is on the whole map, every turn, checked against the engine.

**Architecture:** `actions.py` is the only sender and records what it sent. `SelfBody.predict` replays that action on the body with the per-step rules (add head tile; drop a tail tile unless a pearl; one extra per sprint step; split drops k). `SelfBody.update` next turn checks the prediction against the engine's length and head, lets the window overwrite what it can see, and stamps `Map.self_seq` with head-step sequence numbers so `is_self` is a two-compare test with no clearing. `Map.occ` holds other dragons only.

**Tech Stack:** Python 3.10, plain lists (no numpy), pytest 9 in `.venv`. No new dependencies.

**Spec:** `bots/botv1/docs/specs/2026-09-25-self-body-design.md` (read it first; the map-storage spec `2026-09-21-map-storage-design.md` next to it describes the existing `Map`).

## Global Constraints

- All code lives in `bots/botv1/`. Modules import each other flat (`import helper`, `from mapping import Map`) — no package, no relative imports. `bots/botv1/helper.py` is vendored official code: **do not edit it**. `bots/ourbot/` and `bots/claudebots/` are not touched.
- Directions are ints N=0 E=1 S=2 W=3; tile index `idx = y*w + x`; edge slot `idx*4 + d`. `Map.nbr[slot]` is the landing tile, `-1` kelp, `-2` portal with unknown exit.
- Every `LOG` line costs ~2.5M points on the judge. Every log is behind `config.DEBUG`, which is true iff `bots/botv1/debug.flag` exists (never packaged: `bot.toml` includes `*.py` only).
- Tests run with `bots/botv1/run_tests.sh` (never `pytest` directly — the machine's `PYTHONPATH` has ROS junk). Root `pytest.ini` has `testpaths = tests`; the runner passes the botv1 tests dir explicitly.
- Commit after every task, on branch `botv1-selfbody`. Commit messages end with the attribution lines given in the session.

## Review Focus

Inputs the spec implies but that need a pinned test (each is added to the owning task below):

1. A move that walks off the known map through an unknown portal, then keeps going — indices must not shift (Task 7, `test_unknown_portal_mid_sprint`).
2. A body longer than the window — tiles 4+ steps behind the head must still be `is_self` (Task 5, `test_body_beyond_window`).
3. The engine reports *more* length than predicted (pearl we couldn't see) — the tail tile we dropped must come back, not become `-1` (Task 7, `test_length_mismatch_invisible_pearl`).
4. A tile the tail left and the head later re-enters — must be `is_self` again with the new index (Task 5, `test_revisit`).
5. A sprint of more steps than the body can pay for must not crash `predict` (the engine kills us; we just must not raise) (Task 6, `test_unaffordable_sprint_does_not_raise`).

---

## File Structure

| File | Responsibility |
|---|---|
| `bots/botv1/run_tests.sh` | **new** — runs `bots/botv1/tests` with a clean env |
| `bots/botv1/tests/conftest.py` | **new** — `sys.path`, `FakeCt` (window builder + tiny "engine"), `dir_between` |
| `bots/botv1/actions.py` | **new** — `move/moves/split` record then forward; `take()` |
| `bots/botv1/config.py` | **new** — `DEBUG` from marker file |
| `bots/botv1/mapping.py` | **modify** — identity fields, `self_seq`/`head_seq`/`my_length`/`self_view`, `occ` excludes self, read helpers |
| `bots/botv1/selfbody.py` | **new** — `SelfBody.predict` / `update` |
| `bots/botv1/main.py` | **modify** — wire `SelfBody` and `actions` |
| `bots/botv1/tests/test_actions.py`, `test_config.py`, `test_no_raw_sends.py`, `test_mapping_self.py`, `test_selfbody.py` | tests, one per module |

---

### Task 1: Test scaffolding — runner and `FakeCt`

**Files:**
- Create: `bots/botv1/run_tests.sh`
- Create: `bots/botv1/tests/conftest.py`
- Create: `bots/botv1/tests/test_conftest.py`

**Interfaces:**
- Produces: `FakeCt(w, h, head, length=3, dragon_id=0, team=Team.A, heading=Direction.NORTH, pearl_time=5)` with the `helper.Controller` read API (`get_id/get_team/get_length/get_dir/get_position/get_tiles/output_log/make_move/make_moves/do_split`), public dict/set fields `parts`, `pearls`, `kelp`, `portals`, lists `logs`, `sent`, and conveniences `place(xys, dragon_id, team, heading=None, facings=None)`, `set_body(xys, heading=None, facings=None)`. `dir_between(a, b, w, h) -> int | None`. `DIRS` (helper enums by int), `OFF` (dx, dy by int).

- [ ] **Step 1: Write the runner**

`bots/botv1/run_tests.sh`:
```bash
#!/usr/bin/env bash
# Runs the botv1 test suite with a clean environment (the machine's ROS install
# pollutes PYTHONPATH). Usage: bots/botv1/run_tests.sh [pytest args]
cd "$(dirname "$0")/../.."
env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest bots/botv1/tests -q "$@"
```
Then `chmod +x bots/botv1/run_tests.sh`.

- [ ] **Step 2: Write `conftest.py`**

`bots/botv1/tests/conftest.py`:
```python
"""Test scaffolding for bots/botv1.

Puts the bot directory on sys.path (modules import flat: `import helper`) and
provides FakeCt, a stand-in for helper.Controller that builds the 7x7 window
from a dict board and doubles as a tiny "engine" for multi-turn tests.
"""
import os
import sys

BOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BOT_DIR not in sys.path:
    sys.path.insert(0, BOT_DIR)

from helper import Direction, DragonPart, Edge, EdgeType, Position, Team, Tile  # noqa: E402

DIRS = [Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST]   # by int N=0 E=1 S=2 W=3
OFF = [(0, -1), (1, 0), (0, 1), (-1, 0)]
_EMPTY_H = Edge(True, EdgeType.EMPTY)
_EMPTY_V = Edge(False, EdgeType.EMPTY)


def dir_between(a, b, w, h):
    """Direction int d such that one wrapped step from a in d lands on b, else None."""
    for d, (dx, dy) in enumerate(OFF):
        if ((a[0] + dx) % w, (a[1] + dy) % h) == tuple(b):
            return d
    return None


class FakeCt:
    """helper.Controller stand-in. Board state is plain dicts/sets the test edits directly."""

    def __init__(self, w, h, head, length=3, dragon_id=0, team=Team.A,
                 heading=Direction.NORTH, pearl_time=5):
        self.w, self.h = w, h
        self.head_xy = tuple(head)
        self.length = length
        self.dragon_id = dragon_id
        self.team = team
        self.heading = heading
        self.pearl_time = pearl_time
        self.parts = {}       # (x, y) -> (dragon_id, Team, Direction, is_head)
        self.pearls = set()   # (x, y)
        self.kelp = set()     # (x, y, d): the edge on side d of tile (x, y); either side works
        self.portals = {}     # (x, y, d) -> portal id; either side works
        self.logs = []        # output_log lines
        self.sent = []        # raw commands make_move/make_moves/do_split would print

    # --- helper.Controller API used by botv1 ---
    def get_id(self):
        return self.dragon_id

    def get_team(self):
        return self.team

    def get_length(self):
        return self.length

    def get_dir(self):
        return self.heading

    def get_position(self):
        return Position(*self.head_xy)

    def output_log(self, *msg):
        self.logs.append(" ".join(str(x) for x in msg))

    def make_move(self, d):
        self.sent.append("MOVE " + d.value)

    def make_moves(self, dirs):
        self.sent.append("MOVE " + "".join(d.value for d in dirs))

    def do_split(self, k):
        self.sent.append(f"SPLIT {k}")

    def _edge(self, x, y, d):
        dx, dy = OFF[d]
        other = ((x + dx) % self.w, (y + dy) % self.h, (d + 2) & 3)
        horizontal = d in (0, 2)
        for key in ((x, y, d), other):
            if key in self.kelp:
                return Edge(horizontal, EdgeType.KELP)
            if key in self.portals:
                return Edge(horizontal, EdgeType.PORTAL, self.portals[key])
        return _EMPTY_H if horizontal else _EMPTY_V

    def get_tiles(self):
        """The 49 tiles around the head, row by row from the top left, wrapped."""
        hx, hy = self.head_xy
        out = []
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                x, y = (hx + dx) % self.w, (hy + dy) % self.h
                part = None
                if (x, y) in self.parts:
                    pid, team, facing, is_head = self.parts[(x, y)]
                    part = DragonPart(Position(x, y), pid, team, facing, is_head)
                edges = tuple(self._edge(x, y, d) for d in range(4))
                out.append(Tile(Position(x, y), part, self.pearl_time, (x, y) in self.pearls, edges))
        return out

    # --- test conveniences: the "engine" ---
    def place(self, xys, dragon_id, team, heading=None, facings=None):
        """Put a dragon on the board. xys is head first. A body segment faces the
        previous tile (towards the head); pass facings={(x, y): Direction} for
        segments that aren't grid neighbours (portal crossings)."""
        facings = facings or {}
        xys = [tuple(p) for p in xys]
        for i, xy in enumerate(xys):
            if xy in facings:
                facing = facings[xy]
            elif i == 0:
                if heading is not None:
                    facing = heading
                else:
                    d = dir_between(xys[1], xy, self.w, self.h)
                    facing = DIRS[d] if d is not None else Direction.NORTH
            else:
                d = dir_between(xy, xys[i - 1], self.w, self.h)
                if d is None:
                    raise ValueError(f"{xy} -> {xys[i-1]} not neighbours; pass facings")
                facing = DIRS[d]
            self.parts[xy] = (dragon_id, team, facing, i == 0)

    def set_body(self, xys, heading=None, facings=None):
        """Replace our own dragon: head at xys[0], length len(xys), heading derived unless given."""
        self.parts = {k: v for k, v in self.parts.items() if v[0] != self.dragon_id}
        self.place(xys, self.dragon_id, self.team, heading, facings)
        self.head_xy = tuple(xys[0])
        self.length = len(xys)
        self.heading = self.parts[self.head_xy][2]
```

- [ ] **Step 3: Write a test that exercises the scaffold against the existing `Map`**

`bots/botv1/tests/test_conftest.py`:
```python
from conftest import FakeCt, dir_between
from helper import Direction, Team
from mapping import Map


def test_dir_between_wraps():
    assert dir_between((0, 0), (0, 9), 10, 10) == 0      # north wraps to bottom row
    assert dir_between((9, 3), (0, 3), 10, 10) == 1      # east wraps
    assert dir_between((5, 5), (7, 5), 10, 10) is None


def test_window_is_49_tiles_centred_on_head():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    tiles = ct.get_tiles()
    assert len(tiles) == 49
    centre = tiles[24].get_position()
    assert (centre.x, centre.y) == (5, 5)
    assert tiles[24].get_dragon().is_head()
    assert ct.heading == Direction.NORTH                      # derived: segment 1 is south of head


def test_map_update_reads_edges_from_either_side():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.kelp.add((5, 4, 2))          # south side of (5,4) == north side of (5,5)
    m = Map(10, 10)
    m.update(ct, 1)
    assert m.nbr[m.idx(5, 5) * 4 + 0] == -1
    assert m.nbr[m.idx(5, 4) * 4 + 2] == -1


def test_place_other_dragon_facings():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.place([(2, 2), (3, 2), (3, 3)], dragon_id=4, team=Team.B)
    assert ct.parts[(3, 2)][2] == Direction.WEST     # body faces the head at (2,2)
    assert ct.parts[(3, 3)][2] == Direction.NORTH
    assert ct.parts[(2, 2)][3] is True
```

- [ ] **Step 4: Run it**

Run: `bots/botv1/run_tests.sh`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add bots/botv1/run_tests.sh bots/botv1/tests/conftest.py bots/botv1/tests/test_conftest.py
git commit -m "botv1: test scaffolding — run_tests.sh and FakeCt window builder"
```

---

### Task 2: `actions.py` — the only sender

**Files:**
- Create: `bots/botv1/actions.py`
- Create: `bots/botv1/tests/test_actions.py`
- Create: `bots/botv1/tests/test_no_raw_sends.py`

**Interfaces:**
- Produces: `actions.move(ct, d)`, `actions.moves(ct, dirs)`, `actions.split(ct, k)`, `actions.take() -> tuple | None` where the tuple is `("move", [Direction, ...])` or `("split", k)`.

- [ ] **Step 1: Write the failing tests**

`bots/botv1/tests/test_actions.py`:
```python
import actions
from conftest import FakeCt
from helper import Direction as D


def setup_function():
    actions.take()      # clear module state between tests


def test_move_records_and_forwards():
    ct = FakeCt(10, 10, head=(5, 5))
    actions.move(ct, D.EAST)
    assert ct.sent == ["MOVE E"]
    assert actions.take() == ("move", [D.EAST])


def test_moves_records_a_copy_of_the_list():
    ct = FakeCt(10, 10, head=(5, 5))
    dirs = [D.NORTH, D.NORTH, D.EAST]
    actions.moves(ct, dirs)
    dirs.append(D.WEST)
    assert ct.sent == ["MOVE NNE"]
    assert actions.take() == ("move", [D.NORTH, D.NORTH, D.EAST])


def test_split_records_and_forwards():
    ct = FakeCt(10, 10, head=(5, 5))
    actions.split(ct, 2)
    assert ct.sent == ["SPLIT 2"]
    assert actions.take() == ("split", 2)


def test_last_action_wins():
    ct = FakeCt(10, 10, head=(5, 5))
    actions.move(ct, D.NORTH)
    actions.split(ct, 2)
    actions.move(ct, D.SOUTH)
    assert actions.take() == ("move", [D.SOUTH])


def test_take_clears():
    ct = FakeCt(10, 10, head=(5, 5))
    actions.move(ct, D.NORTH)
    assert actions.take() is not None
    assert actions.take() is None
```

`bots/botv1/tests/test_no_raw_sends.py`:
```python
"""Guard: every action goes through actions.py, or the body tracker silently drifts."""
import os
import re

BOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOWED = {"actions.py", "helper.py"}
PATTERN = re.compile(r'make_move|make_moves|do_split|print\("MOVE|print\("SPLIT')


def test_no_raw_sends_outside_actions():
    offenders = []
    for name in sorted(os.listdir(BOT_DIR)):
        if not name.endswith(".py") or name in ALLOWED:
            continue
        with open(os.path.join(BOT_DIR, name)) as f:
            for lineno, line in enumerate(f, 1):
                if PATTERN.search(line):
                    offenders.append(f"{name}:{lineno}: {line.strip()}")
    assert offenders == [], "\n".join(offenders)
```

- [ ] **Step 2: Run to verify they fail**

Run: `bots/botv1/run_tests.sh -k "actions or raw"`
Expected: `test_actions.py` errors with `ModuleNotFoundError: No module named 'actions'`; `test_no_raw_sends` **fails** because `main.py` calls `ct.make_move` (fixed in Task 8 — leave it failing until then).

- [ ] **Step 3: Implement**

`bots/botv1/actions.py`:
```python
"""The only way botv1 sends an action.

Each call records what it sent, then forwards to the helper, so the body
tracker (selfbody.py) can replay the action next turn. The record is module
state: one process is one dragon. Later calls overwrite earlier ones, which
matches the engine's "last action wins" rule. take() hands the record over
and clears it; SelfBody.predict calls it once per turn.

Never call ct.make_move / make_moves / do_split anywhere else
(tests/test_no_raw_sends.py enforces this).
"""
_sent = None


def move(ct, d) -> None:
    """One step in direction d."""
    global _sent
    _sent = ("move", [d])
    ct.make_move(d)


def moves(ct, dirs) -> None:
    """A sprint: one step per direction, costing len(dirs) - 1 segments."""
    global _sent
    dirs = list(dirs)
    _sent = ("move", dirs)
    ct.make_moves(dirs)


def split(ct, k: int) -> None:
    """Split k tail segments off as a new dragon. Check ct.can_split(k) first."""
    global _sent
    _sent = ("split", k)
    ct.do_split(k)


def take():
    """The action recorded this turn (None if nothing was sent), and clear it."""
    global _sent
    a = _sent
    _sent = None
    return a
```

- [ ] **Step 4: Run**

Run: `bots/botv1/run_tests.sh -k actions`
Expected: 5 passed. (`test_no_raw_sends` still fails on `main.py` — expected until Task 8.)

- [ ] **Step 5: Commit**

```bash
git add bots/botv1/actions.py bots/botv1/tests/test_actions.py bots/botv1/tests/test_no_raw_sends.py
git commit -m "botv1: actions.py wrapper records every send; grep test guards raw sends"
```

---

### Task 3: `config.py` — `DEBUG` from a marker file

**Files:**
- Create: `bots/botv1/config.py`
- Create: `bots/botv1/tests/test_config.py`
- Modify: `bots/botv1/.gitignore` (add `debug.flag`)

**Interfaces:**
- Produces: `config.DEBUG: bool`, `config._debug_enabled(bot_dir: str) -> bool`.

- [ ] **Step 1: Write the failing test**

`bots/botv1/tests/test_config.py`:
```python
import os

import config


def test_debug_follows_marker_file(tmp_path):
    assert config._debug_enabled(str(tmp_path)) is False
    (tmp_path / "debug.flag").write_text("")
    assert config._debug_enabled(str(tmp_path)) is True


def test_debug_is_a_bool():
    assert config.DEBUG in (True, False)


def test_marker_is_not_packaged():
    """bot.toml includes *.py only, so debug.flag can never reach the judge."""
    bot_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(bot_dir, "bot.toml")) as f:
        toml = f.read()
    assert 'include = [ "*.py" ]' in toml
```

- [ ] **Step 2: Run to verify it fails**

Run: `bots/botv1/run_tests.sh -k config`
Expected: `ModuleNotFoundError: No module named 'config'`.

- [ ] **Step 3: Implement**

`bots/botv1/config.py`:
```python
"""Bot-wide switches.

DEBUG is true iff bots/botv1/debug.flag exists. bot.toml packages *.py only,
so the flag never reaches the judge and DEBUG is False there by construction.
Locally: `touch bots/botv1/debug.flag`. Every LOG line costs ~2.5M points on
the judge, so all logging sits behind DEBUG. The lookup costs ~40k points once.
"""
import os


def _debug_enabled(bot_dir: str) -> bool:
    return os.path.exists(os.path.join(bot_dir, "debug.flag"))


DEBUG: bool = _debug_enabled(os.path.dirname(os.path.abspath(__file__)))
```

Append to `bots/botv1/.gitignore`:
```
debug.flag
```

- [ ] **Step 4: Run**

Run: `bots/botv1/run_tests.sh -k config`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add bots/botv1/config.py bots/botv1/tests/test_config.py bots/botv1/.gitignore
git commit -m "botv1: config.DEBUG from a local-only debug.flag marker"
```

---

### Task 4: `Map` — identity, self layer, `occ` excludes self, read helpers

**Files:**
- Modify: `bots/botv1/mapping.py` (`__slots__` ~line 96, `__init__` ~lines 104-118, `update` ~lines 298-350, new methods after `probable_pearl`)
- Create: `bots/botv1/tests/test_mapping_self.py`

**Interfaces:**
- Produces on `Map`: fields `my_id: int`, `my_team: int`, `self_seq: list[int]`, `head_seq: int`, `my_length: int`, `self_view: dict[int, int]` (own-id parts in view this turn, idx → facing int, rebuilt each `update`); methods `is_self(idx) -> bool`, `self_index(idx) -> int`, `is_friend(idx, now, max_age) -> bool`, `is_enemy(idx, now, max_age) -> bool`, `blocked_by_dragon(idx, now, max_age) -> bool`.

- [ ] **Step 1: Write the failing tests**

`bots/botv1/tests/test_mapping_self.py`:
```python
from conftest import FakeCt
from helper import Team
from mapping import Map, unpack_occ


def make(ct, now=1):
    m = Map(ct.w, ct.h)
    m.update(ct, now)
    return m


def test_update_sets_identity():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7, team=Team.B)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m = make(ct)
    assert m.my_id == 7
    assert m.my_team == 1


def test_own_parts_never_in_occ_but_in_self_view():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m = make(ct)
    for xy in [(5, 5), (5, 6), (5, 7)]:
        assert m.occ[m.idx(*xy)] == 0
    assert m.self_view == {m.idx(5, 5): 0, m.idx(5, 6): 0, m.idx(5, 7): 0}   # all face north


def test_self_view_is_rebuilt_each_update():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m = make(ct)
    ct.set_body([(5, 4), (5, 5), (5, 6)])
    m.update(ct, 2)
    assert m.idx(5, 7) not in m.self_view
    assert m.idx(5, 4) in m.self_view


def test_friend_and_enemy_land_in_occ_with_team():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7, team=Team.A)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.place([(2, 2), (3, 2)], dragon_id=3, team=Team.A)
    ct.place([(8, 8), (8, 7)], dragon_id=9, team=Team.B)
    m = make(ct, now=4)
    team, is_head, d, did = unpack_occ(m.occ[m.idx(2, 2)])
    assert (team, is_head, did) == (0, 1, 3)
    team, is_head, d, did = unpack_occ(m.occ[m.idx(8, 7)])
    assert (team, is_head, did) == (1, 0, 9)
    assert m.is_friend(m.idx(2, 2), 4, 0) and not m.is_enemy(m.idx(2, 2), 4, 0)
    assert m.is_enemy(m.idx(8, 7), 4, 0) and not m.is_friend(m.idx(8, 7), 4, 0)


def test_friend_enemy_respect_max_age():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7, team=Team.A)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.place([(2, 2), (3, 2)], dragon_id=3, team=Team.A)
    ct.place([(8, 8), (8, 7)], dragon_id=9, team=Team.B)
    m = make(ct, now=3)
    assert m.is_friend(m.idx(2, 2), now=5, max_age=1) is False
    assert m.is_friend(m.idx(2, 2), now=5, max_age=2) is True
    assert m.is_enemy(m.idx(8, 8), now=5, max_age=1) is False
    assert m.is_enemy(m.idx(8, 8), now=5, max_age=2) is True


def test_is_self_uses_sequence_window():
    m = Map(10, 10)
    m.head_seq, m.my_length = 10, 3
    t = m.idx(1, 1)
    m.self_seq[t] = 8
    assert m.is_self(t) and m.self_index(t) == 2
    m.self_seq[t] = 7
    assert not m.is_self(t)
    m.self_seq[t] = -1
    assert not m.is_self(t)
    m.self_seq[t] = 10
    assert m.is_self(t) and m.self_index(t) == 0


def test_blocked_by_dragon_any_of_the_three():
    ct = FakeCt(10, 10, head=(5, 5), dragon_id=7, team=Team.A)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.place([(2, 2), (3, 2)], dragon_id=3, team=Team.A)
    ct.place([(8, 8), (8, 7)], dragon_id=9, team=Team.B)
    m = make(ct, now=3)
    m.head_seq, m.my_length = 5, 3
    m.self_seq[m.idx(5, 5)] = 5
    assert m.blocked_by_dragon(m.idx(5, 5), 3, 0)      # self
    assert m.blocked_by_dragon(m.idx(2, 2), 3, 0)      # friend
    assert m.blocked_by_dragon(m.idx(8, 8), 3, 0)      # enemy
    assert not m.blocked_by_dragon(m.idx(0, 0), 3, 0)  # empty
    assert not m.blocked_by_dragon(m.idx(2, 2), 9, 0)  # too old
```

- [ ] **Step 2: Run to verify they fail**

Run: `bots/botv1/run_tests.sh -k mapping_self`
Expected: failures with `AttributeError: 'Map' object has no attribute 'my_id'` and similar.

- [ ] **Step 3: Implement**

In `bots/botv1/mapping.py`:

`__slots__` — add after `"last_seen", "pearl", "next_spawn", "occ",`:
```python
        # identity
        "my_id", "my_team",
        # self layer (written by SelfBody only — see selfbody.py)
        "self_seq", "head_seq", "my_length", "self_view",
```

`__init__` — add after the dynamic layer block:
```python
        # --- identity (set by update from the controller) ---
        self.my_id:   int = -1
        self.my_team: int = -1                           # A = 0, B = 1

        # --- self layer (written by SelfBody only) ---
        # self_seq[idx]: head-step sequence number when we last stood on idx, -1 never.
        # A tile is ours iff head_seq - self_seq[idx] < my_length. Nothing is ever cleared:
        # tiles the tail left (or a split gave away) simply fall out of the window.
        self.self_seq:  list[int] = [-1] * n
        self.head_seq:  int = 0
        self.my_length: int = 0
        # own-id parts seen this turn: idx -> facing int (head: heading; body: towards head)
        self.self_view: dict[int, int] = {}
```

`update` — after `tiles = ct.get_tiles()` add:
```python
        my_id = self.my_id = ct.get_id()
        self.my_team = team_map[ct.get_team()]
        self_view = self.self_view = {}
```
and replace the dragon block in the loop with:
```python
            dragon = tile.get_dragon()
            if dragon is None:
                occ_arr[idx] = 0
            elif dragon.get_id() == my_id:
                # our own segments live in the self layer, never in occ
                occ_arr[idx] = 0
                self_view[idx] = dir_map[dragon.get_dir()]
            else:
                occ_arr[idx] = pack_occ(
                    team_map[dragon.get_team()],
                    1 if dragon.is_head() else 0,
                    dir_map[dragon.get_dir()],
                    dragon.get_id(),
                )
```

Read helpers — add after `probable_pearl`:
```python
    # -------------------------------------------------------------------
    # Dragon occupancy: self (exact) vs. others (observed, aged)
    # -------------------------------------------------------------------

    def is_self(self, idx: int) -> bool:
        """True if one of our own segments is on idx right now."""
        s = self.self_seq[idx]
        return s >= 0 and self.head_seq - s < self.my_length

    def self_index(self, idx: int) -> int:
        """Segment index of our segment on idx (0 = head). Only meaningful if is_self(idx)."""
        return self.head_seq - self.self_seq[idx]

    def is_friend(self, idx: int, now: int, max_age: int) -> bool:
        """A teammate's segment was seen on idx within max_age rounds (0 = this turn)."""
        v = self.occ[idx]
        return v != 0 and ((v >> 1) & 1) == self.my_team and now - self.last_seen[idx] <= max_age

    def is_enemy(self, idx: int, now: int, max_age: int) -> bool:
        """An enemy segment was seen on idx within max_age rounds (0 = this turn)."""
        v = self.occ[idx]
        return v != 0 and ((v >> 1) & 1) != self.my_team and now - self.last_seen[idx] <= max_age

    def blocked_by_dragon(self, idx: int, now: int, max_age: int) -> bool:
        """Any dragon segment: ours (exact) or another's seen within max_age."""
        if self.is_self(idx):
            return True
        v = self.occ[idx]
        return v != 0 and now - self.last_seen[idx] <= max_age
```

Also update the module docstring's list of arrays (top of file) to mention `self_seq` and that `occ` holds other dragons only.

- [ ] **Step 4: Run**

Run: `bots/botv1/run_tests.sh -k "mapping_self or conftest"`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add bots/botv1/mapping.py bots/botv1/tests/test_mapping_self.py
git commit -m "botv1: Map self layer (self_seq/head_seq/my_length/self_view), occ holds other dragons only, friend/enemy/self read helpers"
```

---

### Task 5: `SelfBody` — fresh start, plain moves, self layer

**Files:**
- Create: `bots/botv1/selfbody.py`
- Create: `bots/botv1/tests/test_selfbody.py`

**Interfaces:**
- Consumes: `actions.take()`, `config.DEBUG`, `Map.nbr/pearl/idx/last_seen/self_view/self_seq/head_seq/my_length`.
- Produces: `SelfBody()` with `update(ct, m)`, `predict(ct, m)`, `head() -> int`, `tail() -> int`, `known() -> int`; public `tiles` (tail first, head last), `length`, `head_seq`, `predicted`, `predicted_seq`, `last_action`, `eaten`.

- [ ] **Step 1: Write the failing tests**

`bots/botv1/tests/test_selfbody.py` (initial content; Tasks 6–7 append to it):
```python
import actions
import config
from conftest import FakeCt
from helper import Direction as D
from mapping import Map
from selfbody import SelfBody


def setup_function():
    actions.take()


def start(ct, now=1):
    """First turn: map + body from a fresh process."""
    m = Map(ct.w, ct.h)
    body = SelfBody()
    m.update(ct, now)
    body.update(ct, m)
    return m, body


def turn(ct, m, body, now, send, engine):
    """Finish this turn (send an action, predict), let the fake engine apply it,
    then run the next turn's update. `send(ct)` calls into actions; `engine(ct)`
    sets the new body/length on the FakeCt."""
    send(ct)
    body.predict(ct, m)
    engine(ct)
    m.update(ct, now + 1)
    body.update(ct, m)


def idxs(m, xys):
    return [m.idx(*xy) for xy in xys]


# --- fresh start -----------------------------------------------------------

def test_fresh_start_fills_body_from_window():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m, body = start(ct)
    assert body.tiles == idxs(m, [(5, 7), (5, 6), (5, 5)])
    assert body.known() == 3 and body.head() == m.idx(5, 5) and body.tail() == m.idx(5, 7)
    assert all(m.is_self(t) for t in body.tiles)
    assert m.self_index(m.idx(5, 5)) == 0 and m.self_index(m.idx(5, 7)) == 2
    assert not m.is_self(m.idx(5, 4))
    assert min(m.self_seq[t] for t in body.tiles) >= 0


def test_fresh_start_long_body_partly_out_of_view():
    ct = FakeCt(20, 20, head=(10, 10))
    xys = [(10, 10 + i) for i in range(6)]          # tail at (10,15): 5 south, out of view
    ct.set_body(xys)
    m, body = start(ct)
    assert body.length == 6 and len(body.tiles) == 6
    assert body.tiles[-4:] == idxs(m, [(10, 13), (10, 12), (10, 11), (10, 10)])
    assert body.tiles[:2] == [-1, -1]
    assert body.known() == 4


def test_fresh_start_turned_body():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (6, 6), (7, 6)])     # head N, then a bend east
    m, body = start(ct)
    assert body.tiles == idxs(m, [(7, 6), (6, 6), (5, 6), (5, 5)])


# --- plain moves -----------------------------------------------------------

def test_plain_moves_keep_last_length_tiles():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m, body = start(ct)
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH),
         lambda ct: ct.set_body([(5, 4), (5, 5), (5, 6)]))
    assert body.tiles == idxs(m, [(5, 6), (5, 5), (5, 4)])
    turn(ct, m, body, 2, lambda ct: actions.move(ct, D.NORTH),
         lambda ct: ct.set_body([(5, 3), (5, 4), (5, 5)]))
    assert body.tiles == idxs(m, [(5, 5), (5, 4), (5, 3)])
    turn(ct, m, body, 3, lambda ct: actions.move(ct, D.EAST),
         lambda ct: ct.set_body([(6, 3), (5, 3), (5, 4)]))
    assert body.tiles == idxs(m, [(5, 4), (5, 3), (6, 3)])
    assert body.known() == 3 and ct.logs == []
    assert not m.is_self(m.idx(5, 5)) and not m.is_self(m.idx(5, 6))
    assert m.is_self(m.idx(5, 4)) and m.self_index(m.idx(5, 4)) == 2


def test_body_beyond_window():
    """After many moves the tail is far outside the window and still known."""
    ct = FakeCt(30, 30, head=(5, 15))
    xys = [(5, 15), (4, 15), (3, 15)]
    ct.set_body(xys)
    m, body = start(ct)
    # grow to 12 by eating on every step, walking east: body becomes a 12-long line
    body_xys = list(xys)
    now = 1
    for step in range(9):
        nh = (body_xys[0][0] + 1, 15)
        ct.pearls.add(nh)
        m.update(ct, now)                     # pearl now on the map
        def engine(ct, nh=nh):
            body_xys.insert(0, nh)
            ct.pearls.discard(nh)
            ct.set_body(body_xys)
        turn(ct, m, body, now, lambda ct: actions.move(ct, D.EAST), engine)
        now += 1
    assert body.length == 12 and body.known() == 12
    assert ct.logs == []
    tail = body_xys[-1]
    assert abs(tail[0] - ct.head_xy[0]) > 3          # outside the window
    assert m.is_self(m.idx(*tail)) and m.self_index(m.idx(*tail)) == 11


def test_revisit_after_tail_left():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m, body = start(ct)
    body_xys = [(5, 5), (5, 6), (5, 7)]
    now = 1
    for d, nh in [(D.NORTH, (5, 4)), (D.EAST, (6, 4)), (D.SOUTH, (6, 5)), (D.WEST, (5, 5))]:
        def engine(ct, nh=nh):
            body_xys.insert(0, nh); body_xys.pop()
            ct.set_body(body_xys)
        turn(ct, m, body, now, lambda ct, d=d: actions.move(ct, d), engine)
        now += 1
    assert body.tiles == idxs(m, [(6, 4), (6, 5), (5, 5)])
    assert m.is_self(m.idx(5, 5)) and m.self_index(m.idx(5, 5)) == 0
    assert not m.is_self(m.idx(5, 4))
    assert m.self_seq[m.idx(5, 5)] == m.head_seq
```

- [ ] **Step 2: Run to verify they fail**

Run: `bots/botv1/run_tests.sh -k selfbody`
Expected: `ModuleNotFoundError: No module named 'selfbody'`.

- [ ] **Step 3: Implement `selfbody.py`**

`bots/botv1/selfbody.py`:
```python
"""
Exact tracking of our own dragon's body.

The engine only tells us our head tile and length. But every segment sits on
a tile the head passed through, so the body is the `length` most recent head
tiles. Each turn:

    predict(ct, m)  — after the planner has sent its action — replays it on
                      the body with the pearls the planner saw:
                        each step: add the tile at the head;
                                   drop one tail tile unless it had a pearl;
                                   drop one more if not the first step (sprint cost)
                        split k:   drop k tail tiles
    update(ct, m)   — next turn — takes the prediction, lets the engine's
                      length and head win (logging the mismatch under DEBUG),
                      lets the 7x7 window overwrite what it can see, and
                      writes the self layer into the Map.

`tiles` is tail first, head last: a step is append(), a trim is del tiles[:k].
-1 marks a tile we don't know (fresh start; an unknown portal exit).

Self layer: Map.self_seq[idx] is the head-step sequence number when we last
stood on idx. A tile is ours iff head_seq - self_seq[idx] < my_length, so
trimming never clears anything.

Edge cases handled here:
  - first turn of a process (spawn or split child): body built from the window;
  - unknown portal exit or kelp mid-walk: -1 placeholders keep indices right;
  - sprint longer than the body can pay: predict clamps, never raises (engine kills us);
  - engine length differs from prediction: tail restored from the dropped list, or padded/trimmed;
  - engine head differs from prediction: walked tiles marked unknown, head fixed.
"""
from __future__ import annotations

import actions
import config
from helper import Direction

_DIR_INDEX = {Direction.NORTH: 0, Direction.EAST: 1, Direction.SOUTH: 2, Direction.WEST: 3}


class SelfBody:
    __slots__ = ("tiles", "length", "head_seq", "predicted", "predicted_seq",
                 "last_action", "eaten", "_added", "_dropped")

    def __init__(self) -> None:
        self.tiles: list[int] = []          # tail first, head last
        self.length: int = 0
        self.head_seq: int = 0
        self.predicted: list[int] | None = None
        self.predicted_seq: int = 0
        self.last_action = None
        self.eaten: list[int] = []          # tiles predict expected to eat on
        self._added: int = 0                # tiles appended by the last action
        self._dropped: list[int] = []       # tail tiles dropped by the last action, in order

    # --- reads ----------------------------------------------------------

    def head(self) -> int:
        return self.tiles[-1]

    def tail(self) -> int:
        return self.tiles[0]

    def known(self) -> int:
        return sum(1 for t in self.tiles if t >= 0)

    # --- end of turn ----------------------------------------------------

    def predict(self, ct, m) -> None:
        """Apply the action we sent this turn to the body, per the body rules."""
        act = actions.take()
        self.last_action = act
        tiles = list(self.tiles)
        seq = self.head_seq
        eaten: list[int] = []
        dropped: list[int] = []
        added = 0

        def drop(k: int) -> None:
            k = min(k, len(tiles) - 1)          # always keep a head tile
            dropped.extend(tiles[:k])
            del tiles[:k]

        if act is not None:
            kind, arg = act
            if kind == "move":
                nbr, pearl = m.nbr, m.pearl
                head = tiles[-1] if tiles else -1
                for i, d in enumerate(arg):
                    t = nbr[head * 4 + _DIR_INDEX[d]] if head >= 0 else -1
                    if t < 0:
                        t = -1                  # kelp / unknown exit: unknown from here on
                    tiles.append(t)
                    added += 1
                    seq += 1
                    k = 0 if i == 0 else 1      # sprint cost
                    if t >= 0 and pearl[t]:
                        eaten.append(t)
                    else:
                        k += 1                  # tail advances
                    if k:
                        drop(k)
                    head = t
            else:                               # ("split", k)
                drop(arg)

        self.predicted = tiles
        self.predicted_seq = seq
        self.eaten = eaten
        self._added = added
        self._dropped = dropped

    # --- start of turn --------------------------------------------------

    def update(self, ct, m) -> None:
        """Reconcile the prediction with the engine and the window; write the self layer."""
        pos = ct.get_position()
        head = m.idx(pos.x, pos.y)
        length = ct.get_length()
        now = m.last_seen[head]                 # m.update has just run
        debug = config.DEBUG

        # 1. take the prediction, or start fresh (first turn of this process)
        if self.predicted is None:
            tiles = [-1] * (length - 1) + [head]
            seq = length - 1                    # keeps every stamp >= 0 (-1 means never)
            added = 0
            dropped: list[int] = []
        else:
            tiles = self.predicted
            seq = self.predicted_seq
            added = self._added
            dropped = self._dropped
            self.predicted = None

        # 2. the engine's length wins
        if len(tiles) != length:
            if debug:
                ct.output_log("BODY len", now, self.last_action, "predicted", len(tiles),
                              "got", length, "eaten", self.eaten)
            if len(tiles) > length:
                del tiles[: len(tiles) - length]
            else:
                need = length - len(tiles)
                back = dropped[-need:] if need <= len(dropped) else dropped
                tiles[0:0] = [-1] * (need - len(back)) + back

        # 3. the engine's head wins; if the walk was wrong its tiles are unknown
        if tiles[-1] != head:
            if debug:
                ct.output_log("BODY head", now, self.last_action, "predicted", tiles[-1], "got", head)
            for i in range(max(0, len(tiles) - added), len(tiles)):
                tiles[i] = -1
            tiles[-1] = head

        # 4. the window wins: chain own-id parts back from the head
        view, nbr = m.self_view, m.nbr
        t = head
        i = len(tiles) - 1
        while i > 0:
            nxt = -1
            for d in range(4):
                p = nbr[t * 4 + d]
                if p >= 0 and p in view and nbr[p * 4 + view[p]] == t:
                    nxt = p
                    break
            if nxt < 0:
                break
            i -= 1
            if debug and tiles[i] >= 0 and tiles[i] != nxt:
                ct.output_log("BODY window", now, "segment", len(tiles) - 1 - i,
                              "history", tiles[i], "seen", nxt)
            tiles[i] = nxt
            t = nxt

        # 5. write the self layer
        self_seq = m.self_seq
        n = len(tiles)
        for i, t in enumerate(tiles):
            if t >= 0:
                s = seq - (n - 1 - i)
                if self_seq[t] != s:
                    self_seq[t] = s
        m.head_seq = seq
        m.my_length = length
        self.tiles = tiles
        self.length = length
        self.head_seq = seq
```

- [ ] **Step 4: Run**

Run: `bots/botv1/run_tests.sh -k selfbody`
Expected: 6 passed.

- [ ] **Step 5: Commit**

```bash
git add bots/botv1/selfbody.py bots/botv1/tests/test_selfbody.py
git commit -m "botv1: SelfBody — fresh start from the window, plain moves, self layer via sequence numbers"
```

---

### Task 6: `SelfBody` — growth, sprints, splits

**Files:**
- Modify: `bots/botv1/tests/test_selfbody.py` (append)
- Modify: `bots/botv1/selfbody.py` only if a test exposes a bug

**Interfaces:** unchanged.

- [ ] **Step 1: Append the failing-or-passing tests** (they should pass against Task 5's code; if one fails, fix `selfbody.py` and say so in the commit)

```python
# --- growth, sprints, splits ----------------------------------------------

def test_growth_keeps_old_tail():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.pearls.add((5, 4))
    m, body = start(ct)
    def engine(ct):
        ct.pearls.discard((5, 4))
        ct.set_body([(5, 4), (5, 5), (5, 6), (5, 7)])
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert body.tiles == idxs(m, [(5, 7), (5, 6), (5, 5), (5, 4)])
    assert body.eaten == [m.idx(5, 4)]
    assert ct.logs == []


def test_sprint_nne_no_pearls():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7), (5, 8), (5, 9)])
    m, body = start(ct)
    def engine(ct):
        ct.set_body([(6, 3), (5, 3), (5, 4)])
    turn(ct, m, body, 1, lambda ct: actions.moves(ct, [D.NORTH, D.NORTH, D.EAST]), engine)
    assert body.predicted is None and body.length == 3
    assert body.tiles == idxs(m, [(5, 4), (5, 3), (6, 3)])
    assert ct.logs == []
    for xy in [(5, 5), (5, 6), (5, 7), (5, 8), (5, 9)]:
        assert not m.is_self(m.idx(*xy))


def test_sprint_nne_with_one_pearl():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7), (5, 8), (5, 9)])
    ct.pearls.add((5, 3))
    m, body = start(ct)
    def engine(ct):
        ct.pearls.discard((5, 3))
        ct.set_body([(6, 3), (5, 3), (5, 4), (5, 5)])
    turn(ct, m, body, 1, lambda ct: actions.moves(ct, [D.NORTH, D.NORTH, D.EAST]), engine)
    assert body.tiles == idxs(m, [(5, 5), (5, 4), (5, 3), (6, 3)])
    assert ct.logs == []


def test_predict_sprint_step_order_and_drops():
    """Mid-sprint the body is right after every step, not just at the end."""
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7), (5, 8), (5, 9)])
    m, body = start(ct)
    actions.moves(ct, [D.NORTH, D.NORTH, D.EAST])
    body.predict(ct, m)
    assert body.predicted == idxs(m, [(5, 4), (5, 3), (6, 3)])
    assert body.predicted_seq == body.head_seq + 3
    assert body._dropped == idxs(m, [(5, 9), (5, 8), (5, 7), (5, 6), (5, 5)])


def test_unaffordable_sprint_does_not_raise():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6)])
    m, body = start(ct)
    actions.moves(ct, [D.NORTH, D.NORTH, D.NORTH, D.NORTH])
    body.predict(ct, m)                          # engine kills us; we just must not crash
    assert len(body.predicted) >= 1


def test_split_parent_drops_k_without_clearing():
    ct = FakeCt(10, 10, head=(5, 5))
    xys = [(5, 5), (5, 6), (5, 7), (5, 8), (5, 9), (5, 0)]
    ct.set_body(xys)
    m, body = start(ct)
    before = [m.self_seq[m.idx(*xy)] for xy in xys]
    def engine(ct):
        ct.set_body(xys[:4])                          # parent keeps the front 4, doesn't move
        # the child appears where our tail was, with a new id, facing away from us
        ct.place([(5, 0), (5, 9)], dragon_id=1, team=ct.team)
    turn(ct, m, body, 1, lambda ct: actions.split(ct, 2), engine)
    assert body.tiles == idxs(m, xys[:4][::-1])
    assert ct.logs == []
    for xy in xys[4:]:
        assert not m.is_self(m.idx(*xy))
    after = [m.self_seq[m.idx(*xy)] for xy in xys]
    assert after == before                            # nothing rewritten, nothing cleared
    assert m.is_friend(m.idx(5, 0), 2, 0)             # the child shows up in occ


def test_split_child_fresh_start_reversed():
    """The child's body is the parent's old rear, reversed. Parent: (5,5)..(5,0)
    head north; child of 3 gets head (5,0), then (5,9), (5,8), facing back
    towards the parent's remaining tail at (5,7)."""
    ct = FakeCt(10, 10, head=(5, 0), dragon_id=1)
    ct.set_body([(5, 0), (5, 9), (5, 8)])            # facings derived: body faces the head
    ct.place([(5, 5), (5, 6), (5, 7)], dragon_id=0, team=ct.team)
    m, body = start(ct)
    assert body.tiles == idxs(m, [(5, 8), (5, 9), (5, 0)])
    assert body.known() == 3
    assert m.is_friend(m.idx(5, 7), 1, 0) and not m.is_self(m.idx(5, 7))
```

- [ ] **Step 2: Run**

Run: `bots/botv1/run_tests.sh -k selfbody`
Expected: all pass (13 in the file).

- [ ] **Step 3: Commit**

```bash
git add bots/botv1/tests/test_selfbody.py bots/botv1/selfbody.py
git commit -m "botv1: SelfBody tests for growth, sprints (order, cost, pearls), splits (parent and child)"
```

---

### Task 7: `SelfBody` — checks and logs, portals, wrap

**Files:**
- Modify: `bots/botv1/tests/test_selfbody.py` (append)
- Modify: `bots/botv1/selfbody.py` only if a test exposes a bug

- [ ] **Step 1: Append the tests**

```python
# --- checks, logs, portals, wrap ------------------------------------------

def test_length_mismatch_invisible_pearl(monkeypatch):
    """Engine says one longer than predicted: the dropped tail tile comes back."""
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m, body = start(ct)
    def engine(ct):
        ct.set_body([(5, 4), (5, 5), (5, 6), (5, 7)])   # a pearl spawned on (5,4) this round
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert body.tiles == idxs(m, [(5, 7), (5, 6), (5, 5), (5, 4)])
    assert body.known() == 4
    assert len(ct.logs) == 1 and ct.logs[0].startswith("BODY len 2")
    assert "predicted 3 got 4" in ct.logs[0]


def test_length_mismatch_stale_pearl(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.pearls.add((5, 4))                              # map believes a pearl is there
    m, body = start(ct)
    def engine(ct):
        ct.pearls.discard((5, 4))
        ct.set_body([(5, 4), (5, 5), (5, 6)])          # it wasn't
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert body.tiles == idxs(m, [(5, 6), (5, 5), (5, 4)])
    assert not m.is_self(m.idx(5, 7))
    assert len(ct.logs) == 1 and "eaten [" in ct.logs[0]


def test_no_logs_when_debug_off(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", False)
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    m, body = start(ct)
    def engine(ct):
        ct.set_body([(5, 4), (5, 5), (5, 6), (5, 7)])
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert ct.logs == []
    assert body.length == 4 and body.known() == 4     # still corrected


def test_window_overrides_history(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(20, 20, head=(10, 10))
    xys = [(10, 10 + i) for i in range(6)]
    ct.set_body(xys)
    m, body = start(ct)
    # corrupt history: claim segment 1 is somewhere else, and make the far tail "known"
    body.predicted = list(body.tiles)
    body.predicted[-2] = m.idx(3, 3)
    body.predicted[0] = m.idx(10, 15)                  # true tail, out of view
    body.predicted_seq = body.head_seq
    body._added = 0
    body._dropped = []
    m.update(ct, 2)
    body.update(ct, m)
    assert body.tiles[-2] == m.idx(10, 11)             # window won
    assert body.tiles[0] == m.idx(10, 15)              # history beyond view survived
    assert any(l.startswith("BODY window") for l in ct.logs)


def test_wrap_around():
    ct = FakeCt(10, 10, head=(0, 0))
    ct.set_body([(0, 0), (0, 1), (0, 2)])
    m, body = start(ct)
    def engine(ct):
        ct.set_body([(0, 9), (0, 0), (0, 1)])
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert body.tiles == idxs(m, [(0, 1), (0, 0), (0, 9)])
    assert ct.logs == []


def _linked_portal(ct):
    """Portal 3: north edge of (4,5) <-> north edge of (7,3). Both in view of (4,5).
    Going north through (4,5)'s edge emerges north of (7,3), i.e. at (7,2)."""
    ct.portals[(4, 5, 0)] = 3
    ct.portals[(7, 3, 0)] = 3


def test_linked_portal_single_step():
    ct = FakeCt(10, 10, head=(4, 5), heading=D.WEST)
    ct.set_body([(4, 5), (5, 5), (6, 5)], heading=D.WEST)
    _linked_portal(ct)
    m, body = start(ct)
    assert m.nbr[m.idx(4, 5) * 4 + 0] == m.idx(7, 2)
    def engine(ct):
        ct.set_body([(7, 2), (4, 5), (5, 5)], heading=D.NORTH, facings={(4, 5): D.NORTH})
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert body.tiles == idxs(m, [(5, 5), (4, 5), (7, 2)])
    assert ct.logs == []


def test_linked_portal_mid_sprint():
    ct = FakeCt(10, 10, head=(4, 5), heading=D.WEST)
    ct.set_body([(4, 5), (5, 5), (6, 5), (7, 5)], heading=D.WEST)
    _linked_portal(ct)
    m, body = start(ct)
    def engine(ct):
        ct.set_body([(8, 2), (7, 2), (4, 5)], heading=D.EAST, facings={(4, 5): D.NORTH})
    turn(ct, m, body, 1, lambda ct: actions.moves(ct, [D.NORTH, D.EAST]), engine)
    assert body.tiles == idxs(m, [(4, 5), (7, 2), (8, 2)])
    assert ct.logs == []


def test_unknown_portal_mid_sprint(monkeypatch):
    """Portal exit far away and unseen; the sprint carries on 3 steps past it.
    Placeholders keep the indices right, the head check fixes the head, the
    window fills in the two body tiles behind it."""
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(30, 30, head=(4, 5), heading=D.WEST)
    ct.set_body([(4, 5) ] + [(5 + i, 5) for i in range(5)], heading=D.WEST)   # length 6
    ct.portals[(4, 5, 0)] = 3
    ct.portals[(20, 20, 0)] = 3                       # partner: north edge of (20,20)
    m, body = start(ct)
    assert m.nbr[m.idx(4, 5) * 4 + 0] == -2
    actions.moves(ct, [D.NORTH, D.EAST, D.EAST, D.EAST])
    body.predict(ct, m)
    assert body.predicted == [-1, -1, -1]             # 6 + 4 - (1+2+2+2) = 3, all unknown
    # engine: emerge at (20,19), then E,E,E -> head (23,19); length 3
    ct.set_body([(23, 19), (22, 19), (21, 19)], heading=D.EAST)
    m.update(ct, 2)
    body.update(ct, m)
    assert body.tiles == idxs(m, [(21, 19), (22, 19), (23, 19)])
    assert body.known() == 3
    assert [l.split()[1] for l in ct.logs] == ["head"]   # only the head check fired


def test_split_child_partly_out_of_view_then_moves():
    """A child of 5 whose far segments are out of view learns them as it moves."""
    ct = FakeCt(20, 20, head=(10, 10), dragon_id=1)
    xys = [(10, 10 + i) for i in range(5)]           # (10,14) is 4 away: unseen
    ct.set_body(xys)
    m, body = start(ct)
    assert body.known() == 4 and body.tiles[0] == -1
    def engine(ct):
        ct.set_body([(10, 9)] + xys[:4])
    turn(ct, m, body, 1, lambda ct: actions.move(ct, D.NORTH), engine)
    assert body.known() == 5 and ct.logs == []
```

- [ ] **Step 2: Run**

Run: `bots/botv1/run_tests.sh`
Expected: everything passes except `test_no_raw_sends` (still failing on `main.py` until Task 8). If a SelfBody test fails, debug `selfbody.py` against the spec — the tests encode the spec's rules, so fix the code, not the assertion, unless the assertion contradicts the spec.

- [ ] **Step 3: Commit**

```bash
git add bots/botv1/tests/test_selfbody.py bots/botv1/selfbody.py
git commit -m "botv1: SelfBody tests for engine mismatches (len/head/window logs), wrap, linked and unknown portals"
```

---

### Task 8: Wire `main.py`, sync the spec, smoke-run the bot

**Files:**
- Modify: `bots/botv1/main.py`
- Modify: `bots/botv1/docs/specs/2026-09-25-self-body-design.md` (three small syncs)

- [ ] **Step 1: Rewrite `main.py`**

```python
import actions
import helper as unswbc
from helper import Direction
from mapping import Map
from selfbody import SelfBody

ct: unswbc.Controller
game: unswbc.Game
m: Map
body: SelfBody


def execute_turn() -> None:
    """Keep going the way the head already faces."""
    actions.move(ct, ct.get_dir())


def main() -> None:
    global ct, game, m, body
    ct, game = unswbc.init()
    m = Map(*game.get_map_size())
    body = SelfBody()

    while unswbc.update(ct, game):
        m.update(ct, game.get_round_num())   # vision -> map (pearls, edges, other dragons)
        body.update(ct, m)                   # last turn's prediction, checked -> self layer
        execute_turn()                       # planner: reads m + body, sends via actions
        body.predict(ct, m)                  # must run before end_turn: needs this turn's pearls
        unswbc.end_turn()


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Run the whole suite**

Run: `bots/botv1/run_tests.sh`
Expected: all pass, including `test_no_raw_sends`.

- [ ] **Step 3: Sync the spec with three implementation details**

In `bots/botv1/docs/specs/2026-09-25-self-body-design.md`:
- In "New arrays and fields", add a row: `` `self_view` | dict | own-id parts in view this turn, `idx -> facing` | `{}` | `Map.update` `` — and in step 4 of `update` say the chain reads `m.self_view` (so `SelfBody` never re-reads the window).
- In `update` step 1, change `head_seq = 0` to `head_seq = length - 1` with the note "so every stamp is ≥ 0; −1 means never".
- In `update` step 2, change "or pad the tail end with `-1`" to "or put back the most recently dropped tiles (`predict` keeps them), padding with `-1` only if there aren't enough".

- [ ] **Step 4: Smoke-run locally with the flag on**

```bash
touch bots/botv1/debug.flag
cd /data/College/Competitions/unsw_battlecode && unswbc run --help | head -5
```
Then play one game of botv1 against itself the way `arena/tournament.py` does (read its `_play_match` for the exact `unswbc run` invocation and the map path; `maps/arena.map` is fine). Expected: the game runs to completion with no Python traceback in the engine output, and no `BODY` log lines at all (a straight-line bot with no pearls-on-path predictions can still eat: `BODY len` lines mean a pearl spawned on the tile the round we stepped on it — a few are acceptable and informative, a stream of them is a bug). Paste the count of `BODY` lines into the commit message. Remove the flag afterwards: `rm bots/botv1/debug.flag`.

- [ ] **Step 5: Commit**

```bash
git add bots/botv1/main.py bots/botv1/docs/specs/2026-09-25-self-body-design.md
git commit -m "botv1: wire SelfBody + actions into main; spec synced (self_view, seq start, tail restore); smoke run: N BODY lines"
```

---

## Self-review notes

- Spec coverage: helper untouched ✓ (Task 2 wrapper); config/marker ✓ (3); `occ`/identity/helpers ✓ (4); predict/update steps 1–5 ✓ (5–7); fresh start / child ✓ (5, 6); sprints ✓ (6, 7); splits ✓ (6); edge-case table ✓ (6, 7); tests 1–12 of the spec map onto Tasks 2–7; main loop ✓ (8).
- Deviations from the spec, all synced in Task 8: `self_view` on `Map`; `head_seq` starts at `length − 1`; mismatch padding restores dropped tiles.
- Type consistency: `actions.take()` returns `("move", list[Direction])` / `("split", int)` / `None` everywhere; `tiles` is tail-first in code and tests (`idxs(m, [...])` lists are written tail-first); `self_index` = `head_seq − self_seq`.
