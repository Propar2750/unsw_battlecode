#!/usr/bin/env python3
"""Generates valid, symmetric, fair .map files for robustness testing.

    python3 arena/genmaps/generate.py            # writes the fixed set (seed 20260924) here
    python3 arena/genmaps/generate.py --seed 7 --out /tmp/maps --only g07,g09
    python3 arena/genmaps/generate.py --check arena/genmaps/*.map   # validate existing maps

Stdlib only. Every map follows documentation/official/map-files.md:

- `MAP w h` first (10 <= w, h <= 64, map-info.md), then `MAP_NAME`, `SYMMETRY`.
- `TILE x y minGap maxGap` for every tile (maxGap 0: never spawns), `TILE_COUNT` first.
- `EDGE index kind portalId`, only non-open edges. Rows of horizontal edges (a tile row's
  north side) alternate with rows of vertical edges (its west side), each row w + 1 long:
  north of (x, y) is index 2y(w+1) + x, west of (x, y) is (2y+1)(w+1) + x. A kelp edge on
  the wrap border is written at both of its indices (x = 0 and x = w, row 0 and row 2h),
  as the official editor does for arena.map. Portals never sit on the border (a portal
  written twice would give its id four edges) and never on a line of symmetry.
- `DRAGON team n x y ...`, head first, segments adjacent (never across kelp, a portal or
  the wrap border), no overlaps, length >= 2. Team B's dragons are the mirror images of
  team A's and the file alternates A, B, A, B so turn order is as fair as it can be.

Symmetry names, as the engine reads them (checked with a probe bot: mirrored tiles
report the same pearl countdown): `x` mirrors y (y -> h-1-y), `y` mirrors x
(x -> w-1-x), `xy` is the 180 degree rotation. Every feature (kelp, portals, spawn gaps,
dragons) is placed together with its mirror image, so the maps are fair in shape and in
pearl timing. Every open tile is reachable from every other (through portals counted),
checked by `validate`, which also re-checks symmetry, portal pairing and dragon shapes.

Map styles (combined per map in SPECS): open ground with scattered kelp, a symmetric
spanning-tree maze (braid = share of extra openings, so 0 is a perfect maze full of dead
ends), rooms with doors, 1-wide corridor lattices, combs of dead-end pockets, pillars,
kelp on the wrap border, portal clusters, and regions joined only by portals.
"""
from __future__ import annotations

import argparse
import random
import sys
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20260924
N, E, S, W = 0, 1, 2, 3
DX = (0, 1, 0, -1)
DY = (-1, 0, 1, 0)
MIN_SIZE, MAX_SIZE = 10, 64


# ---------------------------------------------------------------- geometry

def side_edge(x: int, y: int, d: int, w: int, h: int) -> tuple:
    """The canonical edge key on side d of tile (x, y): ('H', x, y) is the north side of
    (x, y), ('V', x, y) its west side; coordinates wrapped onto the board."""
    if d == N:
        return ("H", x, y)
    if d == S:
        return ("H", x, (y + 1) % h)
    if d == W:
        return ("V", x, y)
    return ("V", (x + 1) % w, y)


def on_border(e: tuple) -> bool:
    t, x, y = e
    return (t == "V" and x == 0) or (t == "H" and y == 0)


def mirror_tile(sym: str, x: int, y: int, w: int, h: int) -> tuple:
    if sym == "y":
        return (w - 1 - x, y)
    if sym == "x":
        return (x, h - 1 - y)
    return (w - 1 - x, h - 1 - y)


def mirror_edge(sym: str, e: tuple, w: int, h: int) -> tuple:
    t, x, y = e
    if sym in ("y", "xy"):
        x, y = ((w - 1 - x) if t == "H" else (w - x) % w), y
    if sym in ("x", "xy"):
        x, y = x, ((h - y) % h if t == "H" else h - 1 - y)
    return (t, x, y)


def edge_indices(e: tuple, w: int, h: int) -> list:
    """File indices of an edge; a border edge has two (both written for kelp)."""
    t, x, y = e
    stride = w + 1
    if t == "H":
        out = [2 * y * stride + x]
        if y == 0:
            out.append(2 * h * stride + x)
    else:
        out = [(2 * y + 1) * stride + x]
        if x == 0:
            out.append((2 * y + 1) * stride + w)
    return out


