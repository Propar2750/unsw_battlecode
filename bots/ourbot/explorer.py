"""Exploring: picks a step towards the nearest tile we have never seen, or the nearest
portal whose exit we haven't seen, for turns with no pearl target.

Cost: at most EXPLORE_RADIUS steps of this turn's shared BFS (the steps the
pearl search already took are free), stopping once EXPLORE_TRIES candidates
are found, plus at most one safety search per distinct first step. A first
step that boxes in an ally (safety.friendly_check) is rejected like one in
reach of an enemy head.
Normal dragons prefer fog no ally head in view is closer to: such a
candidate counts pol.explore_ally_penalty (3) steps farther (spec
docs/specs/2026-10-02-explore-ally-penalty.md); the queen's order is
unchanged (0). Cost: nothing with no ally head in view; else a couple of
wrapped Chebyshev distances per candidate and ally head.
Nothing here sends an action; callers pass the result to actions.py.
"""
import config
import hyperparameters
import intel
import movement
import pathfinding
import safety

# DEBUG only: ("EXPLORE ally", round, "x,y", "->", "x,y") when the ally penalty
# changed the first candidate tried (old target -> new), for normal_turn to log
# (no controller here); empty and never filled outside DEBUG.
ally_log: list = []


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
    are then sorted by distance (plus the ally penalty below), then first
    step == heading, then BFS order, and the first EXPLORE_TRIES are tried
    in turn.

    Ally penalty (_sort; spec docs/specs/2026-10-02-explore-ally-penalty.md
    §1): a candidate whose target tile an ally head in view (not our queen)
    is strictly closer to than our head counts pol.explore_ally_penalty
    steps farther. It only re-orders: the same candidates are collected and
    tried, and the same first steps rejected, so it never changes whether
    explore returns None.

    A candidate's first step d is taken if movement.can_move allows it,
    safe_check (no eating) after it is not NO_WAY_BACK (UNKNOWN_NO_PATH is
    fine, since exploring means stepping towards edges we haven't seen), and
    safety.enemy_check doesn't flag the tile (an enemy head that sees us as
    longer than itself and can sprint onto it this turn; fallback_dir decides
    between such a step and a split), and safety.friendly_check doesn't flag
    it (the step takes an ally head's last free neighbour; spec
    docs/specs/2026-10-02-friendly-check.md §5), and safety.portal_check doesn't
    flag the direction (the probe's avoid_dirs, also for an unknown exit;
    spec docs/specs/2026-10-03-portal-probe.md §5.2). Order: can_move,
    enemy_check, friendly_check, safe_check (cheap first). Crossing an
    unlinked portal from the head tile only needs can_move: where we land
    can't be simulated, so it is never flagged as in reach of an enemy head,
    nor as boxing in an ally, either. A rejected d is not checked again.

    body_tiles: our body, tail first, head last (SelfBody.tiles).

    Edge cases:
      - head < 0 or no body_tiles: None;
      - more candidates than EXPLORE_TRIES (several portals at the last
        depth): all are sorted (with the ally penalty), then cut, so a
        penalised one can fall off the end where it would have made the cut;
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
    _sort(m, cands, head, now, heading, pol=pol)
    rejected = set()
    for _, d, idx, cross in cands[:tries]:
        if d in rejected:
            continue
        nxt = nbr[base + d]
        if movement.can_move(m, head, d, now, pol=pol) and not safety.portal_check(d) and (
                nxt == -2 or (not safety.enemy_check(m, nxt, now, body_tiles, pol=pol)     # cheaper than safe_check, so first
                              and not safety.friendly_check(m, nxt, now, body_tiles, pol=pol)
                              and safety.safe_check(m, body_tiles, [nxt], now, eat=False, pol=pol) != safety.NO_WAY_BACK)):
            path = [] if idx == head else s.path(idx)
            return path + [cross] if cross >= 0 else path
        rejected.add(d)
    return None


def _sort(m, cands, head: int, now: int, heading: int, *, pol) -> None:
    """Sort explore_dir's candidates in place by (distance + ally penalty, first step != heading), then BFS order.

    cands: (distance, first step, target tile, crossing dir or -1). The
    target tile is the never-seen tile; for an unlinked portal side, the
    tile the portal is on; for a crossing from the head tile, our head.
    Ally penalty (spec docs/specs/2026-10-02-explore-ally-penalty.md §1): a
    candidate whose target tile is strictly closer (wrapped Chebyshev, dx
    and dy each round the board) to an ally head in view (m.ally_heads,
    built by Map.update this round, minus our queen: ally id 0 or 1 in
    m.occ) than to our head adds pol.explore_ally_penalty to its distance,
    once however many allies are closer. The sort is stable, so equal keys
    keep BFS order.

    Cost: with pol.explore_ally_penalty 0 or no ally head in view, today's
    key and no distance computed; else per candidate one distance from our
    head, then one per ally head (~2.3 in view) until one is closer.

    DEBUG: when the penalty changed the first candidate (today's first by
    the plain key vs the new first), adds ("EXPLORE ally", now, old target
    "x,y", "->", new target "x,y") to ally_log; normal_turn logs and empties
    it. At most one line per call, so one per turn.

    Edge cases:
      - pol.explore_ally_penalty 0 (the queen), m.ally_heads empty, or only
        our queen in it: today's order exactly;
      - an ally exactly as close as we are (a tie): not penalised;
      - every candidate penalised: all +penalty, their order is today's;
      - the crossing from our head tile: never penalised (distance 0 to us);
      - an ally head on the target tile itself (only a portal tile can be:
        a never-seen tile isn't in view): 0 < ours, penalised;
      - an enemy head closer: not penalised, only allies count; an ally
        head out of view isn't in m.ally_heads: no penalty for it.
    """
    pen = pol.explore_ally_penalty
    occ = m.occ
    allies = [a for a in m.ally_heads if occ[a] >> 5 > 1] if pen else ()   # not our queen (id 0/1): she stays in her bubble
    if not allies:
        cands.sort(key=lambda c: (c[0], c[1] != heading))
        return
    cheb = intel._cheb
    old = min(cands, key=lambda c: (c[0], c[1] != heading)) if config.DEBUG and cands else None   # today's first (min: the first of equals, as the stable sort)

    def key(c):
        t = c[2]
        if t != head:                            # the crossing from the head tile: never penalised
            mine = cheb(m, head, t)
            for a in allies:
                if cheb(m, a, t) < mine:         # strictly closer: a tie isn't penalised
                    return (c[0] + pen, c[1] != heading)
        return (c[0], c[1] != heading)

    cands.sort(key=key)
    if old is not None and cands[0] != old:
        w = m.w
        ally_log.append(("EXPLORE ally", now, "%d,%d" % (old[2] % w, old[2] // w), "->",
                         "%d,%d" % (cands[0][2] % w, cands[0][2] // w)))
