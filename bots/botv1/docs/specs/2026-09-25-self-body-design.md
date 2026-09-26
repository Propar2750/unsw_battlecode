# Dragon Occupancy Design (self, friendly, enemy)

Date: 2026-09-25 (revised 2026-09-26)
Status: implemented on branch botv1-selfbody (2026-09-26); this document is kept in sync with the code.

## Files (all in `bots/botv1/`)

| File | Change |
|---|---|
| `bots/botv1/actions.py` | **new**: the only place that sends `MOVE`/`SPLIT`; records what it sent |
| `bots/botv1/config.py` | **new**: `DEBUG`, true only when a local marker file exists |
| `bots/botv1/debug.flag` | **new**, local only: its presence turns `DEBUG` on; never reaches the judge |
| `bots/botv1/selfbody.py` | **new**: exact tracking of our own body |
| `bots/botv1/mapping.py` | `occ` holds other dragons only; new `self_seq` array; friend/enemy read helpers |
| `bots/botv1/main.py` | creates a `SelfBody` and calls it twice per turn; sends actions through `actions` |

`bots/botv1/helper.py` (vendored official code) and `bots/ourbot/` are not touched
by this work.

## Goal

The map records every dragon segment it knows about, in three groups that are
stored and trusted differently:

| Group | Source | Accuracy | Where it lives |
|---|---|---|---|
| **Self** (this dragon) | worked out from the actions we sent, checked against the engine | exact, everywhere on the map, every turn | `Map.self_seq`, written only by `SelfBody` |
| **Friendly** (other dragons on our team) | vision only | exact in view, stale outside it | `Map.occ`, written only by `Map.update` |
| **Enemy** | vision only | exact in view, stale outside it | `Map.occ`, written only by `Map.update` |

Self data never goes stale, so it has its own array and its own writer.
Friendly and enemy data are observations, aged by `last_seen` like the rest of
the dynamic layer. Neither writes to the other's array.

## Game rules this relies on (official docs)

- Each turn the helper gives only our head position, head direction, length,
  id and team. There is no body list.
- The window shows every segment within 3 tiles of our head, with id, team,
  facing and head flag. A body segment faces the next segment towards its head.
- One action per turn: a move (1 or more steps) or a split. If several are
  sent, **only the last one** is applied.
