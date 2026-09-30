"""Fallback: picks a direction to step in when there is no pearl target and no exploring step.

Nothing here sends an action; callers pass the result to actions.py.
"""
import budget
import movement
import safety

SPLIT = -2   # fallback_dir's answer when every step worth taking is in reach of an enemy head: main splits


def _pick(m, body_tiles, head: int, now: int, dirs) -> tuple:
    """(direction, code) chosen from the legal dirs (non-empty), as fallback_dir describes.

    code is the chosen step's safe_check code, or -1 if nothing was checked
    (no body_tiles, the turn past hyperparameters.CPU_HARD, or every direction a portal
    step with an unknown exit). The budget is checked before every safety search (one
    costs ~4M points for a long dragon); once it runs out, a step not checked yet beats
    one found NO_WAY_BACK, and is returned with code -1.
    """
    if not body_tiles or not budget.hard_ok():
        return dirs[0], -1                      # nothing to check with, or no CPU left for it
    unknown = -1
    unchecked = -1
    best, best_room = dirs[0], -1
    for d in dirs:
        nxt = m.nbr[head * 4 + d]
        if nxt < 0:
            continue
        if not budget.hard_ok():
            unchecked = d                       # out of CPU mid-way: stop checking
            break
        code, room = safety._safety(m, body_tiles, [nxt], now, eat=False)
        if code == safety.ROOM:
            return d, code
        if code == safety.UNKNOWN_NO_PATH:
            if unknown < 0:
                unknown = d
        elif room > best_room:
            best, best_room = d, room
    if unknown >= 0:
        return unknown, safety.UNKNOWN_NO_PATH
    if unchecked >= 0:
        return unchecked, -1                    # an unchecked step beats a certain trap
    return best, (safety.NO_WAY_BACK if best_room >= 0 else -1)


def fallback_dir(m, body_tiles, head: int, now: int, heading: int = 0, avoid_heads: bool = True) -> int:
    """A direction to step in when no pearl is worth taking: somewhere we can keep moving.

    Tries the directions movement.can_move accepts, starting from heading and
    then right, left, back, checking one step (no eating) with safe_check.
    Takes the first ROOM; failing that the first UNKNOWN_NO_PATH (the fog may
    open up); failing that (all NO_WAY_BACK) the one whose search reached the
    most tiles, so a trapped snake still heads for the roomiest side.
    A step through a portal whose probe hit a dragon (m.portal_hit, main.read_probe)
    is left out while any other step is legal.
    Returns -1 only if no direction is legal (main then splits, or if it can't,
    movement.last_resort: an adjacent enemy head, else no action; never a teammate's head).

    In grower mode (safety.STRICT) the strict check is tried first, and if
    it leaves nothing worth taking, the plain one, before answering SPLIT.

    avoid_heads: legal steps onto a tile in reach of an enemy head
    (safety.enemy_check: next to one, or 2 steps from one long enough to
    sprint; only from HEAD_SPLIT_MIN_LENGTH on) are left out, and
    the rest are chosen from as above, but only a ROOM or UNKNOWN_NO_PATH step
    is returned. If none qualifies, returns SPLIT: main splits instead, since
    a split beats both a head in reach of an enemy head and a certain trap. With
    no step in reach of an enemy head, or avoid_heads False, the answer is the
    same as without the flag.

    Edge cases: a step through a portal with an unknown exit can't be
    simulated, so it's only taken if nothing else was checked. With
    avoid_heads and some step in reach of an enemy head, it counts like
    UNKNOWN_NO_PATH instead (never in reach of an enemy head, not a certain
    trap): it beats a split when the other clear steps are all NO_WAY_BACK
    or there are none. No body_tiles: the first legal direction (with
    avoid_heads, the first one not in reach of an enemy head, else SPLIT).
    """
    if head < 0:
        return -1
    dirs = [d for d in (heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3)
            if movement.can_move(m, head, d, now)]
    if not dirs:
        return -1
    hit = m.portal_hit
    if hit:
        # a portal whose probe hit a dragon (main.read_probe): only if nothing else is legal
        ok = [d for d in dirs if head * 4 + d not in hit]
        if ok:
            dirs = ok
    if avoid_heads:
        base = head * 4
        # grower mode first (safety.STRICT), then the plain check: strictness is a preference
        for strict in ((True, False) if safety.STRICT else (False,)):
            clear = [d for d in dirs if not safety.enemy_check(m, m.nbr[base + d], now, strict)]
            if len(clear) == len(dirs):
                break
            if clear:
                d, code = _pick(m, body_tiles, head, now, clear)
                if code != safety.NO_WAY_BACK:
                    return d
                # a portal step with an unknown exit isn't a certain trap: take it over a split
                p = next((c for c in clear if m.nbr[base + c] < 0), -1)
                if p >= 0:
                    return p
        else:
            return SPLIT
    return _pick(m, body_tiles, head, now, dirs)[0]


def first_turn_dir(m, head: int, now: int, heading: int = 0) -> int:
    """A split child's first turn: the first legal step not in reach of an enemy head.

    No searches (the first turn pays for the imports): tries the directions
    movement.can_move accepts, from heading then right, left, back, and takes
    the first that safety.enemy_check doesn't flag (next to an enemy head, or
    2 steps from one long enough to sprint; only from HEAD_SPLIT_MIN_LENGTH on).
    Split children often spawn next to enemies: the parent split because heads
    were close, and the child starts at the old tail, often beside the head.

    A blind portal step (movement.blind: onto a tile out of view) is taken
    only if no other such step exists: a child has no sonar warnings yet, and
    portal exits are where our own heads crowd.

    Returns the direction, SPLIT if every legal step is in reach of an enemy
    head (main splits, or takes movement.first_safe if it can't), or -1 if no
    step is legal (or head < 0).
    """
    if head < 0:
        return -1
    base = head * 4
    legal = False
    blind = -1
    for d in (heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3):
        if movement.can_move(m, head, d, now):
            legal = True
            if not safety.enemy_check(m, m.nbr[base + d], now):
                if not movement.blind(m, head, d, now):
                    return d
                if blind < 0:
                    blind = d
    if blind >= 0:
        return blind
    return SPLIT if legal else -1
