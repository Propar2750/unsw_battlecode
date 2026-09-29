"""Where an idle dragon walks: a far-away goal tile of its own.

With a 7x7 view and no pearl in sight, walking towards a goal spread over the whole
map carries each dragon into new ground instead of circling where it already looked,
and different ids pick different goals, so the swarm fans out. A goal is kept until
we are within REACHED of it or it is GOAL_ROUNDS old, then a new one is drawn.

The draw is a small integer hash of (id, round): deterministic, no `random` import.
"""
GOAL_ROUNDS = 40
REACHED = 3


class Roam:
    """Per-process roaming state: the goal tile (-1 none) and the round it was drawn."""
    __slots__ = ("goal", "since")

    def __init__(self):
        self.goal = -1
        self.since = 0


def _draw(seed: int, n: int) -> int:
    """A tile index in [0, n) from a seed (64-bit multiplicative hash)."""
    x = (seed * 0x9E3779B97F4A7C15 + 0x632BE59BD9B4E019) & 0xFFFFFFFFFFFFFFFF
    x ^= x >> 29
    x = (x * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    x ^= x >> 32
    return x % n


def goal_for(roam: Roam, view) -> int:
    """This turn's roaming goal, drawing a new one when there is none, it is reached
    (plain Manhattan distance <= REACHED) or it is GOAL_ROUNDS old.

    Edge cases: a goal drawn at our own head is redrawn once with another seed (a
    1-tile map would keep it; harmless). Returns a tile index on the board.
    """
    w, h = view.w, view.h
    head = view.head
    g = roam.goal
    if g >= 0 and view.round - roam.since < GOAL_ROUNDS:
        if abs(g % w - head % w) + abs(g // w - head // w) > REACHED:
            return g
    seed = view.my_id * 1000003 + view.round
    g = _draw(seed, w * h)
    if g == head:
        g = _draw(seed + 1, w * h)
    roam.goal, roam.since = g, view.round
    return g


def give_up(roam: Roam) -> None:
    """Forgets the goal (we cannot get closer to it from here); the next turn draws a new one."""
    roam.goal = -1
