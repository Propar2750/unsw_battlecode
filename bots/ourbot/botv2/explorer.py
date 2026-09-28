"""Exploring: picks a way towards territory we have never seen, for turns with no pearl target.

Spec: docs/specs/2026-09-28-explore-unseen-design.md. Nothing here sends an
action; callers pass the result to actions.py.
"""
import hyperparameters
import movement
import pathfinding
import safety


# --- exploring (spec: docs/specs/2026-09-28-explore-unseen-design.md) ---

def _block_centres(n: int, size: int) -> list:
    """Centre coordinate of each block along an axis of n tiles, blocks size wide.

    Blocks start at 0, size, 2 * size, ...; the last one is whatever is left
    (possibly narrower than size, even 1 wide). A block's centre is its start
    + width // 2.
    """
    return [s + min(size, n - s) // 2 for s in range(0, n, size)]


class Explorer:
    """Picks a direction towards territory we have never seen, for turns with no pearl target.

    Goals are the centres of SECTOR_SIZE x SECTOR_SIZE sectors never seen
    (m.last_seen == -1), plus both sides of every portal whose exit we
    haven't seen. An unlinked portal side within PORTAL_RADIUS (torus
    distance) beats every sector; beyond that everything ranks by torus
    distance from the head, then by distance from the tile ahead, then by
    tile index.

    The path is re-planned every call with pathfinding.astar (our real body,
    other dragons ignored past the first step, at most ASTAR_MAX_NODES
    expansions). A picked goal gets a turn budget of 2 * its torus distance
    + GOAL_SLACK, spent one per explore_dir call, so turns spent chasing
    pearls pause it. A goal too costly to plan (TOO_COSTLY), or not reached
    within its budget, is blacklisted for RETRY_COOLDOWN rounds.
    UNREACHABLE keeps the goal: it nearly always means our own body or a
    dragon boxes us in for now (a dead-end corridor, say), not that the goal
    is walled off, and the budget ends a goal that really is.

    One per process (per dragon); a split child builds its own.

    Attributes: centres (sector centre tiles), seen (centres found seen),
    blacklist (goal key -> until round), goal (key or None: the centre tile
    for a sector, ("portal", tile, crossing dir) for a portal side),
    goal_tile, goal_pid (-1 for a sector), goal_dir (crossing direction,
    -1 for a sector), left (budget calls left).
    """

    __slots__ = ("centres", "seen", "blacklist", "goal", "goal_tile", "goal_pid", "goal_dir", "left")

    def __init__(self, m) -> None:
        size = hyperparameters.SECTOR_SIZE
        w = m.w
        xs = _block_centres(w, size)
        self.centres = [y * w + x for y in _block_centres(m.h, size) for x in xs]
        self.seen = set()
        self.blacklist = {}
        self.goal = None
        self.goal_tile = -1
        self.goal_pid = -1
        self.goal_dir = -1
        self.left = None

    def _done(self, m) -> bool:
        """True once the current goal needs no more work: centre seen, or portal linked."""
        if self.goal_pid < 0:
            if m.last_seen[self.goal_tile] >= 0:
                self.seen.add(self.goal_tile)
                return True
            return False
        return len(m._portals.get(self.goal_pid, ())) == 2

    def _pick(self, m, head: int, heading: int, now: int):
        """The best goal as (key, tile, pid, crossing dir), or None if there is none.

        Candidates: unseen, non-blacklisted sector centres (a centre found
        seen is remembered and skipped from then on), and non-blacklisted
        sides of unlinked portals. Ordering: see the class docstring.
        """
        dist = pathfinding.torus_dist
        last_seen, seen, bl = m.last_seen, self.seen, self.blacklist
        cands = []                                # (rank, distance, tile, key, pid, crossing dir)
        for c in self.centres:
            if c in seen:
                continue
            if last_seen[c] >= 0:
                seen.add(c)
                continue
            if now < bl.get(c, -1):
                continue
            cands.append((1, dist(m, head, c), c, c, -1, -1))
        geo = m._geo_nbr                          # Map keeps these private; read-only here
        radius = hyperparameters.PORTAL_RADIUS
        for pid, slots in m._portals.items():
            if len(slots) != 1:
                continue
            c = slots[0]
            for tile, cross in ((c >> 2, c & 3), (geo[c], (c & 3) ^ 2)):
                key = ("portal", tile, cross)
                if now < bl.get(key, -1):
                    continue
                d = dist(m, head, tile)
                cands.append((0 if d <= radius else 1, d, tile, key, pid, cross))
        if not cands:
            return None
        top = min((c[0], c[1]) for c in cands)
        ties = [c for c in cands if (c[0], c[1]) == top]
        if len(ties) > 1:
            ahead = geo[head * 4 + heading]
            best = min(ties, key=lambda c: (dist(m, ahead, c[2]), c[2]))
        else:
            best = ties[0]
        return best[3], best[2], best[4], best[5]

    def explore_dir(self, m, body_tiles, head: int, now: int, heading: int) -> int:
        """A direction towards the current exploring goal, or -1 meaning "use fallback_dir".

        Each call: drop the goal if done; blacklist it (TIMEOUT) if its budget
        is used up; then make up to MAX_GOAL_TRIES A* calls, picking a new
        goal whenever there is none and blacklisting each TOO_COSTLY one. An
        UNREACHABLE goal is kept and the call gives -1.
        The first step of the path is taken if movement.can_move allows it
        and safe_check (no eating) after it is not NO_WAY_BACK: UNKNOWN_NO_PATH
        is fine, since exploring means stepping towards edges we haven't seen.
        On a portal goal's own tile the crossing direction is returned. A
        blocked step keeps the goal. Every call that ends holding a goal uses
        one call of its budget.

        body_tiles: our body, tail first, head last (SelfBody.tiles).

        Edge cases: head < 0 or no body_tiles: -1, nothing changes. No
        candidate left (all seen or blacklisted), or the tries ran out
        without a path: -1 (untried candidates wait for the next call). A
        goal whose path is empty (head on an unseen centre) gives -1.
        """
        if head < 0 or not body_tiles:
            return -1
        bl = self.blacklist
        if self.goal is not None and self._done(m):
            self.goal = None
        if self.goal is not None and self.left <= 0:
            bl[self.goal] = now + hyperparameters.RETRY_COOLDOWN     # TIMEOUT
            self.goal = None
        path = None
        for _ in range(hyperparameters.MAX_GOAL_TRIES):
            if self.goal is None:
                pick = self._pick(m, head, heading, now)
                if pick is None:
                    return -1
                self.goal, self.goal_tile, self.goal_pid, self.goal_dir = pick
                self.left = 2 * pathfinding.torus_dist(m, head, self.goal_tile) + hyperparameters.GOAL_SLACK
            if self.goal_pid >= 0 and head == self.goal_tile:
                path = []                         # on the portal tile: cross it below
                break
            code, p = pathfinding.astar(m, head, self.goal_tile, now, max_age=-1,
                                        max_nodes=hyperparameters.ASTAR_MAX_NODES)
            if code == pathfinding.FOUND:
                path = p
                break
            if code == pathfinding.UNREACHABLE:
                break                             # boxed in for now (our body, a dragon): the budget decides
            bl[self.goal] = now + hyperparameters.RETRY_COOLDOWN     # TOO_COSTLY
            self.goal = None
        if self.goal is None:
            return -1
        self.left -= 1
        if path is None:
            return -1
        if self.goal_pid >= 0 and head == self.goal_tile:
            # Cross. Stepping into an unlinked portal is always legal (movement.why_not)
            # and where we land can't be checked; portals often sit at the end of a
            # pocket, where crossing is the way on.
            return self.goal_dir
        if not path:
            return -1
        d = path[0]
        nxt = m.nbr[head * 4 + d]
        if (movement.can_move(m, head, d, now)
                and safety.safe_check(m, body_tiles, [nxt], now, eat=False) != safety.NO_WAY_BACK):
            return d
        return -1
