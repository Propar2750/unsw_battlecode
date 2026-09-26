"""Decision helpers: small planners that read the Map and pick a target.

Nothing here sends an action; callers pass the result to actions.py.

Trap avoidance (spec: docs/specs/2026-09-26-trap-avoidance-design.md): a goal
is only worth taking if, from the body we'll have when we get there, the
snake can keep moving forever. goal_is_safe proves that with a small search:
a trail to follow, a loop long enough to circle, or ROOM_TILES tiles of room.

CPU budget (spec: docs/specs/2026-09-26-safety-budget.md): all of a turn's
safety searches together visit at most SAFETY_BUDGET tiles, so a trapped
snake whose every check fails can't run the turn over the judge's limit.
"""
import movement
import pathfinding

TRAIL_GAP = 1         # spare steps when following our own trail; absorbs one surprise pearl
CYCLE_SLACK = 2       # a loop we can circle must be at least our length + this
MAX_CANDIDATES = 4    # nearest pearls checked per turn
PEARL_RADIUS = 7      # walking steps (no sprint) we look for pearls within
ROOM_TILES = 100      # a safety search that reaches this many tiles passes: room to keep moving
SAFETY_BUDGET = 600   # safety-search tiles per turn, all checks together (~0.1M judge points each)
FALLBACK_RESERVE = 200  # of SAFETY_BUDGET, kept back from pearl checks so fallback_dir can still choose

