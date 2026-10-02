"""The queen's pearl patrol: where to go when there's no pearl target and nothing left to explore.

Spec docs/specs/2026-10-02-queen-patrol.md, revamped by
docs/specs/2026-10-02-queen-cpu.md §2 (user, 2026-10-02: "patrol shdnt take
up that much cpu just chill out if u cant find anything and dont take any
self trapping step"). queen_turn calls target() after exploring and before
the fallback, then sends the path with movement.sprint_steps (paced, with her
enemy and room checks); with no target, or no step of it passing, she idles
(queen_turn._idle).
"""
import hyperparameters as hp
import pathfinding
import policy


def target(m, tiles, head: int, now: int, length: int, *, pol=policy.QUEEN):
    """(pearl tile, path) to patrol towards this turn, or None.

    Only known pearl tiles (m.pearl_tiles) within PATROL_RADIUS walking steps
    of this turn's head BFS. Each gets the round she'd eat there, eat =
    max(arrival round, spawn round), with arrival = now + ceil(d / free) - 1
    and spawn = now for a pearl on it, else m.next_spawn if above 0 (else the
    tile is skipped). The earliest eat wins; ties: nearer, then the lower
    tile index. The BFS crosses portals only with pol.cross_portals (the
    queen's patrol, the only caller: never), so a pearl tile behind a
    portal is out of reach.

    Cost: the turn's head BFS is usually already EXPLORE_RADIUS (20) deep by
    now, so extending it to PATROL_RADIUS (15) adds nothing; the loop is over
    the pearl tiles only.

    Edge cases: head unknown or no body -> None. No pearl tile in range ->
    None (the queen idles). A pearl tile under her head (d == 0) is skipped.
    """
    if head < 0 or not tiles:
        return None
    radius = hp.PATROL_RADIUS
    s = pathfinding.bfs(m, head, now, max_dist=0, portals=pol.cross_portals)
    s.run(max_dist=radius)
    dist = s.dist
    free = pathfinding.free_steps(length)
    pearl, next_spawn = m.pearl, m.next_spawn
    best, best_key = -1, None
    for t in m.pearl_tiles:
        d = dist.get(t)
        if not d or d > radius:              # unreached, under her head, or beyond the radius
            continue
        spawn = now if pearl[t] else next_spawn[t]
        if spawn <= 0 and not pearl[t]:
            continue                         # never spawns, or its countdown is unknown
        key = (max(now + -(-d // free) - 1, spawn), d, t)
        if best_key is None or key < best_key:
            best, best_key = t, key
    if best < 0:
        return None
    return best, s.path(best)
