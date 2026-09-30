"""Bounded breadth-first searches over WorldMap.nbr (wrap-around and linked portals
included; unknown edges count as open).

`blocked` (from View) maps a tile to the last step number at which it is still
occupied: a tile can be entered at step t when blocked.get(tile, 0) < t. Our own body
frees up from the tail; every other dragon's part is treated as fixed.
"""


class Reach:
    """What a search from our head found.

    dist      tile -> steps from the head (the head itself is 0)
    first     tile -> the first direction of a shortest path to it
    order     reached tiles by increasing distance, head excluded
    frontier  reached tiles never seen (not expanded further: we know nothing past them)
    portals   (tile, direction) pairs: a reached tile with a portal side whose other
              end is unknown, i.e. a way into the unexplored
    """
    __slots__ = ("dist", "first", "order", "frontier", "portals")

    def __init__(self):
        self.dist = {}
        self.first = {}
        self.order = []
        self.frontier = []
        self.portals = []


def reach(world, blocked: dict, head: int, max_nodes: int) -> Reach:
    """Time-aware BFS from the head: a tile first reached at step t must be free at t.

    Stops after `max_nodes` tiles have been reached. Never-seen tiles are reached but
    not expanded. Edge cases: max_nodes <= 0 returns only the head; a head with no
    free neighbour returns only the head.
    """
    res = Reach()
    dist, first, order = res.dist, res.first, res.order
    dist[head] = 0
    if max_nodes <= 0:
        return res
    nbr, seen = world.nbr, world.last_seen
    get = blocked.get
    frontier, portals = res.frontier, res.portals
    base = head * 4
    for d in range(4):
        nxt = nbr[base + d]
        if nxt < 0:
            if nxt == -2:
                portals.append((head, d))
            continue
        if nxt in dist or get(nxt, 0) >= 1:
            continue
        dist[nxt] = 1
        first[nxt] = d
        order.append(nxt)
    qi = 0
    while qi < len(order) and len(order) < max_nodes:
        cur = order[qi]
        qi += 1
        if seen[cur] < 0:
            frontier.append(cur)
            continue
        t = dist[cur] + 1
        f = first[cur]
        base = cur * 4
        for d in range(4):
            nxt = nbr[base + d]
            if nxt < 0:
                if nxt == -2:
                    portals.append((cur, d))
                continue
            if nxt in dist or get(nxt, 0) >= t:
                continue
            dist[nxt] = t
            first[nxt] = f
            order.append(nxt)
    for cur in order[qi:]:
        if seen[cur] < 0:
            frontier.append(cur)
    return res


def distances(world, blocked: dict, source: int, radius: int, free_from: int = 2,
              wanted=None, max_nodes: int = 1 << 30) -> dict:
    """Plain BFS from `source` up to `radius` steps: tile -> distance.

    A tile is passable when blocked.get(tile, 0) < free_from (so, by default, only our
    own tail's last segment counts as free). The source is always included (distance 0)
    even if occupied, so a search can start from a dragon's head. Portals and wraps
    follow world.nbr; unlinked portals and kelp stop the search. radius <= 0 gives
    only the source.

    wanted: optional tiles we need distances for, all within 2 steps of each other
    (the neighbours of our head). The search then stops two layers after the first of
    them is reached, or once all are: nothing beyond can change their distances, and
    a far target over optimistic unknown ground would otherwise flood hundreds of tiles.
    max_nodes: the search also stops (after the current layer) once it has labelled
    this many tiles, e.g. when none of `wanted` can be reached at all.
    """
    dist = {source: 0}
    if radius <= 0:
        return dist
    nbr = world.nbr
    get = blocked.get
    layer = [source]
    stop_at = radius
    left = len(wanted) if wanted else -1
    for t in range(1, radius + 1):
        nxt_layer = []
        for cur in layer:
            base = cur * 4
            for d in range(4):
                nxt = nbr[base + d]
                if nxt < 0 or nxt in dist or get(nxt, 0) >= free_from:
                    continue
                dist[nxt] = t
                nxt_layer.append(nxt)
                if left > 0 and nxt in wanted:
                    left -= 1
                    if stop_at > t + 2:
                        stop_at = t + 2
        if not nxt_layer or left == 0 or t >= stop_at or len(dist) >= max_nodes:
            break
        layer = nxt_layer
    return dist


def room(world, blocked: dict, start: int, need: int, reached: list | None = None) -> int:
    """How much room a head entering `start` at step 1 has: the number of tiles it can
    reach (start included) with the time-aware rule, counted up to `need`.

    Returns `need` as soon as a never-seen tile is reached (optimistic: unknown space
    counts as open), or when `need` tiles are reached. Edge cases: need <= 1 returns
    need; a start that is occupied at step 1 returns 0. When the room is smaller than
    `need` and `reached` is a list, the enclosed tiles are appended to it.
    """
    if need <= 1:
        return need
    get = blocked.get
    if get(start, 0) >= 1:
        return 0
    nbr, seen = world.nbr, world.last_seen
    dist = {start: 1}
    order = [start]
    qi = 0
    while qi < len(order):
        cur = order[qi]
        qi += 1
        if seen[cur] < 0:
            return need
        t = dist[cur] + 1
        base = cur * 4
        for d in range(4):
            nxt = nbr[base + d]
            if nxt < 0 or nxt in dist or get(nxt, 0) >= t:
                continue
            dist[nxt] = t
            order.append(nxt)
            if len(order) >= need:
                return need
    if reached is not None:
        reached.extend(order)
    return len(order)
