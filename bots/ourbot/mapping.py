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
    ally_heads lists the ally head tiles in view this turn, our own never
    included (rebuilt by Map.update, for safety.friendly_check).
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Direction / Team int constants  (matching spec: N=0 E=1 S=2 W=3)
# ---------------------------------------------------------------------------
N, E, S, W = 0, 1, 2, 3

# (dx, dy) per direction
_DX = (0, 1, 0, -1)   # N  E  S  W
_DY = (-1, 0, 1, 0)

# protocol text -> int, for Map.update's raw-line path (same values as _DIR_MAP / _TEAM_MAP)
_DIR_BY_TEXT = {"N": N, "E": E, "S": S, "W": W}
_TEAM_BY_TEXT = {"A": 0, "B": 1}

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
    there), enemy_view, the enemy-segment tiles in view this turn, and
    ally_heads, the ally head tiles in view this turn (ours never: our own
    segments are not in occ). Only update writes it. reserved, the ring of tiles next to our queen's head
    this round (normal dragons only), is written by intel.board.update and extended by portalprobe.read (the exit tiles of walled portal edges).

    Lazy nbr (lazy=True, main.py only; spec docs/specs/2026-10-02-first-turn-cpu.md
    §2): nbr starts all -1 (blocked) and is built a row at a time, so a fresh
    process's first turn pays only for the rows round its head (build_rows);
    build_all finishes it on the next turn. A row is built when its 4*w slots
    hold their geometric neighbours with every edge set_edge wrote on top.
    set_edge and portal linking build the rows they write into first, so
    building a row never overwrites an edge. complete: every row is built
    (True from the start for an eager Map). Until then a slot in an unbuilt
    row reads -1, like kelp.
    """

    __slots__ = (
        "w", "h", "n",
        # static layer
        "edge", "portal_id", "nbr", "spawns",
        # dynamic layer
        "last_seen", "pearl", "next_spawn", "occ", "pearl_tiles", "enemy_view", "ally_heads",
        # the ring round our queen's head this round (filled by intel.board, not by update)
        "reserved",
        # identity
        "my_id", "my_team",
        # self layer (written by SelfBody only — see selfbody.py)
        "self_seq", "head_seq", "my_length", "self_view",
        # lazy nbr: True once every row is built (an eager Map starts True)
        "complete",
        # internal
        "_portals", "_built", "_todo",
    )

    def __init__(self, w: int, h: int, lazy: bool = False) -> None:
        self.w = w
        self.h = h
        n = w * h
        self.n = n

        # --- static layer ---
        self.edge:      list[int] = [0] * (4 * n)       # 0=unknown 1=open 2=kelp 3=portal
        self.portal_id: list[int] = [-1] * (4 * n)
        self.spawns:    list[int] = [0] * n              # 0=unknown 1=spawns 2=never

        # --- dynamic layer ---
        self.last_seen:  list[int] = [-1] * n
        self.pearl:      list[int] = [0] * n
        self.next_spawn: list[int] = [0] * n             # absolute round; -1=never; 0=unknown
        self.occ:        list[int] = [0] * n
        # tiles with a pearl seen, or a spawn tile (pearl_time >= 0), even out of view
        self.pearl_tiles: set[int] = set()
        # enemy-segment tiles in view this turn (rebuilt by update)
        self.enemy_view: list[int] = []
        # ally head tiles in view this turn, ours excluded (rebuilt by update;
        # safety.friendly_check, spec docs/specs/2026-10-02-friendly-check.md §3)
        self.ally_heads: list[int] = []
        # tiles next to our queen's head this round, blocked for normal dragons
        # (pathfinding.can_enter); refilled every turn by intel.board.update, never
        # filled in the queen's own process. Spec docs/specs/2026-10-02-queen-survival.md §3
        self.reserved: set[int] = set()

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

        # portal_id → list of canonical slots (d in {N=0, W=3})
        self._portals: dict[int, list[int]] = {}

        if lazy:
            # no row built: every slot reads -1 until build_rows / build_all
            self.nbr: list[int] = [-1] * (4 * n)
            self._built = bytearray(h)                   # per row: 1 = built
            self._todo = h                               # rows not built yet
            self.complete = False
            return
        self._built = bytearray(b"\x01") * h
        self._todo = 0
        self.complete = True

        # --- nbr: every slot starts at its geometric neighbour (geo) ---
        # nbr starts optimistic: every unknown edge is passable.
        # Built with slices rather than a per-tile loop: the loop cost ~29M judge
        # points on 32x32 (over 100M on 64x64) on round 0, the slices ~10x less.
        nbr = [0] * (4 * n)
        # north/south: the whole board shifted by one row, wrapping top <-> bottom
        nbr[N::4] = list(range(n - w, n)) + list(range(n - w))
        nbr[S::4] = list(range(w, n)) + list(range(w))
        # east/west: each row shifted by one tile, wrapping within the row
        east: list[int] = []
        west: list[int] = []
        for y in range(0, n, w):                         # one iteration per row
            row = range(y, y + w)
            east += row[1:]
            east.append(y)
            west.append(y + w - 1)
            west += row[:-1]
        nbr[E::4] = east
        nbr[W::4] = west
        self.nbr = nbr

    # -------------------------------------------------------------------
    # Index helpers
    # -------------------------------------------------------------------

    def idx(self, x: int, y: int) -> int:
        """Tile index from board coordinates."""
        return y * self.w + x

    def xy(self, idx: int) -> tuple[int, int]:
        """Board coordinates from tile index."""
        return idx % self.w, idx // self.w

    def geo(self, slot: int) -> int:
        """The geometric neighbour of slot: the tile one step in direction slot & 3
        from tile slot >> 2, wrapping round the board's edges.

        Ignores edges and portals (that is nbr). Edge cases: a 1-wide board's
        east/west step and a 1-high board's north/south step land on the tile itself.
        """
        idx = slot >> 2
        d = slot & 3
        w = self.w
        if d & 1:                                        # E / W: wrap within the row
            y0 = idx - idx % w
            return y0 + (idx - y0 + (1 if d == E else -1)) % w
        return (idx + (w if d == S else -w)) % self.n    # N / S: wrap top <-> bottom

    # -------------------------------------------------------------------
    # Lazy nbr: building rows
    # -------------------------------------------------------------------

    def build_rows(self, y: int, r: int) -> None:
        """Build rows y-r .. y+r (wrapped round the board's top and bottom).

        Rows already built are skipped (their edges stay). 2r+1 >= h: every
        row (build_all). An eager or complete Map: nothing to do.
        """
        if self.complete:
            return
        h = self.h
        if 2 * r + 1 >= h:
            self.build_all()
            return
        built, ids = self._built, range(self.n)
        for yy in range(y - r, y + r + 1):
            yy %= h
            if not built[yy]:
                self._build_row(yy, ids)

    def build_all(self) -> None:
        """Build every row not built yet; complete is True afterwards.

        The rows share the int objects of one list of tile indices (each
        int made once, not once per slot): about 3M points less on 64x64.
        """
        if self.complete:
            return
        built, ids = self._built, list(range(self.n))
        for y in range(self.h):
            if not built[y]:
                self._build_row(y, ids)

    def _build_row(self, y: int, ids) -> None:
        """Write row y's 4*w nbr slots with their geometric neighbours, mark it built.

        ids: the tile indices 0..n-1, as range(n) (a few rows: no list to
        make) or list(range(n)) (many rows: the slots share its ints).
        Overwrites the whole row, so it must only run on an unbuilt row (no
        edge is ever written into one: set_edge builds it first). Slices, no
        per-tile loop. A 1-wide row's east/west slots point at the tile itself.
        """
        w, h, nbr = self.w, self.h, self.nbr
        y0 = y * w
        b = 4 * y0
        e = b + 4 * w
        up = ((y - 1) % h) * w
        down = ((y + 1) % h) * w
        nbr[b + N:e:4] = ids[up:up + w]
        nbr[b + S:e:4] = ids[down:down + w]
        nbr[b + E:e - 3:4] = ids[y0 + 1:y0 + w]          # x = 0 .. w-2: one east
        nbr[e - 4 + E] = ids[y0]                         # x = w-1 wraps to x = 0
        nbr[b + 4 + W:e:4] = ids[y0:y0 + w - 1]          # x = 1 .. w-1: one west
        nbr[b + W] = ids[y0 + w - 1]                     # x = 0 wraps to x = w-1
        self._built[y] = 1
        self._todo -= 1
        if not self._todo:
            self.complete = True

    def _build_rows_of(self, *tiles: int) -> None:
        """Build the rows of the given tiles that aren't built yet (before writing their slots)."""
        w, built = self.w, self._built
        for t in tiles:
            y = t // w
            if not built[y]:
                self._build_row(y, range(self.n))

    # -------------------------------------------------------------------
    # Static edge writing
    # -------------------------------------------------------------------

    def set_edge(self, idx: int, d: int, edge_type: int, pid: int) -> None:
        """Write one edge observation into the static layer.

        edge_type:  1=open  2=kelp  3=portal
        pid:        portal id, or -1

        Lazy map: the rows of both tiles of the edge are built first, so the
        edge sits on top of their geometric values (build_all never undoes it).
        """
        slot1 = idx * 4 + d
        edge = self.edge
        # Skip if already written with the same data
        if edge[slot1] == edge_type and self.portal_id[slot1] == pid:
            return

        # Both slots for this physical edge
        d2 = (d + 2) & 3
        idx2 = self.geo(slot1)
        slot2 = idx2 * 4 + d2

        edge[slot1] = edge_type
        edge[slot2] = edge_type
        self.portal_id[slot1] = pid
        self.portal_id[slot2] = pid

        if not self.complete:                            # lazy map: rows before writes (inline: hot)
            w, built = self.w, self._built
            if not built[idx // w]:
                self._build_row(idx // w, range(self.n))
            if not built[idx2 // w]:
                self._build_row(idx2 // w, range(self.n))
        nbr = self.nbr

        if edge_type == 1:
            # open — ensure nbr points to geometric neighbour
            nbr[slot1] = idx2
            nbr[slot2] = idx

        elif edge_type == 2:
            # kelp — blocked
            nbr[slot1] = -1
            nbr[slot2] = -1

        elif edge_type == 3:
            # portal — link or mark as unknown-exit
            self._register_portal(pid, slot1, slot2, d)

    def _register_portal(self, pid: int, slot1: int, slot2: int, d: int) -> None:
        """Register a portal endpoint and link when both ends are known.

        Canonical slot: the one with d in {N=0, W=3}.
        """
        # Determine canonical slot for this endpoint
        if d == N or d == W:
            canon = slot1
        else:
            canon = slot2

        portals = self._portals
        if pid not in portals:
            # First endpoint — mark as unknown exit
            portals[pid] = [canon]
            self.nbr[slot1] = -2
            self.nbr[slot2] = -2
        else:
            endpoints = portals[pid]
            if canon in endpoints:
                # Same endpoint seen again — nothing to do unless still unlinked
                if self.nbr[slot1] == -2:
                    # Still only one endpoint known
                    return
                return

            endpoints.append(canon)
            # Now we have both endpoints — link them
            self._link_portal_pair(endpoints[0], endpoints[1], d)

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
        idx_a_other = self.geo(canon_a)
        slot_a_opp = idx_a_other * 4 + d_opp

        idx_b_canon = canon_b >> 2
        idx_b_other = self.geo(canon_b)
        slot_b_opp = idx_b_other * 4 + d_opp

        if not self.complete:                            # lazy map: rows before writes
            self._build_rows_of(idx_a_canon, idx_a_other, idx_b_canon, idx_b_other)
        nbr = self.nbr

        if d_a == N:
            # Horizontal edge: canonical d=N (north side), partner d=S (south side)
            # Edge A: between idx_a_other (tile above, via N) and idx_a_canon (tile below)
            # Actually canonical d=N means: tile idx_a_canon has this edge on its North side
            # The tile on the other side is idx_a_other (the tile to the north = geo(canon_a))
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
            # Edge A: between idx_a_other (tile to the west = geo() via W) and idx_a_canon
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

        ct: a helper.Controller, read through its raw protocol lines (spec
        docs/specs/2026-10-03-cpu-cuts.md §A); any other object (the tests'
        FakeCt: .get_tiles() returning Tile objects) goes through
        _update_objects. round_num: the current round number.

        The raw path makes the same writes, in the same tile order, as
        _update_objects, without the helper's 49 Position / Tile objects and
        their getters (6.8M -> 3.3M points a turn):
          - tile i of the window, row-major from the top left, is at
            ((hx - 3 + i % 7) % w, (hy - 3 + i // 7) % h): the helper's own
            window formula round our head (hx, hy);
          - has_pearl and pearl_time come from one split of the joined tile
            lines ("x y hasPearl pearlTime" each);
          - dragon parts are parsed from the body lines ("team id x y facing
            isHead") only if there are any;
          - the edge lines (8 rows of horizontal edges, then 7 of vertical
            ones; "." open, "w" kelp, a number a portal id) are parsed only
            when a tile in view still has an unknown edge, and go through
            set_edge as before.

        Edge cases: our own head takes its facing from the controller
        (ct.head.dir, the DIR line), as the helper's own head object does;
        our other segments take their body line's facing. Maps are at least
        7x7 (the engine refuses smaller), so the window never repeats a
        tile; if it did, tiles are still written in window order. The raw
        lines are helper internals (Vision._tile_lines, _body_lines,
        _edge_lines), fixed by PROTOCOL 3.
        """
        vis = getattr(ct, "vision", None)
        if vis is None or not hasattr(vis, "_tile_lines"):
            self._update_objects(ct, round_num)
            return
        w, h = self.w, self.h
        head = ct.head
        my_id = self.my_id = head.dragon_id
        my_team = self.my_team = _TEAM_BY_TEXT[head.team.value]
        self_view = self.self_view = {}
        enemy_view = self.enemy_view = []
        ally_heads = self.ally_heads = []
        last_seen, pearl_arr, next_spawn, spawns_arr = self.last_seen, self.pearl, self.next_spawn, self.spawns
        occ_arr, pearl_tiles, edge = self.occ, self.pearl_tiles, self.edge

        pos = head.position
        x0, y0 = pos.x - 3, pos.y - 3
        cols = [(x0 + c) % w for c in range(7)]
        idxs = [((y0 + r) % h) * w + cx for r in range(7) for cx in cols]
        tok = "".join(vis._tile_lines).split()
        hps = tok[2::4]
        pts = tok[3::4]
        parts = None
        if vis._body_lines:
            parts = {}
            for line in vis._body_lines:
                team, did, x, y, facing, is_head = line.split()
                parts[int(y) * w + int(x)] = (int(did), team, facing, is_head == "1")
        hor = ver = None

        for i in range(49):
            idx = idxs[i]
            last_seen[idx] = round_num
            has_pearl = hps[i] == "1"
            pearl_arr[idx] = 1 if has_pearl else 0
            pt = pts[i]
            if pt == "-1":
                next_spawn[idx] = -1
                spawns_arr[idx] = 2
                if has_pearl:
                    pearl_tiles.add(idx)
                else:
                    pearl_tiles.discard(idx)
            else:
                next_spawn[idx] = round_num + int(pt)
                if spawns_arr[idx] == 0:
                    spawns_arr[idx] = 1
                pearl_tiles.add(idx)

            p = parts.get(idx) if parts else None
            if p is None:
                occ_arr[idx] = 0
            elif p[0] == my_id:
                occ_arr[idx] = 0
                self_view[idx] = _DIR_BY_TEXT[head.dir.value] if p[3] else _DIR_BY_TEXT[p[2]]
            else:
                team = _TEAM_BY_TEXT[p[1]]
                is_head = 1 if p[3] else 0
                occ_arr[idx] = pack_occ(team, is_head, _DIR_BY_TEXT[p[2]], p[0])
                if team != my_team:
                    enemy_view.append(idx)
                elif is_head:
                    ally_heads.append(idx)

            # static layer: as _update_objects, a tile whose four edges are known has nothing to add
            base = idx * 4
            if edge[base] and edge[base + 1] and edge[base + 2] and edge[base + 3]:
                continue
            if hor is None:
                el = vis._edge_lines
                hor = "".join(el[:8]).split()
                ver = "".join(el[8:]).split()
            west = i + i // 7
            for d, t in ((N, hor[i]), (E, ver[west + 1]), (S, hor[i + 7]), (W, ver[west])):
                if t == ".":
                    self.set_edge(idx, d, 1, -1)
                elif t == "w":
                    self.set_edge(idx, d, 2, -1)
                else:
                    self.set_edge(idx, d, 3, int(t))

    def _update_objects(self, ct: object, round_num: int) -> None:
        """Map.update through the helper's Tile objects (ct.get_tiles()): for objects without raw lines.

        Also rebuilds enemy_view (every enemy segment in view) and ally_heads
        (every ally head in view: our team, not our id, is_head), one append
        per tile found, in the same loop.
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
        ally_heads = self.ally_heads = []

        tiles = ct.get_tiles()
        for tile in tiles:
            pos = tile.get_position()
            idx = pos.y * w + pos.x

            # --- dynamic layer ---
            last_seen[idx] = round_num

            has_pearl = tile.has_pearl()
            pearl_arr[idx] = 1 if has_pearl else 0

            # pearl_tiles: a pearl here, or a spawn tile; a dropped pearl on a
            # never-spawn tile leaves once we see it gone
            pt = tile.get_pearl_time()
            if pt == -1:
                next_spawn[idx] = -1
                spawns_arr[idx] = 2
                if has_pearl:
                    pearl_tiles.add(idx)
                else:
                    pearl_tiles.discard(idx)
            else:
                next_spawn[idx] = round_num + pt
                if spawns_arr[idx] == 0:
                    spawns_arr[idx] = 1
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
                is_head = 1 if dragon.is_head() else 0
                occ_arr[idx] = pack_occ(
                    team,
                    is_head,
                    dir_map[dragon.get_dir()],
                    dragon.get_id(),
                )
                if team != my_team:
                    enemy_view.append(idx)
                elif is_head:
                    ally_heads.append(idx)          # an ally's head (ours is never here: own id above)

            # --- static layer: edges ---
            # Edges never change, and set_edge ignores a known edge re-seen with the
            # same data, so a tile whose four edges are all known has nothing to add.
            # Skipping it saves most of the per-turn update cost. Portal linking is
            # unaffected: it happens when the other end's still-unknown edge is seen.
            base = idx * 4
            if edge[base] and edge[base + 1] and edge[base + 2] and edge[base + 3]:
                continue
            for d in range(4):
                helper_dir = dir_list[d]
                edge_obj = tile.get_edge(helper_dir)
                etype = edge_map[edge_obj.get_edge_type()]
                pid = edge_obj.get_portal_id()
                self.set_edge(idx, d, etype, pid)
