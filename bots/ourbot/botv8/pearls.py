"""Pearls: picks the nearest pearl worth walking to.

The first step never goes where safety.enemy_check or safety.friendly_check
(taking an ally head's last free neighbour) flags it: the search goes round.

A pearl an ally claimed over sonar (`claimed`, written by intel.board.update;
spec docs/specs/2026-10-02-pearl-claims.md §4) is no target while its window
lasts, as if there were no pearl there; the map, paths and safety still see it.

Nothing here sends an action; callers pass the result to actions.py.
"""
import hyperparameters
import intel
import pathfinding
import safety

veto: dict[int, int] = {}   # tile idx -> last round find_remembered_pearl skips it (find_nearest_pearl rated it NO_WAY_BACK, issue #21; or find_remembered_pearl refused its first step)
claimed = intel.claimed     # tile idx -> last round no search here takes it: an ally claimed it over sonar (intel.board.update writes it; issue #16)

"""Human: it will firstly find the nearest pearl, and it will also take into account if the snake can reach a pearl that is about to spawn before it reaches there ( assuming the snake doesnt sprint) . """
def find_nearest_pearl(m, head: int, now: int, body_tiles, *, pol):
    """Closest pearl we can walk to without sprinting, one step per turn, with room after eating.

    A BFS from `head` (pathfinding.bfs, which holds the movement rules), at
    most PEARL_RADIUS steps deep. Distance is walking distance, so a pearl
    through a portal or round kelp counts by its real step count. Only tiles
    in m.pearl_tiles (a pearl seen, or a spawn tile) are tested. A tile at
    distance t counts if it has a pearl now, or one is due to spawn by the
    time we step onto it. Our t-th step happens in round now + t - 1, and
    countdowns tick at the start of a round, so the pearl must spawn by
    then: m.probable_pearl(idx, now + t - 1).

    Candidates are checked closest first with safe_check along their BFS
    path; the first ROOM is returned. If none is ROOM, the closest
    UNKNOWN_NO_PATH pearl is returned only if its *first step* is ROOM: we
    re-plan every turn, so this approaches it one step at a time and backs
    off once the next step would leave no known room (e.g. a corridor whose
    end we can't see yet). NO_WAY_BACK pearls are never taken, and each is
    written to `veto` until round now + PEARL_VETO_ROUNDS (overwriting an
    older entry), so find_remembered_pearl doesn't take it once it is 6+
    steps away (issue #21, spec docs/specs/2026-10-02-pearl-veto.md).

    The first step never enters a tile an enemy head would sprint into
    (safety.enemy_check: it sees us as longer than itself and can reach the
    tile this turn): the BFS leaves those first steps out, so a pearl is
    reached another way round, or skipped. The same goes for a first step
    safety.friendly_check flags (it takes an ally head's last free
    neighbour; NORMAL only): another first step to the pearl, another
    pearl, or None (spec docs/specs/2026-10-02-friendly-check.md §5).

    A tile in `claimed` (an ally's PEARL_CLAIM / QUEEN_CLAIM heard lately)
    is not a candidate while now <= its round, so the BFS goes on to the
    next pearl (spec docs/specs/2026-10-02-pearl-claims.md §4). One dict
    lookup per candidate.

    body_tiles: our body, tail first, head last (SelfBody.tiles).

    Returns (idx, dist, path) with path the whole list of directions to the
    pearl (ints N=0 E=1 S=2 W=3, len(path) == dist), or None if no pearl
    qualifies. Callers send it with movement.sprint(..., targets={idx}, pol=pol): the
    free steps of this turn, paced so we never stand on the tile before its
    pearl spawns (spec docs/specs/2026-10-01-free-step-sprint.md).

    Edge cases (beyond pathfinding's):
      - head < 0 (body tracker lost the head) or no body_tiles: None;
      - m.pearl_tiles empty: None before any search;
      - no pearl within PEARL_RADIUS steps: None (main falls back to fallback_dir);
      - an UNKNOWN_NO_PATH pearl one step away is never taken: its first step is the eat;
      - other dragons block only if seen this round (older sightings have moved);
      - spawns can fail on an occupied tile; that is ignored;
      - every first step flagged by enemy_check or friendly_check: None
        (main falls back to the explorer / fallback_dir);
      - a pearl next to us whose eating boxes an ally in (eating keeps our
        tail) is skipped this turn, unless another first step reaches it;
      - the queen (pol.cross_portals False): the BFS never crosses a portal,
        so a pearl reachable only through one is never found;
      - only candidates whose full path was checked are vetoed: those after the
        first ROOM aren't judged, and the UNKNOWN_NO_PATH first-step check never vetoes;
        ROOM / UNKNOWN_NO_PATH verdicts write and remove nothing;
      - the veto is ignored here: every candidate is re-judged each turn, so a pocket
        that opens up is taken as soon as it is ROOM;
      - at most NEAREST_PEARL_MAX_CHECKS (8) candidates, the first in BFS order, are
        judged with safe_check (spec docs/specs/2026-10-03-cpu-cuts.md §E): candidates
        past the cap are neither judged nor vetoed, as if the list ended there; the
        UNKNOWN_NO_PATH fallback still uses the first such candidate among those judged.
        A cached safe_check counts as one of the 8. (On help, 98% of accepted pearls
        were accepted within 8 checks; turns over 100M came from 9-22 checks in a row);
      - a claimed tile is never judged, so never vetoed; it is still a pearl on the
        map, so the path to another pearl may cross it (and eat it), and safe_check
        counts it; the queen's process never fills `claimed` (intel ignores claims
        for her), so her search is unchanged.
    """
    if head < 0 or not body_tiles:
        return None
    pearl_tiles = m.pearl_tiles
    if not pearl_tiles:
        return None
    hb = head * 4
    avoid = {n for n in m.nbr[hb:hb + 4] if safety.enemy_check(m, n, now, body_tiles, pol=pol)
             or safety.friendly_check(m, n, now, body_tiles, pol=pol)}
    # no danger: this turn's shared search (no new work yet); else a fresh one without those first steps
    s = pathfinding.bfs(m, head, now, max_dist=0, avoid_first=avoid, portals=pol.cross_portals)
    cands = []
    probable = m.probable_pearl
    base = now - 1
    taken = claimed.get

    def is_candidate(idx, t):
        if idx in pearl_tiles and probable(idx, base + t) and taken(idx, -1) < now:
            cands.append(idx)
        return False

    s.run(goal=is_candidate, max_dist=hyperparameters.PEARL_RADIUS)
    unknown = None
    vetoed, until = veto, now + hyperparameters.PEARL_VETO_ROUNDS
    for idx in cands[:hyperparameters.NEAREST_PEARL_MAX_CHECKS]:   # CPU cap (spec cpu-cuts §E)
        path = s.path_tiles(idx)
        code = safety.safe_check(m, body_tiles, path, now, pol=pol)
        if code == safety.ROOM:
            return idx, s.dist[idx], s.path(idx)
        if code == safety.NO_WAY_BACK:
            vetoed[idx] = until
        elif code == safety.UNKNOWN_NO_PATH and unknown is None:
            unknown = idx, path
    if unknown is not None:
        idx, path = unknown
        if safety.safe_check(m, body_tiles, path[:1], now, eat=len(path) == 1, pol=pol) == safety.ROOM:
            return idx, s.dist[idx], s.path(idx)
    return None