"""Human: it will firstly find the nearest pearl, and it will also take into account if the snake can reach a pearl that is about to spawn before it reaches there ( assuming the snake doesnt sprint) . """
def find_nearest_pearl(m, head: int, now: int, body_tiles):
    """Nearest pearl we can walk to without sprinting, one step per turn, and survive eating.

    A BFS from `head` (pathfinding.bfs, which holds the movement rules), at
    most PEARL_RADIUS steps deep: a farther pearl is almost never ours, and
    this keeps the search to a radius-7 diamond whatever the map size.
    Distance is walking distance, so a pearl through a portal or round kelp
    counts by its real step count. Only tiles in m.pearl_tiles (a pearl seen,
    or a spawn tile) are tested. A tile at distance t counts if it has a pearl
    now, or one is due to spawn by the time we step onto it. Our t-th step
    happens in round now + t - 1, and countdowns tick at the start of a round,
    so the pearl must spawn by then: m.probable_pearl(idx, now + t - 1).

    The first MAX_CANDIDATES such pearls, in BFS order, are checked with
    goal_is_safe along their BFS path: first using only edges we've seen
    (tier 1), then, if none passes, treating unseen edges as open (tier 2).
    A tier-2 pearl is only taken if the state after our *first step* towards
    it still passes the seen-edges check. We re-plan every turn, so this
    approaches it one safe step at a time, and backs off once the next step
    would leave no known way out (e.g. a corridor whose end we can't see yet).

    These checks may only spend SAFETY_BUDGET - FALLBACK_RESERVE of the turn's
    safety tiles, so that if no pearl is taken, fallback_dir still has
    FALLBACK_RESERVE tiles to find a direction with room. Once the share is
    used up, the remaining checks count as unsafe (the pearls are skipped this
    turn); this only happens in rare, very expensive turns such as a long
    snake trapped in a pocket.

    body_tiles: our body, tail first, head last (SelfBody.tiles).

    Returns (idx, dist, first_dir) with first_dir an int N=0 E=1 S=2 W=3,
    or None if no reachable pearl is safe.

    Edge cases (beyond pathfinding's):
      - head < 0 (body tracker lost the head) or no body_tiles: None;
      - m.pearl_tiles empty: None before any search;
      - no pearl within PEARL_RADIUS steps: None (main falls back to fallback_dir);
      - other dragons block only if seen this round (older sightings have moved);
      - spawns can fail on an occupied tile; that is ignored;
      - fewer than MAX_CANDIDATES pearls: the BFS covers everything within PEARL_RADIUS.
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
    cap = MAX_CANDIDATES

    def is_candidate(idx, t):
        if idx in pearl_tiles and probable(idx, base + t):
            cands.append(idx)
            return len(cands) >= cap
        return False

    s.run(goal=is_candidate, max_dist=PEARL_RADIUS)
    paths = [(idx, s.path_tiles(idx)) for idx in cands]
    limit = SAFETY_BUDGET - FALLBACK_RESERVE
    for idx, path in paths:
        if goal_is_safe(m, body_tiles, path, now, True, limit=limit):
            return idx, s.dist[idx], s.first[idx]
    for idx, path in paths:
        if (goal_is_safe(m, body_tiles, path, now, False, limit=limit)
                and goal_is_safe(m, body_tiles, path[:1], now, True, eat=len(path) == 1,
                                 limit=limit)):
            return idx, s.dist[idx], s.first[idx]
    return None


def fallback_dir(m, body_tiles, head: int, now: int, heading: int = 0) -> int:
    """A direction to step in when no pearl is worth taking: somewhere we can keep moving.

    Tries the directions movement.can_move accepts, starting from heading and
    then right, left, back. Takes the first whose one step (no eating) passes
    goal_is_safe with seen edges only, then with unseen edges open; failing
    both, the one whose search reached the most tiles. Returns -1 only if no
    step is safe at all.

    Its checks may use the whole SAFETY_BUDGET, including the FALLBACK_RESERVE
    find_nearest_pearl left untouched. A check cut short by the budget counts
    as failed, but the tiles it reached still count towards "most room", so a
    trapped snake still heads for the roomiest side.

    Edge cases: a step through a portal with an unknown exit can't be
    simulated, so it's only taken if nothing else is safe. No body_tiles:
    the first safe direction. Budget already spent: every check fails with
    0 tiles, so the first direction is returned.
    """
    if head < 0:
        return -1
    dirs = [d for d in (heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3)
            if movement.can_move(m, head, d, now)]
    if not dirs:
        return -1
    if not body_tiles:
        return dirs[0]
    steps = [(d, m.nbr[head * 4 + d]) for d in dirs]
    steps = [(d, nxt) for d, nxt in steps if nxt >= 0]
    limit = SAFETY_BUDGET
    for d, nxt in steps:
        if goal_is_safe(m, body_tiles, [nxt], now, True, eat=False, limit=limit):
            return d
    best, best_room = dirs[0], -1
    for d, nxt in steps:
        safe, room = _safety(m, body_tiles, [nxt], now, False, eat=False, limit=limit)
        if safe:
            return d
        if room > best_room:
            best, best_room = d, room
    return best


def final_body(body_tiles, path_tiles, eat: bool = True) -> list:
    """Our body (tail first) after walking path_tiles, eating a pearl on the last step if eat.

    Assumes nothing is eaten earlier on the path. Without eating the length
    stays len(body_tiles); eating adds one.
    """
    keep = len(body_tiles) + (1 if eat else 0)
    tiles = list(body_tiles) + list(path_tiles)
    return tiles[-keep:] if keep else []


# This turn's _safety results, keyed by (known_only, final body). A result
# depends only on the Map, the round, known_only and the final body, and some
# checks repeat within a turn (find_nearest_pearl's first-step check and
# fallback_dir's one-step check often test the same state). Reset whenever the
# Map or the round changes, like pathfinding's search cache.
# _safety_spent: safety-search tiles visited so far this turn (see SAFETY_BUDGET),
# reset together with the cache.
_safety_cache: dict = {}
_safety_m = None
_safety_now = None
_safety_spent = 0


def clear_cache() -> None:
    """Forget cached safety results and the tiles spent this turn.

    Needed only if the Map is edited mid-turn after a check (and in tests).
    """
    global _safety_m, _safety_now, _safety_spent
    _safety_cache.clear()
    _safety_m = None
    _safety_now = None
    _safety_spent = 0


def _safety(m, body_tiles, path_tiles, now: int, known_only: bool, eat: bool = True,
            limit=None):
    """(safe, tiles reached) for the state after walking path_tiles. See goal_is_safe.

    limit: stop once this turn's safety tiles (all checks so far plus this
    one) reach limit; None means SAFETY_BUDGET. A search stopped that way is
    cut short: it returns (False, tiles reached) and is not cached, so a later
    caller with a larger limit can run it in full. If nothing is left when the
    check starts it returns (False, 0) without searching. A trail proof or
    ROOM_TILES reached on the very tile that hits the limit still passes.

    Cached for the turn: asking again about the same final body gives the
    stored answer without searching. A known-only check that fails without
    ever leaving out an unseen edge also answers the optimistic check for the
    same body (the two searches would be identical), so a fully seen trap is
    searched once, not twice. Cache hits cost no budget.
    """
    if not body_tiles:
        return False, 0
    final = final_body(body_tiles, path_tiles, eat)
    head = final[-1]
    if head < 0:
        return False, 0
    global _safety_m, _safety_now, _safety_spent
    if _safety_m is not m or _safety_now != now:
        _safety_cache.clear()
        _safety_m = m
        _safety_now = now
        _safety_spent = 0
    key = (known_only, tuple(final))
    hit = _safety_cache.get(key)
    if hit is not None:
        return hit
    left = (SAFETY_BUDGET if limit is None else limit) - _safety_spent
    if left <= 0:
        return False, 0
    # One threshold per tile keeps the callback as cheap as before: reaching
    # `stop` means either room (ROOM_TILES) or the budget, told apart only then.
    stop = ROOM_TILES if ROOM_TILES <= left else left
    cut = False
    vb = pathfinding.VirtualBody(final)
    length = vb.length
    seg = vb.seg
    known = vb.known_prefix
    need = length + CYCLE_SLACK
    count = 0
    search = None

    def trail(idx, t):
        # (a) a trail tile our body has already left, with spare steps: follow the trail forever
        # (c) or ROOM_TILES tiles reached: room enough to keep moving
        # or the turn's budget reached: stop, cut short (counts as not safe)
        nonlocal count, cut
        count += 1
        k = seg.get(idx)
        if k is not None and 1 <= k <= known and (t - 1) - (length - k) >= TRAIL_GAP:
            return True
        if count >= stop:
            cut = count < ROOM_TILES
            return True
        return False

    def loop(cur, nxt):
        # (b) cur -> nxt closes a loop of free tiles; long enough to circle forever?
        dist = search.dist
        if dist[cur] + dist[nxt] + 1 < need:        # can't be long enough, skip the walk
            return False
        parent = search.parent
        a, b = cur, nxt
        while dist[a] > dist[b]:
            a = parent[a][0]
        while dist[b] > dist[a]:
            b = parent[b][0]
        while a != b:
            a = parent[a][0]
            b = parent[b][0]
        return dist[cur] + dist[nxt] + 1 - 2 * dist[a] >= need

    search = pathfinding.Search(m, head, now, 0, vb, known_only)
    search.run(goal=trail, cross=loop)
    _safety_spent += count
    if cut:
        return False, count
    res = _safety_cache[key] = (search.found >= 0, count)
    if known_only and search.found < 0 and not search.unseen_skipped:
        # Failed without leaving out an unseen edge: the optimistic search would
        # walk exactly the same tiles and fail the same way, so store its answer too.
        _safety_cache[(False, key[1])] = res
    return res


def goal_is_safe(m, body_tiles, path_tiles, now: int, known_only: bool, eat: bool = True,
                 limit=None) -> bool:
    """True if, after walking path_tiles (eating at the end if eat), we can keep moving forever.

    A BFS from the final head over the final body stops at the first of:
      (a) a tile holding final segment k >= 1 that it reaches at step t with
          (t - 1) - (L' - k) >= TRAIL_GAP. From there the snake can follow its
          old trail back to the final head and round again. Only counts if
          segments 0..k-1 are all known;
      (b) a loop of reachable tiles at least L' + CYCLE_SLACK long, found
          when two branches of the search meet. The snake can go round it
          forever: its tail leaves each tile before the head comes back;
      (c) ROOM_TILES tiles reached (the start tile not counted). A space
          that big is room to keep moving for any snake we have in practice.
    Running out of tiles first means a trap. Known risk: a 1-wide dead end
    longer than ROOM_TILES now counts as safe (no current map has one). Cost:
    at most about ROOM_TILES tiles, fewer when (a) or (b) comes first. The
    limit is only here: pathfinding's searches stay unlimited.

    limit: the most safety-search tiles this turn may have used, counting
    this check (None: SAFETY_BUDGET). All of a turn's checks share one count,
    so a turn full of failing checks stays under the judge's CPU limit. A
    check that would go past it stops early and returns False; callers pass a
    smaller limit to keep some budget for later checks (see find_nearest_pearl).

    known_only=True treats edges we haven't seen as kelp: use it before
    committing. Each mode counts tiles under its own view of the map:
    known-only walks only through seen edges, so an unexplored area is as if
    walled off and never helps a check pass; optimistic walks through unseen
    edges, so unexplored area counts as open ground. Blocked tiles include other dragons seen this round, so a
    space closed off by other dragons counts as a trap, the same as kelp.

    Edge cases: empty body_tiles or an unknown final head -> False. An empty
    path checks the current state.
    """
    return _safety(m, body_tiles, path_tiles, now, known_only, eat, limit)[0]
