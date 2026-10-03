# Portal Probe Implementation Plan

> "approved write the implementation plan and implement" (user, 2026-10-03, verbatim)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** botv8 normal dragons send a sonar probe through every portal edge next to their head, read the echo and any heard probe next turn, and refuse, avoid or yield the portal step per the spec, so fewer of our dragons die crossing portals.

**Architecture:** One new module `portalprobe.py` holds a per-process `probe` object with `read` (turn start), `send` (after the move) and the per-turn `wall_dirs` / `avoid_dirs` / `peers`. Existing modules consult it through tiny hooks: `movement.why_not` (walls), `safety.portal_check(d)` (avoid), `movement.sprint` (intent: `probe.next_dir`), `normal_turn` step P (yield), `intel.board.update` (collect probe packets), `communication` (packet type 7).

**Tech Stack:** Python 3.13, pytest, the unswbc engine (`unswbc run`).

**Spec:** `bots/ourbot/botv8/docs/specs/2026-10-03-portal-probe.md` (read it first; this plan argues from it).

## Global Constraints

- Work only in the worktree `/data/College/Competitions/unsw_battlecode-portal`, branch `feat/botv8-portal-probe`. Change only files under `bots/ourbot/botv8/`. botv7 is frozen.
- Run tests with `bots/ourbot/botv8/run_tests.sh` (from the worktree root; it sets the env). Never run plain `python`/`pytest`.
- Every action goes through `actions.py` (`tests/test_no_raw_sends.py`).
- Do not change any comment that starts with "Human: " or "In human words:".
- Match the surrounding code: module docstrings with spec references, behaviour + edge cases in docstrings, comments explaining why.
- `hyperparameters.PORTAL_PROBE = False` must leave behaviour and sonar output exactly as on main.
- Atomic commits, one per task, message style `botv8 portal probe: <what> (spec §N)`, ending with:
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`
- RAM: at most 3 games at once; tests are light.

## Review Focus

1. **Packet that hit our body, not our head** (a probe from an unrelated portal): must match no edge and change nothing (Task 3 test `test_read_drops_packet_not_from_an_exit`).
2. **Head mis-predicted** (`sent_from` differs from this turn's head): echoes must be ignored, no avoid set (Task 3 test `test_read_ignores_echoes_after_a_moved_head`).
3. **Switch off**: with `PORTAL_PROBE = False` no probe is sent, `intel.board.send` runs, no wall/avoid ever set (Task 3 + Task 4 tests named `*_switch_off*`).
4. **Split while a peer is heard**: step P must never split (it moves or suicides) (Task 6 test `test_step_p_never_splits`).
5. **Type 7 words must not reach the pearl-claim branch of `intel.board.update`** (claims use `typ >= TYPE_PEARL_CLAIM`) (Task 2 test `test_probe_word_is_not_a_claim`).

---

### Task 1: `PORTAL_PROBE` packet (`communication.py`)

**Files:**
- Modify: `bots/ourbot/botv8/communication.py` (module docstring type table; constants; new `encode_probe`; `decode`)
- Test: `bots/ourbot/botv8/tests/test_communication.py` (append)

**Interfaces:**
- Produces: `communication.TYPE_PORTAL_PROBE = 7`; `encode_probe(x: int, y: int, length: int, stuck: int, intent: int) -> int`; `decode(word)` returns `(7, x, y, length, stuck, intent)` for it.

- [ ] **Step 1: Write the failing tests** (append to `tests/test_communication.py`)

```python
def test_probe_round_trip():
    w = communication.encode_probe(12, 40, 5, 1, 0)
    assert communication.decode(w) == (communication.TYPE_PORTAL_PROBE, 12, 40, 5, 1, 0)
    w = communication.encode_probe(0, 63, 2, 0, 1)
    assert communication.decode(w) == (communication.TYPE_PORTAL_PROBE, 0, 63, 2, 0, 1)


def test_probe_length_capped():
    w = communication.encode_probe(1, 1, 5000, 0, 0)
    assert communication.decode(w)[3] == communication.MAX_LENGTH


def test_probe_bad_check_rejected():
    w = communication.encode_probe(3, 4, 6, 1, 1)
    assert communication.decode(w ^ (1 << 40)) is None


def test_probe_type_is_seven_and_others_unchanged():
    assert communication.TYPE_PORTAL_PROBE == 7
    assert communication.decode(communication.encode_queen(3, 4, 1)) == (communication.TYPE_QUEEN_POS, 3, 4, 1)
    assert communication.decode(communication.encode_claim(5, 6)) == (communication.TYPE_PEARL_CLAIM, 5, 6)
```

- [ ] **Step 2: Run, expect FAIL** — `bots/ourbot/botv8/run_tests.sh -k probe` → AttributeError `encode_probe`.

- [ ] **Step 3: Implement**

In the docstring: type list becomes `... TYPE_PEARL_CLAIM (5), TYPE_QUEEN_CLAIM (6) or TYPE_PORTAL_PROBE (7); 0 is never sent (the all-zero word would pass the check)` (drop "7 is unused"); add the row

```
    type 7 PORTAL_PROBE x 6, y 6, length 10, stuck 1,    "my head is on (x, y), I am this long,
                        intent 1                          every non-portal step from here is blocked,
                                                          my plan's next step crosses this portal"
                                                          (docs/specs/2026-10-03-portal-probe.md §3)
```
and in the edge cases: "the type is 1..7"; note a false PORTAL_PROBE makes at most one portal edge a wall for one turn.

Code:

```python
TYPE_PORTAL_PROBE = 7


