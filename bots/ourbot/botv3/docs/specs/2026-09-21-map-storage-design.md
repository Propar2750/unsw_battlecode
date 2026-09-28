# Map Storage Design

Date: 2026-09-21
File: `bots/botv1/mapping.py` (an identical copy sits in `bots/ourbot/mapping.py`)
Status: static and dynamic layers implemented; symmetry and tests not yet written.

## Goal

One `Map` object per dragon that remembers everything the dragon has seen, in a
layout that is fast to index in Python and ports unchanged to numpy and C++.

## Constraints (from the official docs)

- Map is 10–64 wide and high, wraps on both axes.
- A dragon sees the 7×7 window around its head, once per turn.
- Every dragon is its own process; nothing is shared. A split child starts blank.
- Kelp, portals and "never spawns" are static. Pearls, dragons and countdowns change.
- Maps are symmetric (x mirror, y mirror, or 180° rotation). Mirrored tiles share
  one pearl countdown.
- Exactly two edges share a portal id, and both have the same orientation (both
  vertical or both horizontal). Portal linking relies on this.

## Conventions

- `n = w * h`
- Tile index: `idx = y*w + x` → `x = idx % w`, `y = idx // w`
- Directions: `N=0, E=1, S=2, W=3`; opposite of `d` is `(d+2) & 3`
- Slot (a tile + a direction): `slot = idx*4 + d` → `idx = slot >> 2`, `d = slot & 3`
- All arrays are flat Python lists of ints.
- A physical edge appears in two slots (A's E and B's W). This duplication is
  deliberate; both slots are always written together.

## Static layer

Written when observed, never goes stale.

| Array | Size | Values | Initial |
|---|---|---|---|
| `edge[slot]` | 4n | `0` unknown, `1` open, `2` kelp, `3` portal | `0` |
| `portal_id[slot]` | 4n | portal id, or `-1` | `-1` |
| `nbr[slot]` | 4n | destination tile idx; `-1` blocked; `-2` portal with unknown exit | wrapped geometric neighbour |
| `spawns[idx]` | n | `0` unknown, `1` spawns pearls, `2` never spawns | `0` |

`nbr` starts optimistic (unknown edges count as open) so pathfinding works from
round 1. Pathfinding reads only `nbr`; wrap-around and portals need no special case.

### `set_edge(idx, d, type, pid)`

The only function that writes the static edge arrays.

`type` is `1` open, `2` kelp, `3` portal; `pid` is the portal id or `-1`.

0. If slot `(idx, d)` already holds the same `type` and `pid`, return. Because both
   slots of an edge are always written together, checking one slot is enough, and
   this also keeps a portal from being registered twice.

1. Let `idx2` be the geometric neighbour of `idx` in direction `d`, and `d2 = (d+2)&3`.
2. Write `edge` and `portal_id` at both `(idx, d)` and `(idx2, d2)`.
3. Update `nbr`:
   - open → leave as geometric neighbour
   - kelp → `-1` on both slots
   - portal → register it (below)

### Portal linking

`portals: dict[portal_id -> list of canonical slots]`. The canonical slot of an
edge is the one with `d` in `{N, W}`.

- First endpoint seen: set `nbr` of both its slots to `-2`.
- The same endpoint seen again: no change.
- Second endpoint seen: link all four slots. Both endpoints have the same
  orientation, so one canonical direction describes both. For a vertical pair `A|B` and `C|D`
  (A, C on the west side):

  ```
  nbr[A,E] = D    nbr[B,W] = C
  nbr[C,E] = B    nbr[D,W] = A
  ```

  For a horizontal pair (`A` above `B`, `C` above `D`): same with `S` for `E`
  and `N` for `W`.

## Dynamic layer

The 49 visible tiles are fully overwritten every turn. Nothing is decremented or
aged; staleness is decided at read time using `last_seen`.

| Array | Size | Values | Initial |
|---|---|---|---|
| `last_seen[idx]` | n | round the tile was last in view | `-1` |
| `pearl[idx]` | n | `1` if a pearl was there when last seen | `0` |
| `next_spawn[idx]` | n | absolute round of next spawn attempt (`round + countdown`); `-1` never; `0` unknown | `0` |

