"""Routes: an order of pearls to eat, checked with the body we'd have along the way.

Spec: docs/specs/2026-09-30-multi-pearl-route-design.md. Nothing here sends an
action. A Route carries its whole path; the turn code sends it with
movement.sprint(..., targets=route.targets, pol=pol), which walks this turn's free
steps of it (docs/specs/2026-10-01-free-step-sprint.md), or does the planned split.

plan() lists up to ROUTE_CANDIDATES pearls from the head BFS (as
pearls.find_nearest_pearl does), ranks every ordering of 1..ROUTE_MAX_PEARLS of
them by estimated pearls per step (plain arithmetic), and walks the best few
with a simulated body (walk). A route whose end state has room scores
pearls / steps. One whose end is a trap (a pocket) scores
(pearls - 2) / (steps + 1): the planned split leaves 2 segments behind and takes
a turn. It is allowed only with enough pearls, below the unit limit, and if
safety.escape_check passes.

Every route's first step is one safety.enemy_check and safety.friendly_check
don't flag (candidates), except that the in-pocket re-plan ignores the
friendly flag (spec docs/specs/2026-10-02-friendly-check.md §5).

A pearl an ally claimed over sonar (pearls.claimed) is no candidate, except
in the in-pocket re-plan (spec docs/specs/2026-10-02-pearl-claims.md §4).
"""
from itertools import permutations

import hyperparameters
import pathfinding
import pearls
import safety

ROOM = 0     # Route.kind: the end state has room to keep moving
POCKET = 1   # Route.kind: the end state is (or may be) a trap; the tail half splits off after

checks = 0        # distinct end states room-checked by the last plan()
escape_fails = 0  # distinct pocket end states, enough pearls, rejected only by escape_check, last plan()
no_pearl = False  # the last plan() returned early with no pearl candidate (spec docs/specs/2026-10-03-cpu-cuts.md §D2)

_NO_BODY = pathfinding.VirtualBody([])
_NO_CLAIMS: dict[int, int] = {}     # candidates(claims=False): no tile is claimed


class Route:
    __slots__ = ("first_dir", "path", "targets", "kind", "pearls", "steps", "final", "score")

    def __init__(self, path, targets, kind, pearls, steps, final, score):
        self.first_dir = path[0]     # int N=0 E=1 S=2 W=3
        self.path = path             # directions for the whole route, head first
        self.targets = targets       # the route's pearl tiles, in order
        self.kind = kind             # ROOM or POCKET
        self.pearls = pearls         # pearls eaten, passed-over ones included
        self.steps = steps
        self.final = final           # our body (tail first) after the last step
        self.score = score


def candidates(m, head: int, now: int, body_tiles, *, pol, friendly: bool = True, claims: bool = True):
    """(head search, pearls): up to ROUTE_CANDIDATES pearl tiles within PEARL_RADIUS, BFS order.

    The search is find_nearest_pearl's: first steps that safety.enemy_check
    flags are left out, and so are those safety.friendly_check flags (taking
    an ally head's last free neighbour) if friendly, and those safety.portal_check
    flags (a portal the probe says to avoid this turn), both only if friendly; a tile at distance t
    counts if it has a pearl, or one is due by our t-th step
    (m.probable_pearl(idx, now + t - 1)).
    Without pol.cross_portals (the queen) it never crosses a portal.

    A tile in pearls.claimed (an ally claimed its pearl over sonar) is not a
    candidate while now <= its round, if claims (spec
    docs/specs/2026-10-02-pearl-claims.md §4): one dict lookup per candidate.

    Edge cases: friendly False (plan's in-pocket re-plan) leaves the friendly
    and portal_check (probe avoid) out, so the first steps are enemy_check's only, as before the check
    existed. The queen's policy never flags a friendly step either. claims
    False (the in-pocket re-plan too) ignores pearls.claimed. A claimed pearl
    is still on the map: a route to another pearl may pass over it and eat it
    (walk counts it). The queen's process never fills pearls.claimed.
    """
    hb = head * 4
    avoid = {n for d, n in enumerate(m.nbr[hb:hb + 4]) if (friendly and safety.portal_check(d))
             or safety.enemy_check(m, n, now, body_tiles, pol=pol)
             or (friendly and safety.friendly_check(m, n, now, body_tiles, pol=pol))}
    s = pathfinding.bfs(m, head, now, max_dist=0, avoid_first=avoid, portals=pol.cross_portals)
    pearl_tiles, probable, base = m.pearl_tiles, m.probable_pearl, now - 1
    taken = (pearls.claimed if claims else _NO_CLAIMS).get
    cap = hyperparameters.ROUTE_CANDIDATES
    cands = []

    def is_candidate(idx, t):
        if idx in pearl_tiles and probable(idx, base + t) and taken(idx, -1) < now:
            cands.append(idx)
            return len(cands) >= cap
        return False

    s.run(goal=is_candidate, max_dist=hyperparameters.PEARL_RADIUS)
    return s, cands


