"""
Attacks on enemy dragons.

A sprint attack is a head-to-head TRADE: moving into another dragon's head
kills both dragons (execution-order.md: the other head dies first, then us).
This module only answers whether we CAN reach an enemy head this turn;
whether the trade is worth it is the caller's call.

Sprint rules (execution-order.md), for each step j = 1..n:
    1. j >= 2: the dragon must pay for the step; at length 2 it cannot and
       dies (no valid action), keeping the steps already taken;
    2. move one tile (portals followed); kelp or any dragon segment kills,
       our own body is checked as it is before this step;
    3. a pearl there is eaten and the tail does not advance, else the tail
       advances; j >= 2 also removes one more tail segment.
So a pearl eaten on the way pays for one more step.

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
      - target next to us: a 1-step move (no cost), returned like any sprint;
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
    (tail first, head last); pearls are read from m.pearl.
    """
    body = list(body_tiles)
    pearl = m.pearl
    last = len(path_tiles) - 1
    for i, t in enumerate(path_tiles):
        if i and len(body) <= 2:
            return False                        # can't pay for this step
        if i == last:
            return True
        if t in body:
            return False                        # our own body, tail included
        body.append(t)
        drop = (0 if pearl[t] else 1) + (1 if i else 0)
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


def assigned_attack(m, body_tiles, head, target, target_id, now):
    """An assignment is only a goal; local identity, value and simulation authorize a trade."""
    if target < 0 or not (m.occ[target] & 4 and m.is_enemy(target, now, 0)):
        return None
    identity = m.occ[target] >> 5
    if target_id is not None and identity != target_id:
        return None
    record = enemy_length.enemies.table.get(identity)
    if record is None or record[0] != now or record[2] <= len(body_tiles):
        return None
    return sprint_attack_viable(m,body_tiles,head,target,now)


def split_attack(m, body_tiles, now, can_split):
    """Smallest legal reversed child with a freshly visible, affordable valuable trade.

    Use an isolated projected map so the child's body, and the retained parent's
    blocking segments, replace the parent's self layer during sprint simulation.
    """
    if not body_tiles or min(body_tiles) < 0:
        return None
    import copy
    from mapping import pack_occ
    import movement
    import safety
    head = body_tiles[-1]
    if not any(movement.can_move(m,head,d,now) and m.nbr[head*4+d] >= 0
               and not safety.enemy_check(m,m.nbr[head*4+d],now) for d in range(4)):
        return None
    targets = []
    cx,cy = m.xy(body_tiles[0])
    for t in m.enemy_view:
        value = m.occ[t]
        rec = enemy_length.enemies.table.get(value >> 5)
        x,y = m.xy(t)
        if (value & 4 and rec and rec[0] == now and rec[2] >= hyperparameters.SONAR_ATTACK_MIN_ENEMY
                and min((x-cx)%m.w,(cx-x)%m.w) <= 3 and min((y-cy)%m.h,(cy-y)%m.h) <= 3):
            targets.append((t,value>>5,rec[2]))
    if not targets:
        return None
    for size in range(2,min(len(body_tiles)-2,hyperparameters.SPRINT_ATTACK_MAX_STEPS+1)+1):
        if not can_split(size):
            continue
        child = list(reversed(body_tiles[:size]))
        projected = copy.copy(m)
        projected.self_seq = [-1]*m.n
        projected.head_seq, projected.my_length = size-1,size
        for index,t in enumerate(child):
            projected.self_seq[t] = index
        projected.occ = m.occ[:]
        for t in body_tiles[size:]:
            projected.occ[t] = pack_occ(m.my_team,int(t==head),0,m.my_id)
        pathfinding.clear_cache()
        for target,identity,minimum in targets:
            if minimum > size and sprint_attack_viable(projected,child,child[-1],target,now):
                pathfinding.clear_cache()
                return size,target,identity
    pathfinding.clear_cache()
    return None
