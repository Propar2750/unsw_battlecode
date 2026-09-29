"""Per-turn reconstruction of every dragon in view, plus exact tracking of our own body.

From the Snapshot's parts we rebuild chains: a body segment's facing points at the
next segment towards the head, so following facings from a tail reaches the head.
The output is a `vacate_after` table: for a tile holding a segment, the number of my
turns after which that segment will have moved on, assuming its dragon neither eats
nor dies. A tail is 1, the segment before it 2, and so on. A head, and any segment
whose distance from the tail is unknown because the chain leaves the window, gets
UNKNOWN_VACATE (treated as never vacating by the planner, which is the safe choice).

Timing convention (see movement.py): my step number t (t = 1 is the move I decide
this turn) can enter a tile only if vacate_after[tile] < t. Since every other dragon
takes exactly one turn between two of mine, and the self-collision check runs before
my own tail advances, the same rule holds for my own body, with one twist that the
planner must apply: a step that eats a pearl does not advance my tail, so every own
segment stays one step longer per pearl eaten (movement.Occupancy.blocked_at).

OwnBody keeps our exact segment list (head first) across turns, which the window
cannot show once we are long. It is rebuilt from the window when the history is
inconsistent (process restart or a split child). Its vacate table is exact even when
only a prefix of the body is known, because the true length is always reported.
"""
from .geometry import DIRS, opposite, step
from .vision import Part, Snapshot
from .world import NBR_UNLINKED

UNKNOWN_VACATE = 1 << 20


class DragonView:
    """What we know about one dragon this turn."""
    __slots__ = ("dragon_id", "is_mine", "parts", "head", "tail", "chain", "complete")

    def __init__(self, dragon_id: int, is_mine: bool):
        self.dragon_id = dragon_id
        self.is_mine = is_mine
        self.parts: dict[int, Part] = {}
        self.head: int | None = None
        self.tail: int | None = None
        self.chain: list[int] = []     # tail first, head last, only the visible run from the tail
        self.complete = False          # chain reaches from the tail to the head with nothing missing


def reconstruct(snap: Snapshot, nbr: list[int] | None = None) -> tuple[dict[int, DragonView], dict[int, int]]:
    """Groups visible parts by dragon and computes vacate times.

    Returns (dragons by id, vacate_after by tile index). Tiles without a segment are
    absent from vacate_after. Malformed input (two parts on one tile, a facing that
    points off the visible chain) degrades to UNKNOWN_VACATE for the affected parts.

    A run's rearmost segment is only a confirmed tail when all four of its neighbours
    are inside the window (snap.visible): a segment on the window's edge may continue
    out of view, so its whole run keeps UNKNOWN_VACATE. Parts that are not themselves
    in snap.visible (hand-built snapshots in unit tests; never a real turn, where every
    part comes from the window) are taken at face value.

    nbr (optional, WorldMap.nbr) makes all of this portal-aware: a facing across a
    linked portal points at the far side, and the "neighbours" of a tail candidate are
    the tiles a step from it actually reaches, so a segment that has just come out of a
    portal whose other end is outside the window (or not linked yet) is not a confirmed
    tail. Without nbr the geometric neighbours are used, and such a segment in the
    middle of the window was taken for the tail with vacate 1 (claudebot6 bug: the
    planner then counted the rest of that body as clearing one turn at a time while it
    was still streaming out of the portal).
    """
    w, h = snap.w, snap.h
    vis = set(snap.visible) if snap.visible else None
    dragons: dict[int, DragonView] = {}
    for p in snap.parts:
        dv = dragons.get(p.dragon_id)
        if dv is None:
            dv = dragons[p.dragon_id] = DragonView(p.dragon_id, p.is_mine)
        dv.parts[p.idx] = p
        if p.is_head:
            dv.head = p.idx

    vacate: dict[int, int] = {}
    for dv in dragons.values():
        pointed_at = set()
        for idx, p in dv.parts.items():
            if not p.is_head:
                nxt = _next_tile(idx, p.facing, nbr, w, h)
                if nxt >= 0:
                    pointed_at.add(nxt)
        tails = [idx for idx, p in dv.parts.items() if not p.is_head and idx not in pointed_at]
        for idx in dv.parts:
            vacate[idx] = UNKNOWN_VACATE
        if len(tails) != 1:
            # The tail is outside the window (or the input is malformed): the only thing
            # we know is that no visible segment vacates sooner than its distance from
            # the visible run's end, which we cannot bound. Keep everything unknown.
            continue
        tail = tails[0]
        if vis is not None and tail in vis and not _enclosed(tail, vis, nbr, w, h):
            # the rearmost visible segment sits on the window edge (or next to a portal
            # leading out of it): the real tail may be further back, so nothing about
            # this dragon's vacate times is known
            continue
        dv.tail = tail
        chain = []
        cur = tail
        seen = set()
        while cur in dv.parts and cur not in seen:
            seen.add(cur)
            chain.append(cur)
            p = dv.parts[cur]
            if p.is_head:
                break
            cur = _next_tile(cur, p.facing, nbr, w, h)
        dv.chain = chain
        dv.complete = bool(chain) and dv.parts[chain[-1]].is_head
        # The head vacates its tile the moment it moves, which is after the rest; if the
        # chain is complete, the head's tile is freed when the tail catches up: after len(chain) turns.
        for k, idx in enumerate(chain, start=1):
            vacate[idx] = k
        if not dv.complete and chain:
            # visible run does not reach the head; the run's vacate times are still right
            pass
    return dragons, vacate


