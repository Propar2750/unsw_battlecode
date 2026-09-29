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
  - it lands on an ally head a sonar named this turn (m.ally_heads), which
    we mostly can't see: the far side of a portal. Stepping there kills
    both dragons (a friendly head-on). A portal whose exit we haven't seen
    counts as leading onto one if any named ally head is out of view.
Portals whose exit we haven't seen are allowed (unless a sonar named an ally
head out of view, see above): they aren't fatal on their own, we just don't
know where we'll land. Edges we haven't seen are assumed
open, like everywhere else.
"""
import actions
import config
from helper import Direction
from pathfinding import can_enter

DIRS = [Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST]
DIR_INT = {d: i for i, d in enumerate(DIRS)}


def why_not(m, head: int, d: int, now: int) -> str:
    """Why stepping from head in direction d is unsafe, or "" if it's fine."""
    nxt = m.nbr[head * 4 + d]
    if nxt == -1:
        return "kelp"
    if nxt == -2:
        # an unlinked portal: we don't know where it leads, but a sonar from an ally head
        # out of view most likely came through it (a fresh child knows no portal exit)
        return "ally head" if unseen_ally_head(m, now) else ""
    if m.is_self(nxt):
        return "self"
    if nxt in m.ally_heads:
        return "ally head"
    if not can_enter(m, nxt, 1, now):
        return "dragon"
    return ""


def unseen_ally_head(m, now: int) -> bool:
    """True if a sonar this turn named an ally head on a tile out of view."""
    last_seen = m.last_seen
    for t in m.ally_heads:
        if last_seen[t] != now:
            return True
    return False


def blind(m, head: int, d: int, now: int) -> bool:
    """True if the step from head in direction d crosses a portal onto a tile not in view
    this round (or an unlinked portal): whatever stands there, we can't see it."""
    slot = head * 4 + d
    if m.edge[slot] != 3:
        return False
    nxt = m.nbr[slot]
    return nxt < 0 or m.last_seen[nxt] != now


def can_move(m, head: int, d: int, now: int) -> bool:
    """True if one step from head in direction d is safe this turn."""
    return not why_not(m, head, d, now)


def first_safe(m, head: int, d: int, now: int) -> int:
    """d if it's safe, else the first safe of: turn right, turn left, reverse. -1 if none is.

    Use this, not step(), to choose a default direction: it never logs.
    """
    for alt in (d, (d + 1) & 3, (d + 3) & 3, (d + 2) & 3):
        if can_move(m, head, alt, now):
            return alt
    return -1


def last_resort(m, head: int, now: int) -> int:
    """With no safe step left: the direction into an enemy head next to us seen
    this round (both die, a trade), else -1, meaning send no action and die alone.

    Order when doomed: enemy head > no action > a teammate's head, which is
    never chosen (it kills two of ours). Checks the 4 edges as m.nbr has them
    (a linked portal counts, kelp and unlinked portals don't).
    """
    if head < 0:
        return -1
    nbr, occ = m.nbr, m.occ
    for d in range(4):
        nxt = nbr[head * 4 + d]
        if nxt >= 0 and occ[nxt] & 4 and m.is_enemy(nxt, now, 0):   # bit 2: is_head
            return d
    return -1


def step(ct, m, head: int, d: int, now: int) -> int:
    """Send one step in direction d, or a safe replacement if d is unsafe.

    Replacements come from first_safe(). If none is safe, last_resort():
    into an adjacent enemy head, else nothing is sent (we die alone rather
    than risk taking a teammate with us).
    Returns the direction actually sent, or -1 if nothing was sent.
    """
    reason = why_not(m, head, d, now)
    if reason:
        if config.DEBUG:
            ct.output_log("MOVE bad", now, "dir", d, reason)
        alt = first_safe(m, head, d, now)
        if alt < 0:
            alt = last_resort(m, head, now)
            if config.DEBUG:
                ct.output_log("MOVE trapped", now, "last resort", alt)
            if alt < 0:
                return -1
        d = alt
    actions.move(ct, DIRS[d])
    return d