def encode_probe(x: int, y: int, length: int, stuck: int, intent: int) -> int:
    """PORTAL_PROBE: our head is on (x, y) after this turn's move, we are `length` long
    (capped at MAX_LENGTH), stuck 1 = every non-portal step from there is blocked, intent 1 =
    our plan's next step crosses the portal this probe goes through
    (spec docs/specs/2026-10-03-portal-probe.md §3)."""
    return _seal(TYPE_PORTAL_PROBE, ((x, 6), (y, 6), (min(length, MAX_LENGTH), 10), (stuck & 1, 1), (intent & 1, 1)))
```

In `decode`, before the final `return None`, and extend its docstring with `(TYPE_PORTAL_PROBE, x, y, length, stuck, intent)`:

```python
    if typ == TYPE_PORTAL_PROBE:
        return (typ, (word >> 55) & 0x3F, (word >> 49) & 0x3F, (word >> 39) & 0x3FF,
                (word >> 38) & 1, (word >> 37) & 1)
```

- [ ] **Step 4: Run, expect PASS** — `bots/ourbot/botv8/run_tests.sh -k "probe or communication"`.
- [ ] **Step 5: Commit** — `git add bots/ourbot/botv8/communication.py bots/ourbot/botv8/tests/test_communication.py && git commit -m "botv8 portal probe: PORTAL_PROBE packet, type 7 (spec §3)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"`

---

### Task 2: `intel.board` collects probe packets

**Files:**
- Modify: `bots/ourbot/botv8/intel.py` (`Intel.reset`, `Intel.update`, module docstring)
- Test: `bots/ourbot/botv8/tests/test_intel.py` (append)

**Interfaces:**
- Consumes: Task 1 `TYPE_PORTAL_PROBE`, `decode`.
- Produces: `intel.board.probes: list[tuple[int, int, int, int, int]]` — `(x, y, length, stuck, intent)` for every PORTAL_PROBE word heard this turn; emptied at the start of every `update`; always empty in the queen's process and when `hyperparameters.PORTAL_PROBE` is False.

- [ ] **Step 1: Write the failing tests.** Read the top of `tests/test_intel.py` to reuse its board/FakeCt setup (it already calls `intel.board.update(ct, m, now, pol)`). Append:

```python
def test_probe_words_are_collected(monkeypatch):
    monkeypatch.setattr(hyperparameters, "PORTAL_PROBE", True)
    m, ct = <the file's normal-dragon setup>          # a normal dragon (id >= 2)
    ct.sonar_in = [communication.encode_probe(3, 4, 5, 1, 0)]
    intel.board.update(ct, m, NOW, NORMAL)
    assert intel.board.probes == [(3, 4, 5, 1, 0)]
    ct.sonar_in = []
    intel.board.update(ct, m, NOW + 1, NORMAL)
    assert intel.board.probes == []                    # emptied every turn


def test_probe_word_is_not_a_claim(monkeypatch):
    monkeypatch.setattr(hyperparameters, "PORTAL_PROBE", True)
    m, ct = <same setup>
    ct.sonar_in = [communication.encode_probe(3, 4, 5, 1, 0)]
    intel.board.update(ct, m, NOW, NORMAL)
    assert intel.claimed == {}
    assert intel.board.queen is None


def test_queen_and_switch_off_ignore_probes(monkeypatch):
    m, ct = <queen setup: id 0 or 1, pol QUEEN>
    ct.sonar_in = [communication.encode_probe(3, 4, 5, 1, 0)]
    intel.board.update(ct, m, NOW, QUEEN)
    assert intel.board.probes == []
    monkeypatch.setattr(hyperparameters, "PORTAL_PROBE", False)
    m, ct = <normal setup>
    ct.sonar_in = [communication.encode_probe(3, 4, 5, 1, 0)]
    intel.board.update(ct, m, NOW, NORMAL)
    assert intel.board.probes == []
```
(Replace `<...>` with the exact setup the existing tests in `test_intel.py` use; `hyperparameters.PORTAL_PROBE` is added in this task's Step 3, defaulting True.)

- [ ] **Step 2: Run, expect FAIL** (`probes` attribute missing / AttributeError `PORTAL_PROBE`).

- [ ] **Step 3: Implement.**
  - `hyperparameters.py`, after the pearl-claims block:
    ```python
    # Portal probe (portalprobe.py; spec docs/specs/2026-10-03-portal-probe.md, issues #30, #24)
    PORTAL_PROBE = True        # probe through portal edges next to our head and act on it; False = off (A/B, kill switch)
    PORTAL_SMALL_LENGTH = 3    # level 1: this length or shorter crosses anyway; a heard peer this short with intent "will cross"
    ```
  - `Intel.reset`: add `self.probes = []`.
  - `Intel.update`: at the start, next to `msgs = self.merge_msgs = []`, add `probes = self.probes = []` and `probe_on = hyperparameters.PORTAL_PROBE and not is_queen` (after `is_queen` is known). In the word loop, **before** the `if typ >= communication.TYPE_PEARL_CLAIM:` branch:
    ```python
            if typ == communication.TYPE_PORTAL_PROBE:     # portalprobe.read uses it; never a claim (typ >= 5 below)
                if probe_on:
                    probes.append(msg[1:])
                continue
    ```
    If `update` has an early return before the loop, `self.probes` must still be emptied first.
  - Docstring: one paragraph "Portal probes (spec docs/specs/2026-10-03-portal-probe.md §3-4): PORTAL_PROBE words go to `probes` for portalprobe.read; the queen drops them."

- [ ] **Step 4: Run, expect PASS** — `run_tests.sh tests/test_intel.py`, then the whole suite `run_tests.sh`.
- [ ] **Step 5: Commit** — `botv8 portal probe: intel collects PORTAL_PROBE words, PORTAL_PROBE switch (spec §4)`.

---

### Task 3: `portalprobe.py` — read, send, own-body trace

**Files:**
- Create: `bots/ourbot/botv8/portalprobe.py`
- Modify: `bots/ourbot/botv8/tests/conftest.py` (FakeCt echoes; autouse reset of `portalprobe.probe`)
- Test: `bots/ourbot/botv8/tests/test_portalprobe.py`

**Interfaces:**
- Consumes: `intel.board.probes`, `intel.board.queen_xy(now)`, `communication.encode_probe`, `hyperparameters.PORTAL_PROBE`, `hyperparameters.PORTAL_SMALL_LENGTH`, `body.predicted` (tail first, head last, `-1` = unknown tile), `m.nbr`, `m.edge` (3 = portal), `m.occ`, `m.last_seen`, `m.reserved`, `m.idx`, `m.xy`, `m.w`, `m.h`.
- Produces: `portalprobe.probe` with attributes `wall_dirs: set[int]`, `avoid_dirs: set[int]`, `peers: list[tuple[int, int, int, int]]` (`(d, length, stuck, intent)`), `next_dir: int`, `log: list[tuple]`; methods `reset()`, `read(ct, m, now, pol) -> None`, `send(ct, m, body, now, pol) -> bool`.

- [ ] **Step 1: conftest support.** In `FakeCt.__init__` add `self.echoes = SonarEchoes()` (import `SonarEchoes` from `helper`) and the method:
```python
    def get_sonar_echoes(self):
        return self.echoes
