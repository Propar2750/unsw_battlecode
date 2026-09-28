"""Decision helpers: small planners that read the Map and pick a target.

Nothing here sends an action; callers pass the result to actions.py.
Safety checks live in safety.py, exploring in explorer.py.
"""
import hyperparameters
import movement
import pathfinding
import safety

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
        code = safety.safe_check(m, body_tiles, path, now)
        if code == safety.ROOM:
            return idx, s.dist[idx], s.first[idx]
        if code == safety.UNKNOWN_NO_PATH and unknown is None:
            unknown = idx, path
    if unknown is not None:
        idx, path = unknown
        if safety.safe_check(m, body_tiles, path[:1], now, eat=len(path) == 1) == safety.ROOM:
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
        code, room = safety._safety(m, body_tiles, [nxt], now, eat=False)
        if code == safety.ROOM:
            return d
        if code == safety.UNKNOWN_NO_PATH:
            if unknown < 0:
                unknown = d
        elif room > best_room:
            best, best_room = d, room
    return unknown if unknown >= 0 else best
