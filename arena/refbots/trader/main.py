"""trader: aggressive head-hunter sparring bot.

Splits into many short dragons (two segments each, while the team is below
MAX_UNITS and before round LATE).  A short dragon (length <= HUNT_MAX_LEN, team
of more than one) steps straight onto any adjacent enemy head whose visible
length is greater than its own: a head-on collision kills both, and we lose the
smaller dragon.  With a longer enemy head in sight it paths to the tiles around
that head and the tile ahead of it, so the enemy runs into range; otherwise it
eats remembered pearls.  Long dragons (team at cap, or late game) grow and avoid
enemy heads.  Survival: timed flood fill over the whole remembered map (see
core.py).  Deterministic, no logging.
"""
import core
from core import nb

HUNT_MAX_LEN = 4
SPLIT_AT = 4
CHILD = 2
MAX_UNITS = 24
LATE = 400


def choose(v):
    L = v.L
    hunting = L <= HUNT_MAX_LEN and v.units > 1
    walls = core.walls
    # 1. an adjacent longer enemy head: trade now
    if hunting:
        for k in range(4):
            if walls[v.head] >> k & 1:
                continue
            part = v.occ.get(nb(v.head, k))
            if part is not None and part.is_dragon_head and part.team != v.team \
                    and v.seg_count.get(part.dragon_id, 1) > L:
                return "move", k
    # 2. split (the head stays put, so only when no enemy head could hit it)
    cap = min(MAX_UNITS, core.N // 24)
    if L >= SPLIT_AT and v.units < cap and v.round < LATE and v.head not in v.enemy_adj \
            and core.split_ok(v, CHILD):
        return "split", CHILD
    if hunting:
        danger_len = lambda el: el <= L
    else:
        danger_len = None
    cands = core.candidates(v, danger_len)
    pool = core.rank_safe(v, cands, L + 1, max(2 * L, 10))
    if not pool:
        return "move", core.last_resort(v)
    # 3. hunt: get next to a longer enemy head or the tile it is heading for
    if hunting:
        goals = set()
        best = None
        for hi, part in v.heads:
            if part.team == v.team or v.seg_count.get(part.dragon_id, 1) <= L:
                continue
            d = core.mdist(v.head, hi)
            if best is None or d < best:
                best = d
        if best is not None:
            for hi, part in v.heads:
                if part.team == v.team or v.seg_count.get(part.dragon_id, 1) <= L:
                    continue
                if core.mdist(v.head, hi) > best + 1:
                    continue
                fk = core.DIRS.index(part.dir)
                ahead = nb(hi, fk)
                for c in (hi, ahead):
                    for k in range(4):
                        q = nb(c, k)
                        if q != hi and q not in v.occ:
                            goals.add(q)
            starts = {cands[k]["tile"]: k for k in pool}
            found = core.bfs_first(v, starts, lambda i, t: i in goals, limit=150)
            if found is not None:
                return "move", found[0]
    return "move", core.eat_or_explore(v, pool, cands)


if __name__ == "__main__":
    core.run(choose)