```
Add an autouse fixture:
```python
@pytest.fixture(autouse=True)
def fresh_portal_probe():
    """Every test starts with no probe sent or heard (portalprobe.probe)."""
    import portalprobe
    portalprobe.probe.reset()
    yield
    portalprobe.probe.reset()
```

- [ ] **Step 2: Write the failing tests** (`tests/test_portalprobe.py`). Board: `trapboard.see_all(blank(16, 16, now=NOW))`, `m.my_team = 0`; our head H = (5, 5); a linked portal on H's north edge (`m.set_edge(H, N, 3, 9)` and `m.set_edge(m.idx(10, 10), S, 3, 9)`; the exit tile is `m.nbr[H*4+N]`, assert `>= 0`). A FakeCt `FakeCt(16, 16, head=(5, 5), length=L, dragon_id=5)`. A minimal body object: `class Body: predicted = [...]` (tail first, head last).

```python
NOW = 7
N, E, S, W = 0, 1, 2, 3

def board():
    m = see_all(blank(16, 16, now=NOW)); m.my_team = 0
    h = m.idx(5, 5)
    m.set_edge(h, N, 3, 9); m.set_edge(m.idx(10, 10), S, 3, 9)
    assert m.nbr[h * 4 + N] >= 0
    return m, h, m.nbr[h * 4 + N]

class Body:
    def __init__(self, tiles): self.predicted = tiles

# --- send
def test_send_without_portal_is_false_and_silent():
    m = see_all(blank(16, 16, now=NOW)); h = m.idx(5, 5)
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    assert portalprobe.probe.send(ct, m, Body([m.idx(5, 7), m.idx(5, 6), h]), NOW, NORMAL) is False
    assert ct.sent == []

def test_send_probes_portal_edge_only():
    m, h, ex = board()
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    assert portalprobe.probe.send(ct, m, Body([m.idx(5, 7), m.idx(5, 6), h]), NOW, NORMAL) is True
    assert len(ct.sent) == 1 and ct.sent[0].startswith("SONAR N ")
    word = int(ct.sent[0].split()[2])
    assert communication.decode(word) == (communication.TYPE_PORTAL_PROBE, 5, 5, 3, 0, 0)

def test_send_skips_the_edge_behind_the_head():
    m, h, ex = board()
    ct = FakeCt(16, 16, head=(5, 5), length=2, dragon_id=5)
    assert portalprobe.probe.send(ct, m, Body([ex, h]), NOW, NORMAL) is False   # neck across the portal

def test_send_sets_intent_on_next_dir_only():
    m, h, ex = board()
    m.set_edge(h, E, 3, 11); m.set_edge(m.idx(12, 2), W, 3, 11)
    portalprobe.probe.next_dir = N
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    portalprobe.probe.send(ct, m, Body([m.idx(5, 7), m.idx(5, 6), h]), NOW, NORMAL)
    got = {s.split()[1]: communication.decode(int(s.split()[2])) for s in ct.sent}
    assert got["N"][5] == 1 and got["E"][5] == 0

def test_send_stuck_bit():
    m, h, ex = board()
    for d in (E, W):
        m.set_edge(h, d, 2, -1)                       # kelp; S is the neck
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    portalprobe.probe.send(ct, m, Body([m.idx(5, 7), m.idx(5, 6), h]), NOW, NORMAL)
    assert communication.decode(int(ct.sent[0].split()[2]))[4] == 1

def test_send_queen_and_switch_off(monkeypatch):
    m, h, ex = board()
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=0)
    assert portalprobe.probe.send(ct, m, Body([m.idx(5, 7), m.idx(5, 6), h]), NOW, QUEEN) is False
    monkeypatch.setattr(hyperparameters, "PORTAL_PROBE", False)
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    assert portalprobe.probe.send(ct, m, Body([m.idx(5, 7), m.idx(5, 6), h]), NOW, NORMAL) is False
    assert ct.sent == []

