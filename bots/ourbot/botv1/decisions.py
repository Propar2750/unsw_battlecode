"""Decision helpers: small planners that read the Map and pick a target.

Nothing here sends an action; callers pass the result to actions.py.
Explorer (bottom of the file) picks a way towards unseen territory when there
is no pearl target.

Safety (spec: docs/specs/2026-09-27-pearl-search-rework-design.md): a goal is
only worth taking if, from the body we'll have when we get there, the snake has
room to keep moving. safe_check answers with one of three codes:
  ROOM            ROOM_TILES tiles reached, or a way back along our own trail;
  UNKNOWN_NO_PATH no room through seen edges, but some edge was unseen;
  NO_WAY_BACK     no room, and every edge met was seen: a certain trap.
A snake trapped after all can still split its way out (main.py), so the check
only asks for a little room, not room for the whole body. Tunable numbers
live in hyperparameters.py.
"""
import hyperparameters
import movement
import pathfinding

ROOM = 0
UNKNOWN_NO_PATH = 1
NO_WAY_BACK = 2

"""Human: it will firstly find the nearest pearl, and it will also take into account if the snake can reach a pearl that is about to spawn before it reaches there ( assuming the snake doesnt sprint) . """
def find_nearest_pearl(m, head: int, now: int, body_tiles):
    """Closest pearl we can walk to without sprinting, one step per turn, with room after eating.

    A BFS from `head` (pathfinding.bfs, which holds the movement rules), at
    most PEARL_RADIUS steps deep. Distance is walking distance, so a pearl
    through a portal or round kelp counts by its real step count. Only tiles
    in m.pearl_tiles (a pearl seen, or a spawn tile) are tested. A tile at
    distance t counts if it has a pearl now, or one is due to spawn by the
    time we step onto it. Our t-th step happens in round now + t - 1, and
    countdowns tick at the start of a round, so the pearl must spawn by
    then: m.probable_pearl(idx, now + t - 1).

    Candidates are checked closest first with safe_check along their BFS
    path; the first ROOM is returned. If none is ROOM, the closest
    UNKNOWN_NO_PATH pearl is returned only if its *first step* is ROOM: we
    re-plan every turn, so this approaches it one step at a time and backs
    off once the next step would leave no known room (e.g. a corridor whose
    end we can't see yet). NO_WAY_BACK pearls are never taken.

    body_tiles: our body, tail first, head last (SelfBody.tiles).

    Returns (idx, dist, first_dir) with first_dir an int N=0 E=1 S=2 W=3,
    or None if no pearl qualifies.

    Edge cases (beyond pathfinding's):
      - head < 0 (body tracker lost the head) or no body_tiles: None;
      - m.pearl_tiles empty: None before any search;
      - no pearl within PEARL_RADIUS steps: None (main falls back to fallback_dir);
      - an UNKNOWN_NO_PATH pearl one step away is never taken: its first step is the eat;
      - other dragons block only if seen this round (older sightings have moved);
      - spawns can fail on an occupied tile; that is ignored.
    """
    if head < 0 or not body_tiles:
        return None
    pearl_tiles = m.pearl_tiles
    if not pearl_tiles:
        return None
    s = pathfinding.bfs(m, head, now, max_dist=0)      # this turn's search, no new work yet
    cands = []
    probable = m.probable_pearl
    base = now - 1

    def is_candidate(idx, t):
        if idx in pearl_tiles and probable(idx, base + t):
            cands.append(idx)
        return False

    s.run(goal=is_candidate, max_dist=hyperparameters.PEARL_RADIUS)
    unknown = None
    for idx in cands:
        path = s.path_tiles(idx)
        code = safe_check(m, body_tiles, path, now)
        if code == ROOM:
            return idx, s.dist[idx], s.first[idx]
        if code == UNKNOWN_NO_PATH and unknown is None:
            unknown = idx, path
    if unknown is not None:
        idx, path = unknown
        if safe_check(m, body_tiles, path[:1], now, eat=len(path) == 1) == ROOM:
            return idx, s.dist[idx], s.first[idx]
    return None


