"""Last check before a step is sent: is this one-step move safe?

Planners (pathfinding / pearls / explorer / fallback) should never pick an
unsafe move. This is a safety net: step() checks the move and, if it's bad,
logs it (under DEBUG) and sends the first safe direction instead, so a planner
bug costs a detour rather than the dragon. Seeing a "MOVE bad" line in a
replay means earlier logic let something through that it shouldn't have.

A move from head in direction d (N=0 E=1 S=2 W=3) is bad if:
  - it crosses kelp (the engine kills us: hit wall);
  - it lands on our own body, tail included (the engine checks collisions
    before the tail moves; this also covers reversing into the neck);
  - it lands on another dragon seen this round;
  - (normal dragons) it lands on the ring next to our queen's head this
    round (m.reserved, filled by intel.board; spec
    docs/specs/2026-10-02-queen-survival.md §3: "never go adjacent to queens
    head"). Never, not even when trapped (user, 2026-10-02: "an normal bot
    shd rather die then go to our queen adjacent tile"; §3 amendment).
Portals whose exit we haven't seen are allowed for normal dragons: they
aren't fatal on their own, we just don't know where we'll land. The queen
never crosses any portal, linked or not (pol.cross_portals False; user,
2026-10-02: "queen should never go through a portal. known exit or unkown";
spec docs/specs/2026-10-02-queen-bubble.md §2). Edges we haven't seen are
assumed open, like everywhere else.

sprint_steps / sprint walk several steps of a planned path in one turn, using
only the free steps (unswbc 1.2.3: the first ceil(L/4) are free), with the
same checks per step plus enemy / friendly / room / pacing checks on where
the turn ends. Spec: docs/specs/2026-10-01-free-step-sprint.md; the friendly
check: docs/specs/2026-10-02-friendly-check.md §5.
"""
import actions
import config
import hyperparameters
import pathfinding
import policy
import portalprobe
import safety
from helper import Constants, Direction
from pathfinding import can_enter

DIRS = [Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST]
DIR_INT = {d: i for i, d in enumerate(DIRS)}


def why_not(m, head: int, d: int, now: int, *, pol) -> str:
    """Why stepping from head in direction d is unsafe, or "" if it's fine.

    "portal" first if d is in portalprobe.probe.wall_dirs (the probe says a
    dragon's head or body is on that portal's exit; spec
    2026-10-03-portal-probe §5.1); else "kelp", then "portal", then "self", then "dragon", then "queen". A portal edge
    (m.edge == 3) is "portal" for the queen (pol.cross_portals False)
    whether its exit is linked or unknown; for NORMAL an unknown exit is ""
    (pol.cross_unknown_portals) and a linked one is checked like any step,
    on the tile it leads to. Standing next to a portal is fine; only the
    crossing is refused. "dragon" is pathfinding.can_enter's rule at step 1
    (a dragon seen this round); "queen" is a tile in m.reserved, the ring
    next to our queen's head (can_enter refuses it too; spec
    docs/specs/2026-10-02-queen-survival.md §3; no exception, not even when
    trapped: the §3 amendment).

    Edge cases: m.reserved is empty in the queen's own process, so she never
    gets "queen". A ring tile holding a dragon is "dragon".
    """
    walls = portalprobe.probe.wall_dirs
    if walls and d in walls:
        return "portal"                     # the portal probe says: a dragon's head or body is on the exit (spec 2026-10-03-portal-probe §5.1)
    slot = head * 4 + d
    nxt = m.nbr[slot]
    if nxt == -1:
        return "kelp"
    if not pol.cross_portals and m.edge[slot] == 3:
        return "portal"
    if nxt == -2:
        return "" if pol.cross_unknown_portals else "portal"
    if m.is_self(nxt):
        return "self"
    if m.occ[nxt] and now - m.last_seen[nxt] <= 0:     # can_enter's dragon rule (max_age 0)
        return "dragon"
    if nxt in m.reserved:
        return "queen"
    return ""


