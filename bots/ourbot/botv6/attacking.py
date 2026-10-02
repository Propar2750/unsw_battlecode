"""
Attacks on enemy dragons.

A sprint attack is a head-to-head TRADE: moving into another dragon's head
kills both dragons (execution-order.md: the other head dies first, then us).
This module only answers whether we CAN reach an enemy head this turn;
whether the trade is worth it is the caller's call.

Sprint rules (execution-order.md, unswbc 1.2.3), for each step j = 1..n, with
L the dragon's length when the move starts:
    1. j > ceil(L/4): the dragon must pay for the step; at length 2 it cannot
       and dies (no valid action), keeping the steps already taken;
    2. move one tile (portals followed); kelp or any dragon segment kills,
       our own body is checked as it is before this step;
    3. a pearl there is eaten and the tail does not advance, else the tail
       advances; j > ceil(L/4) also removes one more tail segment.
So the first ceil(L/4) steps are free, and a pearl eaten on the way pays for
one more step.

Other dragons do not move during our turn and vision shows them as they are
now, so the board we see is the board the sprint runs on; only our own body
moves, and that is simulated exactly.
"""
import actions
import enemy_length
import hyperparameters
import pathfinding
from movement import DIRS


def sprint_attack_viable(m, body_tiles, head: int, target: int, now: int):
    """Directions (N=0 E=1 S=2 W=3) of a sprint whose last step enters `target`,
    an enemy head seen this round, or None if we can't reach it this turn.

    Paths come from a BFS over seen edges only (an unseen edge could be kelp,
    and a sprint cannot back out), at most SPRINT_ATTACK_MAX_STEPS long with the
    last step into target. Each tile next to target gives one path (its shortest
    one), tried shortest first; the first that survives simulate() is returned.

    body_tiles: our body, tail first, head last (SelfBody.tiles).

    Edge cases:
      - head < 0, target < 0, or target not an enemy head seen this round: None;
      - target next to us: a 1-step move (always free), returned like any sprint;
      - only the shortest path to each tile next to target is tried, not one
        with more pearls on it;
      - body tiles we can't place (-1) can't be checked for collisions.
    """
    if head < 0 or target < 0 or not body_tiles:
        return None
    if not (m.occ[target] & 4 and m.is_enemy(target, now, 0)):    # bit 2: is_head
        return None
    max_steps = hyperparameters.SPRINT_ATTACK_MAX_STEPS
    nbr, edge = m.nbr, m.edge
    s = pathfinding.bfs(m, head, now, max_dist=max_steps - 1, known_only=True)
    cands = []                                  # (steps, path tiles, directions)
    for d in range(4):
        nb = nbr[target * 4 + d]                # a tile next to target
        if nb < 0 or nb not in s.dist:
            continue
        # the step from nb into target (not always d reversed: portals)
        for d2 in range(4):
            if nbr[nb * 4 + d2] == target and edge[nb * 4 + d2] != 0:
                break
        else:
            continue
        tiles = s.path_tiles(nb) + [target]
        cands.append((len(tiles), tiles, s.path(nb) + [d2]))
    cands.sort(key=lambda c: c[0])
    for n, tiles, dirs in cands:
        if n <= max_steps and simulate(m, body_tiles, tiles):
            return dirs
    return None


def simulate(m, body_tiles, path_tiles) -> bool:
    """True if we survive every step of the sprint before the last one and can
    pay for the last one, whose tile (the enemy head) is not checked.

    Follows the sprint rules in the module docstring on a copy of body_tiles
    (tail first, head last); pearls are read from m.pearl. The free steps come
    from the length at the start, len(body_tiles), and stay fixed even when a
    pearl on the way makes us longer.
    """
    body = list(body_tiles)
    pearl = m.pearl
    free = max(1, (len(body) + 3) // 4)         # ceil(L/4) free steps; a single step is always free
    last = len(path_tiles) - 1
    for i, t in enumerate(path_tiles):
        paid = i >= free
        if paid and len(body) <= 2:
            return False                        # can't pay for this step
        if i == last:
            return True
        if t in body:
            return False                        # our own body, tail included
        body.append(t)
        drop = (0 if pearl[t] else 1) + (1 if paid else 0)
        del body[:drop]
    return True


def find_attack(m, body_tiles, head: int, now: int, my_length: int):
    """A sprint into the head of an enemy that is definitely longer than us, or None.

    Candidates are enemy heads in view this turn (m.enemy_view) whose known
    minimum length (enemy_length.enemies) is more than my_length, so the trade
    is sure to cost them more than us. Tried longest first; the first viable
    sprint (sprint_attack_viable) is returned as a list of direction ints.

    Edge cases:
      - no length record for an enemy: skipped (not definitely longer);
      - equal lengths: skipped;
      - several heads of one dragon can't happen; each id is tried once.
    """
    table = enemy_length.enemies.table
    occ = m.occ
    cands = []
    for t in m.enemy_view:
        v = occ[t]
        if not v & 4:                           # bit 2: is_head
            continue
        rec = table.get(v >> 5)                 # (last_seen, sure, est_length_min)
        if rec is not None and rec[2] > my_length:
            cands.append((rec[2], t))
    cands.sort(reverse=True)
    for _, t in cands:
        dirs = sprint_attack_viable(m, body_tiles, head, t, now)
        if dirs:
            return dirs
    return None


def attack(ct, dirs) -> None:
    """Send the attack: one move, or a sprint for several steps. Goes through
    actions.py, not movement.step (which would refuse to enter a head)."""
    if len(dirs) == 1:
        actions.move(ct, DIRS[dirs[0]])
    else:
        actions.moves(ct, [DIRS[d] for d in dirs])


def enemy_queen_head(m, now: int) -> int:
    """The enemy queen's head tile if it is in view this round, else -1 (attacking.md §3; head only).

    The enemy queen is the enemy dragon with id 0 or 1. Which team holds id 0
    isn't fixed (the ladder gives it to team B in about half the games), so
    both ids are checked; m.enemy_view holds only enemy tiles, so the team is
    already right. Her body is never used: a body in view without the head
    gives -1. Several matches (can't happen): the first in m.enemy_view wins.
    """
    occ, last_seen = m.occ, m.last_seen
    for t in m.enemy_view:
        v = occ[t]
        if v & 4 and v >> 6 == 0 and last_seen[t] == now:    # bit 2: is_head; id (bits 5+) is 0 or 1
            return t
    return -1


def kill_queen(m, body_tiles, head: int, now: int):
    """A sprint into the enemy queen's head this turn (any length: she is worth any trade), or None."""
    q = enemy_queen_head(m, now)
    if q < 0:
        return None
    return sprint_attack_viable(m, body_tiles, head, q, now)


def chase_path(m, head: int, now: int, q: int):
    """Directions to the nearest tile next to the enemy queen's head q, at most CHASE_RADIUS steps, or None.

    This turn's head BFS (pathfinding.bfs, normal movement rules). None if
    no tile next to q is reachable within CHASE_RADIUS, or the head is unknown.
    """
    if head < 0 or q < 0:
        return None
    nbr = m.nbr
    next_to = {nbr[q * 4 + d] for d in range(4)} - {-1, -2}
    if not next_to:
        return None
    s = pathfinding.bfs(m, head, now, goal=lambda idx, _t: idx in next_to,
                        max_dist=hyperparameters.CHASE_RADIUS)
    best = min((t for t in next_to if t in s.dist and t != head), key=lambda t: s.dist[t], default=-1)
    if best < 0:
        return None
    return s.path(best)
