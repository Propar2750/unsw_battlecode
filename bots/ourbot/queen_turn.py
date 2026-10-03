"""The queen's turn: defense, then a split, then pearls, then exploring, then the queen's fallback.

Only the queen's process imports this (main.py: our dragon with id 0 or 1).
Everything here runs with policy.QUEEN, so every check is the strict one:
75 tiles of room, no unknown way out, every enemy head that can reach feared,
no portals at all (linked or unknown: never stepped across, planned through
or counted as room; pol.cross_portals, spec
docs/specs/2026-10-02-queen-bubble.md §2), no trades, and no turn ending on a
portal-side tile unless nothing else passes (pol.avoid_portal_tiles: her
enemy check flags it; spec docs/specs/2026-10-02-queen-survival.md §1). Spec docs/specs/2026-10-02-queen.md §3;
strategy docs/strategy/queen.md. Every sprint of hers through
movement.sprint_steps (routes, pearls, explore, patrol) stays inside the 3x3
bubble round the tile her head started the turn on (pol.sprint_radius,
QUEEN_SPRINT_RADIUS; spec docs/specs/2026-10-02-queen-bubble.md §1): she
plans towards targets anywhere and walks there a bubble at a time. Defense
is not bound by it ("for defense she can").

Order (the first step that sends an action wins):
  0. the process's first turn (round 0, or after a CPU restart): first_turn,
     cheap, no searches;
  1. defense.defend: an enemy in view could reach a tile she might end on:
     hide on the best end tile (trap class, safety, distance; defense.py);
  1b. split, only before round QUEEN_SPLIT_UNTIL_ROUND (75; spec
     docs/specs/2026-10-03-split-rule-v2.md §2: from round 75 on the step is
     skipped entirely and she keeps all her length), by the normal dragons'
     rules (splitting.decide with QUEEN: rules 1 (length >= 4 before round
     350), E and ct.can_split), only if her head tile is safe to stand on
     after the split (_split_safe: a split turn doesn't move her); the child
     is the rear k segments, a new process playing normal_turn. Spec
     docs/specs/2026-10-02-queen-split.md (user: "the queen should also be
     using the same splitting rule as normal turn so that we populate the
     map with enough bots"). Logs "QUEEN split <round> <k> <length>" under
     DEBUG, so it can be told from her trapped split (4.3), which the
     round-75 cutoff does not touch;
  2. pearls: routes.plan with room routes only (can_split_later False, so
     never a pocket), else find_nearest_pearl, else find_remembered_pearl;
     sent with movement.sprint (free steps, paced onto the pearl tiles);
  3. explore: explorer.explore_dir, sent with movement.sprint(room_check=True);
  3b. patrol: with no pearl target and nothing left to explore, head for the
     known pearl tile she'd eat at soonest within PATROL_RADIUS (patrol.target),
     paced and with her enemy and room checks (movement.sprint_steps); spec
     docs/specs/2026-10-02-queen-patrol.md, revamped 2026-10-02-queen-cpu.md §2;
  3c. idle: no patrol target, or no step of it passing: one step that passes
     her enemy check and her room check, never a self-trapping one (_idle);
  4. fallback, moving before splitting (user, 2026-10-02):
     4.1 fallback.fallback_dir's step (QUEEN): the general fallback moves even
         when her room check fails;
     4.2 every legal step in an enemy's reach (fallback_dir answers SPLIT;
         defense normally handles this first): run, with the least risky
         legal move (_least_risky);
     4.3 no legal step: movement.trapped: split off the last
         QUEEN_FALLBACK_SPLIT segments, if legal;
     4.4 can't split: movement.trapped steps across a portal (linked exit
         with a free landing tile first, then an unknown exit; user: "avoid
         going into portal at all costs but if u have no remaining option
         than u shd go into portal"; spec
         docs/specs/2026-10-02-queen-survival.md §2) -> "portal";
     4.5 nothing: the queen dies alone, never trading (movement.trapped
         never trades for her).
  4.2 and 4.3 log "QUEEN fallback <round> risky|split <dir> <length>" under
  DEBUG, so a lab script can count how often the queen is this cornered;
  4.4 logs "QUEEN portal <round> <dir>" (movement.trapped).

Lazy imports (spec docs/specs/2026-10-02-first-turn-cpu.md §4): defense,
explorer, fallback, patrol, pearls, routes and splitting are imported by
_load_rest on the process's second turn, since step 0 never uses them; a
fresh process's first turn doesn't pay for them.
"""
import actions
import config
import gc
import hyperparameters
import movement
import policy
import safety

POL = policy.QUEEN
_first = True      # this process hasn't played a turn yet
_rest = False      # _load_rest has run
_CODE_RANK = {safety.ROOM: 0, safety.UNKNOWN_NO_PATH: 1, safety.NO_WAY_BACK: 2}


