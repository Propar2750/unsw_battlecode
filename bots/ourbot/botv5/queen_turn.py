"""The queen's turn: defense, then pearls, then exploring, then the queen's fallback.

Only the queen's process imports this (main.py: our dragon with id 0 or 1).
Everything here runs with policy.QUEEN, so every check is the strict one:
75 tiles of room, no unknown way out, every enemy head that can reach feared,
no unknown portals, no trades. Spec docs/specs/2026-10-02-queen.md §3;
strategy docs/strategy/queen.md.

Order (the first step that sends an action wins):
  0. the process's first turn (round 0, or after a CPU restart): first_turn,
     cheap, no searches;
  1. defense.defend (skeleton for now: never acts);
  2. pearls: routes.plan with room routes only (can_split_later False, so
     never a pocket), else find_nearest_pearl, else find_remembered_pearl;
     sent with movement.sprint (free steps, paced onto the pearl tiles);
  3. explore: explorer.explore_dir, sent with movement.sprint(room_check=True);
  3b. patrol: with no pearl target and nothing left to explore, head for the
     known pearl tile she'd eat at soonest in her own area, else the tile she
     saw longest ago (patrol.target), paced and with her enemy and room checks
     (movement.sprint_steps); spec docs/specs/2026-10-02-queen-patrol.md;
  4. fallback, moving before splitting (user, 2026-10-02):
     4.1 fallback.fallback_dir's step (QUEEN): the general fallback moves even
         when her room check fails;
     4.2 every legal step in an enemy's reach (fallback_dir answers SPLIT;
         defense normally handles this first): run, with the least risky
         legal move (_least_risky);
     4.3 no legal step: split off the last QUEEN_FALLBACK_SPLIT segments, if legal;
     4.4 nothing: the queen dies alone, never trading.
  4.2 and 4.3 log "QUEEN fallback <round> risky|split <dir> <length>" under
  DEBUG, so a lab script can count how often the queen is this cornered.
"""
import actions
import config
import defense
import explorer
import fallback
import hyperparameters
import movement
import patrol
import pearls
import policy
import routes
import safety

POL = policy.QUEEN
_first = True      # this process hasn't played a turn yet
_CODE_RANK = {safety.ROOM: 0, safety.UNKNOWN_NO_PATH: 1, safety.NO_WAY_BACK: 2}


def execute_turn(ct, m, body, now: int) -> str:
    """Play the queen's turn. Returns what it did, for logs and tests:
    "defense", "route", "pearl", "explore", "fallback", "split", "risky" or "none".

    Edge cases: head unknown (-1) or no body tiles: steps 2-3 and 4.1 are
    skipped (they need a head and a body); 4.2 still splits if legal; 4.3
    needs a head, else "none".
    """
    global _first
    pos = ct.get_position()
    head = m.idx(pos.x, pos.y)
    tiles = body.tiles
    heading = movement.DIR_INT[ct.get_dir()]
    if _first:
        _first = False
        return first_turn(ct, m, tiles, head, now, heading)
    if defense.defend(ct, m, body, now):
        return "defense"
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
        if _patrol(ct, m, tiles, head, now):
            return "patrol"
    return _fallback(ct, m, tiles, head, now, heading)


def _patrol(ct, m, tiles, head: int, now: int) -> bool:
    """Step 3b: move towards patrol.target if a prefix of its path passes her checks."""
    pt = patrol.target(m, tiles, head, now, ct.get_length())
    if pt is None:
        return False
    t, path = pt
    pace = {t} if t in m.pearl_tiles else ()       # pacing is for pearl tiles only, not the oldest-seen tile
    k = movement.sprint_steps(m, tiles, head, path, now, targets=pace, room_check=True, pol=POL)
    if not k:
        return False
    if config.DEBUG:
        how = f"eat={max(now, m.next_spawn[t])}" if t in m.pearl_tiles else f"oldest={m.last_seen[t]}"
        ct.output_log("PATROL", now, t, how, f"d={len(path)}")
    if len(k) == 1:
        movement.step(ct, m, head, k[0], now, pol=POL)
    else:
        actions.moves(ct, [movement.DIRS[d] for d in k])
    return True


def first_turn(ct, m, tiles, head: int, now: int, heading: int) -> str:
    """The queen process's first turn: cheap, since imports and setup already cost ~66M of 100M.

    Full planning on top ran out of CPU in round 0 on the judge's sandbox
    (cpucheck, 2026-10-02). No searches: of the legal steps (heading, right,
    left, back; movement.can_move under QUEEN), the first no enemy head can
    reach (safety.enemy_check, QUEEN), one onto a pearl if any; every legal
    step in reach: the first legal one (she runs); no legal step: split off
    QUEEN_FALLBACK_SPLIT if legal, else nothing. Full planning from turn 2.
    """
    if head < 0:
        return "none"
    base = head * 4
    order = (heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3)
    legal = [d for d in order if movement.can_move(m, head, d, now, pol=POL)]
    if legal:
        clear = [d for d in legal if not safety.enemy_check(m, m.nbr[base + d], now, tiles, pol=POL)]
        pick = clear or legal
        pearl = m.pearl
        d = next((d for d in pick if m.nbr[base + d] >= 0 and pearl[m.nbr[base + d]]), pick[0])
        movement.step(ct, m, head, d, now, pol=POL)
        return "first"
    k = hyperparameters.QUEEN_FALLBACK_SPLIT
    if ct.can_split(k):
        actions.split(ct, k)
        return "split"
    return "none"


def _fallback(ct, m, tiles, head: int, now: int, heading: int) -> str:
    """Steps 4.1-4.4 of the module docstring: move before splitting (user, 2026-10-02)."""
    d = fallback.fallback_dir(m, tiles, head, now, heading, pol=POL) if head >= 0 and tiles else -1
    if d >= 0:
        movement.step(ct, m, head, d, now, pol=POL)
        return "fallback"
    if d == fallback.SPLIT:
        d = _least_risky(m, tiles, head, now)        # every step in an enemy's reach: run
        if d >= 0:
            if config.DEBUG:
                ct.output_log("QUEEN fallback", now, "risky", d, ct.get_length())
            movement.step(ct, m, head, d, now, pol=POL)
            return "risky"
    k = hyperparameters.QUEEN_FALLBACK_SPLIT
    if ct.can_split(k):
        if config.DEBUG:
            ct.output_log("QUEEN fallback", now, "split", k, ct.get_length())
        actions.split(ct, k)
        return "split"
    return "none"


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
