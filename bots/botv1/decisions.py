"""Decision helpers: small planners that read the Map and pick a target.

Nothing here sends an action; callers pass the result to actions.py.
"""
import pathfinding


def find_nearest_pearl(m, head: int, now: int):
    "Human: it will firstly find the nearest pearl, and it will also take into account if the snake can reach a pearl that is about to spawn before it reaches there ( assuming the snake doesnt sprint) . "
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