# --- read
def _probed(m, h, length=5):
    ct = FakeCt(16, 16, head=(5, 5), length=length, dragon_id=5)
    portalprobe.probe.send(ct, m, Body([m.idx(5, 7), m.idx(5, 6), h]), NOW, NORMAL)
    return ct

def test_read_level0_kelp_echo():
    m, h, ex = board(); ct = _probed(m, h)
    ct.echoes = SonarEchoes(kelp=1)
    portalprobe.probe.read(ct, m, NOW + 1, NORMAL)
    assert portalprobe.probe.wall_dirs == set() and portalprobe.probe.avoid_dirs == set()

@pytest.mark.parametrize("kind", ["ally", "ally_head", "enemy", "enemy_head"])
def test_read_level1_dragon_echo_long_avoids(kind):
    m, h, ex = board(); ct = _probed(m, h, length=5)
    ct.echoes = SonarEchoes(**{kind: 1})
    portalprobe.probe.read(ct, m, NOW + 1, NORMAL)
    assert portalprobe.probe.avoid_dirs == {N} and portalprobe.probe.wall_dirs == set()

def test_read_level1_short_crosses():
    m, h, ex = board(); ct = _probed(m, h, length=3)
    ct.echoes = SonarEchoes(ally_head=1)
    portalprobe.probe.read(ct, m, NOW + 1, NORMAL)
    assert portalprobe.probe.avoid_dirs == set()

def test_read_ignores_echoes_after_a_moved_head():
    m, h, ex = board(); ct = _probed(m, h, length=5)
    ct.head_xy = (6, 5); ct.echoes = SonarEchoes(ally_head=1)
    portalprobe.probe.read(ct, m, NOW + 1, NORMAL)
    assert portalprobe.probe.avoid_dirs == set()

def test_read_level2_peer_is_wall_and_reserved():
    m, h, ex = board()
    ct = FakeCt(16, 16, head=(5, 5), length=5, dragon_id=5)
    intel.board.probes = [(*m.xy(ex), 3, 0, 1)]
    portalprobe.probe.read(ct, m, NOW, NORMAL)
    assert portalprobe.probe.wall_dirs == {N}
    assert portalprobe.probe.peers == [(N, 3, 0, 1)]
    assert ex in m.reserved

def test_read_drops_packet_not_from_an_exit():
    m, h, ex = board()
    ct = FakeCt(16, 16, head=(5, 5), length=5, dragon_id=5)
    intel.board.probes = [(1, 1, 3, 0, 1)]
    portalprobe.probe.read(ct, m, NOW, NORMAL)
    assert portalprobe.probe.wall_dirs == set() and portalprobe.probe.peers == []

def test_read_unknown_exit_match_is_wall_only():
    m = see_all(blank(16, 16, now=NOW)); m.my_team = 0; h = m.idx(5, 5)
    m.set_edge(h, N, 3, 9)                            # exit unknown
    ct = FakeCt(16, 16, head=(5, 5), length=5, dragon_id=5)
    intel.board.probes = [(1, 1, 3, 0, 1)]
    portalprobe.probe.read(ct, m, NOW, NORMAL)
    assert portalprobe.probe.wall_dirs == {N} and portalprobe.probe.peers == []

def test_read_queen_on_exit_is_wall():
    m, h, ex = board()
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    intel.board.probes = []
    intel.board.queen = (*m.xy(ex), NOW)                # stored (x, y, round) as intel keeps it
    portalprobe.probe.sent = (N,); portalprobe.probe.sent_from = h
    portalprobe.probe.read(ct, m, NOW, NORMAL)
    assert portalprobe.probe.wall_dirs == {N}

def test_read_own_body_echo_subtracted():
    # a 5x1 corridor ring through the portal: our own body sits on the ray past the exit
    ...  # build: body tiles on the exit tile's column north of it, seen this round, no dragons in occ;
         # after send, probe.self_expected == 1; with echoes ally=1 read sets no avoid

def test_read_resets_next_dir_and_returns_early():
    m, h, ex = board()
    portalprobe.probe.next_dir = 2
    ct = FakeCt(16, 16, head=(5, 5), length=5, dragon_id=5)
    portalprobe.probe.read(ct, m, NOW, NORMAL)
    assert portalprobe.probe.next_dir == -1 and portalprobe.probe.wall_dirs == set()

def test_read_switch_off(monkeypatch):
    monkeypatch.setattr(hyperparameters, "PORTAL_PROBE", False)
    m, h, ex = board()
    ct = FakeCt(16, 16, head=(5, 5), length=5, dragon_id=5)
    intel.board.probes = [(*m.xy(ex), 3, 0, 1)]
    portalprobe.probe.read(ct, m, NOW, NORMAL)
    assert portalprobe.probe.wall_dirs == set() and ex not in m.reserved
