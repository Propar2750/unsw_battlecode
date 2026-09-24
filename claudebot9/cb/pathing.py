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
        t0: int = 0, budget=None, min_nodes: int = 0) -> BfsResult:
    """BFS from `start`, expanding at most `max_nodes` tiles.

    allowed_first: iterable of directions permitted for the first step (None = all).
    A tile is entered at step t = dist and must not be blocked at t (see movement).
    Pearls along the path (present, or spawning before we arrive: movement.pearl_at)
    count as eaten, which delays our own segments by one step each (see
    movement.Occupancy.blocked_at); the start tile eats only if t0 >= 1.
    Unknown edges are optimistic (open), so unexplored space is reachable.
    max_nodes <= 0 returns an empty result.
    budget: an optional budget.Budget; once `min_nodes` tiles have been expanded the
    search also stops (exhausted) as soon as budget.over_search() is true, checked
    every 16 expansions. Without a budget only max_nodes bounds the search.

    Occupancy.blocked_at and pearl_at are inlined in the loop (same rules, see their
    docstrings): a function call costs ~4k points in the judge and this loop runs up
    to 4 * max_nodes times per turn.
    """
    if max_nodes <= 0:
        return BfsResult(start, {start: t0}, {}, [], True)
    nbr = world.nbr
    pearl, next_spawn, last_seen = world.pearl, world.next_spawn, world.last_seen
    now = occ.now
    blocked_at = occ.blocked_at
    vacate = occ.vacate
    own = occ.own
    dist = {start: t0}
    eaten = {start: pearl_at(world, start, now + t0 - 1) if t0 >= 1 else 0}
    first = {}
    queue = []              # reached tiles in BFS order, start excluded: also the result's `order`
    push = queue.append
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
    qi = 0
    expanded = 0
    check_from = min_nodes if budget is not None else max_nodes
    while qi < len(queue):
        if expanded >= max_nodes:
            return BfsResult(start, dist, first, queue, True)
        if expanded >= check_from and not expanded & 15 and budget.over_search():
            return BfsResult(start, dist, first, queue, True)
        cur = queue[qi]
        qi += 1
        expanded += 1
        t = dist[cur] + 1
        e = eaten[cur]
        f = first[cur]
        rnd = now + t - 1       # the round in which step t happens
        base = cur * 4
        for nxt in nbr[base:base + 4]:
            if nxt < 0 or nxt in dist:
                continue
            if nxt in vacate:
                v = vacate[nxt]
                if e and nxt in own:
                    v += e
                if v >= t:
                    continue
            dist[nxt] = t
            if pearl[nxt]:
                eaten[nxt] = e + 1
            else:
                ns = next_spawn[nxt]
                eaten[nxt] = e + 1 if 0 < ns <= rnd and last_seen[nxt] < ns else e
            first[nxt] = f
            push(nxt)
    return BfsResult(start, dist, first, queue, False)


def path_to(world: WorldMap, res: BfsResult, idx: int) -> list[int] | None:
    """The tiles of a shortest path from res.start to `idx` as the BFS found it,
    start excluded, `idx` last (so len(path) == res.dist[idx] - res.dist[start]).

    Walks back from idx: a predecessor is a neighbour one step closer to the start with
    the same first direction. Every edge is two-way (a portal links both ends, kelp blocks
    both sides), so the tiles that can step onto a tile are exactly the ones it can step
    onto, and world.nbr serves both ways. Blocking depends only on the tile entered and
    the step number, so any such predecessor chain is a path the BFS could have taken;
    the pearls eaten along it may differ from the BFS's own choice.

    Edge cases: idx == res.start gives []; an idx the BFS never reached gives None; a
    broken chain (a result not produced by bfs over this world) gives None.
    """
    dist, first = res.dist, res.first
    d = dist.get(idx)
    if d is None:
        return None
    if idx == res.start:
        return []
    d0 = dist[res.start]
    f = first.get(idx)
    nbr = world.nbr
    path = [idx]
    cur = idx
    while d > d0 + 1:
        base = cur * 4
        prev = -1
        for q in nbr[base:base + 4]:
            if q >= 0 and dist.get(q) == d - 1 and first.get(q) == f and q != res.start:
                prev = q
                break
        if prev < 0:
            return None
        path.append(prev)
        cur = prev
        d -= 1
    if f is None or nbr[res.start * 4 + f] != cur:
        return None
    path.reverse()
    return path
