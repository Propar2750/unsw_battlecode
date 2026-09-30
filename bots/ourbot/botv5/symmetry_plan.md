# Symmetry Detection & Mirror-Fill — Implementation Plan (v2)

Add symmetry inference to [`mapping.py`](file:///Users/rudraksh/Desktop/CP/unsw_battlecode/bots/ourbot/botv4/mapping.py) so the bot can detect the map's symmetry type from observed kelp/portal edges, then mirror-fill unseen tiles to double its effective exploration speed.

## Background

From [map-info.md](file:///Users/rudraksh/Desktop/CP/unsw_battlecode/documentation/official/map-info.md):
> Each map is guaranteed to be symmetric. This will either be via **vertical mirroring**, **horizontal mirroring**, or a **180 degree rotation**.

The map file format defines `SYMMETRY x | y | xy`:
- **`x`** = vertical mirror (left ↔ right)
- **`y`** = horizontal mirror (top ↔ bottom)
- **`xy`** = 180° rotation

Bots cannot query the symmetry — they must infer it from observations.

> [!IMPORTANT]
> **Symmetric portals do NOT share the same portal ID.** A portal at `(3, 2)` with ID 5 and its mirror at `(12, 2)` under SYM_X may have ID 9. Elimination compares **edge types only** (open/kelp/portal), never portal IDs. Mirror-fill cannot copy portal IDs across the mirror.

## Approach: Assume All, Disprove

Start with all 3 candidates alive (`0b111`). Each turn, compare what we see against what each symmetry predicts. If a tile and its mirror are both seen and their **static edge types** (open/kelp/portal) disagree under a candidate, that candidate is eliminated.

Only **edge types** and **spawn status** are used for elimination — they are static ground truth. Portal IDs are never compared.

## Portal ID Sentinel: `-2` = "portal exists, ID unknown"

A new sentinel value for `portal_id[]` to represent a portal whose existence is known (from mirror-fill or comms) but whose ID has not been observed yet.

| `portal_id` value | Meaning |
|---|---|
| `>= 0` | Portal with known ID |
| `-1` | Not a portal (or edge unknown) |
| **`-2`** | **Portal exists, but ID unknown** (from mirror-fill or comms) |

When a portal with `portal_id = -2` is later observed with its real ID, `set_edge` overwrites the `-2` and triggers normal portal linking.

### Compatibility with existing code

| Code path | Reads `portal_id`? | Affected by `-2`? |
|---|---|---|
| `set_edge` early-return | Yes: `portal_id[slot1] == pid` | `-2 != real_pid` → allows overwrite ✓ |
| `_register_portal` | Writes only | Never called for `-2` (mirror-fill bypasses `set_edge`) ✓ |
| Pathfinding | No (uses `nbr`) | N/A ✓ |
| Portal linking (`_portals` dict) | Via `_portals` dict | Dict stays clean — no `-2` key ✓ |

## Proposed Changes

### [MODIFY] [`mapping.py`](file:///Users/rudraksh/Desktop/CP/unsw_battlecode/bots/ourbot/botv4/mapping.py)

#### New Constants

```python
SYM_X  = 0    # bit 0: vertical mirror   (x, y) → (w-1-x, y)
SYM_Y  = 1    # bit 1: horizontal mirror  (x, y) → (x, h-1-y)
SYM_XY = 2    # bit 2: 180° rotation      (x, y) → (w-1-x, h-1-y)

PORTAL_ID_UNKNOWN = -2   # portal exists but ID not yet observed
```

#### New `__slots__` on Map

| Attribute | Type | Purpose |
|-----------|------|---------|
| `sym_candidates` | `int` | Bitmask `0b111` → surviving symmetry types |
| `_mirror_idx` | `list[list[int]]` | `[3][n]` — for each candidate `c`, `_mirror_idx[c][idx]` = the mirror tile index |
| `_mirror_dir` | `list[list[int]]` | `[3][4]` — for each candidate `c`, `_mirror_dir[c][d]` = the mirrored direction |
| `_sym_resolved_round` | `int` | Round when symmetry was first resolved, or `-1` |

#### `__init__` Changes

Pre-compute the 3 mirror tables during init:

```python
# Mirror index tables — _mirror_idx[c][idx] = mirror of idx under candidate c
_mirror_idx = [None, None, None]

# SYM_X: (x, y) → (w-1-x, y)
mx = [0] * n
for idx in range(n):
    x, y = idx % w, idx // w
    mx[idx] = y * w + (w - 1 - x)
_mirror_idx[SYM_X] = mx

# SYM_Y: (x, y) → (x, h-1-y)
my = [0] * n
for idx in range(n):
    x, y = idx % w, idx // w
    my[idx] = (h - 1 - y) * w + x
_mirror_idx[SYM_Y] = my

# SYM_XY: (x, y) → (w-1-x, h-1-y)
mxy = [0] * n
for idx in range(n):
    x, y = idx % w, idx // w
    mxy[idx] = (h - 1 - y) * w + (w - 1 - x)
_mirror_idx[SYM_XY] = mxy

# Mirror direction tables — _mirror_dir[c][d]
# SYM_X:  N→N, E→W, S→S, W→E   (swap E/W)
# SYM_Y:  N→S, E→E, S→N, W→W   (swap N/S)
# SYM_XY: N→S, E→W, S→N, W→E   (swap both)
_mirror_dir = [
    [N, W, S, E],    # SYM_X
    [S, E, N, W],    # SYM_Y
    [S, W, N, E],    # SYM_XY
]
```

> [!NOTE]
> The precomputation is O(3n) — on a 64×64 map that's 12,288 iterations, negligible compared to geo_nbr's existing cost.

#### `_try_eliminate(self, idx: int)` — New Method

Called for each newly-seen tile during `update`. For each surviving candidate bit in `sym_candidates`:

1. Compute `midx = _mirror_idx[c][idx]`
2. If `last_seen[midx] < 0`: the mirror tile hasn't been seen → can't compare → skip
3. Compare the 4 **edge types** (NOT portal IDs): for each direction `d`:
   - `md = _mirror_dir[c][d]`
   - `e1 = edge[idx * 4 + d]`
   - `e2 = edge[midx * 4 + md]`
   - If either is `0` (unknown): skip (can't prove anything)
   - If `e1 != e2`: **mismatch** → clear bit `c`; break
4. Compare `spawns`: if both are non-zero (`1` or `2`) and differ → clear bit `c`

```python
def _try_eliminate(self, idx: int) -> None:
    cands = self.sym_candidates
    if cands == 0 or (cands & (cands - 1)) == 0:
        return  # 0 or 1 candidate left — nothing to do

    edge = self.edge
    last_seen = self.last_seen
    spawns = self.spawns

    for c in range(3):
        bit = 1 << c
        if not (cands & bit):
            continue

        midx = self._mirror_idx[c][idx]
        if last_seen[midx] < 0:
            continue  # mirror not seen yet

        mismatch = False
        mirror_dir = self._mirror_dir[c]

        # Compare edge TYPES only — NOT portal IDs
        # (symmetric portals have different IDs)
        base = idx * 4
        mbase = midx * 4
        for d in range(4):
            e1 = edge[base + d]
            e2 = edge[mbase + mirror_dir[d]]
            if e1 == 0 or e2 == 0:
                continue  # unknown — can't prove anything
            if e1 != e2:
                mismatch = True
                break

        # Compare spawns (if edges didn't mismatch)
        if not mismatch:
            s1 = spawns[idx]
            s2 = spawns[midx]
            if s1 != 0 and s2 != 0 and s1 != s2:
                mismatch = True

        if mismatch:
            self.sym_candidates &= ~bit
            cands = self.sym_candidates
```

> [!IMPORTANT]
> Edge comparison uses `e1 != e2` where values are `1`=open, `2`=kelp, `3`=portal. Two portals with different IDs both have `edge = 3`, so they match correctly. Portal IDs are **never** compared during elimination.

#### `_mirror_fill_tile(self, idx: int)` — New Method

When exactly one candidate remains, copy static data from `idx` to its mirror. Open/kelp edges use `set_edge`; **portal edges are written directly** with `portal_id = -2` (unknown ID) and `nbr = -2` (unknown exit).

```python
def _mirror_fill_tile(self, idx: int) -> None:
    c = self.sym_candidates.bit_length() - 1  # 1→0, 2→1, 4→2
    midx = self._mirror_idx[c][idx]
    mirror_dir = self._mirror_dir[c]

    # Copy spawns
    if self.spawns[idx] != 0 and self.spawns[midx] == 0:
        self.spawns[midx] = self.spawns[idx]

    # Copy next_spawn (only if mirror is still unknown)
    if self.next_spawn[idx] != 0 and self.next_spawn[midx] == 0:
        self.next_spawn[midx] = self.next_spawn[idx]

    # Copy pearl_tiles membership
    if idx in self.pearl_tiles and midx not in self.pearl_tiles:
        self.pearl_tiles.add(midx)

    # Copy edges
    edge = self.edge
    portal_id = self.portal_id
    nbr = self.nbr
    geo = self._geo_nbr

    for d in range(4):
        slot = idx * 4 + d
        e = edge[slot]
        md = mirror_dir[d]
        mslot = midx * 4 + md
        if e == 0 or edge[mslot] != 0:
            continue  # nothing to copy, or mirror already known

        if e == 3:
            # ── Portal: write directly, ID unknown ──
            # Cannot call set_edge (we don't know the mirror portal's ID).
            # Write both slots of the physical edge with portal_id = -2.
            d2 = (md + 2) & 3
            idx2 = geo[mslot]
            slot2 = idx2 * 4 + d2
            edge[mslot] = 3
            edge[slot2] = 3
            portal_id[mslot] = PORTAL_ID_UNKNOWN    # -2
            portal_id[slot2] = PORTAL_ID_UNKNOWN     # -2
            nbr[mslot] = -2                          # unknown exit
            nbr[slot2] = -2                          # unknown exit
        else:
            # ── Open (1) or Kelp (2): normal set_edge ──
            self.set_edge(midx, md, e, -1)
```

> [!NOTE]
> Portal mirror-fill writes directly to `edge[]`, `portal_id[]`, `nbr[]` — bypassing `set_edge` and `_register_portal`. This keeps the `_portals` dict clean (no `-2` key entries). When the bot later sees the real portal, `set_edge` is called with the real ID, the early-return check sees `portal_id[slot] == -2 != real_pid`, so it proceeds to overwrite and triggers normal linking.

#### `_backfill_all_seen(self)` — New Method

Called once when the symmetry first resolves. Iterates all seen tiles and mirror-fills each:

```python
def _backfill_all_seen(self) -> None:
    last_seen = self.last_seen
    for idx in range(self.n):
        if last_seen[idx] >= 0:
            self._mirror_fill_tile(idx)
```

#### `symmetry(self)` → `int | None` — New Method

```python
def symmetry(self) -> int | None:
    c = self.sym_candidates
    if c == 1: return SYM_X
    if c == 2: return SYM_Y
    if c == 4: return SYM_XY
    return None
```

#### `update()` Changes

Capture `sym_candidates` as a local at the top, then at the **end** of the per-tile loop (after dynamic + static layer writes):

```python
# --- symmetry ---
if sym_cands != 0 and (sym_cands & (sym_cands - 1)) != 0:
    # Multiple candidates — try to eliminate
    self._try_eliminate(idx)

    # Check if we just resolved
    new_cands = self.sym_candidates
    if new_cands != sym_cands:
        sym_cands = new_cands
        if new_cands != 0 and (new_cands & (new_cands - 1)) == 0:
            self._sym_resolved_round = round_num
            self._backfill_all_seen()

elif sym_cands != 0:
    # Exactly one candidate — mirror-fill this tile
    self._mirror_fill_tile(idx)
```

---

## Data Flow: Portal Lifecycle

```
┌─────────────────────────────────────────────────────────────────────┐
│  1. Mirror-fill discovers portal at mirror tile                     │
│     edge[mslot] = 3, portal_id[mslot] = -2, nbr[mslot] = -2      │
│     (_portals dict untouched)                                       │
├─────────────────────────────────────────────────────────────────────┤
│  2. Sonar comms can also write portal_id = -2 for communicated      │
│     portals whose ID couldn't fit in the message                    │
├─────────────────────────────────────────────────────────────────────┤
│  3. Bot (or teammate) later visits the tile and sees the real edge  │
│     set_edge(midx, md, 3, real_pid) is called                      │
│     Early-return check: portal_id[slot] == -2 != real_pid → proceed │
│     _register_portal runs with real_pid → normal linking            │
│     portal_id[slot] = real_pid, nbr[slot] = linked destination     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## How Elimination Works in Practice

Consider a 16×16 map with `SYMMETRY y` (horizontal mirror):

```
Turn 1: Dragon at (3, 2) sees kelp on East edge of (3, 2).
        edge[(3,2), E] = 2 (kelp)

Turn 5: Dragon has also seen (3, 13) with open East edge.
        edge[(3,13), E] = 1 (open)

        Now checking SYM_Y: mirror of (3, 2) is (3, 13).
        mirror_dir[SYM_Y][E] = E.
        edge[(3,2), E] = 2 (kelp) vs edge[(3,13), E] = 1 (open)
        MISMATCH → SYM_Y eliminated!

        Checking SYM_X: mirror of (3, 2) is (12, 2).
        mirror_dir[SYM_X][E] = W.
        edge[(12,2), W] hasn't been seen (= 0) → skip.

        Checking SYM_XY: mirror of (3, 2) is (12, 13).
        mirror_dir[SYM_XY][E] = W.
        edge[(12,13), W] hasn't been seen (= 0) → skip.

        sym_candidates = 0b101 (SYM_X and SYM_XY remain)
```

On most maps, kelp walls are asymmetric enough that within 2-3 turns of seeing different parts of the map, all wrong candidates are eliminated.

### Edge Case: All Candidates Eliminated

Should never happen on a valid map. If it does (bug), `symmetry()` returns `None` and mirror-fill is disabled — safe fallback.

---

## Testing

### [NEW] Tests in [`tests/`](file:///Users/rudraksh/Desktop/CP/unsw_battlecode/bots/ourbot/botv4/tests/)

Using the existing `FakeCt` infrastructure:

1. **Mirror table correctness**: verify `_mirror_idx[c][_mirror_idx[c][idx]] == idx` (double-mirror = identity) for all `c`, `idx`.

2. **Direction mirror correctness**: verify `_mirror_dir[c][_mirror_dir[c][d]] == d` for all `c`, `d`.

3. **Elimination on known maps**: for each map in `maps/` with a `SYMMETRY` line, do a full sweep and verify `symmetry()` returns the correct type.

4. **Early elimination**: on a map with kelp, verify that wrong candidates are eliminated after only a few tiles are seen (not the whole map).

5. **Mirror-fill open/kelp**: after resolution, check that unseen mirror tiles have correct `edge` and `spawns`.

6. **Mirror-fill portal**: after resolution, verify mirror portal has `edge = 3`, `portal_id = -2`, `nbr = -2`. Then simulate seeing the real portal and verify `portal_id` upgrades to the real ID with proper linking.

7. **Spawns mirror-fill**: verify `next_spawn` and `pearl_tiles` are copied to the mirror.

---

## Cost Analysis

| Operation | When | Cost |
|-----------|------|------|
| Mirror table precompute | `__init__` | 3 × n iterations ≈ 12K on 64×64 |
| `_try_eliminate` per tile | Each tile, while >1 candidate | ≤ 3 candidates × 4 edges = 12 comparisons |
| `_mirror_fill_tile` per tile | Each tile, after resolution | 4 edge copies + 3 field copies |
| `_backfill_all_seen` once | On resolution turn | n iterations (once) |

Total per-turn overhead: **~600 extra comparisons** (49 tiles × 12) while undecided. Negligible.