```
For `test_read_own_body_echo_subtracted`, write the full board: the exit of H's north portal is (10, 11) (south edge of (10, 10) → the tile across is (10, 11)? check `ex = m.nbr[h*4+N]` and walk `m.nbr[ex*4+N]` to get the next tile T on the ray); put our predicted body so that T is one of its tiles (e.g. `Body([T, h])` is impossible since body must be contiguous — instead use a length-4 body whose tail tile is T is not required: `self_expected` only needs T in `predicted[:-1]`; the trace doesn't check contiguity). Assert `portalprobe.probe.self_expected == 1` after `send`, then `ct.echoes = SonarEchoes(ally=1)`, `read` → `avoid_dirs == set()`.

- [ ] **Step 3: Run, expect FAIL** (module missing).

- [ ] **Step 4: Implement `portalprobe.py`:**

```python
"""Portal probe: a sonar through every portal edge next to our head, read on the next turn.

Spec docs/specs/2026-10-03-portal-probe.md (issue #30, the fix for #24). User,
2026-10-03: "when we reach to a portal adjacent tile that turn we will send the
sonar if we get back an kelp echo we assume it is safe to go ... if we have echo
from a dragon that is level(1) and if we recieve the other dragons sonar(2) we
have confirmation that there is a bot in front".

One instance per process, `probe`. main.py calls probe.read right after
intel.board.update and probe.send after body.predict; send returns True when it
sent probes, and then intel.board.send does not run (echo counts are totals over
everything we send, so a probe turn sends nothing else).

read builds, for this turn only:
  wall_dirs   directions from our head that are a wall: a peer's probe came from
              that exit (level 2), our queen's known head is on that exit, or an
              unknown-exit edge matched by elimination (wall only, never a peer);
              their known exit tiles are added to m.reserved;
  avoid_dirs  level 1 (our probes echoed off a dragon) when we are longer than
              PORTAL_SMALL_LENGTH: planners skip that first step if they can;
  peers       (d, length, stuck, intent) of each level-2 probe, for step P.

Behaviour and edge cases:
  - nothing near a portal: read returns after one test, send returns False;
  - the queen: never probes, never reads (her sets stay empty);
  - echoes count only if last turn's probes were sent from this turn's head;
  - a probe packet whose (x, y) is no exit of a portal next to our head is
    dropped (its ray hit our body, not our head);
  - the edge behind the head (whose nbr is the predicted neck) is never probed:
    a sonar sent into our own body leaves from the tail;
  - several probed edges share one echo total: any dragon echo makes all of them level 1;
  - our own body on a probe's ray (traced over tiles seen this round) is
    subtracted from the dragon echoes;
  - next_dir is set by movement.sprint (the first planned direction not sent
    this turn) and reset to -1 at the start of every read.
"""
import communication
import config
import hyperparameters
import intel
import policy
from helper import Direction

_DIRS = (Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST)


class Probe:
    __slots__ = ("sent", "sent_from", "self_expected", "wall_dirs", "avoid_dirs", "peers", "next_dir", "log")

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """Forget everything (a new process, and tests)."""
        self.sent = ()           # directions probed last turn
        self.sent_from = -1      # the head they were sent from
        self.self_expected = 0   # how many of them should echo off our own body
        self.wall_dirs = set()
        self.avoid_dirs = set()
        self.peers = []
        self.next_dir = -1
        self.log = []            # DEBUG lines for main.py

    def read(self, ct, m, now: int, pol) -> None:
        """This turn's wall_dirs, avoid_dirs and peers (module docstring). Call after intel.board.update."""
        self.next_dir = -1
        if self.wall_dirs:
            self.wall_dirs = set()
        if self.avoid_dirs:
            self.avoid_dirs = set()
        if self.peers:
            self.peers = []
        sent, heard = self.sent, intel.board.probes
        if not (sent or heard) or not hyperparameters.PORTAL_PROBE or pol is policy.QUEEN:
            self.sent = ()
            return
        self.sent, expected = (), self.self_expected
        self.self_expected = 0
        pos = ct.get_position()
        head = m.idx(pos.x, pos.y)
        base = head * 4
        nbr, edge = m.nbr, m.edge
        portal = [d for d in range(4) if edge[base + d] == 3]
        walls, peers = set(), []
        unknown = [d for d in portal if nbr[base + d] == -2]
        for x, y, length, stuck, intent in heard:
            if x >= m.w or y >= m.h:
                continue
            t = m.idx(x, y)
            d = next((d for d in portal if nbr[base + d] == t), -1)
            if d >= 0:
                walls.add(d)
                peers.append((d, length, stuck, intent))
            elif len(unknown) == 1:
                walls.add(unknown[0])                 # wall only: can't tell it came from that exit
            if config.DEBUG:
                self.log.append(("PORTAL peer", now, d, f"{x},{y}", f"len={length}", f"stuck={stuck}", f"intent={intent}"))
        q = intel.board.queen_xy(now)
        if q is not None and q[0] < m.w and q[1] < m.h:
            qt = m.idx(q[0], q[1])
            for d in portal:
                if nbr[base + d] == qt:
                    walls.add(d)
        if sent and self.sent_from == head:
            e = ct.get_sonar_echoes()
            dragons = e.ally + e.ally_head + e.enemy + e.enemy_head - expected
            level1 = dragons > 0
            if level1 and ct.get_length() > hyperparameters.PORTAL_SMALL_LENGTH:
                self.avoid_dirs = set(sent) - walls
            if config.DEBUG:
                for d in sent:
                    lvl = 2 if d in walls else (1 if level1 else 0)
                    self.log.append(("PORTAL", now, d, f"L{lvl}", f"echo={e.kelp},{e.ally},{e.ally_head},{e.enemy},{e.enemy_head}", f"self={expected}"))
        if walls:
            self.wall_dirs = walls
            tiles = {nbr[base + d] for d in walls if nbr[base + d] >= 0}
            if tiles:
                m.reserved = m.reserved | tiles       # a new set: intel rebuilds m.reserved every turn
        self.peers = peers

    def send(self, ct, m, body, now: int, pol) -> bool:
        """Probe through every portal edge next to our predicted head (not behind it).
        True if it sent probes (then nothing else is sent this turn), else False."""
        if not hyperparameters.PORTAL_PROBE or pol is policy.QUEEN:
            return False
        tiles = body.predicted
        if not tiles or tiles[-1] < 0:
            return False
        head = tiles[-1]
        base = head * 4
        neck = tiles[-2] if len(tiles) >= 2 else -3
        edge, nbr = m.edge, m.nbr
        dirs = [d for d in range(4) if edge[base + d] == 3 and nbr[base + d] != neck]
        if not dirs:
            return False
        stuck = 1 if _stuck(m, tiles, head, now) else 0
        x, y = m.xy(head)
        length, nd = len(tiles), self.next_dir
        for d in dirs:
            ct.send_sonar(_DIRS[d], communication.encode_probe(x, y, length, stuck, 1 if d == nd else 0))
        self.sent, self.sent_from = tuple(dirs), head
        self.self_expected = sum(_hits_self(m, tiles, head, d, now) for d in dirs)
        return True


