"""WorldMap: the single persistent store of everything this dragon has ever seen.

One instance lives for the whole process. `vision.observe` writes into it once per
turn; every other module reads from it. All arrays are flat Python lists indexed by
tile index (size n = w*h) or by slot (size 4n, slot = idx*4 + d), so hot loops can
index them directly and the layout ports unchanged to numpy or C++.

Static layer (never goes stale once written):
    edge[slot]       EDGE_UNKNOWN / EDGE_OPEN / EDGE_KELP / EDGE_PORTAL
    portal_id[slot]  the portal id, or -1
    nbr[slot]        destination tile when stepping across that edge:
                     >= 0 a tile index, NBR_BLOCKED for kelp, NBR_UNLINKED for a
                     portal whose far end has not been seen yet.
                     Unknown edges are optimistic: they point at the geometric neighbour.
    spawns[idx]      SPAWN_UNKNOWN / SPAWN_YES / SPAWN_NEVER
    mirrored[idx]    1 while the tile's static data (its four edges and spawns) is only
                     inferred from its mirror image (symmetry.py) and the tile itself has
                     never been in view; 0 otherwise. Real sight of such a tile is checked
                     against the inferred data (confirm_tile_edges) and clears the flag.
    portal_slots     canonical slots (the N or W side) of every portal edge known, real or
                     mirrored. A mirrored portal edge has portal_id -1 until it is seen.

Symmetry (written by symmetry.SymmetryTracker, which infers it; storage lives here):
    mirror_tab       None, or the resolved symmetry's tile map (mirror_tab[idx] = mirror tile)
    mirror_perm      the matching direction map (mirror_perm[d] = the mirrored direction)
    Once set, portal links follow the symmetry too (relink_portals): the mirror image of a
    linked pair is a linked pair, whatever its ids.

Dynamic layer (the 49 visible tiles are overwritten every turn; nothing is aged,
staleness is decided at read time with last_seen):
    last_seen[idx]   round the tile was last in view, -1 never
    pearl[idx]       1 if a pearl was on it when last seen
    next_spawn[idx]  absolute round of the next spawn attempt; 0 unknown; -1 never
    occ[idx]         0 empty when last seen, else a packed dragon part (see pack_part)
    fresh            tiles seen for the first time since the symmetry tracker last read it
                     (each tile enters once, so it holds at most n entries without a tracker)
"""
from .geometry import DIRS, build_step_table, check_size, opposite, step

EDGE_UNKNOWN, EDGE_OPEN, EDGE_KELP, EDGE_PORTAL = 0, 1, 2, 3
NBR_BLOCKED, NBR_UNLINKED = -1, -2
SPAWN_UNKNOWN, SPAWN_YES, SPAWN_NEVER = 0, 1, 2


def pack_part(is_mine: bool, is_head: bool, facing: int, dragon_id: int) -> int:
    """Packs a dragon part into one int: bit0 present, bit1 mine, bit2 head, bits3-4 facing, bits5+ id."""
    return 1 | (int(is_mine) << 1) | (int(is_head) << 2) | ((facing & 3) << 3) | (dragon_id << 5)


def part_is_mine(packed: int) -> bool:
    return bool(packed & 2)


def part_is_head(packed: int) -> bool:
    return bool(packed & 4)


def part_facing(packed: int) -> int:
    return (packed >> 3) & 3


def part_id(packed: int) -> int:
    return packed >> 5


_OPEN4 = [EDGE_OPEN] * 4
_UNKNOWN4 = [EDGE_UNKNOWN] * 4


