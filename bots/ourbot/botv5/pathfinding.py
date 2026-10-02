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
  - a tile in m.reserved (the ring next to our queen's head this round,
    filled for normal dragons only by intel.board; spec
    docs/specs/2026-10-02-queen-survival.md §3) is a wall at every step;
  - the start tile is never a target, and a path never revisits a tile;
  - with portals=False (the queen: policy.cross_portals; spec
    docs/specs/2026-10-02-queen-bubble.md §2) no portal edge (m.edge == 3) is
    followed either, linked or not. Default True: linked portals are steps.

Not modelled (callers should allow some slack):
  - eating a pearl on the way stops the tail for a turn, so our body frees one
    step later per pearl eaten;
  - other dragons' future movement.

Search results only store tiles that were actually reached. A tile that was
blocked at an early step can still be reached later by a longer path, once our
tail has left it. Blocking only ever gets less strict as t grows, so BFS still
finds the shortest path (A* too, unless a portal is a shortcut: see astar).

BFS results are cached for the current turn (see bfs()), so find_nearest_pearl
and any other planner can share one search instead of each running its own.

astar() is for one far target (unused since the explorer went frontier-based;
kept for later planners). It returns (code, path)
with code FOUND, UNREACHABLE or TOO_COSTLY, the last once it has expanded more
than max_nodes nodes, so a caller can cap its CPU per search.
astar_toward() is the capped variant for walking towards a region round a
far target (main.merge_walk_dir): it only answers a first direction, and when
the cap is hit it answers the best partial step instead of giving up.
"""
from collections import deque
from heapq import heappop, heappush

N, E, S, W = 0, 1, 2, 3

# astar result codes
FOUND = 0
UNREACHABLE = 1
TOO_COSTLY = 2


def can_enter(m, idx: int, t: int, now: int, max_age: int = 0, body=None) -> bool:
    """True if the head can step onto idx as step t of a path started in round now.

    body: a VirtualBody to use instead of the Map's self layer, or None for
    our real body. With a VirtualBody the Map's self layer is ignored.

    A tile in m.reserved (the ring round our queen's head; empty in her own
    process and when she isn't known this round) is never enterable, at any
    step: one set lookup.
    """
    if body is None:
        if m.is_self(idx) and m.my_length - m.self_index(idx) > t - 1:
            return False
    else:
        k = body.seg.get(idx)
        if k is not None and body.length - k > t - 1:
            return False
    return not (m.occ[idx] and now - m.last_seen[idx] <= max_age) and idx not in m.reserved


class VirtualBody:
    """A body we might have later, for safety searches. The Map is never touched.

    tiles: tail first, head last, like SelfBody.tiles; -1 marks an unknown tile.
    seg: tile -> segment index (0 = head). If a tile appears twice, the
    head-side index wins, because that's the segment standing there now.
    known_prefix: how many segments from the head are known before the first -1
    (length if none).

    Built with C-level builtins (dict/zip/range, list.index) rather than Python
    loops: a safety check builds one per search, and CPU is charged per Python
    bytecode, so this costs the same few bytecodes whatever the body length.
    tiles is a list or tuple of tile indices, -1 being the only negative value.
    """

    __slots__ = ("tiles", "length", "seg", "known_prefix")

    def __init__(self, tiles) -> None:
        self.tiles = tiles
        L = self.length = len(tiles)
        # tiles run tail to head, so a repeated tile keeps its last (head-side) index
        seg = dict(zip(tiles, range(L - 1, -1, -1)))
        if -1 in seg:
            del seg[-1]
            self.known_prefix = tiles[::-1].index(-1)
        else:
            self.known_prefix = L
        self.seg = seg


class Search:
    """One BFS from `start`, kept so later queries in the same turn can reuse it.

    dist / parent / first cover every tile reached so far. `order` lists them
    in the order BFS reached them, which is also sorted by distance. `queue` is
    the frontier still to expand; once it's empty, every reachable tile is in
    dist. `found` is the answer to the most recent goal query, -1 if none.

    `unseen_skipped` is True once a known_only search has left out an edge we
    haven't seen, or a portal whose exit we haven't seen (both lead somewhere
    unknown). While it stays False, the optimistic search from the same
    state (which only differs by crossing those edges) would reach the same
    tiles in the same order and meet the same loop edges, so a caller can
    reuse this search's answer for it (safety._safety does, for failed checks).
    With portals=False an unlinked portal is never crossed by either search,
    so it doesn't set unseen_skipped.

    portals=False: portal edges (m.edge == 3, linked or not) are not followed.
    The test shares the known_only edge lookup (one lookup per edge, against
    the codes in _SKIP), so a search with portals and without known_only
    reads no edge at all: ~18 bytecodes more per run() call, none per tile
    with a goal (measured 2026-10-02; with no goal, one EXTENDED_ARG per tile
    reached, ~0.5%). Without portals, every edge gets the lookup (~+17%).
    """

    __slots__ = ("m", "start", "now", "max_age", "body", "known_only", "portals", "dist", "parent",
                 "first", "order", "queue", "found", "unseen_skipped")

    def __init__(self, m, start: int, now: int, max_age: int = 0, body=None,
                 known_only: bool = False, avoid_first=None, portals: bool = True) -> None:
        self.m = m
        self.start = start
        self.now = now
        self.max_age = max_age
        self.body = body                # VirtualBody, or None for our real body
        self.known_only = known_only    # True: edges we haven't seen count as kelp
        self.portals = portals          # False: portal edges (linked or not) count as kelp
        self.dist = {start: 0}          # idx -> steps from start
        self.parent = {start: (-1, -1)}  # idx -> (previous idx, direction taken from it)
        self.first = {start: -1}         # idx -> first direction of the path to it
        self.order = [start]
        self.queue = deque([start] if start >= 0 else [])
        self.found = -1
        self.unseen_skipped = False     # set by run() only, and only when known_only
        if avoid_first and start >= 0:
            self._expand_start(avoid_first)

    def _expand_start(self, avoid) -> None:
        """Expand the start tile now, without the first steps onto tiles in avoid.

        Done here rather than in run() so the hot loop has no extra check. A tile
        in avoid stays reachable later by another route (step 2 or more).
        """
        m, start, dist = self.m, self.start, self.dist
        nbr = m.nbr
        skip = _SKIP[self.known_only, self.portals]
        edge = m.edge if skip else None
        unlinked_unseen = self.known_only and self.portals    # without portals an unlinked portal is kelp
        base = start * 4
        self.queue.popleft()
        for d in range(4):
            nxt = nbr[base + d]
            if nxt < 0:
                if nxt == -2 and unlinked_unseen:
                    self.unseen_skipped = True
                continue
            if edge is not None and edge[base + d] in skip:
                if not edge[base + d]:
                    self.unseen_skipped = True      # only known_only skips code 0
                continue
            if nxt in avoid or nxt in dist or not can_enter(m, nxt, 1, self.now, self.max_age, self.body):
                continue
            dist[nxt] = 1
            self.parent[nxt] = (start, d)
            self.first[nxt] = d
            self.order.append(nxt)
            self.queue.append(nxt)

    def reached(self, idx: int) -> bool:
        return idx in self.dist

    def complete(self) -> bool:
        """True once every reachable tile has been found."""
        return not self.queue

    def dist_to(self, idx: int) -> int:
        """Steps from start to idx, or -1 if idx can't be reached.

        Answered from dist straight away if idx was already reached; otherwise
        the search carries on until it reaches idx or runs out of tiles.
        Overwrites .found like any other query.
        """
        d = self.dist.get(idx)
        if d is None and self.queue:
            self.run(goal=lambda i, t: i == idx)
            d = self.dist.get(idx)
        return -1 if d is None else d

    def path_tiles(self, idx: int):
        """Tiles from start to idx (start not included), or None if idx was not reached."""
        if idx not in self.parent:
            return None
        tiles = []
        while idx != self.start:
            tiles.append(idx)
            idx = self.parent[idx][0]
        tiles.reverse()
        return tiles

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

    def run(self, goal=None, max_dist: int = -1, cross=None) -> "Search":
        """Answer a query, reusing everything reached so far and expanding only if needed.

        The goal is checked first on tiles already reached, in BFS order, then
        on each new tile as it's reached. A node's neighbours are always all
        added before we stop, so the frontier stays valid for later queries.

        cross(cur, nxt) -> bool is called for every step from cur to a tile nxt
        that's already reached (an edge outside the BFS tree, so it closes a
        loop). If it returns True, the search stops with found = nxt. Only
        edges met while expanding new tiles are offered.
        """
        self.found = -1
        dist = self.dist
        if goal is not None:
            order = self.order
            for i in range(1, len(order)):           # skip the start tile
                idx = order[i]
                t = dist[idx]
                if 0 <= max_dist < t:
                    return self
                if goal(idx, t):
                    self.found = idx
                    return self
        m, now, max_age, body = self.m, self.now, self.max_age, self.body
        nbr = m.nbr
        # edge codes not followed: 0 (unseen) for known_only, 3 (portal) without portals;
        # with neither, no edge is read at all
        skip = _SKIP[self.known_only, self.portals]
        edge = m.edge if skip else None
        unlinked_unseen = self.known_only and self.portals    # without portals an unlinked portal is kelp
        parent, first, order, q = self.parent, self.first, self.order, self.queue
        # can_enter is inlined below (this loop is the bot's hottest code, and the
        # call plus its attribute reads cost more than the checks themselves), so
        # any change to can_enter must be made here too. Everything it reads is
        # fixed for this search, so read it once:
        occ, last_seen = m.occ, m.last_seen
        reserved = m.reserved                # usually empty: then 2 bytecodes per tile added
        real = body is None
        if real:
            # is_self and my_length - self_index > t - 1 together reduce to
            # s >= 0 and my_length - (head_seq - s) > t - 1: the second part
            # already implies head_seq - s < my_length since t >= 1.
            self_seq, head_seq, my_len = m.self_seq, m.head_seq, m.my_length
        else:
            seg_get, blen = body.seg.get, body.length
        while q:
            cur = q[0]
            t = dist[cur] + 1
            if 0 <= max_dist < t:
                break                                # leave cur queued for a later, deeper query
            q.popleft()
            tm1 = t - 1
            base = cur * 4
            fc = first[cur]
            for d in range(4):
                nxt = nbr[base + d]
                if nxt < 0:
                    if nxt == -2 and unlinked_unseen:
                        self.unseen_skipped = True  # known_only: an unlinked portal leads somewhere unseen
                    continue
                if edge is not None and edge[base + d] in skip:
                    if not edge[base + d]:
                        self.unseen_skipped = True  # known_only: an unseen edge was left out
                    continue                        # (or, without portals, a portal edge)
                if nxt in dist:
                    if cross is not None and self.found < 0 and cross(cur, nxt):
                        self.found = nxt
                    continue
                if real:
                    sq = self_seq[nxt]
                    if sq >= 0 and my_len - (head_seq - sq) > tm1:
                        continue
                else:
                    k = seg_get(nxt)
                    if k is not None and blen - k > tm1:
                        continue
                if occ[nxt] and now - last_seen[nxt] <= max_age:
                    continue
                if reserved and nxt in reserved:
                    continue                        # the ring round our queen's head
                dist[nxt] = t
                parent[nxt] = (cur, d)
                first[nxt] = d if fc < 0 else fc
                order.append(nxt)
                q.append(nxt)
                if goal is not None and self.found < 0 and goal(nxt, t):
                    self.found = nxt
            if self.found >= 0:
                return self
        return self


# Edge codes Search does not follow, by (known_only, portals); None: read no edge.
_SKIP = {(False, True): None, (True, True): (0,), (False, False): (3,), (True, False): (0, 3)}

# One turn's searches, keyed by (start, max_age, portals). Reset whenever the Map or
# the round changes: the board and our body move between turns.
_cache: dict = {}
_cache_m = None
_cache_now = None


def clear_cache() -> None:
    """Forget cached searches. Needed only if the Map is edited mid-turn after a search."""
    global _cache_m, _cache_now
    _cache.clear()
    _cache_m = None
    _cache_now = None


def bfs(m, start: int, now: int, goal=None, max_dist: int = -1, max_age: int = 0,
        body=None, known_only: bool = False, cross=None, avoid_first=None, portals: bool = True) -> Search:
    """Breadth-first search from start, following m.nbr, cached for the rest of this turn.

    goal(idx, t) -> bool: stop at the first tile where it's true (at the
    smallest t, ties broken in N, E, S, W order) and record it in .found.
    Without a goal, the search runs until everything reachable is found, or
    until max_dist steps if max_dist >= 0.

    Repeat calls with the same m, now, start, max_age and portals share one Search:
    tiles already reached aren't searched again, and a search that stopped
    early carries on from where it stopped. So .dist may reach further than
    this call's max_dist, and .found is only valid until the next call.

    body (a VirtualBody) or known_only=True give a fresh Search that is not
    cached: those searches are about hypothetical states and aren't reused.
    avoid_first (tiles the first step may not enter; later steps may) also
    gives a fresh, uncached Search.
    cross: see Search.run.
    portals: False never follows a portal edge (m.edge == 3), linked or not
    (the queen: callers pass pol.cross_portals). It is part of the cache key,
    so a no-portal search and a normal one never share a Search.

    Edge cases: start < 0 (head unknown) returns an empty Search with found = -1.
    The goal is never checked on the start tile.
    """
    if body is not None or known_only or avoid_first:
        return Search(m, start, now, max_age, body, known_only, avoid_first, portals).run(goal, max_dist, cross)
    global _cache_m, _cache_now
    if _cache_m is not m or _cache_now != now:
        _cache.clear()
        _cache_m = m
        _cache_now = now
    key = (start, max_age, portals)
    s = _cache.get(key)
    if s is None:
        s = _cache[key] = Search(m, start, now, max_age, portals=portals)
    return s.run(goal, max_dist, cross)


def free_steps(length: int) -> int:
    """Steps a dragon of this length takes for free in one turn: ceil(length / 4), at least 1.

    unswbc 1.2.3: the first ceil(L/4) steps of a move cost nothing, with L
    fixed when the move starts. A single step is always free, so even a
    nonsense length (0 or less) gives 1.
    """
    return max(1, (length + 3) // 4)


def tiles_to_dirs(m, start: int, tiles):
    """Directions (N=0 E=1 S=2 W=3) walking from start along tiles, or None.

    Each tile must be one step (m.nbr, so portals count) from the one before
    it, start first. None if one isn't. An empty tiles list gives [].
    """
    nbr = m.nbr
    dirs = []
    cur = start
    for t in tiles:
        b = cur * 4
        for d in range(4):
            if nbr[b + d] == t:
                dirs.append(d)
                break
        else:
            return None
        cur = t
    return dirs


def torus_dist(m, a: int, b: int) -> int:
    """Manhattan distance between tiles a and b on the wrapping board, ignoring edges."""
    w, h = m.w, m.h
    dx = abs(a % w - b % w)
    dy = abs(a // w - b // w)
    return min(dx, w - dx) + min(dy, h - dy)


def astar(m, start: int, target: int, now: int, max_age: int = 0, max_nodes: int = -1):
    """A path from start to target: (code, path).

    code is FOUND (path is a list of directions), UNREACHABLE (the open set
    emptied; path is None) or TOO_COSTLY (more than max_nodes nodes expanded
    before reaching target; path is None). A node is expanded when it is
    popped and not already closed, the target included. max_nodes < 0 means
    no limit.

    Heuristic: the wrapped distance to target, one call per node. It ignores
    portals, so where a portal is a shortcut it can overestimate and the path
    found may be longer than the shortest one; it is still a real path, and
    UNREACHABLE still means the open set emptied. A portal-aware heuristic
    (the nearest portal entry per node) cost up to ~3000 bytecodes per node
    on portal-heavy maps, over 100M points per call.
    Among nodes with equal f the one furthest from start is expanded first,
    so on open ground A* runs straight at the target instead of widening.

    Movement rules are can_enter's, with our real body timing. Other dragons
    block if seen within max_age rounds, except that one seen this round
    always blocks the first step: it can't have moved yet. max_age=-1 means
    they block nothing after that.

    Only worth it over bfs() for a single known target that is far away.

    Edge cases: start or target < 0 gives (UNREACHABLE, None); start == target
    gives (FOUND, []).
    """
    if start < 0 or target < 0:
        return UNREACHABLE, None
    if start == target:
        return FOUND, []
    nbr = m.nbr
    g = {start: 0}
    parent = {start: (-1, -1)}
    closed = set()
    heap = [(torus_dist(m, start, target), 0, start)]    # (f, -g, idx): equal f pops the deeper node first
    expanded = 0
    while heap:
        _, ng, cur = heappop(heap)
        if cur in closed:
            continue
        expanded += 1
        if 0 <= max_nodes < expanded:
            return TOO_COSTLY, None
        if cur == target:
            dirs = []
            while cur != start:
                cur, d = parent[cur]
                dirs.append(d)
            dirs.reverse()
            return FOUND, dirs
        closed.add(cur)
        t = 1 - ng
        base = cur * 4
        for d in range(4):
            nxt = nbr[base + d]
            if nxt < 0 or nxt in closed or t >= g.get(nxt, t + 1):
                continue
            # a dragon seen this round is still there for our first step (collisions are
            # checked before anything moves); later steps follow max_age
            if not can_enter(m, nxt, t, now, max_age if t > 1 else max(max_age, 0)):
                continue
            g[nxt] = t
            parent[nxt] = (cur, d)
            heappush(heap, (t + torus_dist(m, nxt, target), -t, nxt))
    return UNREACHABLE, None


def astar_toward(m, start: int, target: int, now: int, goal, max_nodes: int, avoid_first=None) -> int:
    """First direction of an A* walk from start towards target, stopping at the first
    popped tile where goal(idx) is True. Returns a direction, or -1.

    Like astar(): heap of (f, -g, idx), deeper first on equal f, torus_dist
    heuristic to target, can_enter rules with max_age 0 (a dragon seen this
    round blocks). Tiles in avoid_first may not be the first step.
    can_enter and torus_dist are inlined in the loop (as in Search.run), which
    roughly halves its bytecodes; any change to them must be made here too.
    A node is expanded when it is popped and not already closed, start included.

    If goal is met: that tile's first direction. If more than max_nodes nodes
    would be expanded, or the open set empties first: the first direction of
    the expanded tile with the smallest torus_dist to target (ties: deeper,
    then expanded earlier). That is the best partial step; the caller re-plans
    every turn, so a capped search still makes progress.

    Edge cases:
      - start or target < 0: -1;
      - nothing but start expanded (boxed in, or max_nodes <= 1): -1;
      - goal is never checked on start;
      - the heuristic ignores portals and aims at target, not at the goal
        region, so the path found may not be the shortest;
      - a capped partial step can lead into a dead end behind kelp:
        re-planning each turn usually gets out, but it can dither.
    """
    if start < 0 or target < 0:
        return -1
    nbr, occ, last_seen = m.nbr, m.occ, m.last_seen
    self_seq, head_seq, my_len = m.self_seq, m.head_seq, m.my_length
    reserved = m.reserved
    w, h = m.w, m.h
    tx, ty = target % w, target // w
    g = {start: 0}
    first = {start: -1}
    closed = set()
    heap = [(torus_dist(m, start, target), 0, start)]    # (f, -g, idx): equal f pops the deeper node first
    best, best_key = -1, None                            # partial answer: first dir, (h, -g)
    expanded = 0
    while heap:
        f, ng, cur = heappop(heap)
        if cur in closed:
            continue
        expanded += 1
        if expanded > max_nodes:
            break
        if cur != start:
            if goal(cur):
                return first[cur]
            key = (f + ng, ng)                           # h = f - g
            if best_key is None or key < best_key:
                best, best_key = first[cur], key
        closed.add(cur)
        t = 1 - ng
        fc = first[cur]
        base = cur * 4
        for d in range(4):
            nxt = nbr[base + d]
            if nxt < 0 or nxt in closed or t >= g.get(nxt, t + 1):
                continue
            if t == 1 and avoid_first and nxt in avoid_first:
                continue
            sq = self_seq[nxt]                           # can_enter, inlined
            if sq >= 0 and my_len - (head_seq - sq) >= t:
                continue
            if occ[nxt] and now - last_seen[nxt] <= 0:
                continue
            if reserved and nxt in reserved:
                continue
            g[nxt] = t
            first[nxt] = d if t == 1 else fc
            dx = abs(nxt % w - tx)                       # torus_dist, inlined
            dy = abs(nxt // w - ty)
            heappush(heap, (t + min(dx, w - dx) + min(dy, h - dy), -t, nxt))
    return best