def _stuck(m, tiles, head: int, now: int) -> bool:
    """True if no non-portal step from head leads to a tile that is on the map (>= 0), not
    our predicted body bar its tail (tiles[0] moves off), not in m.reserved, and holds no
    dragon seen this round. A 1-step guess about next turn (spec §4.2)."""
    base = head * 4
    edge, nbr, occ, seen, reserved = m.edge, m.nbr, m.occ, m.last_seen, m.reserved
    body = set(tiles[1:])
    for d in range(4):
        if edge[base + d] == 3:
            continue
        t = nbr[base + d]
        if t < 0 or t in body or t in reserved or (occ[t] and now - seen[t] <= 0):
            continue
        return False
    return True


def _hits_self(m, tiles, head: int, d: int, now: int) -> int:
    """1 if the probe from head in direction d should stop on our own body, else 0.
    Walks the ray over m.nbr (straight on, through linked portals) for at most w + h
    tiles; stops with 0 at kelp, an unknown exit, a tile not seen this round, or a
    dragon seen there (we can't know what the engine will hit first)."""
    body = set(tiles)
    nbr, seen, occ = m.nbr, m.last_seen, m.occ
    t = head
    for _ in range(m.w + m.h):
        t = nbr[t * 4 + d]
        if t < 0:
            return 0
        if t in body:
            return 1
        if seen[t] != now or occ[t]:
            return 0
    return 0


probe = Probe()
```

- [ ] **Step 5: Run, expect PASS** — `run_tests.sh tests/test_portalprobe.py`, then the whole suite (`test_lazy_imports` must still pass: portalprobe imports only light modules).
- [ ] **Step 6: Commit** — `botv8 portal probe: portalprobe.py read/send, own-body trace (spec §4)`; include the conftest change.

---

### Task 4: `movement` hooks + `main.py` wiring

**Files:**
- Modify: `bots/ourbot/botv8/movement.py` (`why_not`, `sprint`, module docstring), `bots/ourbot/botv8/main.py`
- Test: `bots/ourbot/botv8/tests/test_portalprobe.py` (append)

**Interfaces:**
- Consumes: `portalprobe.probe.wall_dirs`, `portalprobe.probe.next_dir`, `probe.read`, `probe.send`, `probe.log`.
- Produces: `movement.why_not` returns `"portal"` for a direction in `wall_dirs`; `movement.sprint` sets `portalprobe.probe.next_dir`.

- [ ] **Step 1: Failing tests** (append):

```python
def test_why_not_wall_dir():
    m, h, ex = board()
    assert movement.can_move(m, h, N, NOW, pol=NORMAL)
    portalprobe.probe.wall_dirs = {N}
    assert movement.why_not(m, h, N, NOW, pol=NORMAL) == "portal"
    assert not movement.can_move(m, h, N, NOW, pol=NORMAL)
    assert movement.can_move(m, h, E, NOW, pol=NORMAL)

def test_sprint_sets_next_dir_to_first_unsent_step():
    m = see_all(blank(16, 16, now=NOW)); m.my_team = 0
    h = m.idx(5, 5); stamp_self(m, [m.idx(5, 7), m.idx(5, 6), h])
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    tiles = [m.idx(5, 7), m.idx(5, 6), h]
    sent = movement.sprint(ct, m, tiles, h, [N, N, N, E], NOW, pol=NORMAL)
    assert portalprobe.probe.next_dir == ([N, N, N, E][len(sent)] if len(sent) < 4 else -1)

def test_sprint_whole_path_sent_next_dir_none():
    m = see_all(blank(16, 16, now=NOW)); m.my_team = 0
    h = m.idx(5, 5); stamp_self(m, [m.idx(5, 7), m.idx(5, 6), h])
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    movement.sprint(ct, m, [m.idx(5, 7), m.idx(5, 6), h], h, [N], NOW, pol=NORMAL)
    assert portalprobe.probe.next_dir == -1
```

- [ ] **Step 2: Run, expect FAIL.**

- [ ] **Step 3: Implement.**
  - `movement.py`: `import portalprobe` with the other imports. In `why_not`, first lines after the docstring:
    ```python
    walls = portalprobe.probe.wall_dirs
    if walls and d in walls:
        return "portal"                     # the portal probe says: a dragon's head or body is on the exit (spec 2026-10-03-portal-probe §5.1)
    ```
    Add one docstring line for it.
  - In `sprint`: after `actions.moves(...)`: `portalprobe.probe.next_dir = dirs[len(k)] if len(k) < len(dirs) else -1`. In the one-step branch: `sent = step(...)`; then `portalprobe.probe.next_dir = dirs[1] if sent == dirs[0] and len(dirs) >= 2 else -1`. Docstring: "Sets portalprobe.probe.next_dir: the first planned direction not sent this turn (-1 if none, or if step() replaced the direction); it is the probe's intent bit."
  - `main.py`: `import portalprobe` (top imports). After `intel.board.update(...)`: `portalprobe.probe.read(ct, m, now, pol)   # portal probes: walls / avoid / peers for this turn`. Replace `intel.board.send(ct, m, body, now, pol)` with:
    ```python
        if not portalprobe.probe.send(ct, m, body, now, pol):   # next to a portal: probes only (echo counts are totals)
            intel.board.send(ct, m, body, now, pol)   # one sonar word: queen position, merge status, enemies, relay or pearl claim
    ```
    In the `if config.DEBUG:` block, before `TURN`: `for line in portalprobe.probe.log: ct.output_log(*line)` then `portalprobe.probe.log.clear()`.

