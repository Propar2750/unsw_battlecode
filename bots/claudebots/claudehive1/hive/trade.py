"""Head trades (analysis 4.5-4.6): step into an enemy head when we are not longer.

Nothing else moves during our turn, so an enemy head we can reach this move is a
certain head-on: both dragons die and drop their pearls. Adjacent heads are traded
with a plain step; heads 2-3 steps away with a sprint, which costs k - 1 segments for
k steps (a length-2 dragon cannot sprint at all), paid before the collision, so a
k-step trade needs length >= k + 1.
"""
from .danger import we_trade
from .grid import LETTERS

MAX_SPRINT = 3


def find_trade(view, world) -> str | None:
    """The MOVE line of the shortest trade available this turn, else None.

    Among trades of equal length the longest enemy (by visible count) is taken.
    Sprint paths only cross tiles with no dragon part on them (ours included) and
    follow world.nbr, so wraps and linked portals work; unlinked portals and kelp
    stop a path. Edge cases: no enemy head in view, or none we are allowed to trade
    with, gives None; a length-2 dragon only trades adjacent heads.
    """
    my_len = view.length
    targets = {}
    for enemy in view.heads(False):
        if we_trade(my_len, enemy):
            targets[enemy.head] = enemy
    if not targets:
        return None
    nbr = world.nbr
    occupied = view.occupied
    k_max = min(MAX_SPRINT, my_len - 1)
    layer = [(view.head, "")]
    seen = {view.head}
    for k in range(1, max(1, k_max) + 1):
        best = None
        next_layer = []
        for cur, path in layer:
            base = cur * 4
            for d in range(4):
                nxt = nbr[base + d]
                if nxt < 0 or nxt in seen:
                    continue
                enemy = targets.get(nxt)
                if enemy is not None:
                    if best is None or enemy.count > best[0]:
                        best = (enemy.count, path + LETTERS[d])
                    continue
                if nxt in occupied:
                    continue
                seen.add(nxt)
                next_layer.append((nxt, path + LETTERS[d]))
        if best is not None:
            return "MOVE " + best[1]
        layer = next_layer
    return None