def _next_tile(idx: int, d: int, nbr, w: int, h: int) -> int:
    """The tile a step d from idx reaches: through nbr when given (portals; a negative
    code for kelp or an unlinked portal), else the geometric wrapped neighbour."""
    if nbr is None:
        return step(idx, d, w, h)
    return nbr[idx * 4 + (d & 3)]


def _enclosed(idx: int, vis, nbr, w: int, h: int) -> bool:
    """Whether every tile that could step onto idx is inside the window `vis`: with nbr,
    the destinations of its four slots (kelp needs no check, an unlinked portal could
    lead anywhere), else its four geometric neighbours."""
    if nbr is None:
        return all(step(idx, d, w, h) in vis for d in DIRS)
    for dest in nbr[idx * 4:idx * 4 + 4]:
        if dest == NBR_UNLINKED or (dest >= 0 and dest not in vis):
            return False
    return True


def hidden_segments(dragons: dict[int, DragonView], vacate: dict[int, int], visible,
                    my_id: int, nbr: list[int] | None, w: int, h: int) -> dict[int, int]:
    """Tiles outside the window that certainly hold a segment, with their vacate times.

    A visible body segment's facing points at the next segment towards its head, so when
    that tile is outside the window (`visible`) it is occupied even though we cannot see
    it: by the next segment or by the head itself. Such a tile vacates one turn after the
    segment pointing at it when that one's time is known (vacate + 1), else never
    (UNKNOWN_VACATE). Only the one tile per visible run is known; the rest of the body
    beyond it stays unknown, and so does anything behind a run's rearmost segment.
    (arena vs greedy, round 28: an enemy body left the window westwards, the flood took
    the hidden tile for an open corridor, and we walked into a dead end.)

    Edge cases: our own dragon (`my_id`) is skipped, OwnBody tracks it exactly; a facing
    across a linked portal follows `nbr` (the next segment is on the far side), and across
    an unlinked portal (nbr < 0) nothing is inferred; without `nbr` the geometric wrapped
    neighbour is used; a pointed-at tile that is visible or holds a visible part of the
    same dragon adds nothing; an empty `visible` (hand-built snapshots) infers nothing.
    When two segments point at the same hidden tile the larger time wins.
    """
    out: dict[int, int] = {}
    if not visible:
        return out
    vis = visible if isinstance(visible, (set, frozenset)) else set(visible)
    for dv in dragons.values():
        if dv.dragon_id == my_id:
            continue
        parts = dv.parts
        for idx, p in parts.items():
            if p.is_head:
                continue
            if nbr is not None:
                dest = nbr[idx * 4 + (p.facing & 3)]
                if dest < 0:
                    continue
            else:
                dest = step(idx, p.facing, w, h)
            if dest in vis or dest in parts:
                continue
            v = vacate.get(idx, UNKNOWN_VACATE)
            v = UNKNOWN_VACATE if v >= UNKNOWN_VACATE else v + 1
            if out.get(dest, 0) < v:
                out[dest] = v
    return out