class WorldMap:
    __slots__ = ("w", "h", "n", "edge", "portal_id", "nbr", "spawns",
                 "last_seen", "pearl", "next_spawn", "occ", "occ_seen",
                 "portals", "seen_tiles", "mirrored", "portal_slots", "fresh",
                 "mirror_tab", "mirror_perm", "relink_pending", "sym_conflict", "sym")

    def __init__(self, w: int, h: int):
        check_size(w, h)
        self.w, self.h = w, h
        n = self.n = w * h
        # Every table is built with C-level list operations only: in the judge a Python
        # loop iteration costs ~1.5k points and these tables hold 4n = 16384 slots on 64x64.
        self.nbr = build_step_table(w, h)
        self.edge = [EDGE_UNKNOWN] * (4 * n)
        self.portal_id = [-1] * (4 * n)
        self.spawns = [SPAWN_UNKNOWN] * n
        self.last_seen = [-1] * n
        self.pearl = [0] * n
        self.next_spawn = [0] * n
        self.occ = [0] * n
        self.occ_seen = [-1] * n
        self.portals: dict[int, list[int]] = {}   # portal id -> canonical slots seen (at most 2)
        self.seen_tiles = 0
        self.mirrored = [0] * n
        self.portal_slots: set[int] = set()
        self.fresh: list[int] = []
        self.mirror_tab = None
        self.mirror_perm = None
        self.relink_pending = False     # a portal edge or id arrived while a symmetry is set
        self.sym_conflict = False       # real sight contradicted inferred data (see confirm_tile_edges)
        self.sym = None                 # the symmetry.SymmetryTracker vision feeds, if any

    # ------------------------------------------------------------------ static

    def _geo_step(self, slot: int) -> int:
        """The geometric neighbour across a slot's edge, ignoring kelp and portals."""
        return step(slot >> 2, slot & 3, self.w, self.h)

    def set_edge(self, idx: int, d: int, kind: int, pid: int = -1) -> None:
        """Records one physical edge on both of its slots and updates nbr accordingly.

        Idempotent. A repeated observation of a known edge is a no-op, and a
        contradiction (should never happen; the map is static) keeps the first value.
        Portals are linked as soon as both ends have been seen. A portal with pid < 0 is a
        mirrored one whose id is unknown: it stays NBR_UNLINKED until relink_portals pairs it.
        """
        if idx < 0 or idx >= self.n or kind == EDGE_UNKNOWN:
            return
        d &= 3
        slot = idx * 4 + d
        if self.edge[slot] != EDGE_UNKNOWN:
            return
        idx2 = self._geo_step(slot)
        slot2 = idx2 * 4 + opposite(d)
        self.edge[slot] = self.edge[slot2] = kind
        if kind == EDGE_KELP:
            self.nbr[slot] = self.nbr[slot2] = NBR_BLOCKED
        elif kind == EDGE_PORTAL:
            self.portal_slots.add(slot if (slot & 3) in (0, 3) else slot2)
            if pid < 0:
                self.nbr[slot] = self.nbr[slot2] = NBR_UNLINKED
            else:
                self.portal_id[slot] = self.portal_id[slot2] = pid
                self._register_portal(slot, slot2, pid)
            if self.mirror_tab is not None:
                self.relink_pending = True
        # EDGE_OPEN keeps the geometric neighbour already in nbr

    def _register_portal(self, slot: int, slot2: int, pid: int) -> None:
        """First end seen: both slots become NBR_UNLINKED. Second end: link all four slots.

        For a vertical edge pair A|B (A west) and C|D (C west), entering from A comes
        out of D heading east, and entering from B comes out of C heading west; likewise
        for horizontal pairs with N/S. Both ends always share an orientation per the rules.
        A third slot with the same id (malformed map) is ignored.
        """
        canonical = slot if (slot & 3) in (0, 3) else slot2   # the N or W side names the edge
        ends = self.portals.setdefault(pid, [])
        if canonical in ends:
            return
        if len(ends) >= 2:
            return
        ends.append(canonical)
        if len(ends) == 1:
            self.nbr[slot] = self.nbr[slot2] = NBR_UNLINKED
            return
        self._link(ends[0], ends[1])

    def _link(self, a_slot: int, c_slot: int) -> None:
        """Links the two canonical slots of one portal pair on all four slots (see
        _register_portal); a pair of different orientations is left NBR_UNLINKED."""
        # a_slot is on tile A facing d0 (N or W); its partner across the edge is B facing opposite
        d0 = a_slot & 3
        A, B = a_slot >> 2, self._geo_step(a_slot)
        C, D = c_slot >> 2, self._geo_step(c_slot)
        d1 = c_slot & 3
        if d0 != d1:
            # orientation mismatch: not allowed by the rules; refuse to link and treat as blocked
            for s in (a_slot, B * 4 + opposite(d0), c_slot, D * 4 + opposite(d1)):
                self.nbr[s] = NBR_UNLINKED
            return
        back = opposite(d0)
        # A stepping d0 (through its N/W side) emerges from the far edge's other side: onto D
        self.nbr[A * 4 + d0] = D
        self.nbr[D * 4 + back] = A
        self.nbr[C * 4 + d0] = B
        self.nbr[B * 4 + back] = C

    def set_tile_edges(self, idx: int, kinds, pids) -> None:
        """set_edge for all four sides of one tile: kinds and pids are indexed by direction.

        Same result as set_edge(idx, d, kinds[d], pids[d]) for d in N, E, S, W, with the
        common open edge written inline (a call costs ~4k points in the judge). While a
        slot's edge is unknown its nbr entry is still the geometric neighbour, so that
        is where the edge's other slot lives.
        """
        if idx < 0 or idx >= self.n:
            return
        edge, nbr = self.edge, self.nbr
        base = idx * 4
        for d in DIRS:
            slot = base + d
            if edge[slot] != EDGE_UNKNOWN:
                continue
            kind = kinds[d]
            if kind == EDGE_OPEN:
                edge[slot] = edge[nbr[slot] * 4 + ((d + 2) & 3)] = EDGE_OPEN
            elif kind != EDGE_UNKNOWN:
                self.set_edge(idx, d, kind, pids[d])

    # ---------------------------------------------------------------- symmetry

    def set_mirror(self, tab, perm) -> None:
        """Adopts a resolved symmetry: tab[idx] is the mirror tile of idx, perm[d] the
        mirrored direction (both involutions). None, None forgets it. Portal links are
        recomputed on the next relink_portals."""
        self.mirror_tab, self.mirror_perm = tab, perm
        self.relink_pending = True

    def mirror_tile(self, src: int, dst: int) -> bool:
        """Copies the static data of `src` (a tile seen for real) onto its mirror image
        `dst` under the adopted symmetry.

        Side d of dst mirrors side perm[d] of src. Only unknown edges are written (set_edge
        keeps a known edge), so edges dst shares with tiles seen for real are untouched.
        A portal edge is written with an unknown id (pid -1, NBR_UNLINKED) and paired later
        by relink_portals. A known edge of dst that disagrees with src sets sym_conflict. spawns[dst] is copied when unknown. dst is flagged `mirrored`
        unless it has been seen itself. Nothing happens when no symmetry is adopted, src
        has not been seen, or dst == src (a tile on the axis is its own mirror). Returns True
        whenever dst was written or newly flagged (the tiles unmirror must visit).
        """
        perm = self.mirror_perm
        if perm is None or src == dst or self.last_seen[src] < 0 or self.last_seen[dst] >= 0:
            return False
        edge = self.edge
        sb, db = src * 4, dst * 4
        gained = False
        if edge[sb:sb + 4] == _OPEN4 and edge[db:db + 4] == _UNKNOWN4:
            # the common case, written flat: four open edges onto a tile with none known
            # (its nbr entries are then still the geometric neighbours)
            nbr = self.nbr
            edge[db:db + 4] = _OPEN4
            edge[nbr[db] * 4 + 2] = edge[nbr[db + 1] * 4 + 3] = EDGE_OPEN
            edge[nbr[db + 2] * 4] = edge[nbr[db + 3] * 4 + 1] = EDGE_OPEN
            if self.spawns[dst] == SPAWN_UNKNOWN:
                self.spawns[dst] = self.spawns[src]
            self.mirrored[dst] = 1
            return True
        for d in DIRS:
            kind = edge[sb + perm[d]]
            known = edge[db + d]
            if known == EDGE_UNKNOWN:
                if kind != EDGE_UNKNOWN:
                    if kind == EDGE_OPEN:
                        edge[db + d] = edge[self.nbr[db + d] * 4 + ((d + 2) & 3)] = EDGE_OPEN
                    else:
                        self.set_edge(dst, d, kind, -1)
                    gained = True
            elif known != kind and kind != EDGE_UNKNOWN:
                self.sym_conflict = True     # an edge dst shares with a seen tile disagrees
        if self.spawns[dst] == SPAWN_UNKNOWN and self.spawns[src] != SPAWN_UNKNOWN:
            self.spawns[dst] = self.spawns[src]
            gained = True
        if not self.mirrored[dst]:
            self.mirrored[dst] = 1
            gained = True
        return gained

    def confirm_tile_edges(self, idx: int, kinds, pids) -> bool:
        """Real sight of a tile whose static data was inferred (mirrored[idx] == 1): checks
        the inferred edges against what is seen, writes what was still unknown, records the
        real id of a mirrored portal, and clears the flag. Returns False, and sets
        sym_conflict, on any disagreement; the seen value then replaces the inferred one
        (the symmetry was wrong; symmetry.py undoes the rest with unmirror)."""
        if idx < 0 or idx >= self.n:
            return True
        edge, pid_of = self.edge, self.portal_id
        base = idx * 4
        ok = True
        for d in DIRS:
            slot = base + d
            known, kind = edge[slot], kinds[d]
            if kind == EDGE_UNKNOWN:
                continue
            if known == EDGE_UNKNOWN:
                self.set_edge(idx, d, kind, pids[d])
            elif known != kind:
                ok = False
                self._clear_edge(slot)
                self.set_edge(idx, d, kind, pids[d])
            elif kind == EDGE_PORTAL and pid_of[slot] < 0 <= pids[d]:
                slot2 = self._geo_step(slot) * 4 + opposite(d)
                pid_of[slot] = pid_of[slot2] = pids[d]
                ends = self.portals.setdefault(pids[d], [])
                canonical = slot if d in (0, 3) else slot2
                if canonical not in ends and len(ends) < 2:
                    ends.append(canonical)
                self.relink_pending = True
        self.mirrored[idx] = 0
        if not ok:
            self.sym_conflict = True
        return ok

    def _clear_edge(self, slot: int) -> None:
        """Forgets one edge on both of its slots (back to unknown, geometric nbr), and any
        portal registration it had; the far ends of a portal it was linked to become
        unlinked on the next relink_portals."""
        slot2 = self._geo_step(slot) * 4 + opposite(slot & 3)
        if self.edge[slot] == EDGE_PORTAL:
            canonical = slot if (slot & 3) in (0, 3) else slot2
            self.portal_slots.discard(canonical)
            pid = self.portal_id[slot]
            ends = self.portals.get(pid)
            if ends is not None and canonical in ends:
                ends.remove(canonical)
            self.relink_pending = True
        self.edge[slot] = self.edge[slot2] = EDGE_UNKNOWN
        self.portal_id[slot] = self.portal_id[slot2] = -1
        self.nbr[slot] = slot2 >> 2
        self.nbr[slot2] = slot >> 2

    def unmirror(self, tiles) -> None:
        """Undoes mirror_tile on `tiles` (those it wrote): every tile still flagged
        `mirrored` loses its inferred spawns and every edge it does not share with a tile
        seen for real; the adopted symmetry is dropped and portal links are recomputed
        from real ids only. Used when the symmetry turns out wrong (sym_conflict)."""
        last_seen, edge, mirrored = self.last_seen, self.edge, self.mirrored
        for idx in tiles:
            if not mirrored[idx]:
                continue
            mirrored[idx] = 0
            if last_seen[idx] < 0:
                self.spawns[idx] = SPAWN_UNKNOWN
                if self.next_spawn[idx] > 0:
                    self.next_spawn[idx] = 0
                self.pearl[idx] = 0
            base = idx * 4
            for d in DIRS:
                slot = base + d
                if edge[slot] != EDGE_UNKNOWN and last_seen[self._geo_step(slot)] < 0:
                    self._clear_edge(slot)
        self.set_mirror(None, None)
        self.relink_portals()

    def _mirror_canon(self, slot: int) -> int:
        """The canonical slot (N or W side) of the mirror image of an edge."""
        tile = self.mirror_tab[slot >> 2]
        d = self.mirror_perm[slot & 3]
        if d == 0 or d == 3:
            return tile * 4 + d
        return step(tile, d, self.w, self.h) * 4 + opposite(d)

    def relink_portals(self) -> None:
        """Recomputes the nbr entries of every known portal edge from scratch.

        Pairs come from real ids (both ends seen with one id, same orientation); with a
        symmetry adopted, the mirror image of each such pair is a pair too when both of
        its edges are known portals, whatever their ids (portals map to portals, per
        kelp-and-portals.md). A portal edge without a partner is NBR_UNLINKED. Cheap:
        maps have a few dozen portal edges, and it runs only when one arrives.
        """
        self.relink_pending = False
        pairs = {}
        for ends in self.portals.values():
            if len(ends) == 2 and (ends[0] & 3) == (ends[1] & 3):
                pairs[ends[0]] = ends[1]
                pairs[ends[1]] = ends[0]
        slots = self.portal_slots
        if self.mirror_tab is not None:
            for a, c in list(pairs.items()):
                ma, mc = self._mirror_canon(a), self._mirror_canon(c)
                if (ma in slots and mc in slots and ma not in pairs and mc not in pairs
                        and (ma & 3) == (mc & 3)):
                    pairs[ma] = mc
                    pairs[mc] = ma
        nbr = self.nbr
        for s in slots:
            c = pairs.get(s)
            if c is None:
                nbr[s] = nbr[self._geo_step(s) * 4 + opposite(s & 3)] = NBR_UNLINKED
            elif s < c:
                self._link(s, c)

    def set_spawns(self, idx: int, pearl_in: int) -> None:
        """Records whether a tile can ever spawn pearls, from its countdown (-1 means never)."""
        if self.spawns[idx] == SPAWN_UNKNOWN:
            self.spawns[idx] = SPAWN_NEVER if pearl_in < 0 else SPAWN_YES

    # ----------------------------------------------------------------- dynamic

    def observe_tile(self, idx: int, now: int, has_pearl: bool, pearl_in: int, packed_part: int) -> None:
        """Overwrites the dynamic layer of one visible tile for the given round."""
        if idx < 0 or idx >= self.n:
            return
        if self.last_seen[idx] < 0:
            self.seen_tiles += 1
            self.fresh.append(idx)
        self.last_seen[idx] = now
        self.pearl[idx] = 1 if has_pearl else 0
        self.set_spawns(idx, pearl_in)
        if pearl_in < 0:
            self.next_spawn[idx] = -1
        else:
            self.next_spawn[idx] = now + pearl_in
        self.occ[idx] = packed_part
        self.occ_seen[idx] = now

    def observe_tiles(self, idxs, now: int, pearls, pearl_ins, parts: dict) -> None:
        """observe_tile for a whole window: idxs, pearls (truthy) and pearl_ins are
        parallel sequences, parts maps a tile index to its packed part (absent: 0).
        Same result as calling observe_tile on each tile in order, written inline."""
        n = self.n
        last_seen, pearl, spawns = self.last_seen, self.pearl, self.spawns
        next_spawn, occ, occ_seen = self.next_spawn, self.occ, self.occ_seen
        parts_get = parts.get
        new = 0
        # first sight is recorded in self.fresh; a first window (nothing seen yet) is all
        # fresh and is added in one call below, which a process's first turn can afford
        # better than 49 appends
        append = self.fresh.append if self.seen_tiles else None
        for idx, has_pearl, pearl_in in zip(idxs, pearls, pearl_ins):
            if idx < 0 or idx >= n:
                continue
            if last_seen[idx] < 0:
                new += 1
                if append is not None:
                    append(idx)
            last_seen[idx] = now
            pearl[idx] = 1 if has_pearl else 0
            if pearl_in < 0:
                if spawns[idx] == SPAWN_UNKNOWN:
                    spawns[idx] = SPAWN_NEVER
                next_spawn[idx] = -1
            else:
                if spawns[idx] == SPAWN_UNKNOWN:
                    spawns[idx] = SPAWN_YES
                next_spawn[idx] = now + pearl_in
            occ[idx] = parts_get(idx, 0)
            occ_seen[idx] = now
        if append is None and new:
            idxs = list(idxs)
            if idxs and (min(idxs) < 0 or max(idxs) >= n or new != len(idxs)):
                idxs = list(dict.fromkeys(i for i in idxs if 0 <= i < n))   # malformed or repeating window
            self.fresh.extend(idxs)
        self.seen_tiles += new

    def probable_pearl(self, idx: int, now: int) -> bool:
        """Whether a pearl is probably on the tile now, from memory alone.

        True if a pearl was there when last seen, or if a spawn attempt has happened
        since we last looked (the attempt may have failed if the tile was occupied,
        so this is a guess). Never-seen tiles are False.
        """
        if self.last_seen[idx] < 0:
            return False
        if self.pearl[idx]:
            return True
        ns = self.next_spawn[idx]
        return 0 < ns <= now and self.last_seen[idx] < ns

    def clear_pearl(self, idx: int) -> None:
        """Forgets a remembered pearl (e.g. we just ate it or watched it vanish)."""
        if 0 <= idx < self.n:
            self.pearl[idx] = 0

    def passable(self, idx: int, d: int) -> bool:
        """Whether stepping from idx in direction d crosses a known-passable or unknown edge."""
        return self.nbr[idx * 4 + (d & 3)] >= 0

    def dest(self, idx: int, d: int) -> int:
        """Destination of a step, or a negative NBR_* code when blocked/unlinked."""
        return self.nbr[idx * 4 + (d & 3)]

    def known_fraction(self) -> float:
        return self.seen_tiles / self.n