def fallback_dir(m, body_tiles, head: int, now: int, heading: int = 0) -> int:
    """A direction to step in when no pearl is worth taking: somewhere we can keep moving.

    Tries the directions movement.can_move accepts, starting from heading and
    then right, left, back, checking one step (no eating) with safe_check.
    Takes the first ROOM; failing that the first UNKNOWN_NO_PATH (the fog may
    open up); failing that (all NO_WAY_BACK) the one whose search reached the
    most tiles, so a trapped snake still heads for the roomiest side.
    Returns -1 only if no direction is legal (main then splits).

    Edge cases: a step through a portal with an unknown exit can't be
    simulated, so it's only taken if nothing else was checked. No body_tiles:
    the first legal direction.
    """
    if head < 0:
        return -1
    dirs = [d for d in (heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3)
            if movement.can_move(m, head, d, now)]
    if not dirs:
        return -1
    if not body_tiles:
        return dirs[0]
    unknown = -1
    best, best_room = dirs[0], -1
    for d in dirs:
        nxt = m.nbr[head * 4 + d]
        if nxt < 0:
            continue
        code, room = _safety(m, body_tiles, [nxt], now, eat=False)
        if code == ROOM:
            return d
        if code == UNKNOWN_NO_PATH:
            if unknown < 0:
                unknown = d
        elif room > best_room:
            best, best_room = d, room
    return unknown if unknown >= 0 else best


def final_body(body_tiles, path_tiles, eat: bool = True) -> list:
    """Our body (tail first) after walking path_tiles, eating a pearl on the last step if eat.

    Assumes nothing is eaten earlier on the path. Without eating the length
    stays len(body_tiles); eating adds one.
    """
    keep = len(body_tiles) + (1 if eat else 0)
    tiles = list(body_tiles) + list(path_tiles)
    return tiles[-keep:] if keep else []


# This turn's _safety results, keyed by final body. A result depends only on
# the Map, the round and the final body, and some checks repeat within a turn
# (find_nearest_pearl's first-step check and fallback_dir's one-step check
# often test the same state). Reset whenever the Map or the round changes,
# like pathfinding's search cache.
_safety_cache: dict = {}
_safety_m = None
_safety_now = None


def clear_cache() -> None:
    """Forget cached safety results.

    Needed only if the Map is edited mid-turn after a check (and in tests).
    """
    global _safety_m, _safety_now
    _safety_cache.clear()
    _safety_m = None
    _safety_now = None


def _safety(m, body_tiles, path_tiles, now: int, eat: bool = True):
    """(code, tiles reached) for the state after walking path_tiles. See safe_check.

    Cached for the turn: asking again about the same final body gives the
    stored answer without searching.
    """
    if not body_tiles:
        return NO_WAY_BACK, 0
    final = final_body(body_tiles, path_tiles, eat)
    head = final[-1]
    if head < 0:
        return NO_WAY_BACK, 0
    global _safety_m, _safety_now
    if _safety_m is not m or _safety_now != now:
        _safety_cache.clear()
        _safety_m = m
        _safety_now = now
    key = tuple(final)
    hit = _safety_cache.get(key)
    if hit is not None:
        return hit
    room = hyperparameters.ROOM_TILES
    gap = hyperparameters.TRAIL_GAP
    vb = pathfinding.VirtualBody(final)
    length = vb.length
    seg = vb.seg
    known = vb.known_prefix
    count = 0

    def trail(idx, t):
        # a trail tile our body has already left, with spare steps: follow the trail back round
        # or ROOM_TILES tiles reached: room to keep moving
        nonlocal count
        count += 1
        k = seg.get(idx)
        if k is not None and 1 <= k <= known and (t - 1) - (length - k) >= gap:
            return True
        return count >= room

    search = pathfinding.Search(m, head, now, 0, vb, True)
    search.run(goal=trail)
    if search.found >= 0:
        code = ROOM
    elif search.unseen_skipped:
        code = UNKNOWN_NO_PATH
    else:
        code = NO_WAY_BACK
    res = _safety_cache[key] = (code, count)
    return res