class OwnBody:
    """Exact list of our segments, head first, maintained from our own moves.

    `nbr` (optional, WorldMap.nbr) makes the predicted head follow portals; without it
    a portal step mismatches the observed head and the body is rebuilt from the window.
    """
    __slots__ = ("segments", "complete", "length", "w", "h", "nbr")

    def __init__(self, w: int, h: int, nbr: list[int] | None = None):
        self.w, self.h = w, h
        self.nbr = nbr
        self.segments: list[int] = []
        self.complete = False
        self.length = 0          # true length as reported by the engine

    def _step(self, idx: int, d: int) -> int:
        """Where our head lands stepping d from idx: through a linked portal if nbr knows one."""
        if self.nbr is not None:
            dest = self.nbr[idx * 4 + (d & 3)]
            if dest >= 0:
                return dest
        return step(idx, d, self.w, self.h)

    def _rebuild_from_view(self, snap: Snapshot, dragons: dict[int, DragonView]) -> None:
        """Fallback after a restart or split: use whatever of us is visible (following
        facings through linked portals when self.nbr is set)."""
        dv = dragons.get(snap.my_id)
        if dv is None or dv.head is None:
            self.segments = [snap.head]
            self.complete = snap.length == 1
            return
        if dv.complete:
            self.segments = list(reversed(dv.chain))
            self.complete = len(self.segments) == snap.length
            if not self.complete:
                self.segments = self.segments[:snap.length]
            return
        # Follow the chain backwards from the head as far as it is visible.
        segs = [dv.head]
        back = {}
        for idx, p in dv.parts.items():
            if not p.is_head:
                nxt = _next_tile(idx, p.facing, self.nbr, self.w, self.h)
                if nxt >= 0:
                    back[nxt] = idx
        cur = dv.head
        while cur in back and len(segs) < snap.length:
            cur = back[cur]
            segs.append(cur)
        self.segments = segs
        self.complete = len(segs) == snap.length

    def update(self, snap: Snapshot, dragons: dict[int, DragonView], moves_made: list[int], split_off: int) -> None:
        """Advances the body by the steps we sent last turn, then reconciles with the window.

        moves_made: directions of last turn's MOVE (empty on the first turn or after a split).
        split_off: segments removed from the tail by last turn's SPLIT (0 if none).
        If the predicted head disagrees with the observed head (portal, restart, or the
        first turn) the body is rebuilt from the window instead.

        A partly known body (a long dragon whose rear has never been in view) is a prefix
        of the true body, and stays one when advanced: each move adds the new head in
        front, eating keeps the rear, and the list is cut to the reported length. So the
        prediction is kept whenever its head matches, and replaced by the window's chain
        only when that one is longer; a body that has been followed for `length` moves
        is then complete even though the window never showed all of it. (Before
        claudebot3 a partial body was rebuilt from the window every turn and so never
        became complete: a long dragon never knew its own tail.) After a split the child
        took the rear `split_off` segments of the true body (of the previous length), so
        a partial list only loses what lies beyond length - split_off.
        """
        predicted = None
        if self.segments and (moves_made or split_off):
            segs = self.segments
            if split_off:
                segs = segs[:max(1, max(self.length, len(segs)) - split_off)]
            for d in moves_made:
                segs.insert(0, self._step(segs[0], d))
            predicted = segs[:snap.length]
        if predicted and predicted[0] == snap.head:
            self.segments = predicted
            if len(predicted) < snap.length:
                self._rebuild_from_view(snap, dragons)
                if len(self.segments) < len(predicted):
                    self.segments = predicted
        else:
            self._rebuild_from_view(snap, dragons)
        self.complete = len(self.segments) == snap.length
        self.length = snap.length
        # portals: the head appears somewhere else; the window-based rebuild handles it above.

    def tail(self) -> int | None:
        return self.segments[-1] if self.segments else None

    def vacate_table(self) -> dict[int, int]:
        """vacate_after for our known segments: head = true length, ..., tail = 1.

        Uses the engine-reported length, so a partially known body (only the first k
        segments) still gets exact times: the k-th known segment is length - k + 1,
        never 1, because the real tail lies further back.
        """
        n = max(self.length, len(self.segments))
        return {idx: n - i for i, idx in enumerate(self.segments)}
