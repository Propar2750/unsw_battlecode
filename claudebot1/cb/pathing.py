"""Bounded, time-aware breadth-first search over WorldMap.nbr.

The result stores, for every reached tile, its distance and the first direction
taken from the start, so any module can turn a chosen target into this turn's move
without a second search. Portals and wrap-around are already inside nbr.
"""
from .geometry import DIRS
from .movement import Occupancy, pearl_at
from .world import WorldMap


class BfsResult:
    __slots__ = ("start", "dist", "first", "order", "exhausted")

    def __init__(self, start: int, dist: dict, first: dict, order: list, exhausted: bool):
        self.start = start
        self.dist = dist        # idx -> steps from start (start itself is 0)
        self.first = first      # idx -> first direction from start (absent for start)
        self.order = order      # reached tiles in increasing distance, start excluded
        self.exhausted = exhausted   # True when max_nodes stopped the search

    def first_dir(self, idx: int) -> int | None:
        return self.first.get(idx)


def bfs(world: WorldMap, occ: Occupancy, start: int, max_nodes: int, allowed_first=None,
        t0: int = 0) -> BfsResult:
    """BFS from `start`, expanding at most `max_nodes` tiles.

    allowed_first: iterable of directions permitted for the first step (None = all).
    A tile is entered at step t = dist and must not be blocked at t (see movement).
    Pearls along the path (present, or spawning before we arrive: movement.pearl_at)
    count as eaten, which delays our own segments by one step each (see
    movement.Occupancy.blocked_at); the start tile eats only if t0 >= 1.
    Unknown edges are optimistic (open), so unexplored space is reachable.
    max_nodes <= 0 returns an empty result.
    """
    if max_nodes <= 0:
        return BfsResult(start, {start: t0}, {}, [], True)
    nbr = world.nbr
    now = occ.now
    blocked_at = occ.blocked_at
    dist = {start: t0}
    eaten = {start: pearl_at(world, start, now + t0 - 1) if t0 >= 1 else 0}
    first = {}
    order = []
    queue = []
    base = start * 4
    e0 = eaten[start]
    allowed = DIRS if allowed_first is None else tuple(allowed_first)
    for d in allowed:
        nxt = nbr[base + d]
        if nxt < 0 or nxt in dist or blocked_at(nxt, t0 + 1, e0):
            continue
        dist[nxt] = t0 + 1
        eaten[nxt] = e0 + pearl_at(world, nxt, now + t0)
        first[nxt] = d
        queue.append(nxt)
        order.append(nxt)
    qi = 0
    expanded = 0
    while qi < len(queue):
        if expanded >= max_nodes:
            return BfsResult(start, dist, first, order, True)
        cur = queue[qi]
        qi += 1
        expanded += 1
        t = dist[cur] + 1
        e = eaten[cur]
        f = first[cur]
        base = cur * 4
        for d in DIRS:
            nxt = nbr[base + d]
            if nxt < 0 or nxt in dist or blocked_at(nxt, t, e):
                continue
            dist[nxt] = t
            eaten[nxt] = e + pearl_at(world, nxt, now + t - 1)
            first[nxt] = f
            queue.append(nxt)
            order.append(nxt)
    return BfsResult(start, dist, first, order, False)
