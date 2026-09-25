"""Observed map memory with revocable symmetry inference.

Uses the row-major, four-slots-per-tile convention of lib/mapping.py, but does
not reuse its optimistic neighbours or Boolean pearl beliefs for action safety.
No helper import and no O(board area) geometric precomputation at startup.
"""

UNKNOWN, OPEN, KELP, PORTAL = range(4)
WALL, UNKNOWN_EXIT = -1, -2


class Map:
    def __init__(self, w, h):
        self.w, self.h, self.n = w, h, w * h
        self.edge = [UNKNOWN] * (4 * self.n)
        self.portal_id = [-1] * (4 * self.n)
        self.nbr = [UNKNOWN_EXIT] * (4 * self.n)
        self.spawns = [0] * self.n  # 0 unknown, 1 yes, 2 never
        self.last_seen = [-1] * self.n
        self.pearl = [False] * self.n
        self.next_spawn = [-1] * self.n
        self.occ = [None] * self.n
        self.portals = {}  # id -> set of canonical physical edge slots
        self.symmetries = {"x", "y", "xy"}
        self.clock_symmetries = {"x", "y", "xy"}
        self.portal_mirrors = {s: {} for s in self.symmetries}
        self.changed = set()
        self.visible = set()
        self.known_tiles = set()
        self.now = 0

    def idx(self, x, y):
        return (y % self.h) * self.w + x % self.w

    def xy(self, cell):
        return cell % self.w, cell // self.w

    def geometric(self, cell, d):
        if d == 0:
            return (cell - self.w) % self.n
        if d == 2:
            return (cell + self.w) % self.n
        x = cell % self.w
        return cell - x + ((x + (1 if d == 1 else -1)) % self.w)

    def opposite_slot(self, slot):
        return 4 * self.geometric(slot // 4, slot % 4) + ((slot + 2) % 4)

    def canonical(self, slot):
        return slot if slot % 4 in (0, 3) else self.opposite_slot(slot)

    def mirror(self, cell, symmetry):
        x, y = self.xy(cell)
        if "x" in symmetry:
            x = self.w - 1 - x
        if "y" in symmetry:
            y = self.h - 1 - y
        return y * self.w + x

    def mirror_slot(self, slot, symmetry):
        d = slot % 4
        if (d in (1, 3) and "x" in symmetry) or (d in (0, 2) and "y" in symmetry):
            d = (d + 2) % 4
        return 4 * self.mirror(slot // 4, symmetry) + d

    def distance(self, a, b):
        ax, ay = self.xy(a)
        bx, by = self.xy(b)
        dx, dy = abs(ax - bx), abs(ay - by)
        return min(dx, self.w - dx) + min(dy, self.h - dy)

    def in_vision(self, head, cell):
        x, y = self.xy(cell)
        hx, hy = self.xy(head)
        dx, dy = abs(x - hx), abs(y - hy)
        return min(dx, self.w - dx) <= 3 and min(dy, self.h - dy) <= 3

    def set_edge(self, cell, d, kind, pid=-1):
        slot = 4 * cell + d
        if self.edge[slot] == kind and self.portal_id[slot] == pid:
            return
        other = self.opposite_slot(slot)
        # Static observations should never change. If a custom test or correction
        # does replace a portal, invalidate its old pair before relinking.
        old_pid = self.portal_id[slot]
        if self.edge[slot] == PORTAL and old_pid in self.portals:
            self.portals[old_pid].discard(self.canonical(slot))
            for endpoint in self.portals[old_pid]:
                self.nbr[endpoint] = self.nbr[self.opposite_slot(endpoint)] = UNKNOWN_EXIT
        for s in (slot, other):
            self.edge[s], self.portal_id[s] = kind, pid
            self.nbr[s] = (self.geometric(s // 4, s % 4) if kind == OPEN
                           else WALL if kind == KELP else UNKNOWN_EXIT)
            self.changed.add(s)
        if kind == PORTAL:
            endpoints = self.portals.setdefault(pid, set())
            endpoints.add(self.canonical(slot))
            if len(endpoints) > 2:
                for endpoint in endpoints:
                    self.nbr[endpoint] = self.nbr[self.opposite_slot(endpoint)] = UNKNOWN_EXIT
                return
            if len(endpoints) == 2:
                a, b = sorted(endpoints)
                if a % 4 != b % 4:
                    return  # malformed pair is never traversable with certainty
                ao, bo = self.opposite_slot(a), self.opposite_slot(b)
                self.nbr[a], self.nbr[ao] = bo // 4, b // 4
                self.nbr[b], self.nbr[bo] = ao // 4, a // 4
                self.changed.update((a, ao, b, bo))

    def update(self, snapshot):
        self.now, self.visible = snapshot.round, set(snapshot.tiles)
        for cell, (pearl, countdown) in snapshot.tiles.items():
            self.last_seen[cell] = snapshot.round
            self.pearl[cell] = pearl
            self.next_spawn[cell] = snapshot.round + countdown if countdown >= 0 else -1
            self.spawns[cell] = 1 if countdown >= 0 else 2
            self.occ[cell] = snapshot.parts.get(cell)
        self.known_tiles.update(self.visible)
        for cell, d, kind, pid in snapshot.edges:
            self.set_edge(cell, d, kind, pid)

    def update_symmetry(self, budget=None):
        """Eliminate candidates using direct facts only; bounded by new observations.

        A map without a SYMMETRY timer directive can still have symmetric terrain.
        Keep clock candidates separate and use them only as advisory predictions.
        """
        # Newborns may carry a backlog of hundreds of slots from their first
        # observation. Process bounded work and retain every unexamined slot.
        processed = []
        for slot in tuple(self.changed):
            if budget is not None and (len(processed) >= 64 or not budget.available(.020)):
                break
            for symmetry in tuple(self.symmetries):
                valid = True
                pmap = self.portal_mirrors[symmetry]
                mirrored = self.mirror_slot(slot, symmetry)
                a, b = self.edge[slot], self.edge[mirrored]
                if not a or not b:
                    continue
                if a != b:
                    valid = False
                elif a == PORTAL:
                    pa, pb = self.portal_id[slot], self.portal_id[mirrored]
                    if (pa in pmap and pmap[pa] != pb) or (pb in pmap and pmap[pb] != pa):
                        valid = False
                    pmap[pa], pmap[pb] = pb, pa
                    da, db = self.nbr[slot], self.nbr[mirrored]
                    if da >= 0 and db >= 0 and self.mirror(da, symmetry) != db:
                        valid = False
                if not valid:
                    self.symmetries.discard(symmetry)
                    self.clock_symmetries.discard(symmetry)
            processed.append(slot)
        self.changed.difference_update(processed)
        for cell in self.visible:
            if budget is not None and not budget.available(.020):
                break
            for symmetry in tuple(self.symmetries):
                mirrored = self.mirror(cell, symmetry)
                if self.spawns[mirrored] and self.spawns[cell] != self.spawns[mirrored]:
                    self.symmetries.discard(symmetry)
                    self.clock_symmetries.discard(symmetry)
                    continue
                a, b = self.next_spawn[cell], self.next_spawn[mirrored]
                if a > self.now and b > self.now and a != b:
                    self.clock_symmetries.discard(symmetry)

    def transition(self, cell, d, infer=False, optimistic=False):
        """(destination, confidence): 2 observed, 1 inferred, 0 unknown.

        UNKNOWN_EXIT is kept for an unpaired observed portal. Symmetry can supply
        a partner destination only by reflecting a directly linked transition.
        """
        slot = 4 * cell + d
        kind = self.edge[slot]
        if kind and (kind != PORTAL or self.nbr[slot] >= 0):
            return self.nbr[slot], 2
        if infer and self.symmetries:
            guesses = []
            for symmetry in sorted(self.symmetries):
                ms = self.mirror_slot(slot, symmetry)
                mk, dest = self.edge[ms], self.nbr[ms]
                if not mk or (mk == PORTAL and dest < 0):
                    break
                if kind and mk != kind:
                    break
                guesses.append(WALL if dest == WALL else self.mirror(dest, symmetry))
            if len(guesses) == len(self.symmetries) and len(set(guesses)) == 1:
                return guesses[0], 1
        if not kind and optimistic:
            return self.geometric(cell, d), 0
        return UNKNOWN_EXIT, 0

    def pearl_probability(self, cell, arrival):
        """Resource utility only; cannot authorize growth in immediate physics."""
        seen = self.last_seen[cell]
        if seen < 0:
            # Shared future clock gives an attempt, not a present pearl.
            if len(self.clock_symmetries & self.symmetries) == 1:
                symmetry = next(iter(self.clock_symmetries & self.symmetries))
                other = self.mirror(cell, symmetry)
                attempt = self.next_spawn[other]
                if self.now < attempt <= arrival:
                    return 0.25
            return 0.0
        age = max(0, arrival - seen)
        if self.pearl[cell]:
            return 1.0 / (1.0 + 0.16 * age)
        attempt = self.next_spawn[cell]
        if 0 <= attempt <= arrival:
            occupancy_discount = 0.25 if self.occ[cell] is not None else 1.0
            return 0.55 * occupancy_discount / (1.0 + 0.10 * (arrival - attempt))
        return 0.0
