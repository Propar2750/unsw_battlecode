"""Who would trade heads with whom, and where enemy heads can reach next turn.

The ladder meta's trade rule (analysis 4.5): a dragon steps into an adjacent enemy head
when it is not longer than it. An unknown length counts as equal. Lengths come from
view.Dragon: `count` is a lower bound, exact when the whole body is in view.
"""
from .search import distances

# penalty for ending our move where a diving enemy head reaches us with a k-step move
REACH_PENALTY = (0, 3000, 600, 100)
SPRINT_REACH = 3          # the longest sprint considered (B's sprints are 2-3 steps)
LONG = 8                  # a dragon this long is worth more than any trade it could take:
                          # it trades only enemies proven at least as long, and fears every
                          # enemy head (strong ladder teams dive 28-44% of the time even
                          # when they are the longer dragon)


def keeps_away(my_len: int, enemy) -> bool:
    """True when `enemy`'s reach should be avoided: it would dive by the meta's rule, or
    we are LONG and it might dive anyway."""
    return my_len >= LONG or they_dive(my_len, enemy)


def we_trade(my_len: int, enemy) -> bool:
    """True when we are not longer than `enemy`: its length is unknown (treated as
    equal) or known to be >= ours. A LONG dragon needs proof: at least as many
    visible parts as its own length."""
    if my_len >= LONG:
        return enemy.count >= my_len
    return not enemy.exact or enemy.count >= my_len


def they_dive(my_len: int, enemy) -> bool:
    """True when `enemy` is not longer than us, so by the meta's rule it would step into
    our head: its length is known (or unknown but at least `count`) and count <= ours.
    A body partly out of view with count > my_len is surely longer: False."""
    return enemy.count <= my_len


def max_steps(enemy) -> int:
    """How many steps `enemy` can take in one move: a k-step move needs length k + 1.
    An unknown length is assumed long enough for SPRINT_REACH steps."""
    if not enemy.exact:
        return SPRINT_REACH
    return max(1, min(SPRINT_REACH, enemy.count - 1))


class Threats:
    """penalty      tile -> summed REACH_PENALTY over diving enemy heads that reach it
    head_k       the fewest steps any diving enemy needs to reach our head now (None: none can)
    enemy_heads  the tiles of every enemy head in view, diving or not
    """
    __slots__ = ("penalty", "head_k", "enemy_heads")

    def __init__(self):
        self.penalty = {}
        self.head_k = None
        self.enemy_heads = []


def threats(view, world) -> Threats:
    """Builds the Threats of this turn from the visible enemy heads.

    Each diving enemy's reach is a BFS of up to max_steps over tiles that are free now
    (every dragon part blocks it, our current head included, since it becomes our neck).
    Edge cases: no enemy heads in view gives empty penalties and head_k None; an enemy
    boxed in reaches nothing.
    """
    out = Threats()
    nbr = world.nbr
    head = view.head
    around_head = [nbr[head * 4 + d] for d in range(4)]
    for enemy in view.heads(False):
        out.enemy_heads.append(enemy.head)
        if not keeps_away(view.length, enemy):
            continue
        k_max = max_steps(enemy)
        dist = distances(world, view.blocked, enemy.head, k_max)
        pen = out.penalty
        for tile, k in dist.items():
            if k:
                pen[tile] = pen.get(tile, 0) + REACH_PENALTY[k]
        for n in around_head:
            k = dist.get(n)
            if k is not None and k + 1 <= k_max and (out.head_k is None or k + 1 < out.head_k):
                out.head_k = k + 1
    return out
