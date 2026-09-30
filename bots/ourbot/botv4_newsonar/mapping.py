"""
Map storage for a single dragon.

One Map object per dragon that remembers everything the dragon has seen,
in a layout that is fast to index in Python and ports unchanged to numpy / C++.

Conventions (from the design spec):
    n = w * h
    Tile index:   idx  = y * w + x
    Directions:   N=0  E=1  S=2  W=3;  opposite = (d+2) & 3
    Slot:         slot = idx * 4 + d
    All arrays are flat Python lists of ints.
    A physical edge appears in two slots (A's E and B's W).
    Both slots are always written together.

    occ holds other dragons. Our own body lives in the self layer (self_seq /
    head_seq / my_length), written by SelfBody (see selfbody.py), not by
    Map.update; the one exception is an own segment in view that SelfBody
    can't place in the body, which it puts in occ for that turn.

    enemy_view lists the enemy-segment tiles in view this turn (rebuilt by
    Map.update), so per-turn enemy logic needn't rescan the window.
"""

from __future__ import annotations
from symmetry import SymmetryTracker
import hyperparameters

# ---------------------------------------------------------------------------
# Direction / Team int constants  (matching spec: N=0 E=1 S=2 W=3)
# ---------------------------------------------------------------------------
N, E, S, W = 0, 1, 2, 3

# (dx, dy) per direction
_DX = (0, 1, 0, -1)   # N  E  S  W
_DY = (-1, 0, 1, 0)

# ---------------------------------------------------------------------------
# Helper enum → int mapping  (lazy-built on first use so we don't import
# helper at module level — the helper sets global state we don't want here)
# ---------------------------------------------------------------------------
_DIR_MAP: dict | None = None
_TEAM_MAP: dict | None = None
_EDGE_MAP: dict | None = None
_DIR_LIST: list | None = None  # int d → helper Direction enum (for calling tile.get_edge)


def _build_enum_maps() -> None:
    """Build the Direction/Team/EdgeType → int lookup tables once."""
    global _DIR_MAP, _TEAM_MAP, _EDGE_MAP, _DIR_LIST

    # Import here so the module can be tested without the helper's globals.
    # We import the *classes* only — no side-effects.
    from helper import Direction, Team, EdgeType

    _DIR_MAP = {
        Direction.NORTH: N,
        Direction.EAST:  E,
        Direction.SOUTH: S,
        Direction.WEST:  W,
    }
    _DIR_LIST = [Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST]
    _TEAM_MAP = {
        Team.A: 0,
        Team.B: 1,
    }
    _EDGE_MAP = {
        EdgeType.EMPTY:  1,   # open
        EdgeType.KELP:   2,
        EdgeType.PORTAL: 3,
    }


# ---------------------------------------------------------------------------
# Packing / unpacking an occupant into a single int
# ---------------------------------------------------------------------------
#   bit 0       : occupied flag (1 = occupied)
#   bit 1       : team  (0 = A, 1 = B)
#   bit 2       : is_head
#   bits 3-4    : direction (0..3)
#   bits 5+     : dragon_id

def pack_occ(team: int, is_head: int, d: int, dragon_id: int) -> int:
    """Pack a dragon segment into a single int (bit 0 is always 1)."""
    return 1 | (team << 1) | (is_head << 2) | (d << 3) | (dragon_id << 5)


def unpack_occ(val: int) -> tuple[int, int, int, int]:
    """Unpack → (team, is_head, direction, dragon_id).  Caller must check val != 0."""
    return (val >> 1) & 1, (val >> 2) & 1, (val >> 3) & 3, val >> 5


# ---------------------------------------------------------------------------
# The Map class
# ---------------------------------------------------------------------------