def edge_from_index(i: int, w: int, h: int) -> tuple:
    row, x = divmod(i, w + 1)
    if row % 2 == 0:
        return ("H", x % w, (row // 2) % h)
    return ("V", x % w, row // 2)


# ---------------------------------------------------------------- the map model

class Map:
    """A map under construction: kelp edges, portal edges (edge -> id), spawn gaps and
    dragons. Every mutator applies the symmetry itself."""

    def __init__(self, name: str, w: int, h: int, sym: str, rng: random.Random):
        assert MIN_SIZE <= w <= MAX_SIZE and MIN_SIZE <= h <= MAX_SIZE
        assert sym in ("x", "y", "xy")
        self.name, self.w, self.h, self.sym, self.rng = name, w, h, sym, rng
        self.kelp: set = set()
        self.portal: dict = {}          # edge -> portal id
        self.gaps: dict = {}            # (x, y) -> (min, max)
        self.dragons: list = []         # (team, [(x, y), ...]) in file order
        self.next_pid = 0

    # --- edges
    def orbit(self, e: tuple) -> set:
        return {e, mirror_edge(self.sym, e, self.w, self.h)}

    def all_edges(self):
        for y in range(self.h):
            for x in range(self.w):
                yield ("H", x, y)
                yield ("V", x, y)

    def add_kelp(self, e: tuple) -> None:
        for m in self.orbit(e):
            if m not in self.portal:
                self.kelp.add(m)

    def remove_kelp(self, e: tuple) -> None:
        for m in self.orbit(e):
            self.kelp.discard(m)

    def wall(self, x: int, y: int, d: int) -> None:
        self.add_kelp(side_edge(x % self.w, y % self.h, d, self.w, self.h))

    def on_sym_line(self, e: tuple) -> bool:
        return mirror_edge(self.sym, e, self.w, self.h) == e

    def portal_ok(self, e: tuple) -> bool:
        return (not on_border(e) and not self.on_sym_line(e) and e not in self.kelp
                and e not in self.portal)

    def add_portal_pair(self, a: tuple, b: tuple | None = None) -> bool:
        """Links a with b (same orientation), and mirror(a) with mirror(b). Without b,
        a is linked to its own mirror image. False (nothing added) if any end is
        unusable or the four ends are not distinct."""
        ma = mirror_edge(self.sym, a, self.w, self.h)
        if b is None:
            ends = [a, ma]
            if len(set(ends)) != 2 or not all(self.portal_ok(e) for e in ends):
                return False
            self.portal[a] = self.portal[ma] = self.next_pid
            self.next_pid += 1
            return True
        if a[0] != b[0]:
            return False
        mb = mirror_edge(self.sym, b, self.w, self.h)
        ends = [a, b, ma, mb]
        if len(set(ends)) != 4 or not all(self.portal_ok(e) for e in ends):
            return False
        self.portal[a] = self.portal[b] = self.next_pid
        self.portal[ma] = self.portal[mb] = self.next_pid + 1
        self.next_pid += 2
        return True

    # --- movement (the engine's rules, kelp-and-portals.md / execution-order.md)
    def dest(self, x: int, y: int, d: int):
        e = side_edge(x, y, d, self.w, self.h)
        if e in self.kelp:
            return None
        pid = self.portal.get(e)
        if pid is None:
            return ((x + DX[d]) % self.w, (y + DY[d]) % self.h)
        other = next(o for o, p in self.portal.items() if p == pid and o != e)
        t, ox, oy = other
        if t == "V":    # west side of (ox, oy): east exits onto it, west exits onto (ox-1, oy)
            return (ox, oy) if d == E else ((ox - 1) % self.w, oy)
        return (ox, oy) if d == S else (ox, (oy - 1) % self.h)

    def neighbours(self, x: int, y: int):
        for d in (N, E, S, W):
            nb = self.dest(x, y, d)
            if nb is not None:
                yield nb

    def components(self) -> list:
        seen, comps = set(), []
        for y in range(self.h):
            for x in range(self.w):
                if (x, y) in seen:
                    continue
                comp, q = [], deque([(x, y)])
                seen.add((x, y))
                while q:
                    c = q.popleft()
                    comp.append(c)
                    for nb in self.neighbours(*c):
                        if nb not in seen:
                            seen.add(nb)
                            q.append(nb)
                comps.append(comp)
        return comps

    def connect(self) -> None:
        """Removes kelp (in symmetric pairs) until every tile is reachable."""
        for _ in range(10 * self.w * self.h):
            comps = self.components()
            if len(comps) == 1:
                return
            where = {}
            for i, comp in enumerate(comps):
                for c in comp:
                    where[c] = i
            small = min(comps, key=len)
            cands = []
            for (x, y) in small:
                for d in (N, E, S, W):
                    e = side_edge(x, y, d, self.w, self.h)
                    nb = ((x + DX[d]) % self.w, (y + DY[d]) % self.h)
                    if e in self.kelp and where[nb] != where[(x, y)]:
                        cands.append(e)
            if not cands:
                raise RuntimeError(f"{self.name}: cannot connect a region")
            self.remove_kelp(self.rng.choice(cands))
        raise RuntimeError(f"{self.name}: connect did not converge")

    # --- spawns
    def set_gap(self, x: int, y: int, lo: int, hi: int) -> None:
        for m in {(x, y), mirror_tile(self.sym, x, y, self.w, self.h)}:
            self.gaps[m] = (lo, hi)

    # --- dragons
    def occupied(self) -> set:
        return {c for _, segs in self.dragons for c in segs}

    def free_exits(self, x: int, y: int, taken: set) -> int:
        return sum(1 for nb in self.neighbours(x, y) if nb not in taken)

    def place_dragon(self, length: int, coil: float = 0.0, region=None, tries: int = 400,
                     min_exits: int = 1, keep_off: int = 2) -> bool:
        """Adds a team A dragon of `length` and its team B mirror. The body is a random
        self-avoiding walk from the head over plain open edges (no kelp, portal or wrap
        between segments); `coil` is the chance of turning towards the body each step
        (1.0 winds it up tight). `region(x, y)` limits the head's position. The head
        needs `min_exits` free steps; no segment may lie within `keep_off` tiles of its
        own mirror image (so the two teams do not start touching)."""
        w, h = self.w, self.h
        taken = self.occupied()
        for _ in range(tries):
            hx, hy = self.rng.randrange(w), self.rng.randrange(h)
            if region is not None and not region(hx, hy):
                continue
            segs = [(hx, hy)]
            ok = (hx, hy) not in taken
            heading = self.rng.randrange(4)
            while ok and len(segs) < length:
                x, y = segs[-1]
                order = [heading, (heading + 1) % 4, (heading + 3) % 4]
                if self.rng.random() < coil:
                    order = [(heading + 1) % 4, heading, (heading + 3) % 4]
                    if self.rng.random() < 0.5:
                        order = [(heading + 3) % 4, heading, (heading + 1) % 4]
                else:
                    self.rng.shuffle(order)
                moved = False
                for d in order:
                    nx, ny = x + DX[d], y + DY[d]
                    if not (0 <= nx < w and 0 <= ny < h):
                        continue
                    e = side_edge(x, y, d, w, h)
                    if e in self.kelp or e in self.portal:
                        continue
                    if (nx, ny) in taken or (nx, ny) in segs:
                        continue
                    segs.append((nx, ny))
                    heading = d
                    moved = True
                    break
                ok = moved
            if not ok:
                continue
            mirror = [mirror_tile(self.sym, x, y, w, h) for x, y in segs]
            if set(mirror) & (taken | set(segs)):
                continue
            if keep_off and any(abs(a[0] - b[0]) + abs(a[1] - b[1]) <= keep_off
                                for a in segs for b in mirror):
                continue
            both = taken | set(segs) | set(mirror)
            if self.free_exits(hx, hy, both - {(hx, hy)}) < min_exits:
                continue
            self.dragons.append((0, segs))
            self.dragons.append((1, mirror))
            return True
        return False

    # --- output
    def text(self) -> str:
        w, h = self.w, self.h
        lines = [f"MAP {w} {h}", f"MAP_NAME {self.name}", f"SYMMETRY {self.sym}"]
        tiles = [f"TILE {x} {y} {lo} {hi}" for (x, y), (lo, hi) in sorted(self.gaps.items(), key=lambda t: (t[0][1], t[0][0]))]
        lines.append(f"TILE_COUNT {len(tiles)}")
        lines += tiles
        edges = []
        for e in sorted(self.kelp):
            for i in edge_indices(e, w, h):
                edges.append((i, 1, -1))
        for e, pid in sorted(self.portal.items()):
            edges.append((edge_indices(e, w, h)[0], 2, pid))
        edges.sort()
        lines.append(f"EDGE_COUNT {len(edges)}")
        lines += [f"EDGE {i} {k} {p}" for i, k, p in edges]
        lines.append(f"DRAGON_COUNT {len(self.dragons)}")
        for team, segs in self.dragons:
            lines.append(f"DRAGON {team} {len(segs)} " + " ".join(f"{x} {y}" for x, y in segs))
        return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- features

def f_scatter(m: Map, density: float) -> None:
    for e in list(m.all_edges()):
        if m.rng.random() < density / 2:
            m.add_kelp(e)


def f_maze(m: Map, braid: float, box=None) -> None:
    """Walls every edge inside `box` (x0, y0, x1, y1; default the whole board), then
    carves a symmetric spanning tree (randomised Kruskal, each opening mirrored) and
    reopens a `braid` share of the remaining walls. braid 0 leaves long dead ends."""
    w, h = m.w, m.h
    x0, y0, x1, y1 = box or (0, 0, w, h)
    inside = lambda x, y: x0 <= x < x1 and y0 <= y < y1
    cells = [(x, y) for y in range(y0, y1) for x in range(x0, x1)]
    walls = []
    for x, y in cells:
        for d in (E, S):
            nx, ny = (x + DX[d]) % w, (y + DY[d]) % h
            if inside(nx, ny) or box is None:
                e = side_edge(x, y, d, w, h)
                walls.append((e, (x, y), (nx, ny)))
                m.add_kelp(e)
    parent = {}

    def find(c):
        parent.setdefault(c, c)
        while parent[c] != c:
            parent[c] = parent[parent[c]]
            c = parent[c]
        return c

    m.rng.shuffle(walls)
    for e, a, b in walls:
        if e not in m.kelp:
            continue
        if find(a) != find(b):
            m.remove_kelp(e)
            parent[find(a)] = find(b)
            ma = mirror_tile(m.sym, *a, w, h)
            mb = mirror_tile(m.sym, *b, w, h)
            parent[find(ma)] = find(mb)
        elif m.rng.random() < braid:
            m.remove_kelp(e)


def f_rooms(m: Map, count: int, min_size: int = 4, max_size: int = 9, doors: int = 2) -> None:
    w, h = m.w, m.h
    for _ in range(count):
        rw, rh = m.rng.randint(min_size, max_size), m.rng.randint(min_size, max_size)
        rx, ry = m.rng.randrange(w), m.rng.randrange(h)
        border = []
        for i in range(rw):
            border.append((rx + i, ry, N))
            border.append((rx + i, ry + rh - 1, S))
        for j in range(rh):
            border.append((rx, ry + j, W))
            border.append((rx + rw - 1, ry + j, E))
        for x, y, d in border:
            m.wall(x, y, d)
        for x, y, d in m.rng.sample(border, min(doors, len(border))):
            m.remove_kelp(side_edge(x % w, y % h, d, w, h))


def f_corridors(m: Map, spacing: int, gap_every: int) -> None:
    """Parallel kelp walls every `spacing` rows, each broken every ~gap_every tiles:
    long 1-wide (spacing 2) or 2-wide corridors."""
    w, h = m.w, m.h
    for y in range(1, h, spacing):
        for x in range(w):
            if m.rng.randrange(gap_every) != 0:
                m.add_kelp(("H", x, y))


def f_combs(m: Map, count: int, depth: int) -> None:
    """Dead-end pockets: a U of kelp `depth` deep and one tile wide, open at one end."""
    w, h = m.w, m.h
    for _ in range(count):
        x, y = m.rng.randrange(w), m.rng.randrange(h)
        vertical = m.rng.random() < 0.5
        for k in range(depth):
            if vertical:
                m.wall(x, y + k, W)
                m.wall(x, y + k, E)
            else:
                m.wall(x + k, y, N)
                m.wall(x + k, y, S)
        if vertical:
            m.wall(x, y + depth - 1, S)
        else:
            m.wall(x + depth - 1, y, E)


def f_pillars(m: Map, count: int) -> None:
    w, h = m.w, m.h
    for _ in range(count):
        x, y = m.rng.randrange(w), m.rng.randrange(h)
        for d in (N, E, S, W):
            m.wall(x, y, d)     # a sealed tile: connect() reopens one side if needed


def f_border_kelp(m: Map, share: float) -> None:
    """Kelp on the wrap borders (x = 0 and y = 0 lines), written at both indices."""
    for y in range(m.h):
        if m.rng.random() < share:
            m.add_kelp(("V", 0, y))
    for x in range(m.w):
        if m.rng.random() < share:
            m.add_kelp(("H", x, 0))


def f_divide(m: Map, axis: str) -> None:
    """A full kelp wall across the board through the middle (and along the wrap border),
    so the halves meet only through portals added afterwards."""
    w, h = m.w, m.h
    if axis == "v":
        for y in range(h):
            m.add_kelp(("V", w // 2, y))
            m.add_kelp(("V", 0, y))
    else:
        for x in range(w):
            m.add_kelp(("H", x, h // 2))
            m.add_kelp(("H", x, 0))


def f_portals(m: Map, pairs: int, self_mirror_share: float = 0.3, near: int | None = None) -> int:
    """Adds up to `pairs` portal links: some join an edge with its own mirror image, the
    rest are quads (a-b and mirror(a)-mirror(b)). `near` puts both ends of a quad within
    that many tiles of each other (portal clusters)."""
    w, h = m.w, m.h
    made = 0
    for _ in range(pairs * 60):
        if made >= pairs:
            break
        t = m.rng.choice("HV")
        a = (t, m.rng.randrange(w), m.rng.randrange(h))
        if m.rng.random() < self_mirror_share:
            made += m.add_portal_pair(a)
            continue
        if near:
            b = (t, (a[1] + m.rng.randint(-near, near)) % w, (a[2] + m.rng.randint(-near, near)) % h)
        else:
            b = (t, m.rng.randrange(w), m.rng.randrange(h))
        made += m.add_portal_pair(a, b)
    return made


def gaps_uniform(m: Map, lo: int, hi: int, never: float = 0.0) -> None:
    for y in range(m.h):
        for x in range(m.w):
            if (x, y) in m.gaps and m.gaps[(x, y)] != (0, 0):
                continue
            if m.rng.random() < never:
                m.set_gap(x, y, 0, 0)
            else:
                a = m.rng.randint(lo, hi)
                b = m.rng.randint(lo, hi)
                m.set_gap(x, y, min(a, b), max(a, b))


def gaps_zones(m: Map, rich: tuple, poor: tuple, radius_share: float) -> None:
    """Rich spawns near the centre and the mirrored quarter points, poor elsewhere."""
    w, h = m.w, m.h
    r = radius_share * min(w, h)
    centres = [(w / 2, h / 2), (w / 4, h / 4), (3 * w / 4, 3 * h / 4)]
    for y in range(h):
        for x in range(w):
            lo, hi = poor
            for cx, cy in centres:
                if abs(x + 0.5 - cx) + abs(y + 0.5 - cy) <= r:
                    lo, hi = rich
            m.gaps[(x, y)] = (lo, hi)
    for y in range(h):          # enforce symmetry: take the smaller-index tile's values
        for x in range(w):
            mx, my = mirror_tile(m.sym, x, y, w, h)
            if (my, mx) < (y, x):
                m.gaps[(x, y)] = m.gaps[(mx, my)]


# ---------------------------------------------------------------- validation

def validate(text: str) -> list:
    """Problems with a .map file's text (empty list: valid). Checks the format rules of
    map-files.md and map-info.md, symmetry of kelp/portals/gaps/dragons, portal pairing
    (exactly two edges per id, same orientation, off the border), dragon shapes, and
    that every tile is reachable."""
    errs = []
    lines = [ln.split() for ln in text.splitlines() if ln.strip()]
    if not lines or lines[0][0] != "MAP":
        return ["MAP must come first"]
    w, h = int(lines[0][1]), int(lines[0][2])
    if not (MIN_SIZE <= w <= MAX_SIZE and MIN_SIZE <= h <= MAX_SIZE):
        errs.append(f"size {w}x{h} outside 10..64")
    sym = None
    tiles, edges, dragons = {}, [], []
    counts = {}
    for p in lines[1:]:
        k = p[0]
        if k == "SYMMETRY":
            sym = p[1]
        elif k in ("TILE_COUNT", "EDGE_COUNT", "DRAGON_COUNT"):
            counts[k] = int(p[1])
        elif k == "TILE":
            x, y, lo, hi = map(int, p[1:5])
            if not (0 <= x < w and 0 <= y < h) or (x, y) in tiles:
                errs.append(f"bad/duplicate tile {x},{y}")
            if hi != 0 and not (1 <= lo <= hi):
                errs.append(f"bad gaps {lo},{hi} at {x},{y}")
            tiles[(x, y)] = (lo, hi)
        elif k == "EDGE":
            edges.append(tuple(map(int, p[1:4])))
        elif k == "DRAGON":
            team, n = int(p[1]), int(p[2])
            c = list(map(int, p[3:]))
            if len(c) != 2 * n or n < 2 or team not in (0, 1):
                errs.append(f"bad dragon line {p}")
                continue
            dragons.append((team, [(c[2 * i], c[2 * i + 1]) for i in range(n)]))
    if counts.get("TILE_COUNT") != len(tiles):
        errs.append("TILE_COUNT mismatch")
    if counts.get("EDGE_COUNT") != len(edges):
        errs.append("EDGE_COUNT mismatch")
    if counts.get("DRAGON_COUNT") != len(dragons):
        errs.append("DRAGON_COUNT mismatch")
    m = Map("check", max(w, MIN_SIZE), max(h, MIN_SIZE), sym or "xy", random.Random(0))
    m.w, m.h = w, h
    limit = (2 * h + 1) * (w + 1)
    seen_idx = set()
    for i, kind, pid in edges:
        if not 0 <= i < limit or i in seen_idx:
            errs.append(f"edge index {i} out of range or repeated")
            continue
        seen_idx.add(i)
        e = edge_from_index(i, w, h)
        if kind == 1:
            if pid != -1:
                errs.append(f"kelp {i} with portal id {pid}")
            m.kelp.add(e)
        elif kind == 2:
            if pid < 0 or on_border(e):
                errs.append(f"portal {i} bad id or on the border")
            m.portal[e] = pid
        elif kind != 0:
            errs.append(f"edge {i} kind {kind}")
    ids = {}
    for e, pid in m.portal.items():
        ids.setdefault(pid, []).append(e)
    for pid, es in ids.items():
        if len(es) != 2 or es[0][0] != es[1][0]:
            errs.append(f"portal id {pid}: {es}")
    if m.kelp & set(m.portal):
        errs.append("an edge is both kelp and portal")
    if errs:
        return errs
    if sym:
        for e in m.kelp:
            if mirror_edge(sym, e, w, h) not in m.kelp:
                errs.append(f"kelp {e} not symmetric")
                break
        for e, pid in m.portal.items():
            me = mirror_edge(sym, e, w, h)
            if me not in m.portal:
                errs.append(f"portal {e} not symmetric")
                break
            a, b = ids[pid]
            partner = b if a == e else a
            if m.portal[mirror_edge(sym, partner, w, h)] != m.portal[me]:
                errs.append(f"portal {pid}: mirror images are not linked to each other")
                break
        for pid, (a, b) in ids.items():
            if (mirror_edge(sym, a, w, h) == a) != (mirror_edge(sym, b, w, h) == b):
                errs.append(f"portal {pid}: one end on the symmetry line, one off")
        for (x, y), g in tiles.items():
            if tiles.get(mirror_tile(sym, x, y, w, h), (0, 0)) != g:
                errs.append(f"gaps at {x},{y} not symmetric")
                break
        a = sorted(sorted(s) for t, s in dragons if t == 0)
        b = sorted(sorted(mirror_tile(sym, x, y, w, h) for x, y in s) for t, s in dragons if t == 1)
        if a != b:
            errs.append("dragons not symmetric")
    occupied = set()
    for team, segs in dragons:
        for i, (x, y) in enumerate(segs):
            if not (0 <= x < w and 0 <= y < h):
                errs.append(f"segment {x},{y} off the board")
            if (x, y) in occupied:
                errs.append(f"segment {x},{y} overlaps")
            occupied.add((x, y))
            if i:
                px, py = segs[i - 1]
                if abs(px - x) + abs(py - y) != 1:
                    errs.append(f"segments {px},{py} and {x},{y} not adjacent")
    comps = m.components()
    if len(comps) != 1:
        errs.append(f"{len(comps)} disconnected regions (sizes {sorted(len(c) for c in comps)[:5]})")
    return errs


# ---------------------------------------------------------------- the fixed set

def build(spec: dict, seed: int) -> Map:
    rng = random.Random(f"{seed}-{spec['name']}")
    m = Map(spec["name"], spec["w"], spec["h"], spec["sym"], rng)
    for feat, args in spec.get("features", []):
        FEATURES[feat](m, *args)
    m.connect()
    for feat, args in spec.get("portals", []):
        FEATURES[feat](m, *args)
    m.connect()                          # a portal replaces an open edge: reconnect if it cut a pocket off
    gap = spec.get("gaps", ("uniform", (1, 60, 0.1)))
    GAPS[gap[0]](m, *gap[1])
    for d in spec["dragons"]:
        length, coil = d["len"], d.get("coil", 0.0)
        for _ in range(d.get("count", 1)):
            if not m.place_dragon(length, coil, min_exits=d.get("exits", 1)):
                raise RuntimeError(f"{m.name}: could not place a dragon of length {length}")
    order = []                           # alternate A, B, A, B (placement pairs already do)
    for i in range(0, len(m.dragons), 2):
        order += [m.dragons[i], m.dragons[i + 1]]
    m.dragons = order
    return m


FEATURES = {
    "scatter": f_scatter, "maze": f_maze, "rooms": f_rooms, "corridors": f_corridors,
    "combs": f_combs, "pillars": f_pillars, "border": f_border_kelp, "divide": f_divide,
    "portals": f_portals,
}
GAPS = {"uniform": gaps_uniform, "zones": gaps_zones}

SPECS = [
    {"name": "g01_tiny_open", "w": 10, "h": 10, "sym": "xy",
     "features": [("scatter", (0.06,))], "gaps": ("uniform", (5, 30, 0.0)),
     "dragons": [{"len": 3}]},
    {"name": "g02_tiny_maze", "w": 10, "h": 10, "sym": "y",
     "features": [("maze", (0.15,))], "gaps": ("uniform", (3, 25, 0.0)),
     "dragons": [{"len": 2, "count": 2}]},
    {"name": "g03_small_portals", "w": 12, "h": 12, "sym": "xy",
     "features": [("scatter", (0.12,))], "portals": [("portals", (6, 0.3))],
     "gaps": ("uniform", (4, 40, 0.1)), "dragons": [{"len": 3, "count": 2}]},
    {"name": "g04_thin_tall", "w": 10, "h": 64, "sym": "x",
     "features": [("corridors", (3, 4)), ("scatter", (0.05,))], "portals": [("portals", (4, 0.5))],
     "gaps": ("uniform", (10, 80, 0.1)), "dragons": [{"len": 4, "count": 3}]},
    {"name": "g05_thin_wide", "w": 64, "h": 10, "sym": "y",
     "features": [("scatter", (0.15,)), ("combs", (6, 3))], "portals": [("portals", (6, 0.3))],
     "gaps": ("uniform", (8, 70, 0.2)), "dragons": [{"len": 3, "count": 3}]},
    {"name": "g06_max_open", "w": 64, "h": 64, "sym": "xy",
     "features": [("scatter", (0.02,))], "gaps": ("uniform", (20, 120, 0.05)),
     "dragons": [{"len": 2, "count": 3}, {"len": 4, "count": 3}, {"len": 6, "count": 2}]},
    {"name": "g07_max_maze", "w": 64, "h": 64, "sym": "x",
     "features": [("maze", (0.35,))], "portals": [("portals", (10, 0.3))],
     "gaps": ("uniform", (30, 200, 0.1)), "dragons": [{"len": 3, "count": 4}]},
    {"name": "g08_rooms", "w": 40, "h": 40, "sym": "xy",
     "features": [("rooms", (10, 4, 10, 2))], "portals": [("portals", (8, 0.2, 6))],
     "gaps": ("zones", ((5, 25), (40, 160), 0.2)), "dragons": [{"len": 4, "count": 3}]},
    {"name": "g09_portal_heavy", "w": 32, "h": 32, "sym": "y",
     "features": [("scatter", (0.05,))], "portals": [("portals", (26, 0.3))],
     "gaps": ("uniform", (5, 60, 0.05)), "dragons": [{"len": 3, "count": 4}]},
    {"name": "g10_corridors", "w": 30, "h": 20, "sym": "xy",
     "features": [("corridors", (2, 7))], "portals": [("portals", (4, 0.5))],
     "gaps": ("uniform", (5, 50, 0.0)), "dragons": [{"len": 3, "count": 2}]},
    {"name": "g11_coils", "w": 20, "h": 20, "sym": "x",
     "features": [("scatter", (0.08,))], "gaps": ("uniform", (5, 40, 0.1)),
     "dragons": [{"len": 10, "coil": 0.9, "count": 2}, {"len": 8, "coil": 1.0, "exits": 0}]},
    {"name": "g12_sparse_pearls", "w": 48, "h": 36, "sym": "xy",
     "features": [("scatter", (0.06,)), ("pillars", (20,))],
     "gaps": ("zones", ((60, 150), (150, 400), 0.15)), "dragons": [{"len": 3, "count": 3}]},
    {"name": "g13_rich_pearls", "w": 24, "h": 24, "sym": "y",
     "features": [("rooms", (4, 4, 7, 2))], "gaps": ("uniform", (1, 5, 0.0)),
     "dragons": [{"len": 2, "count": 2}]},
    {"name": "g14_many_dragons", "w": 32, "h": 32, "sym": "xy",
     "features": [("scatter", (0.08,))], "portals": [("portals", (4, 0.5))],
     "gaps": ("uniform", (5, 50, 0.05)), "dragons": [{"len": 2, "count": 8}, {"len": 3, "count": 4}]},
    {"name": "g15_long_dragons", "w": 36, "h": 36, "sym": "x",
     "features": [("scatter", (0.04,)), ("combs", (8, 4))],
     "gaps": ("uniform", (10, 60, 0.1)), "dragons": [{"len": 20, "coil": 0.7, "count": 2}]},
    {"name": "g16_odd_maze", "w": 33, "h": 17, "sym": "xy",
     "features": [("maze", (0.25,))], "portals": [("portals", (8, 0.3))],
     "gaps": ("uniform", (5, 60, 0.1)), "dragons": [{"len": 3, "count": 3}]},
    {"name": "g17_deadends", "w": 28, "h": 28, "sym": "y",
     "features": [("combs", (40, 5)), ("scatter", (0.03,))],
     "gaps": ("uniform", (3, 30, 0.0)), "dragons": [{"len": 4, "count": 3}]},
    {"name": "g18_border_kelp", "w": 20, "h": 30, "sym": "x",
     "features": [("border", (0.7,)), ("scatter", (0.1,))], "portals": [("portals", (6, 0.3))],
     "gaps": ("uniform", (5, 50, 0.1)), "dragons": [{"len": 3, "count": 2}]},
    {"name": "g19_portal_islands", "w": 40, "h": 24, "sym": "xy",
     "features": [("divide", ("v",)), ("scatter", (0.05,))], "portals": [("portals", (8, 0.0))],
     "gaps": ("uniform", (5, 60, 0.1)), "dragons": [{"len": 3, "count": 3}]},
    {"name": "g20_huge_portal_maze", "w": 64, "h": 48, "sym": "y",
     "features": [("maze", (0.3,))], "portals": [("portals", (30, 0.3))],
     "gaps": ("uniform", (10, 90, 0.1)), "dragons": [{"len": 4, "count": 6}]},
    {"name": "g21_pillars_perfect_maze", "w": 26, "h": 26, "sym": "x",
     "features": [("maze", (0.0,))], "portals": [("portals", (3, 0.5))],
     "gaps": ("uniform", (5, 40, 0.0)), "dragons": [{"len": 3, "count": 2}]},
    {"name": "g22_crowded_small", "w": 14, "h": 14, "sym": "y",
     "features": [("scatter", (0.1,))], "portals": [("portals", (2, 0.5))],
     "gaps": ("uniform", (2, 20, 0.0)), "dragons": [{"len": 2, "count": 6}]},
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out", default=str(HERE))
    ap.add_argument("--only", default="", help="comma-separated name prefixes (e.g. g07,g09)")
    ap.add_argument("--check", nargs="*", help="validate these .map files instead of generating")
    args = ap.parse_args(argv)
    if args.check is not None:
        bad = 0
        for f in args.check:
            errs = validate(Path(f).read_text())
            print(f"{f}: {'ok' if not errs else '; '.join(errs[:5])}")
            bad += bool(errs)
        return 1 if bad else 0
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    only = [p for p in args.only.split(",") if p]
    for spec in SPECS:
        if only and not any(spec["name"].startswith(p) for p in only):
            continue
        m = build(spec, args.seed)
        text = m.text()
        errs = validate(text)
        if errs:
            print(f"{spec['name']}: INVALID: {errs[:5]}", file=sys.stderr)
            return 1
        (out / f"{spec['name']}.map").write_text(text)
        print(f"{spec['name']}: {m.w}x{m.h} sym={m.sym} kelp={len(m.kelp)} "
              f"portals={len(m.portal) // 2} dragons={len(m.dragons)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
