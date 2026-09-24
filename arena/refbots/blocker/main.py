"""blocker: territorial sparring bot.

Grows a long body first (eats like grower while shorter than ENGAGE_AT), keeps a
small team of long dragons (splits a CHILD-segment child at SPLIT_AT while the
team has fewer than MAX_UNITS), then uses its body as a wall.  With an enemy head
within ENGAGE_RANGE, each safe step is scored by how much it shrinks that
enemy's free region (flood fill from the enemy head, capped at REGION_CAP, with
our new head as an extra wall; a region smaller than the enemy's visible length
is a trap and scores highest), then by closeness to the tile two steps ahead of
the enemy head, so our body swings across its path.  Never steps next to an
enemy head.  Survival: timed flood fill over the remembered map (core.py).
Deterministic, no logging.
"""
import core
from core import nb

ENGAGE_AT = 7
ENGAGE_RANGE = 5
SPLIT_AT = 18
CHILD = 8
MAX_UNITS = 3
REGION_CAP = 24


def enemy_region(v, start, extra):
    """Free tiles reachable from an enemy head, with `extra` also blocked; capped."""
    seen = {start}
    stack = [start]
    count = 0
    walls = core.walls
    occ = v.occ
    while stack and count < REGION_CAP:
        i = stack.pop()
        w = walls[i]
        for k in range(4):
            if w >> k & 1:
                continue
            q = nb(i, k)
            if q in seen or q in occ or q == extra:
                continue
            seen.add(q)
            stack.append(q)
            count += 1
    return count


def choose(v):
    L = v.L
    if L >= SPLIT_AT and v.units < MAX_UNITS and v.head not in v.enemy_adj \
            and core.split_ok(v, CHILD):
        return "split", CHILD
    cands = core.candidates(v)
    pool = core.rank_safe(v, cands, L + 2, min(2 * L + 4, 60))
    if not pool:
        return "move", core.last_resort(v)
    if L >= ENGAGE_AT:
        targets = []
        for hi, part in v.heads:
            if part.team == v.team:
                continue
            d = core.mdist(v.head, hi)
            if d <= ENGAGE_RANGE:
                targets.append((d, hi, part))
        targets.sort(key=lambda x: x[0])
        targets = targets[:2]
        if targets:
            best, best_score = None, None
            for k in pool:
                tile = cands[k]["tile"]
                score = 0
                for d, hi, part in targets:
                    reg = enemy_region(v, hi, tile)
                    score += 4 * (REGION_CAP - reg)
                    if reg < v.seg_count.get(part.dragon_id, 2):
                        score += 200
                    fk = core.DIRS.index(part.dir)
                    aim = nb(nb(hi, fk), fk)
                    score -= core.mdist(tile, aim)
                if cands[k]["pearl"]:
                    score += 1
                if best_score is None or score > best_score:
                    best, best_score = k, score
            return "move", best
    return "move", core.eat_or_explore(v, pool, cands)


if __name__ == "__main__":
    core.run(choose)