- **A move is applied one step at a time** (`execution-order.md`, "Applying a
  move"). For each step: the head moves onto the destination tile; a pearl
  there is eaten; the tail advances unless a pearl was eaten; and if this is not
  the first step, one further tail segment is removed (the sprint cost).
  Collisions are checked at every step. An unaffordable sprint kills the dragon
  partway through (its process ends; nothing to track).
- **Own tail:** the self-collision check runs *before* the tail advances, so the
  tail's tile is fatal as a first step. Within a sprint, each step is checked
  against the body as the previous step left it, so a tile that is fatal as a
  first step may be safe as a second.
- **Pearls we can't see:** every round starts with the pearl tick, before any
  dragon moves, and a dragon that dies earlier in the round (lower id) drops a
  pearl on every second segment. Either can put a pearl on a tile that was empty
  when we last saw it.
- **Split k:** removes our last k segments. They become a new dragon: the same
  segments reversed, so our old tail is its head. It gets the next free id,
  moves later in the same round, and is a new process with no memory. The
  parent doesn't move on the turn it splits.
- Dragon ids are unique across the game.
- Crossing a portal puts the head on the far side, so consecutive segments may
  be on tiles that aren't grid neighbours.

## Key fact

Each of our segments sits on a tile our head passed through earlier. So our body
is the `length` most recent head tiles, newest first. This holds for sprints
(every step's tile is a head tile) and after splits (the parent keeps its front
segments).

## The body rules (what the tracker simulates)

Starting from the body as it stands at the start of a turn:

| Action | Head side | Tail side |
|---|---|---|
| step onto a tile with no pearl | add the tile | drop one tail tile |
| step onto a tile with a pearl | add the tile | drop nothing |
| each sprint step after the first | as above | drop one more tail tile |
| split k | add nothing | drop k tail tiles |

So a sprint step with a pearl on it drops one (cost) and keeps one (growth):
the length stays constant for that step. These are exactly the engine's rules
above, applied with the map's pearl knowledge at the moment we decide.

The engine's reported length next turn is the ground truth for how many tail
tiles were dropped. The simulation should agree with it; when it doesn't, the
tracker says so (in local runs) and takes the engine's number.

## `bots/botv1/actions.py` (new)

A thin wrapper that is the only way `botv1` sends an action. It records what it
sent so the tracker can replay it; the helper stays as shipped.

```python
def move(ct, d) -> None            # records ("move", [d]),        then ct.make_move(d)
def moves(ct, dirs) -> None        # records ("move", list(dirs)), then ct.make_moves(dirs)
def split(ct, k) -> None           # records ("split", k),         then ct.do_split(k)
def take() -> tuple | None         # returns what was recorded this turn and clears it
```

- Each call overwrites the record, matching the engine's "last one wins" rule.
- `take()` is called once per turn by `SelfBody.predict`; it returns `None` if
  nothing was sent (the engine will kill us, so it doesn't matter).
- The record is module state (one process is one dragon). Tests reset it by
  calling `take()`.

**Invariant, enforced by a test:** no file in `bots/botv1/` other than `actions.py`
and `helper.py` contains `make_move`, `make_moves`, `do_split` or
`print("MOVE`/`print("SPLIT`. The test greps for it. A raw send would bypass
the tracker silently, which is the one failure this design can't detect.

## `bots/botv1/config.py` (new)

```python
import os

def _debug_enabled(start_dir: str) -> bool:
    d = start_dir
    for _ in range(4):                      # start_dir plus up to 3 parents
        if os.path.exists(os.path.join(d, "debug.flag")):
            return True
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return False

DEBUG = _debug_enabled(os.path.dirname(os.path.abspath(__file__)))
```

`unswbc run` executes the bot from a build directory one level under the
source dir (`bots/botv1/.unswbc-build/`, built from `bot.toml`'s
`include = ["*.py"]`), so a plain same-directory check would never see a flag
placed next to the source. `_debug_enabled` walks up to 3 parent directories
from the running module's directory, so `bots/botv1/debug.flag` is found from
`bots/botv1/.unswbc-build/`. `bot.toml` packages `*.py` only, so `debug.flag`
is never part of a submission, and on the judge no ancestor directory has it
either, so `DEBUG` is `False` there by construction — nobody has to remember
to flip a constant. Locally, `touch bots/botv1/debug.flag` turns the logs on.
The lookup costs at most four path checks once, at import.

On the judge a `LOG` line costs about 2.5M points plus 4000 per byte, so every
log in this design is behind `DEBUG`. Before relying on it, run once under
`unswbc run --sandbox -v` with the flag present and absent and confirm the
`__file__`-relative path resolves the same way there as in a plain run.

## `bots/botv1/mapping.py` changes

### New arrays and fields

| Name | Size | Values | Initial | Written by |
|---|---|---|---|---|
| `self_seq[idx]` | n | sequence number of the head step that put us on this tile, or `-1` | `-1` | `SelfBody` only |
| `my_id` | int | our dragon id | `-1` | `Map.update` (from `ct.get_id()`) |
| `my_team` | int | our team (A = 0, B = 1) | `-1` | `Map.update` (from `ct.get_team()`) |
| `head_seq` | int | sequence number of the current head tile | `0` | `SelfBody` only |
| `my_length` | int | `ct.get_length()` from the latest update | `0` | `SelfBody` only |
| `self_view` | dict | own-id parts in view this turn, `idx -> facing` | `{}` | `Map.update` |

A **sequence number** goes up by one for every head step, including each step
of a sprint. It never goes down and is never cleared. Tile `idx` is ours iff
`self_seq[idx] >= 0 and head_seq - self_seq[idx] < my_length`, and its segment
index (0 = head) is `head_seq - self_seq[idx]`.

This makes trimming free: dropping tail tiles is just `my_length` getting
smaller. Tiles given to a child or left behind by the tail keep their stamp but
fail the `< my_length` test. A tile we revisit after the tail has passed gets a
new stamp, which is right: a tile can't be revisited while it is still body.

### `occ` holds other dragons only

In `Map.update`, a visible part whose id equals `my_id` is **not** written to
`occ`; that tile's `occ` is set to `0`. Everything else stays as today.

### New read helpers

```python
def is_self(self, idx) -> bool                           # the sequence test above
def self_index(self, idx) -> int                         # head_seq - self_seq[idx]; caller checks is_self first
def is_friend(self, idx, now, max_age) -> bool           # occ set, team == my_team, seen within max_age
def is_enemy(self, idx, now, max_age) -> bool            # occ set, team != my_team, seen within max_age
def blocked_by_dragon(self, idx, now, max_age) -> bool   # any of the three
```

Age test: `now - last_seen[idx] <= max_age`; `max_age = 0` means "in view this
turn". The caller chooses it.

## `bots/botv1/selfbody.py` (new)

### State

| Field | Type | Meaning |
|---|---|---|
| `tiles` | list[int] | segment tiles, tail first, head last (so a step is `append` and a trim is `del tiles[:k]`); `-1` where unknown |
| `length` | int | `ct.get_length()` from the latest update; `== len(tiles)` after every update |
| `head_seq` | int | sequence number of `tiles[-1]` |
| `predicted` | list[int] or None | `tiles` after applying the action we sent this turn, per the body rules; `None` until the first `predict` |
| `predicted_seq` | int | `head_seq` after that action |
| `last_action` | tuple or None | the action `predict` consumed, kept for the mismatch log |
| `eaten` | list[int] | the tiles in the action we expected to have a pearl (for the mismatch log) |

There is no `faces` array. The window's own facings are used for chaining and
nothing else needs them.

### Per turn

```python
# main.py
while unswbc.update(ct, game):
    now = game.get_round_num()
    m.update(ct, now)       # vision → static layer, friendly/enemy occ, my_id/my_team
    body.update(ct, m)      # last turn's prediction → checked → self layer
    execute_turn()          # planner reads m + body; sends via actions.move / moves / split
    body.predict(ct, m)     # body rules applied to actions.take(), with the pearls the planner saw
    unswbc.end_turn()
```

`predict` runs after the planner because it needs the recorded action, and before
`end_turn` because it needs this turn's map: by next turn the pearls we stepped
on are gone (eaten, and the tile is under our body), so the check couldn't be
made then.

#### `predict(ct, m)`

If no `update` has run yet in this process (`tiles` is still empty), `predict`
records `last_action` and returns early, leaving `predicted = None`: there is
nothing to replay a move onto.

`last_action = actions.take()`. Start from `tiles`; apply it with the body
rules:

- `("move", dirs)`: for each direction `d`, in order: `t = m.nbr[head*4 + d]`.
  - `t >= 0`: append `t`. If `m.pearl[t] == 0`, drop one tail tile, else record
    `t` in `eaten`. If this is not the first step, drop one more tail tile.
  - `t < 0` (unknown portal exit, or kelp): append `-1` for this step **and
    every remaining step**, with the same tail drops, so the list keeps the
    right length. Stop following `nbr`.
- `("split", k)`: drop `k` tail tiles.
- `None`: nothing was sent; the engine will kill us, so it doesn't matter.

`predicted_seq = head_seq + steps`. `predict` writes nothing to the map.

#### `update(ct, m)`

1. **Take the prediction.** If `predicted is None` (first turn, or a child
   from a split: no `predict` has run in this process) start fresh: if
   `DEBUG` log `"BODY start"` with the round and length (one line per process
   start; the positive control that `DEBUG` reached the running bot), then
   `tiles = [-1] * (length - 1) + [head]`, `head_seq = length - 1` (so every
   stamp is ≥ 0; −1 means never). Otherwise `tiles = predicted`,
   `head_seq = predicted_seq`.
2. **Check the length.** `length = ct.get_length()`. If `len(tiles) != length`:
   - if `DEBUG`: `ct.output_log("BODY len", round, last_action, "predicted", len(tiles), "got", length, "eaten", eaten)`;
   - drop tail tiles until `len(tiles) == length`, or put back the most
     recently dropped tiles (`predict` keeps them), padding with `-1` only if
     there aren't enough. The engine's length wins.
3. **Check the head.** `tiles[-1]` must equal `m.idx(pos.x, pos.y)` for
   `pos = ct.get_position()`. If not (an `nbr` error, or a portal exit we
   didn't know): if `DEBUG` log `"BODY head"` with both tiles; set `tiles[-1]`
   to the real head, and set every tile added by the last action other than
   the head to `-1`.
4. **Check against the window.** Starting at the head, chain our own-id parts
   from `m.self_view` (so `SelfBody` never re-reads the window): from tile
   `t`, the next segment is the one satisfying `p = m.nbr[t*4 + d]`,
   `p != head`, `p in m.self_view`, and `m.nbr[p*4 + m.self_view[p]] == t`.
   The head is excluded from the candidates because it faces its heading, not
   a predecessor, so it can falsely match when it faces its own body. Among
   body segments the match is unique, since segment j faces j−1. Each segment
   found overwrites the matching entry of `tiles`; if that entry was a known
   (not `-1`) history tile that disagrees, log `"BODY window"` (under
   `DEBUG`) and, if that tile's `self_seq` stamp is the one that would still
   mark it as this segment, clear it, so an overridden history tile can't go
   on satisfying `is_self`. The window is ground truth; history fills in what
   it can't see.
5. **Write the self layer.** `m.self_seq[t] = head_seq - i` for every known
   segment `i` (0 = head) whose stamp isn't already that value; `m.head_seq =
   head_seq`; `m.my_length = length`; and clears `m.pearl` on every known body
   tile (a pearl can't share a tile with a segment, and a tile eaten mid-sprint
   may already be out of view). In the steady state only the tiles added by
   the last action get a new `self_seq` stamp; the pearl clear runs over every
   known tile each turn regardless, since it's a cheap idempotent write.

The mismatch logs are the point of the check: a `"BODY len"` line with the
`eaten` list tells you whether the map thought a pearl was there and it wasn't
(stale pearl knowledge), or the engine found one we couldn't see (a spawn this
round, or a death-drop from a lower id). They should be rare; if they aren't,
that's a map-layer bug to chase.

### Starting with no history (first turn, or a dragon created by a split)

`tiles = [-1] * (length - 1) + [head]`, then step 4 fills in every segment in
view. The unknown tail entries drop off as the dragon moves, since trimming
takes them first. After `length` moves the body is fully known.

For a child from a split this is always the case, because it's a new process.
Its segments are the parent's old rear, reversed: its head is the parent's old
tail, and its body leads back towards the parent. With a length of 4 or less
the whole child usually fits in its 7×7 window, so it's known on turn one.

Padding only ever happens here. A move can't grow the body by more than the
tiles it adds (at most one pearl per step), so after turn one `predict` always
produces a list of the right length unless the check in step 2 fires.

### Interface

```python
class SelfBody:
    def __init__(self) -> None
    def update(self, ct, m: Map) -> None
    def predict(self, ct, m: Map) -> None
    def head(self) -> int      # tiles[-1]
    def tail(self) -> int      # tiles[0]; may be -1
    def known(self) -> int     # number of tiles that are not -1
```

`tiles` is public. `m.is_self(idx)` and `m.self_index(idx)` give the caller
what it needs for timing (see below).

## Timing: stepping onto our own tail (caller's side)

Segment index `i = m.self_index(idx)`, `L = m.my_length`. Planning a path of
single steps without eating: before step `j` (1-based), the segments still on
the board are `0 .. L - j`, so tile `idx` is free for step `j` iff
`i > L - j`. That's the "fatal as a first step, safe as a second" rule from the
docs. Eating a pearl on an earlier step keeps one more tail segment, and a sprint
step after the first removes one more; a planner that sprints should count
`2` segments freed per step after the first (and `1` less for each pearl on the
way). The tracker doesn't encode this; it only supplies `i` and `L`.

## Sprints in detail

- **Tiles:** every step's tile is added in order, so the body is correct in the
  middle of a sprint path (e.g. `N N E` adds three tiles), not just at its end.
- **Cost:** `predict` drops one extra tail tile per step after the first; the
  reported length confirms it next turn.
- **Eating during a sprint:** a pearl on a step keeps one tail tile, so a
  sprint step with a pearl leaves the length unchanged.
- **Portals mid-sprint:** each step goes through `m.nbr`, so a linked portal is
  followed correctly. Because `m.update` runs before `body.update`, a portal
  exit next to the new head is already linked by the time the walk is checked;
  an unknown exit only survives when the sprint carried on 3 or more steps past
  the portal. Then `predict` has padded `-1` for those steps, step 3 puts the
  real head in place, and step 4 fills in what's visible.

## Splits in detail

- **Parent, on the split turn:** calls `actions.split(ct, k)`, which records
  `("split", k)`; `predict` drops `k` tail tiles.
- **Parent, next turn:** step 2 confirms the length is `old − k`. Nothing is
  cleared: the child's tiles fail the `< my_length` test from now on. The
  child's segments are then shown only through `occ`, from vision, as a
  friendly dragon with a new id.
- **Child:** starts with no history (above), with `my_id` equal to its own new
  id. The parent's segments next to it show up in its `occ` as friendly.
- **Illegal split:** the engine kills the dragon; its process ends, so there is
  nothing to track. `ct.can_split` should be checked before calling.

## Edge cases

| Case | Handling |
|---|---|
| Several actions sent in one turn | `actions` keeps only the last, which is the one the engine applies |
| No action sent | `take()` returns `None`; the engine kills the dragon, so there is no next turn |
| An action sent without going through `actions` | undetectable at runtime; the grep test is the guard |
| Pearl on a stepped tile that the map didn't know about (spawn this round, death-drop) | length check fires, logs under `DEBUG`, engine's length wins |
| Pearl the map believed in that wasn't there | same, the other way; `eaten` in the log names the tile |
| Pearl eaten on a tile that is out of view next turn | cleared by step 5, since no body tile can hold a pearl |
| Head jumps through an unknown portal | the tiles between are `-1`, and the window fills in what's visible |
| Own-id part in view that doesn't chain | ignored (can't happen for a valid dragon) |
| Stale `occ` under our body | possible after a long sprint (a path tile 4+ from both heads is never in view); `blocked_by_dragon` checks `is_self` first, and callers using `is_friend`/`is_enemy` with a large `max_age` should check `is_self` first too |
| Head facing its own body (coiled) | the chain skips the head as a candidate; regression test `test_fresh_start_head_facing_own_body` |

## Out of scope

- Following friendly or enemy bodies over time (guessing where their segments
  are now). Only raw observations are stored.
- The parent telling the child its body (or anything else) via sonar.
- Predicting pearl spawns or death-drops in `predict`. The check reports them;
  the planner's own pearl reasoning is separate.

## Testing

`bots/botv1/tests/test_selfbody.py` plus map and helper tests, using a stub `ct`
that imports from `botv1` (add `bots/botv1` to `sys.path` in a `conftest.py`):

1. `actions`: `move`, `moves` and `split` record and forward to the stub `ct`;
   a later call overwrites an earlier one; `take()` returns the record and
   clears it; a second `take()` returns `None`.
   Grep test: no file in `bots/botv1/` except `actions.py` and `helper.py` mentions
   `make_move`, `make_moves`, `do_split`, `print("MOVE` or `print("SPLIT`.
   `config.DEBUG` is true iff `debug.flag` exists in the running module's
   directory or one of its next 3 ancestors, and false beyond that (use
   `tmp_path`, nested subdirectories, and `_debug_enabled` directly).
2. Plain moves: `tiles` is always the last `length` head tiles; `is_self` is
   true on exactly those tiles and false on tiles the tail has left.
3. Growth (pearl in the map) keeps the old tail; the length check doesn't fire.
4. Sprint `N N E` at length 5 with no pearls: three tiles added in order,
   predicted length 3; with one pearl on the path, predicted length 4.
5. Length mismatch: the engine reports one more than predicted (invisible
   pearl) → tail padded, `is_self` correct, log emitted only when `DEBUG` is
   true; one fewer than predicted (stale pearl) → tail dropped.
6. Split k: `is_self` goes false on the k tail tiles with no writes to
   `self_seq`. A child built from a window with the reversed segments gets its
   whole body.
7. Wrap-around and a linked portal (including mid-sprint): tiles follow `nbr`.
8. Unknown portal exit with a sprint carrying on past it: `-1` placeholders
   keep the indices right, step 3 fixes the head, the window fills them in.
9. History vs window disagreement: the window wins, and history beyond the
   visible prefix survives.
10. Revisit: a tile left by the tail and stepped on again is `is_self` with
    the new index.
11. `Map.update` never writes our own id to `occ`; friendly and enemy parts get
    the right team.
12. `is_friend` / `is_enemy` respect `max_age`.
13. Head facing its own body on a fresh start: every visible segment is found
    and stamped.
14. Length mismatch with the restored tile out of view (single step, and a
    two-step sprint that must restore from the newest end of the dropped list).
15. `"BODY start"` appears in a local `unswbc run -v` with the flag present
    (once per process: parent and each split child) and never without it —
    the positive control that the flag reached the build directory the
    engine actually runs.
