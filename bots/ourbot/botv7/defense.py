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
takes the best (choose; spec docs/specs/2026-10-02-queen-survival.md §4).
User, 2026-10-02: "defense should also run safety_check and not just go the
farther tile from enemy, safety check if definitely trapped that tile should
never be chosen" ... "if some tiles had returned maybe trapped prioritize
those tiles ... just take the best possible decision to maximize living
chances." Each checked tile gets a trap class from the raw room search of
the body she'd have there (safety.trap_class): ROOM, MAYBE (no room, but an
unseen edge left out) or TRAPPED (no room, nothing unseen). Ranking:
  1. trap class: ROOM, then MAYBE, then TRAPPED;
  2. absolute safety: the strict enemy check fails there, no enemy
     reported by sonar could see her there (safety.reported_danger), and it
     has no portal edge (safety.portal_side) - unflagged before flagged;
  3. more tiles reached by that room search (MAYBE and TRAPPED only: a
     ROOM search stops as soon as it finds room, so its count says nothing);
  4. the most walking steps any threat needs to reach it (bodies and kelp as
     barriers);
  5. the fewest steps, then path order.
Only the first DEFENSE_ROOM_CHECKS tiles by (unflagged first, distance,
steps, path order) are checked, stopping at the first unflagged ROOM.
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
    False, and the turn goes on to pearls. Once triggered with end tiles it
    always sends its pick, even a definitely trapped one (choose).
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
    e, code, reached, checked = choose(m, ends, flagged, dist, now)
    path = ends[e][0]
    if config.DEBUG:
        ct.output_log("DEFENSE", now, e, f"safe={int(e not in flagged)}", f"trap={TRAP_NAMES[code]}",
                      f"reached={reached}", f"dist={dist[e]}", f"steps={len(path)}", f"checked={checked}")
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


def choose(m, ends: dict, flagged: set, dist: dict, now: int) -> tuple:
    """(hiding tile, its trap class, tiles its room search reached, room searches run): the module docstring's ranking.

    Candidates are sorted by (flagged, -dist, steps, path order): unflagged
    first, farthest from threats first. They are checked in that order with
    safety.trap_class (QUEEN: her room threshold, no portals, unknowns not
    mapped to ROOM / NO_WAY_BACK), at most DEFENSE_ROOM_CHECKS of them,
    stopping at the first unflagged ROOM (nothing can beat it). Of the
    checked ones the best by: class (ROOM < MAYBE < TRAPPED), unflagged,
    more tiles reached (MAYBE and TRAPPED only), larger dist, fewer steps,
    path order.

    Edge cases: every checked tile TRAPPED: the one whose search reached
    the most tiles; no tile unflagged: the flagged one with the best class;
    a tile past the first DEFENSE_ROOM_CHECKS is never picked. ends must
    not be empty (defend returns before). Cost: at most DEFENSE_ROOM_CHECKS
    room searches (~1-5M points each), cached for the turn.
    """
    order = {e: i for i, e in enumerate(ends)}
    cands = sorted(ends, key=lambda e: (e in flagged, -dist[e], len(ends[e][0]), order[e]))
    best, best_key, best_code, best_reached = -1, None, safety.NO_WAY_BACK, 0
    checked = 0
    for e in cands[:hp.DEFENSE_ROOM_CHECKS]:
        code, reached = safety.trap_class(m, ends[e][2], now, pol=POL)
        checked += 1
        bad = e in flagged
        key = (code, bad, 0 if code == safety.ROOM else -reached, -dist[e], len(ends[e][0]), order[e])
        if best_key is None or key < best_key:
            best, best_key, best_code, best_reached = e, key, code, reached
        if code == safety.ROOM and not bad:
            break
    return best, best_code, best_reached, checked


TRAP_NAMES = {safety.ROOM: "ROOM", safety.UNKNOWN_NO_PATH: "MAYBE", safety.NO_WAY_BACK: "TRAPPED"}
