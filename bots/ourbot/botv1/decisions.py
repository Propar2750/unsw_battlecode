"""Decision helpers: small planners that read the Map and pick a target.

Nothing here sends an action; callers pass the result to actions.py.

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
