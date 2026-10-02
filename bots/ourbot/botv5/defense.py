"""The queen's defense: when an enemy she fears could reach her, hide where it's hardest to reach.

Called first in queen_turn.execute_turn. Spec docs/specs/2026-10-02-defense.md.

When the queen uses defense
---------------------------
User, 2026-10-02: "whenever the queen sees an enemy bot ... we will consider
only enemy bots which enemy check will highlight for us." Defense acts when
the strict enemy check (safety.enemy_check, policy.QUEEN) flags at least one
tile she could end on this turn, counting enemies in her view only: an enemy
reported by sonar alone never triggers it (sonar spec
docs/specs/2026-10-02-sonar.md §6), nor does a portal-side tile alone
(docs/specs/2026-10-02-queen-survival.md §1).

What defense does
-----------------
User, 2026-10-02: "it tries to hide itself into a position such that the tile
has the maximum distance to reach from any of the enemy bot ... maximum
distance will include enemy or queen's body as barriers ... if we are able to
get to absolute safety, that is well and good ... if we aren't, we will choose
the safest spot." Of every tile she can end on with a free-step sprint, she
takes the best by:
  1. absolute safety: the strict enemy check fails there, no enemy
     reported by sonar could see her there (safety.reported_danger), and it
     has no portal edge (safety.portal_side);
  2. her room check (safety.safe_check, QUEEN) is ROOM there;
  3. the most walking steps any threat needs to reach it (bodies and kelp as
     barriers);
  4. the fewest steps, then path order.
"""
import actions
import config
import hyperparameters as hp
import movement
import pathfinding
import policy
import safety

POL = policy.QUEEN


def defend(ct, m, body, now: int) -> bool:
    """Hide the queen this turn if a feared enemy could reach her. Returns True if an action was sent.

    Edge cases: head unknown or no body, or no tile she can end on: False
    (the queen's fallback handles a queen with no legal step). Nothing flagged:
    False, and the turn goes on to pearls.
    """
    pos = ct.get_position()
    head = m.idx(pos.x, pos.y)
    tiles = body.tiles
    if head < 0 or not tiles:
        return False
    length = ct.get_length()
    ends = end_tiles(m, tiles, head, now, length)
    if not ends:
        return False
    # one reach search per enemy head (spec 2026-10-02-queen-cpu.md §1a): blocked is the
    # part of her body no sprint of up to `depth` steps leaves, so it's inside every body
    # she could end with, and each reach set covers what that head can really reach
    depth = min(pathfinding.free_steps(length), hp.DEFENSE_MAX_STEPS)
    reaches = safety.enemy_reaches(m, now, {t for t in tiles[depth:] if t >= 0}, pol=POL)
    flagged = {e for e, (_, before, _) in ends.items()
               if safety.enemy_check_pre(m, e, now, before, reaches, pol=POL, reported=False)}
    if not flagged:
        return False
    if POL.avoid_reported_enemies:
        # a tile a sonar-reported enemy could see her on counts as flagged when choosing (sonar spec §6)
        flagged |= {e for e in ends if safety.reported_danger(m, e)}
    if POL.avoid_portal_tiles:
        # so does a portal-side tile: an enemy can come out next to her unseen (queen-survival spec §1)
        flagged |= {e for e in ends if safety.portal_side(m, e)}
    threats = threat_heads(m, ends, now, reaches)
    dist = distances(m, threats, ends, tiles, now)
    e = choose(m, ends, flagged, dist, now)
    path = ends[e][0]
    if config.DEBUG:
        ct.output_log("DEFENSE", now, e, f"safe={int(e not in flagged)}",
                      f"room={int(safety.safe_check(m, ends[e][2], [], now, eat=False, pol=POL) == safety.ROOM)}",
                      f"dist={dist[e]}", f"steps={len(path)}")
    if len(path) == 1:
        movement.step(ct, m, head, path[0], now, pol=POL)
    else:
        actions.moves(ct, [movement.DIRS[d] for d in path])
    return True