def find_remembered_pearl(m, head: int, now: int, body_tiles, *, pol):
    """Closest pearl we saw earlier, beyond PEARL_RADIUS: for when find_nearest_pearl finds none.

    Mainly for the endgame merge: an ally's corpse drops a pearl on every
    second segment, and most of the chain is soon out of our 7x7 view.

    A pearl counts if we saw it (m.pearl, so not a spawn tile we only guess
    has respawned), it is more than PEARL_RADIUS and at most
    MEMORY_PEARL_RADIUS walking steps away, and turns to get there + rounds
    since we last saw its tile <= MEMORY_PEARL_BUDGET (older sightings have
    likely been eaten). Turns = ceil(steps / free_steps(our length)): we
    sprint the free steps (unswbc 1.2.3), so at lengths 2-4 turns = steps.

    Only the first step is checked, like the explorer: not flagged by
    safety.enemy_check or safety.friendly_check (left out of the BFS, as in
    find_nearest_pearl), and
    safe_check after it is not NO_WAY_BACK. We re-plan every turn, and once the pearl is within
    PEARL_RADIUS find_nearest_pearl takes over with its full-path check.
    Each first direction is checked at most once, so at most 4 safe_checks.
    A tile in `veto` (find_nearest_pearl rated it NO_WAY_BACK) is not a
    candidate through its expiry round, so the BFS goes on to the next pearl.
    A candidate refused here (first step NO_WAY_BACK) is written to `veto`
    until now + PEARL_VETO_ROUNDS as well, so we don't circle back for it next
    turn from a tile where its first step passes (Portals circling, spec
    docs/specs/2026-10-02-pearl-veto-mem.md).
    A tile in `claimed` (an ally claimed it over sonar) is not a candidate
    through its round either (spec docs/specs/2026-10-02-pearl-claims.md §4).

    Returns (idx, dist, path) like find_nearest_pearl, or None.

    Edge cases:
      - head < 0 or no body_tiles: None;
      - pearls within PEARL_RADIUS are skipped: find_nearest_pearl already
        judged them (a failed full check must not be walked into here);
      - a pearl we saw gone is cleared by Map.update, so it never counts;
      - the queen (pol.cross_portals False): no path through a portal;
        she gets the same veto (queen_turn calls both finders);
      - a veto holds while now <= expiry; stale entries are never pruned
        (bounded by the map's pearl tiles);
      - veto is per process: no sharing between allies, a split child starts empty;
        so is `claimed` (filled only from sonar words heard by this process);
      - when no pearl can be a candidate (_remembered_in_reach False: none recent
        enough, unvetoed and unclaimed, or all out of walking reach) it returns None
        before the enemy/friendly checks and the BFS: the same answer, no veto written
        (spec docs/specs/2026-10-03-cpu-cuts.md §D1, §D1');
      - only candidates looked at are vetoed: those before the returned one whose first
        direction failed (also when ok[d] is cached False), none after it; all of them if None;
      - only NO_WAY_BACK vetoes: a pearl behind an enemy_check / friendly_check first step
        is not a candidate this turn (left out of the BFS), so it isn't vetoed;
      - refusing it again moves the expiry to now + PEARL_VETO_ROUNDS;
      - accepted downside: a refused pearl reachable another way later (e.g. once our body
        moved) stays skipped here up to PEARL_VETO_ROUNDS; find_nearest_pearl ignores the
        veto, so within PEARL_RADIUS it is judged fresh.
    """
    if head < 0 or not body_tiles:
        return None
    pearl, last_seen = m.pearl, m.last_seen
    near = hyperparameters.PEARL_RADIUS
    budget = hyperparameters.MEMORY_PEARL_BUDGET - now
    free = pathfinding.free_steps(len(body_tiles))
    if not _remembered_in_reach(m, head, now, free):
        return None                             # no pearl can be a candidate: no BFS (spec cpu-cuts §D1)
    hb = head * 4
    avoid = {n for n in m.nbr[hb:hb + 4] if safety.enemy_check(m, n, now, body_tiles, pol=pol)
             or safety.friendly_check(m, n, now, body_tiles, pol=pol)}
    s = pathfinding.bfs(m, head, now, max_dist=0, avoid_first=avoid, portals=pol.cross_portals)
    cands = []
    vetoed, taken = veto.get, claimed.get

    def is_candidate(idx, t):
        if (pearl[idx] and t > near and -(-t // free) - last_seen[idx] <= budget   # ceil(t / free) turns
                and vetoed(idx, -1) < now and taken(idx, -1) < now):
            cands.append(idx)
        return False

    s.run(goal=is_candidate, max_dist=hyperparameters.MEMORY_PEARL_RADIUS)
    ok = {}                                     # first dir -> first step passes
    nbr, until = m.nbr, now + hyperparameters.PEARL_VETO_ROUNDS
    for idx in cands:
        d = s.first[idx]
        if d not in ok:
            step = nbr[hb + d]
            ok[d] = safety.safe_check(m, body_tiles, [step], now,
                                      eat=bool(pearl[step]), pol=pol) != safety.NO_WAY_BACK
        if ok[d]:
            return idx, s.dist[idx], s.path(idx)
        veto[idx] = until                        # refused: don't circle back for it next turn
    return None


def _remembered_in_reach(m, head: int, now: int, free: int) -> bool:
    """False if find_remembered_pearl's BFS can't find a candidate, so it can skip it (spec
    docs/specs/2026-10-03-cpu-cuts.md §D1, §D1'). True means "maybe": the search runs as before.

    D1: a candidate is a seen pearl (m.pearl; always in m.pearl_tiles, as only
    Map.update sets it, adding the tile), not vetoed, not claimed, more than
    PEARL_RADIUS steps away (t >= PEARL_RADIUS + 1, so ceil(t / free) >=
    ceil((PEARL_RADIUS + 1) / free)) with ceil(t / free) - last_seen <=
    MEMORY_PEARL_BUDGET - now. No tile passing these tests ("qualifying") -> False.

    D1': the BFS walks m.nbr: geometric steps plus linked portals (never an
    unlinked one). A walk of t steps without a portal ends within wrapped
    Manhattan t of the head; one through a portal first reaches a tile next
    to a linked portal edge, then crosses (+1). So a qualifying pearl farther
    than MEMORY_PEARL_RADIUS (wrapped Manhattan) is only reachable when such
    a tile is within MEMORY_PEARL_RADIUS - 1 of the head.

    One pass over m.pearl_tiles: True at the first qualifying pearl within
    MEMORY_PEARL_RADIUS (usually early: the scan then costs little); after
    the pass, False if none qualified, else the portal test. The full pass
    (up to ~600 tiles, ~3M points on help) happens only when the answer is
    False, so the 12-step BFS it saves pays for it, or when every
    qualifying pearl is far.

    Edge cases: a linked portal side within MEMORY_PEARL_RADIUS - 1 and a far
    qualifying pearl -> True (the BFS decides). The queen (no portals at
    all) gets the same bound, weaker than it could be but still exact.
    """
    pearl, last_seen = m.pearl, m.last_seen
    lo = -(-(hyperparameters.PEARL_RADIUS + 1) // free) + now - hyperparameters.MEMORY_PEARL_BUDGET
    vetoed, taken = veto.get, claimed.get
    R = hyperparameters.MEMORY_PEARL_RADIUS
    w, h = m.w, m.h
    hy, hx = divmod(head, w)
    far = False
    for i in m.pearl_tiles:
        if pearl[i] and last_seen[i] >= lo and vetoed(i, -1) < now and taken(i, -1) < now:
            iy, ix = divmod(i, w)
            dx = abs(ix - hx)
            dy = abs(iy - hy)
            if min(dx, w - dx) + min(dy, h - dy) <= R:
                return True
            far = True
    if not far:
        return False
    td = pathfinding.torus_dist
    for ends in m._portals.values():
        if len(ends) == 2:
            for c in ends:
                if td(m, head, c >> 2) < R or td(m, head, m.geo(c)) < R:
                    return True
    return False
