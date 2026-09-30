"""WorldMap: what this dragon has seen, kept for the life of its process.

B-style dragons live short lives (a split child starts with an empty map), so memory
is small: the static edges (kelp, portals and their links) and, per tile, when it was
last seen, whether a pearl was on it and when its next spawn attempt is.

Adapted from claudebot13's cb/world.py (edge and portal linking unchanged).

    edge[slot]       EDGE_UNKNOWN / EDGE_OPEN / EDGE_KELP / EDGE_PORTAL
    nbr[slot]        where a step across that edge lands: a tile index, BLOCKED (kelp)
                     or UNLINKED (a portal whose other end has not been seen). Unknown
                     edges are optimistic: the geometric neighbour.
    last_seen[idx]   round the tile was last in view, -1 never
    pearl[idx]       1 if a pearl was on it when last seen
    next_spawn[idx]  absolute round of its next spawn attempt; -1 never; 0 unknown
"""
from .grid import build_step_table, step

EDGE_UNKNOWN, EDGE_OPEN, EDGE_KELP, EDGE_PORTAL = 0, 1, 2, 3
BLOCKED, UNLINKED = -1, -2


class WorldMap:
    __slots__ = ("w", "h", "n", "edge", "nbr", "portals", "last_seen", "pearl", "next_spawn")

    def __init__(self, w: int, h: int):
        """An empty memory for a w x h board. Raises ValueError for a non-positive size."""
        self.nbr = build_step_table(w, h)
        self.w, self.h = w, h
        n = self.n = w * h
        self.edge = [EDGE_UNKNOWN] * (4 * n)
        self.portals: dict = {}          # portal id -> canonical slots seen (at most 2)
        self.last_seen = [-1] * n
        self.pearl = [0] * n
        self.next_spawn = [0] * n

    def set_edge(self, idx: int, d: int, kind: int, pid: int = -1) -> None:
        """Records one physical edge on both of its slots and updates nbr.

        Idempotent: a known edge is never rewritten (the map is static, so a second
        observation can only agree). An out-of-range idx or EDGE_UNKNOWN is ignored.
        A portal is linked as soon as both of its ends have been seen.
        """
        if idx < 0 or idx >= self.n or kind == EDGE_UNKNOWN:
            return
        d &= 3
        slot = idx * 4 + d
        if self.edge[slot] != EDGE_UNKNOWN:
            return
        slot2 = step(idx, d, self.w, self.h) * 4 + ((d + 2) & 3)
        self.edge[slot] = self.edge[slot2] = kind
        if kind == EDGE_KELP:
            self.nbr[slot] = self.nbr[slot2] = BLOCKED
        elif kind == EDGE_PORTAL:
            self._register_portal(slot, slot2, pid)

    def _register_portal(self, slot: int, slot2: int, pid: int) -> None:
        """First end seen: both slots become UNLINKED. Second end: link all four slots.

        For vertical edges A|B and C|D (A and C west of the edge), stepping east out of
        A comes out onto D, and stepping west out of B comes out onto C; horizontal
        pairs likewise with N/S. A pair with different orientations (illegal by the
        rules) stays UNLINKED; a third edge with the same id is ignored.
        """
        w, h = self.w, self.h
        canonical = slot if (slot & 3) in (0, 3) else slot2   # the N or W side names the edge
        ends = self.portals.setdefault(pid, [])
        if canonical in ends or len(ends) >= 2:
            return
        ends.append(canonical)
        if len(ends) == 1:
            self.nbr[slot] = self.nbr[slot2] = UNLINKED
            return
        a_slot, c_slot = ends
        d0, d1 = a_slot & 3, c_slot & 3
        A, C = a_slot >> 2, c_slot >> 2
        B, D = step(A, d0, w, h), step(C, d1, w, h)
        back = (d0 + 2) & 3
        if d0 != d1:
            for s in (a_slot, B * 4 + back, c_slot, D * 4 + ((d1 + 2) & 3)):
                self.nbr[s] = UNLINKED
            return
        self.nbr[A * 4 + d0] = D
        self.nbr[D * 4 + back] = A
        self.nbr[C * 4 + d0] = B
        self.nbr[B * 4 + back] = C

    def set_tile_edges(self, idx: int, kinds, pids) -> None:
        """set_edge for the four sides of one tile (kinds/pids indexed by direction),
        with the common open edge written inline. Known sides are skipped."""
        edge, nbr = self.edge, self.nbr
        base = idx * 4
        for d in range(4):
            slot = base + d
            if edge[slot] != EDGE_UNKNOWN:
                continue
            kind = kinds[d]
            if kind == EDGE_OPEN:
                # while unknown, nbr still holds the geometric neighbour: the other slot's tile
                edge[slot] = edge[nbr[slot] * 4 + ((d + 2) & 3)] = EDGE_OPEN
            elif kind != EDGE_UNKNOWN:
                self.set_edge(idx, d, kind, pids[d])

    def has_pearl(self, idx: int, arrive: int) -> bool:
        """Whether a pearl is (probably) on the tile when we step onto it in round `arrive`.

        True if one was there when last seen, or if its next spawn attempt comes after
        the last sighting and no later than `arrive` (the attempt fails on an occupied
        tile, so it is a guess). Never-seen tiles are False.
        """
        if self.pearl[idx]:
            return True
        ns = self.next_spawn[idx]
        return 0 < ns <= arrive and self.last_seen[idx] < ns
