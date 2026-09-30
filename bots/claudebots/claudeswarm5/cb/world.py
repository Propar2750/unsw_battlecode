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

Dynamic layer (the 49 visible tiles are overwritten every turn; nothing is aged,
staleness is decided at read time with last_seen):
    last_seen[idx]   round the tile was last in view, -1 never
    pearl[idx]       1 if a pearl was on it when last seen
    next_spawn[idx]  absolute round of the next spawn attempt; 0 unknown; -1 never
    occ[idx]         0 empty when last seen, else a packed dragon part (see pack_part)

Hot tiles (claudeswarm3, note_countdowns / mark_hot): a tile whose spawn range is 1-1
(documentation/official/map-files.md: "a pearl EVERY round when free") always shows a
countdown of 1 on our turn, since the countdown ticks and redraws before any dragon
moves. The gaps are not given to bots, so a tile is taken for hot once it has shown a
countdown <= HOT_LOW on HOT_HITS different rounds and never more than HOT_COLD:
    cd_hits[idx]     rounds the tile showed a countdown <= HOT_LOW (at most one per round)
    cd_round[idx]    the last such round, -1 never
    cold[idx]        1 once it showed a countdown > HOT_COLD (never hot again)
    hot[idx]         1 while it counts as hot; hot_tiles lists those tiles in order found
A tile with a range of 1-200 shows 1 on a given round with probability ~1/100, and on
the next round again only with 1/200, so two hits are a false positive about once per
20,000 tile-watches; a single countdown above HOT_COLD rules the tile out for good.
Gossip (comms T_HOT) can mark a tile hot directly (mark_hot), unless it is known cold.
"""
from .geometry import DIRS, build_step_table, check_size, opposite, step

EDGE_UNKNOWN, EDGE_OPEN, EDGE_KELP, EDGE_PORTAL = 0, 1, 2, 3
NBR_BLOCKED, NBR_UNLINKED = -1, -2
SPAWN_UNKNOWN, SPAWN_YES, SPAWN_NEVER = 0, 1, 2
HOT_LOW, HOT_COLD, HOT_HITS = 1, 3, 2      # see "Hot tiles" in the module docstring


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


class WorldMap:
    __slots__ = ("w", "h", "n", "edge", "portal_id", "nbr", "spawns",
                 "last_seen", "pearl", "next_spawn", "occ", "occ_seen",
                 "portals", "seen_tiles", "cd_hits", "cd_round", "cold", "hot", "hot_tiles")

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
        self.cd_hits = [0] * n
        self.cd_round = [-1] * n
        self.cold = [0] * n
        self.hot = [0] * n
        self.hot_tiles: list[int] = []

    # ------------------------------------------------------------------ static

    def _geo_step(self, slot: int) -> int:
        """The geometric neighbour across a slot's edge, ignoring kelp and portals."""
        return step(slot >> 2, slot & 3, self.w, self.h)

    def set_edge(self, idx: int, d: int, kind: int, pid: int = -1) -> None:
        """Records one physical edge on both of its slots and updates nbr accordingly.

        Idempotent. A repeated observation of a known edge is a no-op, and a
        contradiction (should never happen; the map is static) keeps the first value.
        Portals are linked as soon as both ends have been seen.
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
            self.portal_id[slot] = self.portal_id[slot2] = pid
            self._register_portal(slot, slot2, pid)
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
        a_slot, c_slot = ends[0], ends[1]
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
        for idx, has_pearl, pearl_in in zip(idxs, pearls, pearl_ins):
            if idx < 0 or idx >= n:
                continue
            if last_seen[idx] < 0:
                new += 1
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
        self.seen_tiles += new

    def note_countdowns(self, idxs, pearl_ins, now: int) -> None:
        """Updates the hot-tile tables (module docstring, "Hot tiles") from one window:
        idxs and pearl_ins are parallel sequences (a tile's countdown as the protocol
        reports it; -1 = never spawns). A tile seen twice in one round (tiny maps, where
        the window wraps onto itself) counts once. Off-map indices are skipped.
        One pass of a few comparisons per tile: cheap next to the rest of the turn."""
        n = self.n
        cd_hits, cd_round, cold, hot = self.cd_hits, self.cd_round, self.cold, self.hot
        for idx, p in zip(idxs, pearl_ins):
            if p > HOT_LOW:
                if p > HOT_COLD and 0 <= idx < n and not cold[idx]:
                    cold[idx] = 1
                    if hot[idx]:
                        hot[idx] = 0
                        self.hot_tiles.remove(idx)
                continue
            if p < 0 or idx < 0 or idx >= n or cold[idx] or cd_round[idx] == now:
                continue
            cd_round[idx] = now
            cd_hits[idx] += 1
            if cd_hits[idx] >= HOT_HITS and not hot[idx]:
                hot[idx] = 1
                self.hot_tiles.append(idx)

    def mark_hot(self, idx: int) -> bool:
        """Marks a tile hot on a teammate's word (comms T_HOT). Returns whether it is hot
        now: False for an off-map index or a tile we have seen cold."""
        if idx < 0 or idx >= self.n or self.cold[idx]:
            return False
        if not self.hot[idx]:
            self.hot[idx] = 1
            if self.cd_hits[idx] < HOT_HITS:
                self.cd_hits[idx] = HOT_HITS
            self.hot_tiles.append(idx)
        return True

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

    def unlinked_portal_tiles(self) -> list[int]:
        """The tiles next to a portal edge whose other end we have never seen (claudeswarm3:
        the swarm's portal frontier, targets.score_targets `frontier`): for every portal id
        with one known end, the tiles on both sides of that edge. Few portals, no search."""
        out = []
        for ends in self.portals.values():
            if len(ends) == 1:
                slot = ends[0]
                out.append(slot >> 2)
                out.append(self._geo_step(slot))
        return out

    def passable(self, idx: int, d: int) -> bool:
        """Whether stepping from idx in direction d crosses a known-passable or unknown edge."""
        return self.nbr[idx * 4 + (d & 3)] >= 0

    def dest(self, idx: int, d: int) -> int:
        """Destination of a step, or a negative NBR_* code when blocked/unlinked."""
        return self.nbr[idx * 4 + (d & 3)]

    def known_fraction(self) -> float:
        return self.seen_tiles / self.n
