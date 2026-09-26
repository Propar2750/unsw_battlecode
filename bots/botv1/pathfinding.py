"""Walking paths over the Map: which tiles the head can enter, BFS, and A*.

A path is a list of direction ints (N=0 E=1 S=2 W=3), one per turn, no sprinting.
Step t of a path (t = 1, 2, ...) is taken in round now + t - 1.

Every search here uses can_enter(), so all planners share one set of rules:
  - kelp (nbr == -1) is never crossed; a portal whose exit we haven't seen
    (nbr == -2) is never crossed either, since we can't know where it leads;
  - edges we haven't seen are assumed open (Map.nbr starts optimistic);
  - our own segment k (0 = head) leaves its tile after my_length - k steps.
    The engine checks for collisions before anything moves, so moving into our
    own tail kills us even if the tail moves that same turn. A tile is enterable
    at step t only once its segment is gone *before* the step:
    my_length - k <= t - 1. That also rules out reversing into the neck;
  - another dragon's segment blocks its tile if it was seen within max_age
    rounds. Older sightings are treated as gone because dragons move;
  - the start tile is never a target, and a path never revisits a tile.

Not modelled (callers should allow some slack):
  - eating a pearl on the way stops the tail for a turn, so our body frees one
    step later per pearl eaten;
  - other dragons' future movement.

Search results only store tiles that were actually reached. A tile that was
blocked at an early step can still be reached later by a longer path, once our
tail has left it. Blocking only ever gets less strict as t grows, so BFS and
A* still find the shortest path.
"""
from collections import deque
from heapq import heappop, heappush

N, E, S, W = 0, 1, 2, 3


def can_enter(m, idx: int, t: int, now: int, max_age: int = 0) -> bool:
    """True if the head can step onto idx as step t of a path started in round now."""
    if m.is_self(idx) and m.my_length - m.self_index(idx) > t - 1:
        return False
    return not (m.occ[idx] and now - m.last_seen[idx] <= max_age)


class Search:
    """What a BFS reached: distances, parents, and the goal tile it stopped on."""

    __slots__ = ("start", "dist", "parent", "first", "found")

    def __init__(self, start: int) -> None:
        self.start = start
        self.dist = {start: 0}          # idx -> steps from start
        self.parent = {start: (-1, -1)}  # idx -> (previous idx, direction taken from it)
        self.first = {start: -1}         # idx -> first direction of the path to it
        self.found = -1                  # goal tile the search stopped on, -1 if none

    def reached(self, idx: int) -> bool:
        return idx in self.dist

    def path(self, idx: int):
        """Directions from start to idx, or None if idx was not reached."""
        if idx not in self.parent:
            return None
        dirs = []
        while idx != self.start:
            idx, d = self.parent[idx]
            dirs.append(d)
        dirs.reverse()
        return dirs


def bfs(m, start: int, now: int, goal=None, max_dist: int = -1, max_age: int = 0) -> Search:
    """Breadth-first search from start, following m.nbr.

    goal(idx, t) -> bool: stop at the first tile where it's true (at the
    smallest t, ties broken in N, E, S, W order) and record it in .found.
    Without a goal, the search runs until everything reachable is found, or
    until max_dist steps if max_dist >= 0.

    Edge cases: start < 0 (head unknown) returns an empty Search with found = -1.
    The goal is never checked on the start tile.
    """
    res = Search(start)
    if start < 0:
        return res
    nbr = m.nbr
    dist, parent, first = res.dist, res.parent, res.first
    q = deque([start])
    while q:
        cur = q.popleft()
        t = dist[cur] + 1
        if 0 <= max_dist < t:
            break
        base = cur * 4
        fc = first[cur]
        for d in range(4):
            nxt = nbr[base + d]
            if nxt < 0 or nxt in dist or not can_enter(m, nxt, t, now, max_age):
                continue
            dist[nxt] = t
            parent[nxt] = (cur, d)
            first[nxt] = d if fc < 0 else fc
            if goal is not None and goal(nxt, t):
                res.found = nxt
                return res
            q.append(nxt)
    return res


def torus_dist(m, a: int, b: int) -> int:
    """Manhattan distance between tiles a and b on the wrapping board, ignoring edges."""
    w, h = m.w, m.h
    dx = abs(a % w - b % w)
    dy = abs(a // w - b // w)
    return min(dx, w - dx) + min(dy, h - dy)


def _portal_tiles(m):
    """(entries, exits): tiles next to a linked portal edge, and where those crossings land."""
    geo = m._geo_nbr        # the board without edges; Map keeps it private but it's read-only here
    nbr = m.nbr
    entries, exits = set(), set()
    for slot in range(len(nbr)):
        j = nbr[slot]
        if j >= 0 and j != geo[slot]:
            entries.add(slot >> 2)
            exits.add(j)
    return entries, exits


def astar(m, start: int, target: int, now: int, max_age: int = 0):
    """Shortest path from start to target as a list of directions, or None.

    Heuristic: the smaller of the direct wrapped distance, and the wrapped
    distance to the nearest portal entry + 1 + the smallest wrapped distance
    from any portal exit to target. It never overestimates, and moving one step
    changes it by at most 1, so the first path A* finds is a shortest one.

    Only worth it over bfs() for a single known target that is far away.
    Returns [] if start == target, and None if start or target is < 0 or the
    target can't be reached.
    """
    if start < 0 or target < 0:
        return None
    if start == target:
        return []
    entries, exits = _portal_tiles(m)
    via_exit = min((torus_dist(m, e, target) for e in exits), default=0) + 1

    def h(a):
        d = torus_dist(m, a, target)
        if entries:
            d = min(d, min(torus_dist(m, p, a) for p in entries) + via_exit)
        return d

    nbr = m.nbr
    g = {start: 0}
    parent = {start: (-1, -1)}
    closed = set()
    heap = [(h(start), 0, start)]
    while heap:
        _, gc, cur = heappop(heap)
        if cur in closed:
            continue
        if cur == target:
            dirs = []
            while cur != start:
                cur, d = parent[cur]
                dirs.append(d)
            dirs.reverse()
            return dirs
        closed.add(cur)
        t = gc + 1
        base = cur * 4
        for d in range(4):
            nxt = nbr[base + d]
            if nxt < 0 or nxt in closed or t >= g.get(nxt, t + 1):
                continue
            if not can_enter(m, nxt, t, now, max_age):
                continue
            g[nxt] = t
            parent[nxt] = (cur, d)
            heappush(heap, (t + h(nxt), t, nxt))
    return None