def _load_rest() -> None:
    """Import the modules only full planning uses, as this module's globals. Once:
    later calls return at once. execute_turn calls it on every turn but the first."""
    global _rest, defense, explorer, fallback, patrol, pearls, routes, splitting
    if _rest:
        return
    _rest = True
    gc.disable()                                   # no GC pass while importing (spec cpu-cuts §G2)
    import defense
    import explorer
    import fallback
    import patrol
    import pearls
    import routes
    import splitting
    gc.freeze()                                    # the modules live all game: never scanned again
    gc.enable()


def execute_turn(ct, m, body, now: int) -> str:
    """Play the queen's turn. Returns what it did, for logs and tests:
    "defense", "route", "pearl", "explore", "patrol", "idle", "fallback", "split",
    "risky", "portal" or "none" (first turn: "first", "split", "portal" or "none").

    "split" is either step 1b (her strategic split, rounds < QUEEN_SPLIT_UNTIL_ROUND
    only; DEBUG log "QUEEN split") or 4.3 (her trapped split, any round; DEBUG
    log "QUEEN fallback ... split").

    Edge cases: head unknown (-1) or no body tiles: steps 1b, 2-3 and 4.1
    are skipped (they need a head and a body), and so is 4.2; 4.3 still
    splits if legal (movement.trapped needs no head), else "none" (4.4 needs
    her head). Her first
    turn (first_turn) and a turn defense acted on never reach step 1b.
    Round >= QUEEN_SPLIT_UNTIL_ROUND: step 1b is skipped (splitting.decide
    isn't even called) and the turn goes on at step 2; a trapped queen still
    splits in 4.3. Step 1b wins over everything after it: when she is also
    trapped before round 75, she splits by the rules (no distress call this
    turn; that comes only from movement.trapped in 4.3).
    """
    global _first
    fresh = _first
    _first = False
    if not fresh:
        _load_rest()                               # every turn but the first: planning modules
    pos = ct.get_position()
    head = m.idx(pos.x, pos.y)
    tiles = body.tiles
    heading = movement.DIR_INT[ct.get_dir()]
    if fresh:
        return first_turn(ct, m, tiles, head, now, heading)
    if defense.defend(ct, m, body, now):
        return "defense"
    if head >= 0 and tiles:
        if now < hyperparameters.QUEEN_SPLIT_UNTIL_ROUND:
            k = splitting.decide(ct, m, body, now, pol=POL)
            if k and _split_safe(m, tiles, head, k, now):
                if config.DEBUG:
                    ct.output_log("QUEEN split", now, k, ct.get_length())
                actions.split(ct, k)
                return "split"
        if hyperparameters.ROUTES:
            r = routes.plan(m, head, now, tiles, False, False, pol=POL)
            if r is not None and movement.sprint(ct, m, tiles, head, r.path, now,
                                                 targets=set(r.targets), pol=POL):
                return "route"
        # routes.no_pearl: no candidate in the plan just run, so find_nearest_pearl would find
        # none either: skip it (spec docs/specs/2026-10-03-cpu-cuts.md §D2)
        t = ((None if hyperparameters.ROUTES and routes.no_pearl
              else pearls.find_nearest_pearl(m, head, now, tiles, pol=POL))
             or pearls.find_remembered_pearl(m, head, now, tiles, pol=POL))
        if t and movement.sprint(ct, m, tiles, head, t[2], now, targets={t[0]}, pol=POL):
            return "pearl"
        if hyperparameters.EXPLORE:
            p = explorer.explore_dir(m, tiles, head, now, heading, pol=POL)
            if p and movement.sprint(ct, m, tiles, head, p, now, room_check=True, pol=POL):
                return "explore"
        if _patrol(ct, m, tiles, head, now):
            return "patrol"
        if _idle(ct, m, tiles, head, now, heading):
            return "idle"
    return _fallback(ct, m, tiles, head, now, heading)


