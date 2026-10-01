"""The queen's pearl patrol: where to go when there's no pearl target and nothing left to explore.

Spec docs/specs/2026-10-02-queen-patrol.md. queen_turn calls target() after
exploring and before the fallback, then sends the path with
movement.sprint_steps (paced, with her enemy and room checks).
"""
import hyperparameters as hp
import pathfinding


def target(m, tiles, head: int, now: int, length: int):
    """(tile, path) to patrol towards this turn, or None.

    Within this turn's head BFS (at most PATROL_RADIUS steps): the known
    pearl tile (m.pearl_tiles) where she'd eat soonest, eat =
    max(arrival round, spawn round), with arrival = now + ceil(d / free) - 1
    and spawn = now for a pearl on it, else m.next_spawn if above 0 (else
    the tile is skipped). Ties: nearer, then BFS order. With no such tile:
    the tile she saw longest ago (smallest m.last_seen >= 0), nearer first.
    None if no other tile is reachable, or the head or body is unknown.
    """
    if head < 0 or not tiles:
        return None
    s = pathfinding.bfs(m, head, now, max_dist=0)
    s.run(max_dist=hp.PATROL_RADIUS)
    free = pathfinding.free_steps(length)
    pearl, next_spawn, last_seen, pearl_tiles = m.pearl, m.next_spawn, m.last_seen, m.pearl_tiles
    best, best_key = -1, None
    oldest, oldest_key = -1, None
    for t in s.order:
        if t == head:
            continue
        d = s.dist[t]
        if t in pearl_tiles:
            spawn = now if pearl[t] else next_spawn[t]
            if spawn > 0 or pearl[t]:
                eat = max(now + -(-d // free) - 1, spawn)
                if best_key is None or (eat, d) < best_key:
                    best, best_key = t, (eat, d)
        ls = last_seen[t]
        if ls >= 0 and (oldest_key is None or (ls, d) < oldest_key):
            oldest, oldest_key = t, (ls, d)
    t = best if best >= 0 else oldest
    if t < 0:
        return None
    return t, s.path(t)