def can_move(m, head: int, d: int, now: int, *, pol) -> bool:
    """True if one step from head in direction d is safe this turn."""
    return not why_not(m, head, d, now, pol=pol)


def first_safe(m, head: int, d: int, now: int, *, pol) -> int:
    """d if it's safe, else the first safe of: turn right, turn left, reverse. -1 if none is.

    Use this, not step(), to choose a default direction: it never logs.
    """
    for alt in (d, (d + 1) & 3, (d + 3) & 3, (d + 2) & 3):
        if can_move(m, head, alt, now, pol=pol):
            return alt
    return -1


def last_resort(m, head: int, now: int, *, pol) -> int:
    """With no safe step left: the direction into an enemy head next to us seen
    this round (both die, a trade), else -1, meaning send no action and die alone.
    The queen never trades (pol.may_trade False): always -1.

    Order when doomed: enemy head > no action > a teammate's head, which is
    never chosen (it kills two of ours). Checks the 4 edges as m.nbr has them
    (a linked portal counts, kelp and unlinked portals don't).
    """
    if head < 0 or not pol.may_trade:
        return -1
    nbr, occ = m.nbr, m.occ
    for d in range(4):
        nxt = nbr[head * 4 + d]
        if nxt >= 0 and occ[nxt] & 4 and m.is_enemy(nxt, now, 0):   # bit 2: is_head
            return d
    return -1


def portal_step(m, head: int, now: int) -> int:
    """The queen's last-resort portal crossing: a direction across a portal edge from head, or -1.

    Spec docs/specs/2026-10-02-queen-survival.md §2 (user: "avoid going into
    portal at all costs but if u have no remaining option than u shd go into
    portal"). A step across a portal edge (m.edge == 3) qualifies if:
      - its exit is linked (m.nbr >= 0) and the landing tile can be entered
        (pathfinding.can_enter at step 1: not our body, no dragon seen this
        round; a linked exit is never kelp), or
      - its exit is unknown (m.nbr == -2): nothing to check.
    Linked exits first, then unknown ones, each in N, E, S, W order.

    Cost: 4 edge lookups, at most 4 can_enter calls.

    Edge cases: head unknown (< 0) -> -1. A linked portal whose exit tile
    holds a dragon (or our body) is skipped. A portal edge whose nbr is -1
    (can't happen: Map writes kelp only for kelp edges) is skipped.
    """
    if head < 0:
        return -1
    nbr, edge = m.nbr, m.edge
    base = head * 4
    unknown = -1
    for d in range(4):
        if edge[base + d] != 3:
            continue
        n = nbr[base + d]
        if n >= 0:
            if can_enter(m, n, 1, now):
                return d
        elif n == -2 and unknown < 0:
            unknown = d
    return unknown


def trapped(ct, m, head: int, now: int, *, pol) -> str:
    """With no legal step: split, else a portal (queen) or a trade (normal), else die.
    Returns "split", "portal", "trapped" or "none".

    User, 2026-10-02: "split is the last thing it tries before dying". Spec
    docs/specs/2026-10-02-distress.md §1. In order:
      1. split, if legal (ct.can_split): a normal dragon splits off all but 2
         (ct.get_length() - 2), the queen hyperparameters.QUEEN_FALLBACK_SPLIT
         (pol is policy.QUEEN) -> "split". The queen also calls distress on
         the friendly dragons touching her head (intel.board.call_distress;
         spec §2): her DISTRESS word goes out instead of QUEEN_POS this turn;
      2. the queen only: a step across a portal (portal_step: linked exits
         whose landing tile is free first, then unknown exits; user: "below
         splitting" ... "take any valid move if u can"; spec
         docs/specs/2026-10-02-queen-survival.md §2) -> "portal", DEBUG log
         "QUEEN portal <round> <d>";
      3. trade (pol.may_trade: normal dragons only): last_resort, a move into
         an adjacent enemy head seen this round -> "trapped". It trades even
         when that head stands on a ring tile next to our queen's head;
      4. send nothing (the engine kills us) -> "none".
    Never moves into a friendly dragon (last_resort only picks enemy heads,
    portal_step only free tiles). A normal dragon never steps onto the ring
    next to our queen's head, not even here (user, 2026-10-02: "an normal
    bot shd rather die then go to our queen adjacent tile"; spec
    docs/specs/2026-10-02-queen-survival.md §3 amendment): boxed in by the
    ring with no split and no enemy head next to it, it sends nothing.

    Edge cases: head unknown (< 0): the split needs no head, so step 1 still
    splits if legal; portal_step and last_resort answer -1 for it. The queen below QUEEN_FALLBACK_SPLIT + 2 can't split and never
    trades: a portal step if there is one, else "none". Normal dragons never
    get step 2 (they cross portals as ordinary steps already).
    """
    return _trapped(ct, m, head, now, pol)[0]