def _split_safe(m, tiles, head: int, k: int, now: int) -> bool:
    """Step 1b's guard: True if her head tile is safe to stand on once the rear k segments leave.

    A split turn means she doesn't move, so her body after it is tiles[k:]
    (tail first, head last; the k rear segments become the child).
    safety.enemy_check simulates our head stepping onto idx: final_body
    appends idx to the body it is given and, without eating, drops its first
    tile. So it gets idx = head and the body [-1] + tiles[k:-1]: the
    simulated body is [-1] + tiles[k:-1] + [head] less its first tile, which
    is exactly tiles[k:-1] + [head], her real body after the split. If
    m.pearl[head] were set (eat), final_body keeps the -1 too, and
    enemy_check leaves -1 placeholders out: the same tiles. (Passing just
    tiles[k:-1] would be one tile short.) Safe = not flagged by her strict
    check (QUEEN: every enemy head in view that can reach the tile, unsure
    lengths + QUEEN_UNSURE_EXTRA, unknown ones assumed fast), sonar-reported
    enemies included (reported_danger), and not portal-side (portal_side:
    she stays on that tile for the turn, so the queen-survival spec §1 rule
    applies; she moves off it first and splits on a later turn).

    Edge cases: head < 0 or no body tiles -> False (no split). -1
    placeholders in tiles[k:-1] are left out the same way. k >= len(tiles) - 1:
    the body is just [head] (splitting.decide never asks for that: the
    parent keeps at least 2). The child's tiles block an enemy's path only as
    occupied tiles seen this round (m.occ), as in every enemy_check. The
    reported part can't fire in a real game: intel.board.reported keeps only
    heads outside her 7x7 view, and a head that could see her head tile is
    inside it (Chebyshev radius 3 both ways); only in-view enemies (and a portal side) stop the split.
    """
    if head < 0 or not tiles:
        return False
    return not safety.enemy_check(m, head, now, [-1] + tiles[k:-1], pol=POL)


def _patrol(ct, m, tiles, head: int, now: int) -> bool:
    """Step 3b: move towards patrol.target if a prefix of its path passes her checks."""
    pt = patrol.target(m, tiles, head, now, ct.get_length(), pol=POL)
    if pt is None:
        return False
    t, path = pt
    k = movement.sprint_steps(m, tiles, head, path, now, targets={t}, room_check=True, pol=POL)
    if not k:
        return False
    if config.DEBUG:
        ct.output_log("PATROL", now, t, f"eat={max(now, m.next_spawn[t])}", f"d={len(path)}")
    if len(k) == 1:
        movement.step(ct, m, head, k[0], now, pol=POL)
    else:
        actions.moves(ct, [movement.DIRS[d] for d in k])
    return True


def _idle(ct, m, tiles, head: int, now: int, heading: int) -> bool:
    """Step 3c: "just chill out" (user, 2026-10-02). One safe step, or False for the fallback.

    The first of heading, turn right, turn left that is legal for her
    (movement.can_move, QUEEN), not flagged by her enemy check, and whose
    room check is ROOM (never a self-trapping step). A known pearl tile with
    no pearl on it now is taken only if no other step passes (standing there
    would block its spawn). Spec docs/specs/2026-10-02-queen-cpu.md §2b.

    Cost: at most 3 enemy checks and 3 room checks, cached for the turn.
    Edge cases: reverse is never tried (her neck is there). Nothing passes:
    False, and the queen's fallback decides.
    """
    nbr, pearl, pearl_tiles = m.nbr, m.pearl, m.pearl_tiles
    spare = -1
    for d in (heading, (heading + 1) & 3, (heading + 3) & 3):
        if not movement.can_move(m, head, d, now, pol=POL):
            continue
        n = nbr[head * 4 + d]
        if safety.enemy_check(m, n, now, tiles, pol=POL):
            continue
        if safety.safe_check(m, tiles, [n], now, eat=bool(pearl[n]), pol=POL) != safety.ROOM:
            continue
        if n in pearl_tiles and not pearl[n]:
            if spare < 0:
                spare = d
            continue
        spare = d
        break
    if spare < 0:
        return False
    if config.DEBUG:
        ct.output_log("IDLE", now, spare)
    movement.step(ct, m, head, spare, now, pol=POL)
    return True


def first_turn(ct, m, tiles, head: int, now: int, heading: int) -> str:
    """The queen process's first turn: cheap, since imports and setup already cost ~66M of 100M.

    Full planning on top ran out of CPU in round 0 on the judge's sandbox
    (cpucheck, 2026-10-02). No searches: of the legal steps (heading, right,
    left, back; movement.can_move under QUEEN), the first no enemy head can
    reach (safety.enemy_check, QUEEN), one onto a pearl if any; every legal
    step in reach: the first legal one (she runs); no legal step:
    movement.trapped (split off QUEEN_FALLBACK_SPLIT if legal, else a step
    across a portal -> "portal", else nothing).
    Full planning from turn 2.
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
    return movement.trapped(ct, m, head, now, pol=POL)


def _fallback(ct, m, tiles, head: int, now: int, heading: int) -> str:
    """Steps 4.1-4.5 of the module docstring: move before splitting (user, 2026-10-02)."""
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
    what = movement.trapped(ct, m, head, now, pol=POL)     # 4.3-4.5: split if legal, else a portal, else nothing
    if what == "split" and config.DEBUG:
        ct.output_log("QUEEN fallback", now, "split", hyperparameters.QUEEN_FALLBACK_SPLIT, ct.get_length())
    return what


def _least_risky(m, tiles, head: int, now: int) -> int:
    """The legal step most likely to keep the queen alive this round, or -1.

    Legal: movement.why_not (QUEEN) has nothing against it: no kelp, no body
    or head seen this round, no portal (linked or not). Ranked, best first:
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