class Map:
    """Persistent map memory for one dragon.

    All arrays are public so hot loops can index them directly.

    Dynamic layer: last_seen, pearl, next_spawn, occ, plus pearl_tiles, the
    set of tiles that can ever hold a pearl (probable_pearl is only true
    there), and enemy_view, the enemy-segment tiles in view this turn. Only
    update writes it.
    """

    __slots__ = (
        "w", "h", "n",
        # static layer
        "edge", "portal_id", "nbr", "spawns",
        # dynamic layer
        "last_seen", "pearl", "next_spawn", "occ", "pearl_tiles", "enemy_view",
        # identity
        "my_id", "my_team",
        # self layer (written by SelfBody only — see selfbody.py)
        "self_seq", "head_seq", "my_length", "self_view",
        # internal
        "_geo_nbr", "_portals", "provenance", "static_dirty", "portal_dirty", "static_slots", "_static_known", "quarantined",
        # symmetry tracking
        "sym", "seen_history", "_updates", "_sym_cursor"
    )

    def __init__(self, w: int, h: int) -> None:
        self.w = w
        self.h = h
        n = w * h
        self.n = n

        # --- static layer ---
        self.edge:      list[int] = [0] * (4 * n)       # 0=unknown 1=open 2=kelp 3=portal
        self.portal_id: list[int] = [-1] * (4 * n)
        self.spawns:    list[int] = [0] * n              # 0=unknown 1=spawns 2=never

        self.provenance = [0] * (4 * n)  # 0=inferred/unknown, 1=shared, 2=direct
        self.static_dirty = set()
        self.portal_dirty = set()
        self.static_slots = []
        self._static_known = set()
        self.quarantined = set()

        # --- dynamic layer ---
        self.last_seen:  list[int] = [-1] * n
        self.pearl:      list[int] = [0] * n
        self.next_spawn: list[int] = [0] * n             # absolute round; -1=never; 0=unknown
        self.occ:        list[int] = [0] * n
        # tiles with a pearl seen, or a spawn tile (pearl_time >= 0), even out of view
        self.pearl_tiles: set[int] = set()
        # enemy-segment tiles in view this turn (rebuilt by update)
        self.enemy_view: list[int] = []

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

        # --- symmetry ---
        self.sym = SymmetryTracker(w, h)
        self.seen_history: list[int] = []
        self._updates = 0
        self._sym_cursor = 0

        # --- precompute geometric neighbours ---
        # _geo_nbr[slot] = tile idx you reach stepping in direction d from tile idx
        # Built with slices rather than a per-tile loop: the loop cost ~29M judge
        # points on 32x32 (over 100M on 64x64) on round 0, the slices ~10x less.
        geo = [0] * (4 * n)
        # north/south: the whole board shifted by one row, wrapping top <-> bottom
        geo[N::4] = list(range(n - w, n)) + list(range(n - w))
        geo[S::4] = list(range(w, n)) + list(range(w))
        east: list[int] = []
        west: list[int] = []
        for y in range(0, n, w):                         # one iteration per row
            row = range(y, y + w)
            east += row[1:]
            east.append(y)
            west.append(y + w - 1)
            west += row[:-1]
        geo[E::4] = east
        geo[W::4] = west
        self._geo_nbr: list[int] = geo

        # nbr starts optimistic — every unknown edge is passable
        self.nbr: list[int] = geo[:]

        # portal_id → list of canonical slots (d in {N=0, W=3})
        self._portals: dict[int, list[int]] = {}

    # -------------------------------------------------------------------
    # Index helpers
    # -------------------------------------------------------------------

    def idx(self, x: int, y: int) -> int:
        """Tile index from board coordinates."""
        return y * self.w + x

    def xy(self, idx: int) -> tuple[int, int]:
        """Board coordinates from tile index."""
        return idx % self.w, idx // self.w

    # -------------------------------------------------------------------
    # Static edge writing
    # -------------------------------------------------------------------

    def canonical_slot(self, slot):
        return slot if slot & 3 in (N, W) else self._geo_nbr[slot] * 4 + ((slot + 2) & 3)

    def _physical_slots(self, canon):
        return canon, self._geo_nbr[canon] * 4 + ((canon + 2) & 3)

    def _rebuild_portal(self, pid):
        ends = self._portals.get(pid, [])
        for c in ends:
            for slot in self._physical_slots(c):
                self.nbr[slot] = -2
        if len(ends) == 2 and ends[0] & 3 == ends[1] & 3:
            self._link_portal_pair(ends[0], ends[1], ends[0] & 3)
        if not ends:
            self._portals.pop(pid, None)

    def _write_static(self, canon, edge_type, pid, source):
        old_pid = self.portal_id[canon]
        if self.edge[canon] == 3 and old_pid >= 0:
            ends = self._portals.get(old_pid, [])
            if canon in ends:
                ends.remove(canon)
            self._rebuild_portal(old_pid)
        for slot in self._physical_slots(canon):
            self.edge[slot] = edge_type
            self.portal_id[slot] = pid
            self.provenance[slot] = source
            self.nbr[slot] = -2 if edge_type == 3 else (-1 if edge_type == 2 else self._geo_nbr[slot])
        if edge_type == 3 and pid >= 0:
            if source:
                self.portal_dirty.add(canon)
            self._portals.setdefault(pid, []).append(canon)
            self._rebuild_portal(pid)
        if source:
            if canon not in self._static_known:
                self._static_known.add(canon)
                self.static_slots.append(canon)
            self.static_dirty.add(canon)

    def set_edge(self, idx: int, d: int, edge_type: int, pid: int, source=2) -> None:
        """Write direct evidence (2), or symmetry inference (0); shared facts use merge_static_fact."""
        slot = idx * 4 + d
        if self.edge[slot] == edge_type and self.portal_id[slot] == pid and self.provenance[slot] >= source:
            return
        canon = self.canonical_slot(slot)
        if source == 0 and (self.provenance[canon] or canon in self.quarantined):
            return
        same = self.edge[canon] == edge_type and self.portal_id[canon] == pid
        if same and self.provenance[canon] >= source:
            return
        if source == 2:
            self.quarantined.discard(canon)
            # A directly seen third endpoint invalidates shared members, never direct ones.
            if edge_type == 3 and pid >= 0:
                ends = self._portals.get(pid, [])
                if canon not in ends and (len(ends) >= 2 or any(c & 3 != canon & 3 for c in ends)):
                    for c in ends[:]:
                        if self.provenance[c] < 2:
                            self.quarantined.add(c)
                            self._write_static(c, 0, -1, 0)
        if edge_type != 3 and self.edge[canon] != 3:
            # Common open/kelp path: no registry needs repair.
            other = self._geo_nbr[canon] * 4 + ((canon + 2) & 3)
            self.edge[canon] = self.edge[other] = edge_type
            self.portal_id[canon] = self.portal_id[other] = pid
            self.provenance[canon] = self.provenance[other] = source
            self.nbr[canon] = -1 if edge_type == 2 else self._geo_nbr[canon]
            self.nbr[other] = -1 if edge_type == 2 else self._geo_nbr[other]
            if source:
                if canon not in self._static_known:
                    self._static_known.add(canon)
                    self.static_slots.append(canon)
                self.static_dirty.add(canon)
        else:
            self._write_static(canon, edge_type, pid, source)
        if source != 2 or self._updates == 0:
            return
        cands = self.sym.sym_candidates
        if cands != 0:
            if (cands & (cands - 1)) != 0:
                self.sym.on_new_edge(self, idx, d, edge_type)
            elif not self.sym.just_resolved:
                self.sym.mirror_fill_edge(self, idx, d, edge_type)

    def merge_static_fact(self, fact) -> bool:
        """Merge ('edge', slot, type, id) or ('pair', slot_a, slot_b, id).

        Validate the entire pair before writing. Contradictory shared evidence
        is quarantined until direct vision resolves it; no dynamic arrays change.
        """
        try:
            if fact[0] == 'pair':
                _, a, b, pid = fact
                entries = [(a, 3, pid), (b, 3, pid)]
                if a == b or a & 3 != b & 3:
                    return False
            elif fact[0] == 'edge':
                _, slot, state, pid = fact
                entries = [(slot, state, pid)]
            else:
                return False
            for c, state, pid in entries:
                if (type(c) is not int or not 0 <= c < 4 * self.n or c & 3 not in (N, W)
                        or type(state) is not int or state not in (1, 2, 3)
                        or type(pid) is not int or (state == 3 and not 0 <= pid < 2**64)
                        or (state != 3 and pid != -1) or c in self.quarantined):
                    return False
            conflicts = []
            for c, state, pid in entries:
                if self.provenance[c] and (self.edge[c], self.portal_id[c]) != (state, pid):
                    conflicts.append(c)
                if state == 3:
                    ends = set(self._portals.get(pid, ())) | {e[0] for e in entries}
                    if len(ends) > 2 or any(e & 3 != c & 3 for e in ends):
                        return False
            if conflicts:
                for c in conflicts:
                    if self.provenance[c] == 1:
                        self.quarantined.add(c)
                        self._write_static(c, 0, -1, 0)
                return False
            changed = False
            for c, state, pid in entries:
                if not self.provenance[c]:
                    self._write_static(c, state, pid, 1)
                    changed = True
            return changed
        except (TypeError, ValueError, IndexError):
            return False

    def _link_portal_pair(self, canon_a: int, canon_b: int, d_hint: int) -> None:
        """Link two portal endpoints in all four nbr slots.

        Each canonical slot has d in {N, W}.
        For a canonical slot with d=N (horizontal edge): the pair is (idx,S) and (idx_above,N)
            but canonical is the N side, so:
            slot_a1 = canon (d=N), slot_a2 = the S-side partner
        For a canonical slot with d=W (vertical edge): the pair is (idx,E_neighbour's W) and (idx,W)
            canonical is the W side, so:
            slot_a1 = canon (d=W), slot_a2 = the E-side partner

        The canonical slot's direction tells us orientation.
        """
        d_a = canon_a & 3
        d_b = canon_b & 3

        # Compute the two slots for each endpoint
        # Canonical has d in {N, W}. The other slot is the geometric neighbour's opposite.
        d_opp = (d_a + 2) & 3
        idx_a_canon = canon_a >> 2
        idx_a_other = self._geo_nbr[canon_a]
        slot_a_opp = idx_a_other * 4 + d_opp

        idx_b_canon = canon_b >> 2
        idx_b_other = self._geo_nbr[canon_b]
        slot_b_opp = idx_b_other * 4 + d_opp

        nbr = self.nbr
        if d_a == N:
            # Horizontal edge: canonical d=N (north side), partner d=S (south side)
            # Edge A: between idx_a_other (tile above, via N) and idx_a_canon (tile below)
            # Actually canonical d=N means: tile idx_a_canon has this edge on its North side
            # The tile on the other side is idx_a_other (the tile to the north = geo_nbr[canon_a])
            # So: crossing North from idx_a_canon → should arrive at the OTHER portal's south-side tile
            # And: crossing South from idx_a_other → should arrive at the OTHER portal's north-side tile
            #
            # Portal A: tiles idx_a_canon (below edge, d=N) and idx_a_other (above edge, d=S)
            # Portal B: tiles idx_b_canon (below edge, d=N) and idx_b_other (above edge, d=S)
            #
            # Crossing A going North  (from idx_a_canon)  → emerge going North from portal B
            #   = arrive at idx_b_other (the tile above portal B)... No.
            #
            # Portal semantics: entering from one side exits from the partner's other side.
            # "Entering a portal from the left causes the head to emerge from the right"
            #
            # For horizontal edges (N/S):
            #   Moving North across portal A: you're going from idx_a_canon upward through the edge.
            #   You emerge from portal B, coming out on the north side = idx_b_other
            #   Wait — "entering from left exits from right" for vertical. For horizontal:
            #   entering from below (going N) exits from above (going N) at the partner.
            #   So you end up at idx_b_other.
            #
            #   Moving South across portal A: from idx_a_other downward.
            #   Emerge from portal B going south = idx_b_canon.
            nbr[canon_a]   = idx_b_other   # A's N-side → B's above
            nbr[slot_a_opp] = idx_b_canon   # A's S-side → B's below
            nbr[canon_b]   = idx_a_other   # B's N-side → A's above
            nbr[slot_b_opp] = idx_a_canon   # B's S-side → A's below

        elif d_a == W:
            # Vertical edge: canonical d=W (west side), partner d=E (east side)
            # Edge A: between idx_a_other (tile to the west = geo_nbr via W) and idx_a_canon
            # idx_a_canon has this edge on its West side.
            # idx_a_other is the tile to the west (crossing W from idx_a_canon).
            #
            # Moving West across portal A: from idx_a_canon westward.
            #   Emerge from portal B going west = idx_b_other (tile to the west of B's canon).
            #
            # Moving East across portal A: from idx_a_other eastward.
            #   Emerge from portal B going east = idx_b_canon.
            nbr[canon_a]    = idx_b_other   # A's W-side → B's west-neighbour
            nbr[slot_a_opp] = idx_b_canon   # A's E-side → B's canon tile
            nbr[canon_b]    = idx_a_other   # B's W-side → A's west-neighbour
            nbr[slot_b_opp] = idx_a_canon   # B's E-side → A's canon tile

    # -------------------------------------------------------------------
    # Read helpers
    # -------------------------------------------------------------------

    def probable_pearl(self, idx: int, now: int) -> bool:
        """True if a pearl was seen, or a spawn attempt has passed since we last looked."""
        if self.pearl[idx]:
            return True
        ns = self.next_spawn[idx]
        return 0 < ns <= now and self.last_seen[idx] < ns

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

    # -------------------------------------------------------------------
    # Per-turn update from the helper's Controller
    # -------------------------------------------------------------------

    def update(self, ct: object, round_num: int) -> None:
        """Read the 49 visible tiles from the controller and update all layers.

        ct: a helper.Controller (or any object with .get_tiles() returning Tile objects)
        round_num: the current round number
        """
        global _DIR_MAP, _TEAM_MAP, _EDGE_MAP, _DIR_LIST
        if _DIR_MAP is None:
            _build_enum_maps()

        dir_map = _DIR_MAP
        team_map = _TEAM_MAP
        edge_map = _EDGE_MAP
        dir_list = _DIR_LIST

        w = self.w
        last_seen = self.last_seen
        pearl_arr = self.pearl
        next_spawn = self.next_spawn
        spawns_arr = self.spawns
        occ_arr = self.occ
        pearl_tiles = self.pearl_tiles
        edge = self.edge

        my_id = self.my_id = ct.get_id()
        my_team = self.my_team = team_map[ct.get_team()]
        self_view = self.self_view = {}
        enemy_view = self.enemy_view = []

        tiles = ct.get_tiles()
        for tile in tiles:
            pos = tile.get_position()
            idx = pos.y * w + pos.x

            if last_seen[idx] == -1:
                self.seen_history.append(idx)

            last_seen[idx] = round_num

            has_pearl = tile.has_pearl()
            pearl_arr[idx] = 1 if has_pearl else 0

            # pearl_tiles: a pearl here, or a spawn tile; a dropped pearl on a
            # never-spawn tile leaves once we see it gone
            pt = tile.get_pearl_time()
            if pt == -1:
                next_spawn[idx] = -1
                if spawns_arr[idx] != 2:
                    spawns_arr[idx] = 2
                    if self._updates:
                        self.sym.on_new_spawn(self, idx, 2)
                    if self.sym.sym_candidates != 0 and (self.sym.sym_candidates & (self.sym.sym_candidates - 1)) == 0 and not self.sym.just_resolved:
                        self.sym.mirror_fill_spawn(self, idx)
                if has_pearl:
                    pearl_tiles.add(idx)
                else:
                    pearl_tiles.discard(idx)
            else:
                next_spawn[idx] = round_num + pt
                if spawns_arr[idx] == 0:
                    spawns_arr[idx] = 1
                    if self._updates:
                        self.sym.on_new_spawn(self, idx, 1)
                    if self.sym.sym_candidates != 0 and (self.sym.sym_candidates & (self.sym.sym_candidates - 1)) == 0 and not self.sym.just_resolved:
                        self.sym.mirror_fill_spawn(self, idx)
                pearl_tiles.add(idx)

            dragon = tile.get_dragon()
            if dragon is None:
                occ_arr[idx] = 0
            elif dragon.get_id() == my_id:
                # our own segments live in the self layer; SelfBody.update puts
                # any it can't place in the body back in occ for this turn
                occ_arr[idx] = 0
                self_view[idx] = dir_map[dragon.get_dir()]
            else:
                team = team_map[dragon.get_team()]
                occ_arr[idx] = pack_occ(
                    team,
                    1 if dragon.is_head() else 0,
                    dir_map[dragon.get_dir()],
                    dragon.get_id(),
                )
                if team != my_team:
                    enemy_view.append(idx)

            # --- static layer: edges ---
            # Edges never change, and set_edge ignores a known edge re-seen with the
            # same data, so a tile whose four edges are all known has nothing to add.
            # Skipping it saves most of the per-turn update cost. Portal linking is
            # unaffected: it happens when the other end's still-unknown edge is seen.
            base = idx * 4
            if (self.provenance[base] == 2 and self.provenance[base + 1] == 2
                    and self.provenance[base + 2] == 2 and self.provenance[base + 3] == 2):
                continue
            for d in range(4):
                helper_dir = dir_list[d]
                edge_obj = tile.get_edge(helper_dir)
                etype = edge_map[edge_obj.get_edge_type()]
                pid = edge_obj.get_portal_id()
                self.set_edge(idx, d, etype, pid)

        # Direct observation is immediate; defer inferred bulk fill past startup.
        self._updates += 1
        if self._updates > 1:
            # Replay deferred startup evidence in small batches. Direct observations
            # already populated every edge; this work only adds symmetry inference.
            stop = min(len(self.seen_history),self._sym_cursor + hyperparameters.SONAR_SYMMETRY_TILE_BUDGET)
            while self._sym_cursor < stop:
                tile = self.seen_history[self._sym_cursor]
                self._sym_cursor += 1
                self.sym.on_new_spawn(self,tile,self.spawns[tile])
                for d in range(4):
                    slot = tile * 4 + d
                    if self.provenance[slot] == 2:
                        self.sym.on_new_edge(self,tile,d,self.edge[slot])
            if self.sym.just_resolved:
                self.sym.backfill_all_seen(self, round_num)