def _trapped(ct, m, head: int, now: int, pol):
    """trapped(), plus the direction moved (-1 unless it moved), for step()."""
    queen = pol is policy.QUEEN
    k = hyperparameters.QUEEN_FALLBACK_SPLIT if queen else ct.get_length() - 2
    if ct.can_split(k):
        actions.split(ct, k)
        if queen:
            import intel                      # at call time: intel -> merge -> movement at import time
            intel.board.call_distress(ct, m, head, now)
        return "split", -1
    if queen:
        d = portal_step(m, head, now)
        if d >= 0:
            if config.DEBUG:
                ct.output_log("QUEEN portal", now, d)
            actions.move(ct, DIRS[d])
            return "portal", d
    d = last_resort(m, head, now, pol=pol)
    if d >= 0:
        actions.move(ct, DIRS[d])
        return "trapped", d
    return "none", -1


def step(ct, m, head: int, d: int, now: int, *, pol) -> int:
    """Send one step in direction d, or a safe replacement if d is unsafe.

    Replacements come from first_safe(). If none is safe, trapped(): split
    if legal, else (the queen) across a portal, else (a normal dragon) into
    an adjacent enemy head, else nothing is sent (we die alone rather than risk taking a
    teammate with us).
    Returns the direction actually moved, or -1 if no move was sent (a
    split, or nothing).

    Edge case: a planner asking for a bad direction while we are boxed in
    now makes us split rather than die (DEBUG log "MOVE trapped <round> <what>").
    """
    reason = why_not(m, head, d, now, pol=pol)
    if reason:
        if config.DEBUG:
            ct.output_log("MOVE bad", now, "dir", d, reason, pol.name)
        alt = first_safe(m, head, d, now, pol=pol)
        if alt < 0:
            what, alt = _trapped(ct, m, head, now, pol)
            if config.DEBUG:
                ct.output_log("MOVE trapped", now, what, alt)
            return alt
        d = alt
    actions.move(ct, DIRS[d])
    return d


