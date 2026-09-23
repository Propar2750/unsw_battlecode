"""swarm: reference sparring bot.

Plays like greedy, but splits off a two-segment child whenever it is at least
SPLIT_AT_LENGTH long and the team is below the unit limit (64).  The board
fills with small dragons, which stresses an opponent's collision avoidance and
turn-order reasoning.  Deterministic, no logging.
"""
from collections import deque

import helper as unswbc
from helper import Direction, EdgeType

ct: unswbc.Controller
game: unswbc.Game

DIRS = Direction.get_direction_list()  # N, E, S, W: the tie-break order everywhere
SPLIT_AT_LENGTH = 4  # parent keeps 2, the minimum length
SPLIT_CHILD = 2
OPEN = 10**6  # room() of a region that leaves the 7x7 window: treat as unbounded


def edge_open(tile, direction) -> bool:
    """True if crossing this edge lands on the adjacent tile: no kelp, no portal."""
    return tile.get_edge(direction).get_edge_type() == EdgeType.EMPTY


def dragon_at(pos):
    """The dragon part on pos, or None if the tile is empty or out of sight."""
    tile = ct.get_tile(pos)
    return tile.get_dragon() if tile is not None else None


def near_other_head(pos) -> bool:
    """Some head other than ours is next to pos, so it might step there too (head-on)."""
    here = ct.get_position()
    for d in DIRS:
        q = pos.add_dir(d)
        if q == here:
            continue
        part = dragon_at(q)
        if part is not None and part.is_head():
            return True
    return False


def is_free(direction) -> bool:
    """No kelp or portal and no dragon part ahead; ignores head-on risk."""
    here = ct.get_position()
    dest_tile = ct.get_tile(here.add_dir(direction))
    return edge_open(ct.get_tile(here), direction) and dest_tile is not None and dest_tile.get_dragon() is None


def is_safe(direction) -> bool:
    """Stepping this way is not fatal as far as we can see."""
    return is_free(direction) and not near_other_head(ct.get_position().add_dir(direction))


def room(start) -> int:
    """Free tiles reachable from start (our head counts as a wall); OPEN if the region leaves the window."""
    here = ct.get_position()
    seen = {start}
    stack = [start]
    while stack:
        tile = ct.get_tile(stack.pop())
        for d in DIRS:
            if not edge_open(tile, d):
                continue
            nxt = tile.get_position().add_dir(d)
            if nxt == here or nxt in seen:
                continue
            nxt_tile = ct.get_tile(nxt)
            if nxt_tile is None:
                return OPEN
            if nxt_tile.get_dragon() is None:
                seen.add(nxt)
                stack.append(nxt)
    return len(seen)


def good_directions():
    """Safe directions, keeping only those with room for twice our length (or the roomiest ones if none has).

    Twice, because we keep eating (and growing) inside the region we pick.
    """
    here = ct.get_position()
    rooms = {d: room(here.add_dir(d)) for d in DIRS if is_safe(d)}
    if not rooms:
        return []
    need = min(2 * ct.get_length(), max(rooms.values()))
    return [d for d in DIRS if rooms.get(d, -1) >= need]


def bfs_first_step(allowed, is_goal):
    """First step (one of allowed) of the shortest path inside the 7x7 window to a tile where is_goal(tile).

    Kelp and portal edges and tiles holding any dragon part are walls.  Returns
    None when nothing is reachable.
    """
    here = ct.get_position()
    first = {}
    queue = deque()
    for d in allowed:
        pos = here.add_dir(d)
        first[pos] = d
        queue.append(pos)
    while queue:
        pos = queue.popleft()
        tile = ct.get_tile(pos)
        if is_goal(tile):
            return first[pos]
        for d in DIRS:
            if not edge_open(tile, d):
                continue
            nxt = pos.add_dir(d)
            if nxt == here or nxt in first:
                continue
            nxt_tile = ct.get_tile(nxt)
            if nxt_tile is None or nxt_tile.get_dragon() is not None:
                continue
            first[nxt] = first[pos]
            queue.append(nxt)
    return None


def fallback_direction(allowed):
    """Heading if allowed, else any allowed, else any free (head-on risk), else a portal, else straight on."""
    facing = ct.get_dir()
    if facing in allowed:
        return facing
    if allowed:
        return allowed[0]
    for d in DIRS:
        if is_free(d):
            return d
    here_tile = ct.get_tile(ct.get_position())
    for d in DIRS:  # the far side of a portal is unknown, which beats certain death
        if d != facing.get_opposite() and here_tile.get_edge(d).get_edge_type() == EdgeType.PORTAL:
            return d
    return facing


def greedy_direction():
    allowed = good_directions()
    step = bfs_first_step(allowed, lambda tile: tile.has_pearl())
    return step if step is not None else fallback_direction(allowed)


def execute_turn() -> None:
    if ct.get_length() >= SPLIT_AT_LENGTH and ct.can_split(SPLIT_CHILD):  # can_split checks the unit limit
        ct.do_split(SPLIT_CHILD)
        return
    ct.make_move(greedy_direction())


def main() -> None:
    global ct, game
    ct, game = unswbc.init()

    while unswbc.update(ct, game):
        execute_turn()
        unswbc.end_turn()


if __name__ == "__main__":
    main()