def end_tiles(m, tiles, head: int, now: int, length: int) -> dict:
    """{tile: (path, body before the last step, body after)} for every tile a free-step sprint can end on.

    Breadth-first over paths of 1..min(free_steps(length), DEFENSE_MAX_STEPS)
    steps, N, E, S, W order; each tile keeps its first (shortest) path. The
    sprint rules under QUEEN: no kelp or unknown portal (nbr < 0), no portal
    at all (edge == 3, linked too: the queen never crosses one; spec
    docs/specs/2026-10-02-queen-bubble.md §2), no unseen edge after the first
    step, only tiles seen this round, not our simulated body (a pearl keeps
    the tail), no dragon (in view, so occ is this round's). Not bound by the
    3x3 bubble (user: "for defense she can").
    Bodies are tail first.
    """
    nbr, edge, occ, last_seen, pearl = m.nbr, m.edge, m.occ, m.last_seen, m.pearl
    depth = min(pathfinding.free_steps(length), hp.DEFENSE_MAX_STEPS)
    ends = {}
    layer = [(head, list(tiles), [])]
    for step in range(depth):
        nxt_layer = []
        for cur, bd, path in layer:
            b = cur * 4
            for d in range(4):
                n = nbr[b + d]
                e = edge[b + d]
                if (n < 0 or e == 3 or n == head or n in ends or (step and e == 0)
                        or last_seen[n] != now or n in bd or occ[n]):
                    continue
                nb = bd + [n]
                if not pearl[n]:
                    del nb[0]
                ends[n] = (path + [d], bd, nb)
                nxt_layer.append((n, nb, path + [d]))
        layer = nxt_layer
    return ends


def threat_heads(m, ends: dict, now: int, reaches) -> list:
    """Enemy heads seen this round that can physically reach at least one end tile this turn.

    "Can reach" is the strict enemy check's rule (safety._can_reach with
    safety.reach_length under QUEEN: unsure length + 4, no record = full
    reach), against the body the queen would have on that tile.

    reaches: safety.enemy_reaches for this turn (defend). An end tile outside
    a head's reach set can't be reached by it, so only the tiles inside get
    the exact _can_reach test (spec 2026-10-02-queen-cpu.md §1a): the same
    answer as testing every end tile.
    """
    out = []
    for h, length, reach in reaches:
        for e, (_, _, after) in ends.items():
            if e in reach and safety._can_reach(m, h, e, length, {t for t in after if t >= 0}, now):
                out.append(h)
                break
    return out


def distances(m, threats, ends: dict, tiles, now: int) -> dict:
    """{end tile: fewest walking steps any threat needs to reach it}, capped at DEFENSE_DIST_CAP + 1.

    One BFS per threat from its head over m.nbr. Barriers: kelp and unknown
    portals (nbr < 0), every dragon segment seen this round (its own body
    included), and the queen's current body. A target tile is never a
    barrier. No threats: every tile at the cap + 1.

    A threat's search stops once it has reached every end tile: it grows a
    step at a time, so each tile's first reach is its shortest distance from
    that threat, and nothing further out changes an answer (spec
    2026-10-02-queen-cpu.md §1b). Same answers as searching to the cap.
    """
    cap = hp.DEFENSE_DIST_CAP
    dist = {e: cap + 1 for e in ends}
    nbr, occ, last_seen = m.nbr, m.occ, m.last_seen
    ours = {t for t in tiles if t >= 0}
    for h in threats:
        seen = {h}
        layer = [h]
        left = len(dist)                    # end tiles this threat hasn't reached yet
        for d in range(1, cap + 1):
            nxt = []
            for t in layer:
                b = t * 4
                for e in range(4):
                    n = nbr[b + e]
                    if n < 0 or n in seen:
                        continue
                    seen.add(n)
                    if n in dist:
                        left -= 1
                        if d < dist[n]:
                            dist[n] = d
                    elif n in ours or (occ[n] and last_seen[n] == now):
                        continue
                    nxt.append(n)
            if not nxt or not left:
                break
            layer = nxt
    return dist


def choose(m, ends: dict, flagged: set, dist: dict, now: int) -> int:
    """The hiding tile: absolute safety, then room, then distance, then fewest steps (module docstring).

    Room checks are searches, so only the best DEFENSE_ROOM_CHECKS of a class
    (by distance) get one; if none of those has room, the class's best by
    distance is taken. The safe class always beats the flagged one.
    """
    order = {e: i for i, e in enumerate(ends)}
    for cls in ([e for e in ends if e not in flagged], [e for e in ends if e in flagged]):
        if not cls:
            continue
        cls.sort(key=lambda e: (-dist[e], len(ends[e][0]), order[e]))
        for e in cls[:hp.DEFENSE_ROOM_CHECKS]:
            if safety.safe_check(m, ends[e][2], [], now, eat=False, pol=POL) == safety.ROOM:
                return e
        return cls[0]
    return next(iter(ends))
