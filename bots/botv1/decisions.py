"""Decision helpers: small planners that read the Map and pick a target.

Nothing here sends an action; callers pass the result to actions.py.
"""
from collections import deque


def find_nearest_pearl(m, head: int, now: int):
    """Nearest pearl we can walk to without sprinting, one step per turn.

    BFS from `head` over m.nbr. A tile at distance t counts if it has a pearl
    now, or one is due to spawn by the time we step onto it. Our t-th step
    happens in round now + t - 1, and countdowns tick at the start of a round,
    so the pearl must spawn by then: m.probable_pearl(idx, now + t - 1).

    Returns (idx, dist, first_dir) with first_dir an int N=0 E=1 S=2 W=3,
    or None if no pearl is reachable.

    Edge cases:
      - head < 0 (body tracker lost the head): None;
      - kelp (-1) and portals with an unknown exit (-2) are not crossed;
      - our own segment k (0 = head) frees after my_length - k steps; we only
        enter it once it is already free (stepping onto the moving tail is avoided);
      - other dragons block only if seen this round (older sightings have moved);
      - spawns can fail on an occupied tile; that is ignored;
      - the head tile itself is never a target.
    """
    if head < 0:
        return None
    nbr = m.nbr
    occ = m.occ
    last_seen = m.last_seen
    length = m.my_length
    dist = {head: 0}
    first = {head: -1}
    q = deque([head])
    while q:
        cur = q.popleft()
        t = dist[cur] + 1
        base = cur * 4
        for d in range(4):
            nxt = nbr[base + d]
            if nxt < 0 or nxt in dist:
                continue
            if m.is_self(nxt) and length - m.self_index(nxt) > t - 1:
                continue
            if occ[nxt] and last_seen[nxt] == now:
                continue
            fd = d if cur == head else first[cur]
            if m.probable_pearl(nxt, now + t - 1):
                return nxt, t, fd
            dist[nxt] = t
            first[nxt] = fd
            q.append(nxt)
    return None