def sprint_steps(m, body_tiles, head: int, dirs, now: int, targets=(), room_check: bool = False, *, pol,
                 ignore_heads=(), friendly: bool = True) -> list:
    """The prefix of dirs to send this turn: the longest that passes every check, [] if none.

    At most pathfinding.free_steps(len(body_tiles)) steps, so a sprint never
    costs length. Per step, in order, with our body simulated as the engine
    moves it (the head is added; the tail moves on unless m.pearl had a pearl
    on the new tile):
      - kelp (nbr == -1): stop before it;
      - any portal edge (m.edge == 3, linked or not) without
        pol.cross_portals (the queen): stop before it (as the first step: []);
      - a portal whose exit we haven't seen (nbr == -2): as the first step it
        is the whole sprint ([d], no further checks: where we land is
        unknown, as can_move allows it), except for the queen
        (pol.cross_unknown_portals False): []; later, stop before it;
      - an unseen edge (m.edge == 0) from step 2 on: stop before it (a
        sprint can't back out of kelp we couldn't see);
      - a tile not seen this round (m.last_seen != now): stop before it.
        Outside the 7x7 view we don't know where dragons and pearls are now,
        and sprints that ran out of view hit dragons they couldn't see. So a
        sprint stays inside this turn's view;
      - our own simulated body, tail included: stop before it;
      - another dragon seen this round (occ, last_seen == now), heads
        included: stop before it, so a sprint never trades;
      - a tile in m.reserved (the ring next to our queen's head this round;
        spec docs/specs/2026-10-02-queen-survival.md §3): stop before it (as
        the first step: []);
      - a tile farther than pol.sprint_radius (wrapped Chebyshev: dx and dy
        both counted round the board) from head, the tile the turn started
        on: stop before it. NORMAL's radius is VISION_RADIUS, which the
        seen-this-round rule already enforces in play, so a radius of
        VISION_RADIUS or more isn't tested at all (no CPU for normal
        dragons, and boards seen everywhere, as in tests, keep their long
        normal sprints). Only the queen notices: her QUEEN_SPRINT_RADIUS 1 keeps her inside the 3x3 round her start
        head (user, 2026-10-02: "the queen is not allowed to move outside the
        3*3 bubble around her head, for pearl or exploring"; spec
        docs/specs/2026-10-02-queen-bubble.md §1). A straight path gives her
        1 step a turn, a path that turns inside the 3x3 up to 2. Defense
        (defense.end_tiles) doesn't come through here, so it isn't bound.
    Then, for each candidate length k, longest first (at most
    SPRINT_MAX_CHECKS of them, plus k = 1 as a last try), the end of the turn:
      - pacing: the last tile is not in targets with no pearl on it now
        (standing there at the next round start would block its spawn);
      - safety.enemy_check on the last tile, with the simulated body from
        before the last step (enemy_check adds that step itself);
      - friendly: safety.friendly_check on the last tile, the same way: a
        sprint whose end takes an ally head's last free neighbour is cut
        shorter ("before" is the turn start, so an ally closed in by an
        earlier step counts too; the tiles in between don't matter: the
        ally moves only after our whole move). The chase passes False (it is
        part of the attack, which ignores the flag), as does a tagged
        dragon's pocket route; the queen's policy never flags;
      - room_check: safety.safe_check of the simulated final body is not
        NO_WAY_BACK.

    body_tiles: our body, tail first, head last (SelfBody.tiles); -1 tiles
    never collide. dirs: ints N=0 E=1 S=2 W=3.

    Edge cases: head < 0, empty dirs or empty body_tiles -> []. Lengths 2-4
    have 1 free step, so the answer is at most dirs[:1]. No length passing
    (every end flagged, say) -> [], and sprint's one-step net sends dirs[0]
    anyway. A first step out of
    the bubble (possible only through a portal, which the queen never
    crosses) -> []. An unknown-exit first step in portalprobe.probe.wall_dirs -> []. Boards narrower than the
    bubble wrap: every tile is then inside it along that axis.
    """
    if head < 0 or not dirs or not body_tiles:
        return []
    nbr, edge, occ, last_seen, pearl = m.nbr, m.edge, m.occ, m.last_seen, m.pearl
    reserved = m.reserved
    w, h, r = m.w, m.h, pol.sprint_radius
    bubble = r < Constants.VISION_RADIUS
    no_portals = not pol.cross_portals
    hy, hx = divmod(head, w)
    cap = min(len(dirs), pathfinding.free_steps(len(body_tiles)))
    body = list(body_tiles)
    bodies = []                                  # bodies[i]: our body after step i + 1
    cur = head
    for i in range(cap):
        d = dirs[i]
        slot = cur * 4 + d
        nxt = nbr[slot]
        if no_portals and edge[slot] == 3:
            break                                # the queen never crosses a portal, linked or not
        if nxt == -2 and i == 0:
            # unknown landing: a 1-step sprint, nothing to check after it; never for the queen
            return [d] if pol.cross_unknown_portals and d not in portalprobe.probe.wall_dirs else []
        if (nxt < 0 or (i and edge[slot] == 0) or last_seen[nxt] != now or nxt in body
                or occ[nxt] or nxt in reserved):  # in view, so occ is this round's; the queen's ring
            break
        if bubble:                               # wrapped Chebyshev <= r from the start head
            ny, nx = divmod(nxt, w)
            dx, dy = (nx - hx) % w, (ny - hy) % h
            if (dx > r and w - dx > r) or (dy > r and h - dy > r):
                break
        body = body + [nxt]
        if not pearl[nxt]:
            del body[0]
        bodies.append(body)
        cur = nxt
    return _shorter(m, body_tiles, bodies, len(bodies), dirs, now, targets, room_check, pol, ignore_heads,
                    friendly)


