"""Fallback: picks a direction to step in when there is no pearl target and no exploring step.

fallback_dir prefers a step that doesn't box in an ally (safety.friendly_check)
when that step is ROOM or UNKNOWN_NO_PATH; else it answers as without the
check (spec docs/specs/2026-10-02-friendly-check.md §5).

Nothing here sends an action; callers pass the result to actions.py.
"""
import movement
import safety

SPLIT = -2   # fallback_dir's answer when every step worth taking is in reach of an enemy head: main splits


def _pick(m, body_tiles, head: int, now: int, dirs, *, pol) -> tuple:
    """(direction, code) chosen from the legal dirs (non-empty), as fallback_dir describes.

    code is the chosen step's safe_check code, or -1 if nothing was checked
    (no body_tiles, or every direction a portal step with an unknown exit).
    """
    if not body_tiles:
        return dirs[0], -1
    unknown = -1
    best, best_room = dirs[0], -1
    for d in dirs:
        nxt = m.nbr[head * 4 + d]
        if nxt < 0:
            continue
        code, room = safety._safety(m, body_tiles, [nxt], now, eat=False, pol=pol)
        if code == safety.ROOM:
            return d, code
        if code == safety.UNKNOWN_NO_PATH:
            if unknown < 0:
                unknown = d
        elif room > best_room:
            best, best_room = d, room
    if unknown >= 0:
        return unknown, safety.UNKNOWN_NO_PATH
    return best, (safety.NO_WAY_BACK if best_room >= 0 else -1)


def fallback_dir(m, body_tiles, head: int, now: int, heading: int = 0, avoid_heads: bool = True, *, pol) -> int:
    """A direction to step in when no pearl is worth taking: somewhere we can keep moving.

    Tries the directions movement.can_move accepts, starting from heading and
    then right, left, back, checking one step (no eating) with safe_check.
    Takes the first ROOM; failing that the first UNKNOWN_NO_PATH (the fog may
    open up); failing that (all NO_WAY_BACK) the one whose search reached the
    most tiles, so a trapped snake still heads for the roomiest side.
    Returns -1 only if no direction is legal (main then splits, or if it can't,
    movement.last_resort: an adjacent enemy head, else no action; never a teammate's head).

    avoid_heads: legal steps onto a tile in reach of an enemy head
    (safety.enemy_check: one that sees us as longer than itself and can
    sprint onto the tile this turn) are left out, and
    the rest are chosen from as above, but only a ROOM or UNKNOWN_NO_PATH step
    is returned. If none qualifies, returns SPLIT: main splits instead, since
    a split beats both a head in reach of an enemy head and a certain trap. With
    no step in reach of an enemy head, or avoid_heads False, the answer is the
    same as without the flag.

    Allies, survival first (pol.avoid_boxing_allies, NORMAL only; spec
    docs/specs/2026-10-02-friendly-check.md §5): if safety.friendly_check
    flags some legal steps but not all (the step takes an ally head's last
    free neighbour), the rule above runs first on the unflagged ones alone,
    and its answer is taken only if it is a step whose safe_check code is
    ROOM or UNKNOWN_NO_PATH. Otherwise (no unflagged step, the unflagged
    ones all NO_WAY_BACK or unchecked, or SPLIT) the rule above runs on all
    legal steps, exactly as without the check. So the flag never pushes us
    into a worse step class than ROOM / UNKNOWN_NO_PATH, nor into a split.

    Edge cases: a step through a portal with an unknown exit can't be
    simulated, so it's only taken if nothing else was checked. With
    avoid_heads and some step in reach of an enemy head, it counts like
    UNKNOWN_NO_PATH instead (never in reach of an enemy head, not a certain
    trap): it beats a split when the other clear steps are all NO_WAY_BACK
    or there are none. No body_tiles: the first legal direction (with
    avoid_heads, the first one not in reach of an enemy head, else SPLIT).
    The friendly pass never takes such an unchecked answer (unknown-exit
    portal, no body_tiles): the all-steps rule decides those. The queen
    (pol.avoid_boxing_allies False) never runs the friendly pass.
    """
    if head < 0:
        return -1
    dirs = [d for d in (heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3)
            if movement.can_move(m, head, d, now, pol=pol)]
    if not dirs:
        return -1
    if pol.avoid_boxing_allies:
        base = head * 4
        unboxed = [d for d in dirs if not safety.portal_check(d) and not safety.friendly_check(m, m.nbr[base + d], now, body_tiles, pol=pol)]
        if unboxed and len(unboxed) < len(dirs):
            d, code = _decide(m, body_tiles, head, now, unboxed, avoid_heads, pol)
            if code == safety.ROOM or code == safety.UNKNOWN_NO_PATH:
                return d
    return _decide(m, body_tiles, head, now, dirs, avoid_heads, pol)[0]


def _decide(m, body_tiles, head: int, now: int, dirs, avoid_heads: bool, pol) -> tuple:
    """(answer, code): fallback_dir's rule (avoid_heads included) on the legal dirs (non-empty).

    answer: a direction or SPLIT. code: the chosen step's safe_check code,
    or -1 if it wasn't checked (SPLIT, a portal step with an unknown exit,
    no body_tiles). fallback_dir uses the code only for its friendly pass.
    """
    if avoid_heads:
        base = head * 4
        clear = [d for d in dirs if not safety.enemy_check(m, m.nbr[base + d], now, body_tiles, pol=pol)]
        if len(clear) < len(dirs):
            if not clear:
                return SPLIT, -1
            d, code = _pick(m, body_tiles, head, now, clear, pol=pol)
            if code != safety.NO_WAY_BACK:
                return d, code
            # a portal step with an unknown exit isn't a certain trap: take it over a split
            return next((c for c in clear if m.nbr[base + c] < 0), SPLIT), -1
    return _pick(m, body_tiles, head, now, dirs, pol=pol)


def first_turn_dir(m, body_tiles, head: int, now: int, heading: int = 0, *, pol) -> int:
    """A split child's first turn: the first legal step not in reach of an enemy head.

    No searches (the first turn pays for the imports): tries the directions
    movement.can_move accepts, from heading then right, left, back, and takes
    the first that safety.enemy_check doesn't flag (an enemy head that sees
    us as longer than itself and can sprint onto the tile this turn).
    Split children often spawn next to enemies: the parent split because heads
    were close, and the child starts at the old tail, often beside the head.

    body_tiles: our body, tail first, head last (SelfBody.tiles).

    Returns the direction, SPLIT if every legal step is in reach of an enemy
    head (main splits, or takes movement.first_safe if it can't), or -1 if no
    step is legal (or head < 0).
    """
    if head < 0:
        return -1
    base = head * 4
    legal = False
    for d in (heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3):
        if movement.can_move(m, head, d, now, pol=pol):
            legal = True
            if not safety.enemy_check(m, m.nbr[base + d], now, body_tiles, pol=pol):
                return d
    return SPLIT if legal else -1
