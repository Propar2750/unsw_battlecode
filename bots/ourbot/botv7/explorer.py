"""Exploring: picks a step towards the nearest tile we have never seen, or the nearest
portal whose exit we haven't seen, for turns with no pearl target.

Cost: at most EXPLORE_RADIUS steps of this turn's shared BFS (the steps the
pearl search already took are free), stopping once EXPLORE_TRIES candidates
are found, plus at most one safety search per distinct first step. A first
step that boxes in an ally (safety.friendly_check) is rejected like one in
reach of an enemy head.
Nothing here sends an action; callers pass the result to actions.py.
"""
import hyperparameters
import movement
import pathfinding
import safety


def explore_dir(m, body_tiles, head: int, now: int, heading: int, *, pol):
    """The whole path (directions N=0 E=1 S=2 W=3) to the nearest unexplored thing, or None meaning "use fallback_dir".

    The path: to a tile never seen, Search.path to it; to an unlinked portal
    side, the path to its tile plus the crossing; from the head tile itself,
    just the crossing. Callers send it with movement.sprint(...,
    room_check=True, pol=pol), which walks this turn's free steps of it
    (spec docs/specs/2026-10-01-free-step-sprint.md).

    Candidates, by walking distance from this turn's cached BFS
    (pathfinding.bfs, at most EXPLORE_RADIUS steps):
      - a tile never seen (m.last_seen == -1), at its BFS distance t;
      - a side d of a tile with an unlinked portal (m.nbr == -2), at t + 1:
        the walk to the tile, then the crossing. BFS never crosses these;
      - an unlinked portal side on the head tile itself, at 1.
    The queen (pol.cross_unknown_portals False) never crosses an unlinked
    portal, so the two portal kinds aren't candidates for her; nor does her
    BFS cross a linked one (pol.cross_portals False), so she never plans
    through a portal at all.
    The BFS stops once EXPLORE_TRIES candidates are collected. Candidates
    are then sorted by distance, then first step == heading, then BFS
    order, and the first EXPLORE_TRIES are tried in turn.

    A candidate's first step d is taken if movement.can_move allows it,
    safe_check (no eating) after it is not NO_WAY_BACK (UNKNOWN_NO_PATH is
    fine, since exploring means stepping towards edges we haven't seen), and
    safety.enemy_check doesn't flag the tile (an enemy head that sees us as
    longer than itself and can sprint onto it this turn; fallback_dir decides
    between such a step and a split), and safety.friendly_check doesn't flag
    it (the step takes an ally head's last free neighbour; spec
    docs/specs/2026-10-02-friendly-check.md §5). Order: can_move,
    enemy_check, friendly_check, safe_check (cheap first). Crossing an
    unlinked portal from the head tile only needs can_move: where we land
    can't be simulated, so it is never flagged as in reach of an enemy head,
    nor as boxing in an ally, either. A rejected d is not checked again.

    body_tiles: our body, tail first, head last (SelfBody.tiles).

    Edge cases:
      - head < 0 or no body_tiles: None;
      - nothing unseen and no unlinked portal within EXPLORE_RADIUS
        (e.g. the whole map seen): None;
      - every candidate's first step rejected (e.g. all in reach of an enemy
        head, or all boxing in an ally): None, even if a candidate beyond
        the first EXPLORE_TRIES would pass; the turn goes to the fallback;
      - stopping at EXPLORE_TRIES collected is an approximation: a portal
        collected at depth t counts as t + 1, so it can beat an unseen tile
        at depth t that the BFS hadn't reached yet, and a tie at the last
        depth may miss the candidate straight ahead.
    """
    if head < 0 or not body_tiles:
        return None
    tries = hyperparameters.EXPLORE_TRIES
    nbr = m.nbr
    cands = []                                   # (distance, first step, tile reached, crossing dir or -1)
    base = head * 4
    portals = pol.cross_unknown_portals
    for d in range(4):
        if portals and nbr[base + d] == -2:
            cands.append((1, d, head, d))
    s = None
    if len(cands) < tries:
        last_seen = m.last_seen
        s = pathfinding.bfs(m, head, now, max_dist=0, portals=pol.cross_portals)   # this turn's search, no new work yet
        first = s.first

        def collect(idx, t):
            if last_seen[idx] == -1:
                cands.append((t, first[idx], idx, -1))
            b = idx * 4
            if portals and -2 in nbr[b:b + 4]:
                fd = first[idx]
                for d in range(4):
                    if nbr[b + d] == -2:
                        cands.append((t + 1, fd, idx, d))
            return len(cands) >= tries

        s.run(goal=collect, max_dist=hyperparameters.EXPLORE_RADIUS)
    cands.sort(key=lambda c: (c[0], c[1] != heading))
    rejected = set()
    for _, d, idx, cross in cands[:tries]:
        if d in rejected:
            continue
        nxt = nbr[base + d]
        if movement.can_move(m, head, d, now, pol=pol) and (
                nxt == -2 or (not safety.enemy_check(m, nxt, now, body_tiles, pol=pol)     # cheaper than safe_check, so first
                              and not safety.friendly_check(m, nxt, now, body_tiles, pol=pol)
                              and safety.safe_check(m, body_tiles, [nxt], now, eat=False, pol=pol) != safety.NO_WAY_BACK)):
            path = [] if idx == head else s.path(idx)
            return path + [cross] if cross >= 0 else path
        rejected.add(d)
    return None