def ranked(m, s, cands):
    """Every ordering of 1..ROUTE_MAX_PEARLS candidates as (est, pearls, -rank, seq), best first.

    est = pearls / estimated steps: the BFS distance to the first pearl plus
    the torus Manhattan distance between consecutive ones. Ties: more pearls,
    then the first pearl earlier in BFS order.
    """
    dist = s.dist
    td = pathfinding.torus_dist
    pair = {(a, b): td(m, a, b) for a in cands for b in cands if a != b}
    rank = {c: i for i, c in enumerate(cands)}
    out = []
    for r in range(1, min(hyperparameters.ROUTE_MAX_PEARLS, len(cands)) + 1):
        for seq in permutations(cands, r):
            steps = dist[seq[0]]
            for i in range(1, r):
                steps += pair[seq[i - 1], seq[i]]
            out.append((r / steps, r, -rank[seq[0]], seq))
    out.sort(reverse=True)
    return out


def _leg(m, a: int, b: int, now: int, legs, body_tiles=None, portals: bool = True):
    """Tiles of a shortest walk from a to b (a left out), at most torus_dist + ROUTE_LEG_SLACK steps, or None.

    The search also gives up (None) once it has reached ROUTE_LEG_MAX_TILES
    tiles: an out-of-reach pearl would otherwise cost every tile within the
    step cap, and a leg that long is a detour the per-step score won't take.

    body_tiles None: our body is ignored and the answer is cached in legs
    (a dict) by (a, b). With body_tiles, the walk goes round that body
    (a VirtualBody, which frees the tail as we move) and isn't cached.
    portals False (the queen): the walk never crosses a portal; legs is
    per plan() call, so the cache never mixes the two.
    """
    if body_tiles is None:
        if (a, b) in legs:
            return legs[a, b]
        vb = _NO_BODY
    else:
        vb = pathfinding.VirtualBody(body_tiles)
    cap = hyperparameters.ROUTE_LEG_MAX_TILES
    reached = 0

    def goal(idx, _t):
        nonlocal reached
        reached += 1
        return idx == b or reached >= cap

    ls = pathfinding.bfs(m, a, now, goal=goal,
                         max_dist=pathfinding.torus_dist(m, a, b) + hyperparameters.ROUTE_LEG_SLACK,
                         body=vb, portals=portals)
    path = ls.path_tiles(b) if ls.found == b else None
    if body_tiles is None:
        legs[a, b] = path
    return path


def _advance(m, body, eaten, path, t: int, now: int) -> int:
    """Walk path with body (tail first, edited in place), as the engine would. Returns steps so far, or -1.

    Each step: the new head tile must not hold any of our segments, the tail
    included (collisions are checked before anything moves), else -1. The
    head is added; a probable pearl there that we haven't eaten on this route
    (eaten, edited in place) is eaten and the tail stays, else the tail moves on.
    """
    probable = m.probable_pearl
    for idx in path:
        if idx in body:
            return -1
        t += 1
        body.append(idx)
        if idx not in eaten and probable(idx, now + t - 1):
            eaten.add(idx)
        else:
            del body[0]
    return t


def walk(m, s, seq, body_tiles, now: int, legs, portals: bool = True):
    """(pearls eaten, steps, final body, tiles walked) of walking the route seq from the head, or None.

    Leg 1 is the head search's path (s). Each later leg is the cached path that
    ignores our body (_leg); if walking it hits our body, the leg is searched
    again round the body we'd have then. If the path that ignores our body
    doesn't exist, there is no retry: our body only blocks more. Every step
    goes through _advance.

    None if: a leg can't be found (within its step cap) or still hits our
    body, or a planned pearl was already eaten earlier on the way (that route
    repeats a shorter one).

    portals: passed to every leg search (False for the queen; s, the head
    search, must have been made the same way).
    """
    body = list(body_tiles)
    eaten = set()
    walked = []
    t = 0
    cur = -1
    for i, p in enumerate(seq):
        if p in eaten:
            return None
        if i == 0:
            path = s.path_tiles(p)
            t = _advance(m, body, eaten, path, t, now)
        else:
            path = _leg(m, cur, p, now, legs, portals=portals)
            if path is None:
                return None                         # ignoring our body can only help: round it can't reach p either
            b2, e2 = body[:], set(eaten)
            nt = _advance(m, b2, e2, path, t, now)
            if nt < 0:
                path = _leg(m, cur, p, now, legs, body, portals=portals)
                if path is None:
                    return None
                b2, e2 = body[:], set(eaten)
                nt = _advance(m, b2, e2, path, t, now)
            body, eaten, t = b2, e2, nt
        if t < 0:
            return None
        walked += path
        cur = p
    return len(eaten), t, body, walked


