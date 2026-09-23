"""The single owner of move legality and safety.

Everything that can kill a dragon by moving is decided here and nowhere else:
kelp, unlinked portals, any segment still present when we arrive (own tail included),
another head on the destination, head-on risk from a neighbouring head, sprint
affordability, and dead-end pockets (flood fill).

Time convention: t = 1 is the step decided this turn; t = k is the k-th step along a
planned path (or the k-th step of a sprint). A tile holding a segment with
vacate_after == v is blocked at step t iff v >= t.
"""
from .dragons import UNKNOWN_VACATE
from .geometry import DIRS, opposite
from .world import WorldMap

BLOCKED, RISKY, SAFE = 0, 1, 2


class Occupancy:
    """Answers blocked_at(idx, t) from the merged vacate tables, and knows where heads are."""
    __slots__ = ("vacate", "head_tiles", "risky_tiles")

    def __init__(self, vacate: dict[int, int], head_tiles: set[int], risky_tiles: set[int]):
        self.vacate = vacate
        self.head_tiles = head_tiles
        self.risky_tiles = risky_tiles

    def blocked_at(self, idx: int, t: int) -> bool:
        v = self.vacate.get(idx)
        return v is not None and v >= t


def build_occupancy(world: WorldMap, snap, dragons: dict, vacate: dict[int, int], own_vacate: dict[int, int],
                    stale_turns: int) -> Occupancy:
    """Merges what we see, what we remember, and our exact own body into one Occupancy.

    - visible segments use the reconstructed vacate times
    - our own segments (also the ones outside the window) use the exact table
    - remembered segments just outside the window, seen within `stale_turns`, block for
      a couple of steps because a body rarely clears that fast
    - head tiles of every other dragon are recorded, and every tile a foreign head could
      step onto next is `risky` (a head-on collision kills both dragons)
    """
    merged = dict(vacate)
    merged.update(own_vacate)
    now = snap.round
    visible = set(snap.visible)
    occ, occ_seen = world.occ, world.occ_seen
    if stale_turns > 0:
        # cheap scan of the recently seen ring: only tiles seen in the last `stale_turns` rounds
        for idx in _recent_ring(world, snap, stale_turns):
            if idx in visible or idx in merged:
                continue
            if occ[idx] and now - occ_seen[idx] <= stale_turns:
                merged[idx] = 2
    head_tiles = set()
    risky = set()
    my_id = snap.my_id
    for dv in dragons.values():
        if dv.dragon_id == my_id or dv.head is None:
            continue
        head_tiles.add(dv.head)
        merged[dv.head] = max(merged.get(dv.head, 0), UNKNOWN_VACATE if not dv.complete else merged.get(dv.head, 1))
        base = dv.head * 4
        for d in DIRS:
            dest = world.nbr[base + d]
            if dest >= 0:
                risky.add(dest)
    return Occupancy(merged, head_tiles, risky)


def _recent_ring(world: WorldMap, snap, stale_turns: int):
    """Tiles within stale_turns of the window edge (Chebyshev radius 3 + stale_turns), excluding the window."""
    from .geometry import window_indices
    r = 3 + stale_turns
    return window_indices(snap.head, r, world.w, world.h)


def classify_step(world: WorldMap, occ: Occupancy, from_idx: int, d: int, t: int) -> tuple[int, int]:
    """(status, destination) for stepping from from_idx in direction d as step t.

    BLOCKED: kelp, an unlinked portal, a segment still there at t, or another head.
    RISKY:   free, but a foreign head could move onto it as well (head-on).
    SAFE:    free and no head next to it.
    Destination is -1 when BLOCKED by an edge.
    """
    dest = world.nbr[from_idx * 4 + (d & 3)]
    if dest < 0:
        return BLOCKED, -1
    if dest in occ.head_tiles or occ.blocked_at(dest, t):
        return BLOCKED, dest
    if dest in occ.risky_tiles:
        return RISKY, dest
    return SAFE, dest


def first_steps(world: WorldMap, occ: Occupancy, head: int) -> list[tuple[int, int, int]]:
    """All four directions as (status, direction, destination), for the step decided this turn."""
    out = []
    for d in DIRS:
        status, dest = classify_step(world, occ, head, d, 1)
        out.append((status, d, dest))
    return out


def sprint_affordable(length: int, steps: int) -> bool:
    """n steps cost n - 1 segments and the dragon must keep at least 2, so length - (n - 1) >= 2."""
    return steps >= 1 and length - (steps - 1) >= 2


def reachable_area(world: WorldMap, occ: Occupancy, start: int, t0: int, need: int, cap: int,
                   want: int | None = None) -> tuple[int, bool]:
    """Time-aware flood fill from `start` (which we occupy at step t0).

    Counts tiles reachable while respecting vacate times, stopping early once `need`
    tiles are counted or `cap` nodes were expanded. Returns (count, want_reached),
    where want_reached tells whether tile `want` (typically our own tail) was reached.
    A start that is itself blocked still counts as 1 (we are standing on it).
    """
    nbr = world.nbr
    blocked_at = occ.blocked_at
    dist = {start: t0}
    queue = [start]
    qi = 0
    count = 1
    found = start == want
    limit = max(need, 1)
    while qi < len(queue) and count < limit and qi < cap:
        cur = queue[qi]
        qi += 1
        t = dist[cur] + 1
        base = cur * 4
        for d in DIRS:
            nxt = nbr[base + d]
            if nxt < 0 or nxt in dist or blocked_at(nxt, t):
                continue
            dist[nxt] = t
            queue.append(nxt)
            count += 1
            if nxt == want:
                found = True
            if count >= limit:
                break
    return count, found


def trap_safe(world: WorldMap, occ: Occupancy, dest: int, length: int, margin: int, cap: int,
              own_tail: int | None) -> tuple[bool, int]:
    """Whether moving onto `dest` this turn leaves enough room to keep living.

    Safe if the time-aware reachable area from dest is at least length + margin, or if
    our own tail is reachable (following the tail is always survivable while nothing
    else interferes). Returns (safe, area_counted).
    """
    need = max(2, length + margin)
    area, tail_ok = reachable_area(world, occ, dest, 1, need, cap, own_tail)
    return (area >= need or tail_ok), area


def fallback_direction(steps: list[tuple[int, int, int]], facing: int) -> int:
    """The least bad direction when planning failed: SAFE before RISKY before BLOCKED,
    keep facing when tied, and never the reverse unless everything else is blocked."""
    best, best_key = facing, (-1, -1)
    back = opposite(facing)
    for status, d, _ in steps:
        key = (status, 1 if d == facing else 0 if d != back else -1)
        if key > best_key:
            best, best_key = d, key
    return best
