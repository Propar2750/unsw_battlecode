"""Decision helpers: small planners that read the Map and pick a target.

Nothing here sends an action; callers pass the result to actions.py.
Safety checks live in safety.py, exploring in explorer.py, pearls in pearls.py.
"""
import movement
import safety


def fallback_dir(m, body_tiles, head: int, now: int, heading: int = 0) -> int:
    """A direction to step in when no pearl is worth taking: somewhere we can keep moving.

    Tries the directions movement.can_move accepts, starting from heading and
    then right, left, back, checking one step (no eating) with safe_check.
    Takes the first ROOM; failing that the first UNKNOWN_NO_PATH (the fog may
    open up); failing that (all NO_WAY_BACK) the one whose search reached the
    most tiles, so a trapped snake still heads for the roomiest side.
    Returns -1 only if no direction is legal (main then splits).

    Edge cases: a step through a portal with an unknown exit can't be
    simulated, so it's only taken if nothing else was checked. No body_tiles:
    the first legal direction.
    """
    if head < 0:
        return -1
    dirs = [d for d in (heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3)
            if movement.can_move(m, head, d, now)]
    if not dirs:
        return -1
    if not body_tiles:
        return dirs[0]
    unknown = -1
    best, best_room = dirs[0], -1
    for d in dirs:
        nxt = m.nbr[head * 4 + d]
        if nxt < 0:
            continue
        code, room = safety._safety(m, body_tiles, [nxt], now, eat=False)
        if code == safety.ROOM:
            return d
        if code == safety.UNKNOWN_NO_PATH:
            if unknown < 0:
                unknown = d
        elif room > best_room:
            best, best_room = d, room
    return unknown if unknown >= 0 else best
