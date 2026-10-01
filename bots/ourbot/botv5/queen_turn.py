"""The queen's turn: defense, then pearls, then exploring, then the queen's fallback.

Only the queen's process imports this (main.py: our dragon with id 0 or 1).
Everything here runs with policy.QUEEN, so every check is the strict one:
75 tiles of room, no unknown way out, every enemy head that can reach feared,
no unknown portals, no trades. Spec docs/specs/2026-10-02-queen.md §3;
strategy docs/strategy/queen.md.

Order (the first step that sends an action wins):
  1. defense.defend (skeleton for now: never acts);
  2. pearls: routes.plan with room routes only (can_split_later False, so
     never a pocket), else find_nearest_pearl, else find_remembered_pearl;
     sent with movement.sprint (free steps, paced onto the pearl tiles);
  3. explore: explorer.explore_dir, sent with movement.sprint(room_check=True);
  4. fallback (queen.md "no valid action"):
     4.1 fallback.fallback_dir, taken only if that step passes the queen's
         checks (no enemy head can reach it, safe_check is ROOM);
     4.2 split off the last QUEEN_FALLBACK_SPLIT segments, if legal and if
         it helps: with those segments gone, some step would pass her
         checks (_split_frees_a_step); otherwise straight to 4.3;
     4.3 the least risky legal move (_least_risky);
     4.4 nothing: the queen dies alone, never trading.
  4.2 and 4.3 log "QUEEN fallback <round> split|risky <dir> <length>" under
  DEBUG, so a lab script can count how often the queen is this cornered.
"""
import actions
import config
import defense
import explorer
import fallback
import hyperparameters
import movement
import pearls
import policy
import routes
import safety

POL = policy.QUEEN
_CODE_RANK = {safety.ROOM: 0, safety.UNKNOWN_NO_PATH: 1, safety.NO_WAY_BACK: 2}


def execute_turn(ct, m, body, now: int) -> str:
    """Play the queen's turn. Returns what it did, for logs and tests:
    "defense", "route", "pearl", "explore", "fallback", "split", "risky" or "none".

    Edge cases: head unknown (-1) or no body tiles: steps 2-3 and 4.1 are
    skipped (they need a head and a body); 4.2 still splits if legal; 4.3
    needs a head, else "none".
    """
    if defense.defend(ct, m, body, now):
        return "defense"
    pos = ct.get_position()
    head = m.idx(pos.x, pos.y)
    tiles = body.tiles
    heading = movement.DIR_INT[ct.get_dir()]
    if head >= 0 and tiles:
        if hyperparameters.ROUTES:
            r = routes.plan(m, head, now, tiles, False, False, pol=POL)
            if r is not None and movement.sprint(ct, m, tiles, head, r.path, now,
                                                 targets=set(r.targets), pol=POL):
                return "route"
        t = (pearls.find_nearest_pearl(m, head, now, tiles, pol=POL)
             or pearls.find_remembered_pearl(m, head, now, tiles, pol=POL))
        if t and movement.sprint(ct, m, tiles, head, t[2], now, targets={t[0]}, pol=POL):
            return "pearl"
        if hyperparameters.EXPLORE:
            p = explorer.explore_dir(m, tiles, head, now, heading, pol=POL)
            if p and movement.sprint(ct, m, tiles, head, p, now, room_check=True, pol=POL):
                return "explore"
    return _fallback(ct, m, tiles, head, now, heading)


def _fallback(ct, m, tiles, head: int, now: int, heading: int) -> str:
    """Steps 4.1-4.4 of the module docstring."""
    if head >= 0 and tiles:
        d = fallback.fallback_dir(m, tiles, head, now, heading, pol=POL)
        if d >= 0 and _queen_ok(m, tiles, head, d, now):
            movement.step(ct, m, head, d, now, pol=POL)
            return "fallback"
    k = hyperparameters.QUEEN_FALLBACK_SPLIT
    if ct.can_split(k) and _split_frees_a_step(m, tiles, head, k, now):
        if config.DEBUG:
            ct.output_log("QUEEN fallback", now, "split", k, ct.get_length())
        actions.split(ct, k)
        return "split"
    d = _least_risky(m, tiles, head, now)
    if d >= 0:
        if config.DEBUG:
            ct.output_log("QUEEN fallback", now, "risky", d, ct.get_length())
        movement.step(ct, m, head, d, now, pol=POL)
        return "risky"
    return "none"


def _queen_ok(m, tiles, head: int, d: int, now: int) -> bool:
    """One step d passes every queen check: no enemy head can reach it, and safe_check is ROOM."""
    nxt = m.nbr[head * 4 + d]
    if nxt < 0:
        return False
    if safety.enemy_check(m, nxt, now, tiles, pol=POL):
        return False
    return safety.safe_check(m, tiles, [nxt], now, eat=bool(m.pearl[nxt]), pol=POL) == safety.ROOM


def _split_frees_a_step(m, tiles, head: int, k: int, now: int) -> bool:
    """True if, with our last k segments split off, some step from head passes every queen check.

    The queen doesn't move on the turn she splits; next turn her body is
    tiles[k:]. The child's head is our old tail tiles[0]: when the child moves
    away later this round its body still covers that tile, so it stays
    blocked (put at the tail end of the body we check with, which frees it
    after one more step); the child's other tiles count as free. Other
    dragons are taken as they are now. A step is legal if it isn't kelp, an
    unknown portal, that body, or a dragon seen this round. Without a head
    or with k segments or fewer: True (nothing to check; the split is the
    only thing left to try).
    """
    if head < 0 or len(tiles) <= k:
        return True
    after = [tiles[0]] + tiles[k:]
    blocked = set(after)
    nbr, occ, last_seen = m.nbr, m.occ, m.last_seen
    for d in range(4):
        nxt = nbr[head * 4 + d]
        if nxt < 0 or nxt in blocked or (occ[nxt] and last_seen[nxt] == now):
            continue
        if _queen_ok(m, after, head, d, now):
            return True
    return False


def _least_risky(m, tiles, head: int, now: int) -> int:
    """The legal step most likely to keep the queen alive this round, or -1.

    Legal: movement.why_not (QUEEN) has nothing against it: no kelp, no body
    or head seen this round, no unknown portal. Ranked, best first:
      1. no enemy head can reach it (safety.enemy_check, QUEEN);
      2. the best safe_check code, scored with the NORMAL policy since every
         option is a gamble here: ROOM, then UNKNOWN_NO_PATH, then NO_WAY_BACK;
      3. the most tiles that room search reached.
    Ties: N, E, S, W order. Without body tiles, the first legal step.
    """
    if head < 0:
        return -1
    legal = [d for d in range(4) if not movement.why_not(m, head, d, now, pol=POL)]
    if not legal or not tiles:
        return legal[0] if legal else -1
    nbr, pearl = m.nbr, m.pearl
    best, best_key = -1, None
    for d in legal:
        nxt = nbr[head * 4 + d]
        code, count = safety._safety(m, tiles, [nxt], now, eat=bool(pearl[nxt]), pol=policy.NORMAL)
        key = (safety.enemy_check(m, nxt, now, tiles, pol=POL), _CODE_RANK[code], -count)
        if best_key is None or key < best_key:
            best, best_key = d, key
    return best