- [ ] **Step 4: Run, expect PASS**; full suite.
- [ ] **Step 5: Commit** — `botv8 portal probe: walls in why_not, intent from sprint, main wiring (spec §4.2, §5.1)`.

---

### Task 5: `safety.portal_check` + call sites

**Files:**
- Modify: `bots/ourbot/botv8/safety.py`, `pearls.py` (two `avoid` sets, ~lines 93 and 189), `routes.py` (~line 78), `explorer.py` (~line 123), `normal_turn.py` (`first_turn`, ~line 255), `fallback.py` (~line 91)
- Test: `bots/ourbot/botv8/tests/test_portalprobe.py` (append)

**Interfaces:**
- Consumes: `portalprobe.probe.avoid_dirs`.
- Produces: `safety.portal_check(d: int) -> bool`.

- [ ] **Step 1: Failing tests** (append). Use the `board()` helper plus a pearl:

```python
def test_portal_check_empty_is_false():
    assert safety.portal_check(N) is False

def test_pearl_search_skips_avoided_portal_first_step():
    m, h, ex = board()
    stamp_self(m, [m.idx(5, 7), m.idx(5, 6), h])
    put_pearl(m, *m.xy(ex))                           # the pearl is right through the portal
    tiles = [m.idx(5, 7), m.idx(5, 6), h]
    t = pearls.find_nearest_pearl(m, h, NOW, tiles, pol=NORMAL)
    assert t is not None and t[2][0] == N             # today: through the portal
    pathfinding.clear_cache(); safety.clear_cache()
    portalprobe.probe.avoid_dirs = {N}
    t = pearls.find_nearest_pearl(m, h, NOW, tiles, pol=NORMAL)
    assert t is None or t[2][0] != N

def test_fallback_prefers_non_portal_but_takes_it_if_only_one():
    m, h, ex = board()
    tiles = [m.idx(5, 7), m.idx(5, 6), h]; stamp_self(m, tiles)
    portalprobe.probe.avoid_dirs = {N}
    d = fallback.fallback_dir(<same call shape as tests/test_fallback.py>)
    assert d != N
    for dd in (E, W):
        m.set_edge(h, dd, 2, -1)
    pathfinding.clear_cache(); safety.clear_cache()
    d = fallback.fallback_dir(<same call shape>)
    assert d == N
```
(Read `tests/test_fallback.py` and `tests/test_pearls.py` for the exact call signatures and return shapes of `fallback_dir` and `find_nearest_pearl`, and adjust the assertions to them.) Add one similar test for `explorer.explore_dir` (a candidate in an avoided direction is rejected) and one for `normal_turn.first_turn` (prefers a non-avoided legal step).

- [ ] **Step 2: Run, expect FAIL.**

- [ ] **Step 3: Implement.**
  - `safety.py`: `import portalprobe`; new function near `friendly_check`:
    ```python
    def portal_check(d: int) -> bool:
        """True if a first step in direction d crosses a portal the probe says to avoid this turn.

        Spec docs/specs/2026-10-03-portal-probe.md §5.2: level 1 (our probe echoed off
        a dragon) and we are longer than PORTAL_SMALL_LENGTH. Callers treat it like
        friendly_check: skip the step if anything else exists, else still take it.
        One emptiness test when nothing is flagged (almost every turn).
        """
        avoid = portalprobe.probe.avoid_dirs
        return bool(avoid) and d in avoid
    ```
  - `pearls.py` (both places) and `routes.py`: rewrite the `avoid` comprehension over directions, cheapest test first:
    ```python
    avoid = {n for d, n in enumerate(m.nbr[hb:hb + 4]) if safety.portal_check(d)
             or safety.enemy_check(m, n, now, body_tiles, pol=pol)
             or safety.friendly_check(m, n, now, body_tiles, pol=pol)}
    ```
    (routes keeps its `(friendly and ...)` guard on friendly_check.) Update the docstring sentence that lists what is left out of the first step.
  - `explorer.py`: in the candidate condition add `and not safety.portal_check(d)` right after `movement.can_move(...)`, so it also covers unknown exits (`nxt == -2`).
  - `normal_turn.first_turn`: `unboxed = [d for d in clear if not safety.portal_check(d) and not safety.friendly_check(...)]`.
  - `fallback.py`: the `unboxed` comprehension likewise gets `not safety.portal_check(d) and`. Docstrings: one line each.

- [ ] **Step 4: Run, expect PASS**; full suite (`test_cpu_cuts.py` must pass: same moves when `avoid_dirs` is empty).
- [ ] **Step 5: Commit** — `botv8 portal probe: safety.portal_check at the friendly_check call sites (spec §5.2)`.

---

### Task 6: step P in `normal_turn`

**Files:**
- Modify: `bots/ourbot/botv8/normal_turn.py` (module docstring order list; `execute_turn`; new `_portal_yield`)
- Test: `bots/ourbot/botv8/tests/test_portalprobe.py` (append)