def plan(m, head: int, now: int, body_tiles, in_pocket: bool, can_split_later: bool, *, pol):
    """The best route we can take this turn, or None (spec §3). Sets checks and escape_fails.

    Routes are walked in ranked() order, until ROUTE_WALKS walks,
    ROUTE_CHECKS distinct end states, or an estimate below the best real
    score. A route's end state (safe_check on its final body) is:
      ROOM:  a room route, score pearls / steps;
      else:  a pocket route if pearls >= POCKET_MIN_PEARLS (1 if in_pocket),
             can_split_later (our team below the unit limit) and
             safety.escape_check passes; score (pearls - 2) / (steps + 1).
             Rejected otherwise (counted in escape_fails when only
             escape_check said no).
    Best: highest score, then more pearls, then earliest in ranked order.

    Edge cases: head < 0, no body or no pearl tiles -> None. A duplicate
    end state (another ordering that ends in the same body) re-uses the
    turn's cached checks and doesn't count towards ROUTE_CHECKS. An ordering
    whose head path to its first pearl passes over a later pearl of the same
    ordering is skipped without a walk (walk would say None). The early
    stop is a heuristic: a portal can make a real route shorter than its
    estimate. Without pol.cross_portals (the queen) the head search and every
    leg search never cross a portal, so a pearl behind one is no candidate.
    Every route's first step is one safety.friendly_check doesn't flag
    (candidates), except in_pocket: a tagged dragon's re-plan ignores the
    friendly flag, so it can never miss its route and split early because
    of it (spec docs/specs/2026-10-02-friendly-check.md §5, user: "if pocket
    flag is on this check does not matter"). Pearls allies claimed over sonar
    (pearls.claimed) are no candidates either, except in_pocket: the same
    exemption, so a claim can never make a tagged dragon miss its pocket
    route (spec docs/specs/2026-10-02-pearl-claims.md §4).

    Sets no_pearl: True when it returns None early (no head, no body, no
    pearl tiles, or no candidate), else False. A plan with in_pocket False
    searches exactly as find_nearest_pearl does (same avoid first steps,
    same PEARL_RADIUS, same candidate test with claims), so no_pearl then
    means find_nearest_pearl would return None too: step 3 of normal_turn
    and step 2 of queen_turn skip it (spec docs/specs/2026-10-03-cpu-cuts.md §D2).
    """
    global checks, escape_fails, no_pearl
    checks = escape_fails = 0
    no_pearl = True
    if head < 0 or not body_tiles or not m.pearl_tiles:
        return None
    s, cands = candidates(m, head, now, body_tiles, pol=pol, friendly=not in_pocket, claims=not in_pocket)
    if not cands:
        return None
    no_pearl = False
    need = 1 if in_pocket else hyperparameters.POCKET_MIN_PEARLS
    max_checks, max_walks = hyperparameters.ROUTE_CHECKS, hyperparameters.ROUTE_WALKS
    legs, seen = {}, set()
    on_way = {c: set(s.path_tiles(c)[:-1]) for c in cands}   # tiles passed on the way to each candidate
    walks = 0
    best = None
    for est, _, _, seq in ranked(m, s, cands):
        if walks >= max_walks or checks >= max_checks or (best is not None and est < best.score):
            break
        if len(seq) > 1 and not on_way[seq[0]].isdisjoint(seq[1:]):
            continue                                # a later pearl is eaten on the way to the first: walk() says None
        walks += 1
        w = walk(m, s, seq, body_tiles, now, legs, pol.cross_portals)
        if w is None:
            continue
        k, steps, final, walked = w
        key = tuple(final)
        new = key not in seen
        if new:
            seen.add(key)
            checks += 1
        if safety.safe_check(m, final, [], now, eat=False, pol=pol) == safety.ROOM:
            kind, score = ROOM, k / steps
        elif k < need or not can_split_later:
            continue
        elif safety.escape_check(m, final, now, pol=pol):
            kind, score = POCKET, (k - 2) / (steps + 1)
        else:
            escape_fails += new
            continue
        if best is None or (score, k) > (best.score, best.pearls):
            path = pathfinding.tiles_to_dirs(m, head, walked) or [s.first[seq[0]]]
            best = Route(path, tuple(seq), kind, k, steps, final, score)
    return best
