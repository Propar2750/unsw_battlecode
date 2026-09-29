"""Exploring: picks a step towards the nearest tile we have never seen, or the nearest
portal whose exit we haven't seen, for turns with no pearl target.

Cost: at most EXPLORE_RADIUS steps of this turn's shared BFS (the steps the
pearl search already took are free), stopping once EXPLORE_TRIES candidates
are found, plus at most one safety search per distinct first step.
Nothing here sends an action; callers pass the result to actions.py.
"""
import hyperparameters
import movement
import pathfinding
import safety


def explore_dir(m, body_tiles, head: int, now: int, heading: int) -> int:
    """A direction (N=0 E=1 S=2 W=3) towards the nearest unexplored thing, or -1 meaning "use fallback_dir".

    Candidates, by walking distance from this turn's cached BFS
    (pathfinding.bfs, at most EXPLORE_RADIUS steps):
      - a tile never seen (m.last_seen == -1), at its BFS distance t;
      - a side d of a tile with an unlinked portal (m.nbr == -2), at t + 1:
        the walk to the tile, then the crossing. BFS never crosses these;
      - an unlinked portal side on the head tile itself, at 1.
    The BFS stops once EXPLORE_TRIES candidates are collected. Candidates
    are then sorted by distance, then first step == heading, then BFS
    order, and the first EXPLORE_TRIES are tried in turn.

    A candidate's first step d is taken if movement.can_move allows it,
    safe_check (no eating) after it is not NO_WAY_BACK (UNKNOWN_NO_PATH is
    fine, since exploring means stepping towards edges we haven't seen), and
    safety.enemy_check says the tile isn't in reach of an enemy head (next
    to one, or 2 steps from one long enough to sprint; only from
    HEAD_SPLIT_MIN_LENGTH on; fallback_dir decides between such a step and a
    split). Crossing an unlinked portal from the head tile only needs
    can_move: where we land can't be simulated, so it is never flagged as
    in reach of an enemy head either. A rejected d is not checked again.

    body_tiles: our body, tail first, head last (SelfBody.tiles).

    Edge cases:
      - head < 0 or no body_tiles: -1;
      - nothing unseen and no unlinked portal within EXPLORE_RADIUS
        (e.g. the whole map seen): -1;
      - every candidate's first step rejected (e.g. all in reach of an enemy
        head): -1, even if a candidate beyond the first EXPLORE_TRIES
        would pass;
      - stopping at EXPLORE_TRIES collected is an approximation: a portal
        collected at depth t counts as t + 1, so it can beat an unseen tile
        at depth t that the BFS hadn't reached yet, and a tie at the last
        depth may miss the candidate straight ahead.
    """
    if head < 0 or not body_tiles:
        return -1
    tries = hyperparameters.EXPLORE_TRIES
    nbr = m.nbr
    cands = []                                   # (distance, first step)
    base = head * 4
    for d in range(4):
        if nbr[base + d] == -2:
            cands.append((1, d))
    if len(cands) < tries:
        last_seen = m.last_seen
        s = pathfinding.bfs(m, head, now, max_dist=0)   # this turn's search, no new work yet
        first = s.first

        def collect(idx, t):
            if last_seen[idx] == -1:
                cands.append((t, first[idx]))
            b = idx * 4
            if -2 in nbr[b:b + 4]:
                fd = first[idx]
                for d in range(4):
                    if nbr[b + d] == -2:
                        cands.append((t + 1, fd))
            return len(cands) >= tries

        s.run(goal=collect, max_dist=hyperparameters.EXPLORE_RADIUS)
    cands.sort(key=lambda c: (c[0], c[1] != heading))
    rejected = set()
    for _, d in cands[:tries]:
        if d in rejected:
            continue
        nxt = nbr[base + d]
        if movement.can_move(m, head, d, now) and (
                nxt == -2 or (not safety.enemy_check(m, nxt, now)     # cheap, so first
                              and safety.safe_check(m, body_tiles, [nxt], now, eat=False) != safety.NO_WAY_BACK)):
            return d
        rejected.add(d)
    return -1


def goal_dir(m, body_tiles, head, goal, now, portal_slot=None):
    """A bounded, safety-checked step toward an assigned tile or portal entrance."""
    if head < 0 or not body_tiles:
        return -1
    if head == goal:
        if portal_slot is None:
            return -1
        d = portal_slot & 3
    else:
        search = pathfinding.bfs(m, head, now, max_dist=hyperparameters.EXPLORE_RADIUS)
        if goal not in search.dist:
            return -1
        d = search.first[goal]
    if not movement.can_move(m, head, d, now):
        return -1
    nxt = m.nbr[head*4+d]
    if nxt == -2:
        return d if portal_slot is not None and head*4+d == portal_slot else -1
    if nxt < 0 or safety.enemy_check(m,nxt,now):
        return -1
    return d if safety.safe_check(m,body_tiles,[nxt],now,eat=bool(m.pearl[nxt])) != safety.NO_WAY_BACK else -1