A countdown of `-1` also sets `spawns[idx] = 2`; any other countdown sets
`spawns[idx] = 1` if it is still `0`.
| `occ[idx]` | n | `0` empty, else packed part of **another** dragon (friendly or enemy); our own dragon is in `self_seq` | `0` |
| `self_seq[idx]` | n | head-step sequence number when we last stood here, or `-1`; ours iff `head_seq - self_seq[idx] < my_length`; written only by `SelfBody` (see `2026-09-25-self-body-design.md`) | `-1` |

Packed dragon part: `1 | team<<1 | is_head<<2 | dir<<3 | id<<5`
(team A = 0, B = 1). Module-level helpers `pack_occ(team, is_head, d, id)` and
`unpack_occ(val) -> (team, is_head, d, id)` do the packing; callers check
`val != 0` first.

Read helpers:

- `probable_pearl(idx, now)` → `pearl[idx] == 1` or
  `0 < next_spawn[idx] <= now and last_seen[idx] < next_spawn[idx]`.
  The `0 <` guard is needed: without it an unseen tile (`last_seen = -1`,
  `next_spawn = 0`) would always report a pearl.
- How old an `occ` value may be before it is ignored is decided by the caller.

Our own body is tracked exactly by `bots/botv1/selfbody.py`; friendly and enemy parts are raw observations aged by `last_seen`. See `2026-09-25-self-body-design.md` (planned, not implemented).

## Symmetry

*Not yet implemented.*

- `sym_candidates`: bitmask, bit 0 = x mirror, bit 1 = y mirror, bit 2 = rot 180. Starts at `0b111`.
- Precomputed per candidate `c`: `mirror[c][idx]` and `mirror_dir[c][d]`
  (x mirror swaps E/W, y mirror swaps N/S, rot 180 swaps both).

**Elimination.** After observing a tile, for each remaining candidate `c`, if the
mirror tile has also been seen (`last_seen >= 0`), compare:

- `spawns` and the four `edge` values (through `mirror_dir`), skipping any value
  that is still `0` (unknown) on either side;
- `next_spawn`, only when the mirror's stored value is still in the future
  (`> now`) — an expired value is stale and proves nothing.

Any mismatch clears bit `c`.

**Mirror fill.** Once exactly one candidate remains, every observation also
writes to the mirror tile:

- copied: `edge` / `portal_id` (via `set_edge`, so portals link too), `spawns`, `next_spawn`
- not copied: `pearl`, `occ`, `last_seen`

On the turn the symmetry is first resolved, run the mirror fill once over all
tiles already seen.

## Interface

```python
class Map:
    def __init__(self, w: int, h: int)
    def update(self, ct, round_num: int) -> None  # read ct.get_tiles(), apply all of the above
    def idx(self, x: int, y: int) -> int
    def xy(self, idx: int) -> tuple[int, int]
    def set_edge(self, idx: int, d: int, type: int, pid: int) -> None
    def probable_pearl(self, idx: int, now: int) -> bool
    def symmetry(self) -> int | None    # 0, 1, 2 or None while undecided (not yet implemented)
```

Arrays are public attributes so hot loops index them directly. The class uses
`__slots__`. Internal state: `_geo_nbr` (the wrapped geometric neighbour of
each slot, precomputed) and `_portals`.

The helper's `Direction` / `Team` / `EdgeType` enums are converted to ints
through lookup tables built on the first `update`, so the module imports
without the helper.

`update` per visible tile: write `last_seen`, `pearl`, `next_spawn`, `spawns`,
`occ`; call `set_edge` for its four edges; run symmetry elimination; mirror-fill
if the symmetry is known.

## Out of scope

- Sonar encoding of map data
- Dragon body tracking
- Pathfinding (only consumes `nbr`)

## Testing

*Not yet written.*

`tests/test_mapping.py`, using a small `.map` parser and a stub `ct` that serves
7×7 windows from the parsed ground truth.

1. Sweep the window over a whole map → static layer equals the file.
2. Every edge's two slots agree.
3. Each portal pair links correctly in all four slots; a lone endpoint gives `-2`.
4. Edges on the map border wrap to the opposite side.
5. `next_spawn` is absolute; `probable_pearl` flips when the round passes it.
6. The correct symmetry is detected on each map in `maps/`; after that, unseen
   mirror tiles have correct static data.
