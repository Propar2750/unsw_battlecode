"""Pearls: picks the nearest pearl worth walking to.

Nothing here sends an action; callers pass the result to actions.py.
"""
import budget
import hyperparameters
import pathfinding
import safety

"""Human: it will firstly find the nearest pearl, and it will also take into account if the snake can reach a pearl that is about to spawn before it reaches there ( assuming the snake doesnt sprint) . """
def find_nearest_pearl(m, head: int, now: int, body_tiles):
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
    end we can't see yet). NO_WAY_BACK pearls are never taken.

    The first step never enters a tile next to an enemy head (safety.enemy_check,
    which only applies from HEAD_SPLIT_MIN_LENGTH), nor an ally head a sonar
    named (m.ally_heads: across a portal, out of view), nor through a portal
    edge whose probe hit a dragon (m.portal_hit, main.read_probe): the BFS
    leaves those first steps out, so a pearl is reached another way round, or
    skipped.

    body_tiles: our body, tail first, head last (SelfBody.tiles).

    Returns (idx, dist, first_dir) with first_dir an int N=0 E=1 S=2 W=3,
    or None if no pearl qualifies.

    Edge cases (beyond pathfinding's):
      - head < 0 (body tracker lost the head) or no body_tiles: None;
      - m.pearl_tiles empty: None before any search;
      - no pearl within PEARL_RADIUS steps: None (main falls back to fallback_dir);
      - an UNKNOWN_NO_PATH pearl one step away is never taken: its first step is the eat;
      - other dragons block only if seen this round (older sightings have moved);
      - spawns can fail on an occupied tile; that is ignored;
      - every first step next to an enemy head: None (main falls back to the explorer / fallback_dir);
      - the turn's CPU budget spent (budget.ok() False) before a candidate's check: stop,
        keeping what the checks so far found (None if nothing): each check is ~4M points
        for a long dragon, and a 35-long leader died over 100M with 17 pearls in range.
    """
    if head < 0 or not body_tiles:
        return None
    pearl_tiles = m.pearl_tiles
    if not pearl_tiles:
        return None
    hb = head * 4
    ally_heads, hit = m.ally_heads, m.portal_hit
    avoid = {n for d, n in enumerate(m.nbr[hb:hb + 4])
             if n in ally_heads or hb + d in hit or safety.enemy_check(m, n, now)}
    # no danger: this turn's shared search (no new work yet); else a fresh one without those first steps
    s = pathfinding.bfs(m, head, now, max_dist=0, avoid_first=avoid)
    cands = []
    probable = m.probable_pearl
    base = now - 1

    def is_candidate(idx, t):
        if idx in pearl_tiles and probable(idx, base + t):
            cands.append(idx)
        return False

    s.run(goal=is_candidate, max_dist=hyperparameters.PEARL_RADIUS)
    unknown = None
    for idx in cands:
        if not budget.ok():
            break                                   # out of CPU for this turn: no more checks
        path = s.path_tiles(idx)
        code = safety.safe_check(m, body_tiles, path, now)
        if code == safety.ROOM:
            return idx, s.dist[idx], s.first[idx]
        if code == safety.NO_WAY_BACK:
            m.pearl_reject[idx] = now + hyperparameters.PEARL_REJECT_ROUNDS
        if code == safety.UNKNOWN_NO_PATH and unknown is None:
            unknown = idx, path
    if unknown is not None and budget.ok():
        idx, path = unknown
        if safety.safe_check(m, body_tiles, path[:1], now, eat=len(path) == 1) == safety.ROOM:
            return idx, s.dist[idx], s.first[idx]
    return None


def find_remembered_pearl(m, head: int, now: int, body_tiles):
    """Closest pearl we saw earlier, beyond PEARL_RADIUS: for when find_nearest_pearl finds none.

    Mainly for the endgame merge: an ally's corpse drops a pearl on every
    second segment, and most of the chain is soon out of our 7x7 view.

    A pearl counts if we saw it (m.pearl, so not a spawn tile we only guess
    has respawned), it is more than PEARL_RADIUS and at most
    MEMORY_PEARL_RADIUS walking steps away, and steps + rounds since we last
    saw its tile <= MEMORY_PEARL_BUDGET (older sightings have likely been eaten).

    Only the first step is checked, like the explorer: not next to an enemy
    head nor through a portal whose probe hit a dragon (left out of the BFS, as
    in find_nearest_pearl), and safe_check after
    it is not NO_WAY_BACK. We re-plan every turn, and once the pearl is within
    PEARL_RADIUS find_nearest_pearl takes over with its full-path check.
    Each first direction is checked at most once, so at most 4 safe_checks.

    Returns (idx, dist, first_dir) like find_nearest_pearl, or None.

    Edge cases:
      - head < 0 or no body_tiles: None;
      - pearls within PEARL_RADIUS are skipped: find_nearest_pearl already
        judged them (a failed full check must not be walked into here);
      - a pearl we saw gone is cleared by Map.update, so it never counts;
      - a pearl find_nearest_pearl found a certain trap in the last
        PEARL_REJECT_ROUNDS rounds (m.pearl_reject) doesn't count.
    """
    if head < 0 or not body_tiles:
        return None
    pearl, last_seen = m.pearl, m.last_seen
    reject = m.pearl_reject
    near = hyperparameters.PEARL_RADIUS
    mem_budget = hyperparameters.MEMORY_PEARL_BUDGET - now
    hb = head * 4
    ally_heads, hit = m.ally_heads, m.portal_hit
    avoid = {n for d, n in enumerate(m.nbr[hb:hb + 4])
             if n in ally_heads or hb + d in hit or safety.enemy_check(m, n, now)}
    s = pathfinding.bfs(m, head, now, max_dist=0, avoid_first=avoid)
    cands = []

    def is_candidate(idx, t):
        if pearl[idx] and t > near and reject.get(idx, -1) < now and t - last_seen[idx] <= mem_budget:
            cands.append(idx)
        return False

    s.run(goal=is_candidate, max_dist=hyperparameters.MEMORY_PEARL_RADIUS)
    ok = {}                                     # first dir -> first step passes
    nbr = m.nbr
    for idx in cands:
        d = s.first[idx]
        if d not in ok:
            if not budget.ok():
                break                               # out of CPU for this turn
            step = nbr[hb + d]
            ok[d] = safety.safe_check(m, body_tiles, [step], now,
                                      eat=bool(pearl[step])) != safety.NO_WAY_BACK
        if ok[d]:
            return idx, s.dist[idx], d
    return None
