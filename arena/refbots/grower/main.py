"""grower: length-maximising sparring bot.

One main dragon (plus at most two insurance children of SPLIT_CHILD segments,
split off at length SPLIT_AT before round SPLIT_BEFORE) that only eats and survives:
  * never steps next to an enemy head, and prefers steps that keep every enemy
    head at least three tiles away (a head two tiles away can reach us in one
    move after we step);
  * keeps a timed flood fill over the whole remembered map (own body freed as the
    tail moves, kelp/portal edges remembered) and only takes steps whose region
    holds at least its length, preferring roomier ones;
  * paths to remembered pearls and predicted spawns while routing around enemy
    heads' neighbourhoods, and explores stale ground otherwise.
Designed to win on the length tiebreak at round 500.  Deterministic, no logging.
"""
import core

SPLIT_AT = 10
SPLIT_CHILD = 4
SPLIT_BEFORE = 250
MAX_UNITS = 3


def choose(v):
    L = v.L
    if L >= SPLIT_AT and v.units < MAX_UNITS and v.round < SPLIT_BEFORE \
            and v.head not in v.enemy_adj and core.split_ok(v, SPLIT_CHILD):
        return "split", SPLIT_CHILD
    cands = core.candidates(v)
    cap = min(2 * L + 6, 70)
    pool = core.rank_safe(v, cands, L + 2, cap)
    if not pool:
        return "move", core.last_resort(v)
    enemies = [hi for hi, part in v.heads if part.team != v.team]
    # keep a two-tile buffer from enemy heads when possible
    if enemies:
        far = [k for k in pool if min(core.mdist(cands[k]["tile"], e) for e in enemies) >= 3]
        if far:
            pool = far
    avoid = set()  # route pearl paths around enemy heads' reach
    for e in enemies:
        avoid.add(e)
        for k in range(4):
            q = core.nb(e, k)
            avoid.add(q)
            for k2 in range(4):
                avoid.add(core.nb(q, k2))
    return "move", core.eat_or_explore(v, pool, cands, avoid=avoid, limit=250)


if __name__ == "__main__":
    core.run(choose)
