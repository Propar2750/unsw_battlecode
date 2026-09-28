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
  - it lands on another dragon seen this round.
Portals whose exit we haven't seen are allowed: they aren't fatal on their
own, we just don't know where we'll land. Edges we haven't seen are assumed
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
        return ""
    if m.is_self(nxt):
        return "self"
    if not can_enter(m, nxt, 1, now):
        return "dragon"
    return ""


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


def step(ct, m, head: int, d: int, now: int) -> int:
    """Send one step in direction d, or a safe replacement if d is unsafe.

    Replacements come from first_safe(). If none is safe we send d anyway,
    because sending nothing also kills us.
    Returns the direction actually sent.
    """
    reason = why_not(m, head, d, now)
    if reason:
        if config.DEBUG:
            ct.output_log("MOVE bad", now, "dir", d, reason)
        alt = first_safe(m, head, d, now)
        if alt >= 0:
            d = alt
        elif config.DEBUG:
            ct.output_log("MOVE trapped", now)
    actions.move(ct, DIRS[d])
    return d
