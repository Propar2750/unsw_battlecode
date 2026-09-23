"""greedy: reference sparring bot.

Every turn it eats a neighbouring pearl if there is one, otherwise walks the
shortest visible path to the nearest pearl, otherwise keeps its heading.  It
never steps into anything fatal it can see (kelp, any dragon part, or a tile
another head could also step onto).  Fully deterministic: no randomness, no
logging.
"""
from collections import deque

import helper as unswbc
from helper import Direction, EdgeType

ct: unswbc.Controller
game: unswbc.Game

DIRS = Direction.get_direction_list()  # N, E, S, W: the tie-break order everywhere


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


def neighbours():
    """(direction, position) for the four tiles around our head."""
    here = ct.get_position()
    return [(d, here.add_dir(d)) for d in DIRS]


def is_free(direction) -> bool:
    """No kelp and no dragon part ahead; ignores head-on risk."""
    here = ct.get_position()
    dest_tile = ct.get_tile(here.add_dir(direction))
    return edge_open(ct.get_tile(here), direction) and dest_tile is not None and dest_tile.get_dragon() is None


def is_safe(direction) -> bool:
    """Stepping this way is not fatal as far as we can see."""
    return is_free(direction) and not near_other_head(ct.get_position().add_dir(direction))


def neighbour_pearl():
    """A safe direction whose tile holds a pearl, or None."""
    for d, pos in neighbours():
        if is_safe(d) and ct.get_tile(pos).has_pearl():
            return d
    return None


def bfs_first_step(is_goal):
    """First step of the shortest path, inside the 7x7 window, to a tile where is_goal(tile).

    Kelp and portal edges and tiles holding any dragon part are walls.  The first
    step must pass is_safe.  Returns None when nothing is reachable.
    """
    here = ct.get_position()
    first = {}
    queue = deque()
    for d, pos in neighbours():
        if is_safe(d) and pos not in first:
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


def fallback_direction():
    """Heading if safe, else any safe, else any free (head-on risk), else a portal, else straight on."""
    facing = ct.get_dir()
    if is_safe(facing):
        return facing
    for test in (is_safe, is_free):
        for d in DIRS:
            if test(d):
                return d
    here_tile = ct.get_tile(ct.get_position())
    for d in DIRS:  # the far side of a portal is unknown, which beats certain death
        if d != facing.get_opposite() and here_tile.get_edge(d).get_edge_type() == EdgeType.PORTAL:
            return d
    return facing


def greedy_direction():
    step = neighbour_pearl()
    if step is None:
        step = bfs_first_step(lambda tile: tile.has_pearl())
    return step if step is not None else fallback_direction()


def execute_turn() -> None:
    ct.make_move(greedy_direction())


def main() -> None:
    global ct, game
    ct, game = unswbc.init()

    while unswbc.update(ct, game):
        execute_turn()
        unswbc.end_turn()


if __name__ == "__main__":
    main()