def safe_check(m, body_tiles, path_tiles, now: int, eat: bool = True) -> int:
    """ROOM, UNKNOWN_NO_PATH or NO_WAY_BACK for the state after walking path_tiles.

    The body after the walk (final_body, eating at the end if eat) becomes a
    pathfinding.VirtualBody, so the tail frees its tiles as the head moves
    on. A BFS from its head over seen edges only (unseen edges count as kelp)
    returns ROOM at the first of:
      - trail: a tile holding final segment k >= 1, reached at step t with
        (t - 1) - (L' - k) >= TRAIL_GAP, segments 0..k-1 all known. From
        there the snake can follow its old trail back round;
      - room: ROOM_TILES tiles reached (the start tile not counted).
    Running out of tiles first gives UNKNOWN_NO_PATH if the search left out
    an unseen edge, else NO_WAY_BACK. Blocked tiles include other dragons
    seen this round, so a space closed off by other dragons is a trap, the
    same as kelp. Cost: at most ROOM_TILES tiles per check.

    Known risk: a 1-wide dead end longer than ROOM_TILES counts as ROOM;
    splitting is the way out if the snake does get trapped.

    Edge cases: empty body_tiles or an unknown final head -> NO_WAY_BACK.
    An empty path checks the current state.
    """
    return _safety(m, body_tiles, path_tiles, now, eat)[0]


# --- exploring (spec: docs/specs/2026-09-28-explore-unseen-design.md) ---

FOREVER = float("inf")   # blacklist "until" for UNREACHABLE goals; cleared on a new portal link