**Interfaces:**
- Consumes: `portalprobe.probe.peers` `(d, length, stuck, intent)`, `hyperparameters.PORTAL_SMALL_LENGTH`, `movement.can_move`, `movement.DIRS`, `safety.enemy_check`, `safety.friendly_check`, `actions.move`.
- Produces: `execute_turn` returns `"portal-suicide"` (nothing sent) or `"portal-aside"` (one move).

- [ ] **Step 1: Failing tests.** Read `tests/test_normal_turn.py` for how it drives `normal_turn.execute_turn(ct, m, body, now)` (body object, `_first` flag, `_load_rest`). Write a helper that runs a non-first turn with our head on (5, 5), the portal on N, and `portalprobe.probe.peers` / `wall_dirs` set directly (as `read` would):

```python
@pytest.mark.parametrize("our_len,peer,expect", [
    (5, (N, 3, 0, 1), "portal-aside"),      # B short + intent: will cross; we are longer -> aside
    (3, (N, 5, 1, 0), "portal-suicide"),    # B stuck: will cross; we are shorter -> suicide
    (3, (N, 3, 0, 1), "portal-aside"),      # equal length -> aside
    (5, (N, 3, 0, 0), "portal-aside"),      # B short, no intent: won't cross -> still aside (never split)
    (5, (N, 5, 0, 1), "portal-aside"),      # B long, not stuck: won't cross -> aside
])
def test_step_p(our_len, peer, expect): ...
    # assert the return value; "portal-suicide" -> ct.sent == []; "portal-aside" -> one MOVE, not N

def test_step_p_no_legal_step_and_crossing_peer_suicides(): ...   # kelp E, W; S is the neck
def test_step_p_no_legal_step_no_crossing_peer_goes_on(): ...     # returns something else (trapped handling)
def test_step_p_never_splits(): ...    # a length-8 dragon whose splitting.decide would split: still "portal-aside"
def test_step_p_longest_crossing_peer_decides(): ...  # peers (N,3,0,1) and (E,6,1,0), our length 5 -> suicide
def test_no_peers_no_effect(): ...     # same board without peers: execute_turn doesn't return a portal-* value
```
Write each body in full with the setup helper; no elided code in the final test file.

- [ ] **Step 2: Run, expect FAIL.**

- [ ] **Step 3: Implement.** `import portalprobe` in `normal_turn.py`. In `execute_turn`, right after `tiles`, `heading` are computed and **before** `if fresh: return first_turn(...)`:

```python
    if portalprobe.probe.peers and head >= 0:
        did = _portal_yield(ct, m, tiles, head, now, heading)
        if did:
            return did
```

```python
def _portal_yield(ct, m, tiles, head: int, now: int, heading: int) -> str:
    """Step P (spec docs/specs/2026-10-03-portal-probe.md §2.3, §5.3): a level-2 peer's head is on
    the exit of a portal next to us (its probe reached us, and it hasn't acted since).

    A peer "will cross" if it is stuck, or short (<= PORTAL_SMALL_LENGTH) with its intent bit.
      - a crossing peer and (no legal step, or we are shorter than the longest crossing peer):
        send nothing -> "portal-suicide" (it comes through and eats our head pearl);
      - no legal step and no crossing peer: "" (the turn goes on; the trapped handling decides);
      - otherwise step aside now with a real move -> "portal-aside": never a split, which would
        leave our head on the tile for a crossing peer to hit (both would die).
    The portal edges with peers are already walls (portalprobe.read), so can_move refuses them.
    Step aside = the first legal step in heading order that enemy_check and friendly_check
    don't flag, else the first legal step.
    """
    small = hyperparameters.PORTAL_SMALL_LENGTH
    crossing = [p for p in portalprobe.probe.peers if p[2] or (p[1] <= small and p[3])]
    order = (heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3)
    legal = [d for d in order if movement.can_move(m, head, d, now, pol=POL)]
    if crossing and (not legal or ct.get_length() < max(p[1] for p in crossing)):
        if config.DEBUG:
            ct.output_log("PORTAL suicide", now, crossing)
        return "portal-suicide"
    if not legal:
        return ""
    base = head * 4
    pick = next((d for d in legal if not safety.enemy_check(m, m.nbr[base + d], now, tiles, pol=POL)
                 and not safety.friendly_check(m, m.nbr[base + d], now, tiles, pol=POL)), legal[0])
    actions.move(ct, movement.DIRS[pick])
    if config.DEBUG:
        ct.output_log("PORTAL aside", now, pick, crossing)
    return "portal-aside"
```
Add step P to the module docstring's order list (after E, before 0) and to `execute_turn`'s return-value list.

- [ ] **Step 4: Run, expect PASS**; full suite.
- [ ] **Step 5: Commit** — `botv8 portal probe: step P - suicide or step aside for a level-2 peer (spec §2.3, §5.3)`.

---

### Task 7: switch-off identity + smoke run (verification, no code)

- [ ] **Step 1:** Full suite: `bots/ourbot/botv8/run_tests.sh` → all pass.
- [ ] **Step 2:** Switch off = main. With `PORTAL_PROBE = False` temporarily in the worktree copy (do not commit), run `unswbc run -v --seed N` for botv8-branch vs botv8-main (same bot folder path for both, see the evaluation-method notes) on 3 maps with portals and 1 without, and diff the logs with points/timing lines stripped: must be identical. Restore `True`.
- [ ] **Step 3:** Smoke: 2 games with DEBUG on a portal map (e.g. Portals); grep the logs for `PORTAL` lines, `portal-suicide`, `portal-aside`; no Python exceptions.
- [ ] **Step 4:** Report; the A/B arena, CPU check and ladder follow-up (spec §10.2-10.4) are run by the orchestrator after review.
