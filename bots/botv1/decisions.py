"""Decision helpers: small planners that read the Map and pick a target.

Nothing here sends an action; callers pass the result to actions.py.

Trap avoidance (spec: docs/specs/2026-09-26-trap-avoidance-design.md): a goal
is only worth taking if, from the body we'll have when we get there, the
snake can keep moving forever. goal_is_safe proves that with a small search.
"""
import pathfinding

TRAIL_GAP = 1         # spare steps when following our own trail; absorbs one surprise pearl
AREA_SLACK = 2        # tiles beyond our length that count as "room to move"
MAX_CANDIDATES = 4    # nearest pearls checked per turn

"""Human: it will firstly find the nearest pearl, and it will also take into account if the snake can reach a pearl that is about to spawn before it reaches there ( assuming the snake doesnt sprint) . """
def find_nearest_pearl(m, head: int, now: int):
    """Nearest pearl we can walk to without sprinting, one step per turn.

    A BFS from `head` (pathfinding.bfs, which holds the movement rules). A tile
    at distance t counts if it has a pearl now, or one is due to spawn by the
    time we step onto it. Our t-th step happens in round now + t - 1, and
    countdowns tick at the start of a round, so the pearl must spawn by then:
    m.probable_pearl(idx, now + t - 1).

    Returns (idx, dist, first_dir) with first_dir an int N=0 E=1 S=2 W=3,
    or None if no pearl is reachable.

    Edge cases (beyond pathfinding's):
      - head < 0 (body tracker lost the head): None;
      - other dragons block only if seen this round (older sightings have moved);
      - spawns can fail on an occupied tile; that is ignored.
    """
    res = pathfinding.bfs(m, head, now, goal=lambda idx, t: m.probable_pearl(idx, now + t - 1))
    if res.found < 0:
        return None
    return res.found, res.dist[res.found], res.first[res.found]


def final_body(body_tiles, path_tiles, eat: bool = True) -> list:
    """Our body (tail first) after walking path_tiles, eating a pearl on the last step if eat.

    Assumes nothing is eaten earlier on the path. Without eating the length
    stays len(body_tiles); eating adds one.
    """
    keep = len(body_tiles) + (1 if eat else 0)
    tiles = list(body_tiles) + list(path_tiles)
    return tiles[-keep:] if keep else []


def _safety(m, body_tiles, path_tiles, now: int, known_only: bool, eat: bool = True):
    """(safe, tiles reached) for the state after walking path_tiles. See goal_is_safe."""
    if not body_tiles:
        return False, 0
    final = final_body(body_tiles, path_tiles, eat)
    head = final[-1]
    if head < 0:
        return False, 0
    vb = pathfinding.VirtualBody(final)
    length = vb.length
    seg = vb.seg
    known = vb.known_prefix
    need = length + AREA_SLACK
    count = 0

    def proof(idx, t):
        nonlocal count
        k = seg.get(idx)
        # (a) a trail tile our body has already left, with spare steps: follow the trail forever
        if k is not None and 1 <= k <= known and (t - 1) - (length - k) >= TRAIL_GAP:
            return True
        # (b) room to move
        count += 1
        return count >= need

    s = pathfinding.bfs(m, head, now, goal=proof, body=vb, known_only=known_only)
    return s.found >= 0, count


def goal_is_safe(m, body_tiles, path_tiles, now: int, known_only: bool, eat: bool = True) -> bool:
    """True if, after walking path_tiles (eating at the end if eat), we can keep moving forever.

    A BFS from the final head over the final body stops at the first of:
      (a) a tile holding final segment k >= 1 that it reaches at step t with
          (t - 1) - (L' - k) >= TRAIL_GAP. From there the snake can follow its
          old trail back to the final head and round again. Only counts if
          segments 0..k-1 are all known;
      (b) L' + AREA_SLACK tiles reached: enough room to move.
    Running out of tiles first means a trap. Cost is at most about L' tiles.

    known_only=True treats edges we haven't seen as kelp: use it before
    committing. Blocked tiles include other dragons seen this round, so a
    space closed off by other dragons counts as a trap, the same as kelp.

    Edge cases: empty body_tiles or an unknown final head -> False. An empty
    path checks the current state.
    """
    return _safety(m, body_tiles, path_tiles, now, known_only, eat)[0]