def _block_centres(n: int, size: int) -> list:
    """Centre coordinate of each block along an axis of n tiles, blocks size wide.

    Blocks start at 0, size, 2 * size, ...; the last one is whatever is left
    (possibly narrower than size, even 1 wide). A block's centre is its start
    + width // 2.
    """
    return [s + min(size, n - s) // 2 for s in range(0, n, size)]


class Explorer:
    """Picks a direction towards territory we have never seen, for turns with no pearl target.

    Goals are the centres of SECTOR_SIZE x SECTOR_SIZE sectors never seen
    (m.last_seen == -1), plus both sides of every portal whose exit we
    haven't seen. An unlinked portal side within PORTAL_RADIUS (torus
    distance) beats every sector; beyond that everything ranks by torus
    distance from the head, then by distance from the tile ahead, then by
    tile index.

    The path is re-planned every call with pathfinding.astar (our real body,
    other dragons ignored, at most ASTAR_MAX_NODES expansions). A goal A*
    can't reach is blacklisted forever (until a new portal link), a goal too
    costly to plan or not reached within its turn budget for RETRY_COOLDOWN
    rounds. The budget, 2 * first path length + GOAL_SLACK, is spent only on
    calls to explore_dir, so turns spent chasing pearls pause it.

    One per process (per dragon); a split child builds its own.

    Attributes: centres (sector centre tiles), seen (centres found seen),
    blacklist (goal key -> until round), goal (key or None: the centre tile
    for a sector, ("portal", tile, crossing dir) for a portal side),
    goal_tile, goal_pid (-1 for a sector), goal_dir (crossing direction,
    -1 for a sector), left (budget calls left, None until the first path),
    linked (linked portal count at the last call).
    """

    __slots__ = ("centres", "seen", "blacklist", "linked",
                 "goal", "goal_tile", "goal_pid", "goal_dir", "left")

    def __init__(self, m) -> None:
        size = hyperparameters.SECTOR_SIZE
        w = m.w
        xs = _block_centres(w, size)
        self.centres = [y * w + x for y in _block_centres(m.h, size) for x in xs]
        self.seen = set()
        self.blacklist = {}
        self.linked = 0
        self.goal = None
        self.goal_tile = -1
        self.goal_pid = -1
        self.goal_dir = -1
        self.left = None

    def _done(self, m) -> bool:
        """True once the current goal needs no more work: centre seen, or portal linked."""
        if self.goal_pid < 0:
            if m.last_seen[self.goal_tile] >= 0:
                self.seen.add(self.goal_tile)
                return True
            return False
        return len(m._portals.get(self.goal_pid, ())) == 2

    def _pick(self, m, head: int, heading: int, now: int):
        """The best goal as (key, tile, pid, crossing dir), or None if there is none.

        Candidates: unseen, non-blacklisted sector centres (a centre found
        seen is remembered and skipped from then on), and non-blacklisted
        sides of unlinked portals. Ordering: see the class docstring.
        """
        dist = pathfinding.torus_dist
        last_seen, seen, bl = m.last_seen, self.seen, self.blacklist
        cands = []                                # (rank, distance, tile, key, pid, crossing dir)
        for c in self.centres:
            if c in seen:
                continue
            if last_seen[c] >= 0:
                seen.add(c)
                continue
            if now < bl.get(c, -1):
                continue
            cands.append((1, dist(m, head, c), c, c, -1, -1))
        geo = m._geo_nbr                          # Map keeps these private; read-only here
        radius = hyperparameters.PORTAL_RADIUS
        for pid, slots in m._portals.items():
            if len(slots) != 1:
                continue
            c = slots[0]
            for tile, cross in ((c >> 2, c & 3), (geo[c], (c & 3) ^ 2)):
                key = ("portal", tile, cross)
                if now < bl.get(key, -1):
                    continue
                d = dist(m, head, tile)
                cands.append((0 if d <= radius else 1, d, tile, key, pid, cross))
        if not cands:
            return None
        top = min((c[0], c[1]) for c in cands)
        ties = [c for c in cands if (c[0], c[1]) == top]
        if len(ties) > 1:
            ahead = geo[head * 4 + heading]
            best = min(ties, key=lambda c: (dist(m, ahead, c[2]), c[2]))
        else:
            best = ties[0]
        return best[3], best[2], best[4], best[5]

    def explore_dir(self, m, body_tiles, head: int, now: int, heading: int) -> int:
        """A direction towards the current exploring goal, or -1 meaning "use fallback_dir".

        Each call: drop the goal if done; blacklist it (TIMEOUT) if its budget
        is used up; then make up to MAX_GOAL_TRIES A* calls, picking a new
        goal whenever there is none and blacklisting each goal A* can't plan.
        The first step of the path is taken only if movement.can_move allows
        it and safe_check (no eating) says ROOM after it. On a portal goal's
        own tile the crossing direction is taken if can_move allows it and
        safe_check says ROOM where we stand (the far side can't be checked).
        A blocked step keeps the goal. Every call that ends holding a goal
        uses one call of its budget.

        body_tiles: our body, tail first, head last (SelfBody.tiles).

        Edge cases: head < 0 or no body_tiles: -1, nothing changes. No
        candidate left (all seen or blacklisted), or the tries ran out
        without a path: -1 (untried candidates wait for the next call). A
        goal whose path is empty (head on an unseen centre) gives -1.
        """
        if head < 0 or not body_tiles:
            return -1
        bl = self.blacklist
        linked = 0
        for slots in m._portals.values():
            if len(slots) == 2:
                linked += 1
        if linked > self.linked:
            # a new link can open a route to a goal A* couldn't reach
            for key in [k for k, until in bl.items() if until == FOREVER]:
                del bl[key]
        self.linked = linked
        if self.goal is not None and self._done(m):
            self.goal = None
        if self.goal is not None and self.left is not None and self.left <= 0:
            bl[self.goal] = now + hyperparameters.RETRY_COOLDOWN     # TIMEOUT
            self.goal = None
        path = None
        for _ in range(hyperparameters.MAX_GOAL_TRIES):
            if self.goal is None:
                pick = self._pick(m, head, heading, now)
                if pick is None:
                    return -1
                self.goal, self.goal_tile, self.goal_pid, self.goal_dir = pick
                self.left = None
            if self.goal_pid >= 0 and head == self.goal_tile:
                path = []                         # on the portal tile: cross it below
                break
            code, p = pathfinding.astar(m, head, self.goal_tile, now, max_age=-1,
                                        max_nodes=hyperparameters.ASTAR_MAX_NODES)
            if code == pathfinding.FOUND:
                path = p
                break
            bl[self.goal] = (FOREVER if code == pathfinding.UNREACHABLE
                             else now + hyperparameters.RETRY_COOLDOWN)
            self.goal = None
        if path is None:
            return -1
        if self.left is None:
            self.left = 2 * len(path) + hyperparameters.GOAL_SLACK
        self.left -= 1
        if self.goal_pid >= 0 and head == self.goal_tile:
            d = self.goal_dir
            if (movement.can_move(m, head, d, now)
                    and safe_check(m, body_tiles, [], now, eat=False) == ROOM):
                return d
            return -1
        if not path:
            return -1
        d = path[0]
        nxt = m.nbr[head * 4 + d]
        if (movement.can_move(m, head, d, now)
                and safe_check(m, body_tiles, [nxt], now, eat=False) == ROOM):
            return d
        return -1