def _shorter(m, body_tiles, bodies, top: int, dirs, now: int, targets, room_check, pol, ignore_heads=(),
             friendly: bool = True) -> list:
    """dirs[:k] for the longest k <= top whose end passes _end_ok (SPRINT_MAX_CHECKS tries, then k = 1), or []."""
    if top < 1:
        return []
    ks = list(range(top, max(top - hyperparameters.SPRINT_MAX_CHECKS, 0), -1))
    if ks[-1] != 1:
        ks.append(1)
    for k in ks:
        if _end_ok(m, body_tiles, bodies, k, now, targets, room_check, pol, ignore_heads, friendly):
            return dirs[:k]
    return []


def _end_ok(m, body_tiles, bodies, k: int, now: int, targets, room_check, pol, ignore_heads=(),
            friendly: bool = True) -> bool:
    """Whether a sprint of k steps (bodies[k - 1] after it) may end the turn there.

    In order: pacing, safety.enemy_check, then (if friendly)
    safety.friendly_check, then (if room_check) safe_check; each enemy /
    friendly check gets the body from before the last step (bodies[k - 2],
    or body_tiles for k = 1).
    """
    final = bodies[k - 1]
    end = final[-1]
    if end in targets and not m.pearl[end]:
        return False                             # pace: don't stand on a pearl tile before it spawns
    before = bodies[k - 2] if k >= 2 else body_tiles
    if safety.enemy_check(m, end, now, before, pol=pol, ignore_heads=ignore_heads):
        return False
    if friendly and safety.friendly_check(m, end, now, before, pol=pol):
        return False                             # the end boxes in an ally
    if room_check and safety.safe_check(m, final, [], now, eat=False, pol=pol) == safety.NO_WAY_BACK:
        return False
    return True


def sprint(ct, m, body_tiles, head: int, dirs, now: int, targets=(), room_check: bool = False, *, pol,
           ignore_heads=(), friendly: bool = True) -> list:
    """Send this turn's part of a planned path; returns the directions sent ([] if nothing was).

    sprint_steps picks the prefix. Two or more steps go out as one sprint
    (actions.moves, so SelfBody.predict replays it). One step, or none
    passing (the board changed since the planner ran), goes through step()
    with dirs[0], which keeps the one-step safety net and its replacement.
    friendly: passed to sprint_steps (False: the end may box in an ally).
    Sets portalprobe.probe.next_dir: the first planned direction not sent this
    turn (-1 if none, or if step() replaced the direction); it is the probe's
    intent bit.
    """
    k = sprint_steps(m, body_tiles, head, dirs, now, targets, room_check, pol=pol, ignore_heads=ignore_heads,
                     friendly=friendly)
    if len(k) >= 2:
        if config.DEBUG:
            ct.output_log("SPRINT", now, k)
        actions.moves(ct, [DIRS[d] for d in k])
        portalprobe.probe.next_dir = dirs[len(k)] if len(k) < len(dirs) else -1
        return k
    if not dirs:
        return []
    sent = step(ct, m, head, k[0] if k else dirs[0], now, pol=pol)
    portalprobe.probe.next_dir = dirs[1] if sent == dirs[0] and len(dirs) >= 2 else -1
    return [] if sent < 0 else [sent]
