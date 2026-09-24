"""Shared engine for the trader / grower / blocker sparring bots.

Identical copies live in each of those bot folders (like helper.py), so every bot
stays a self-contained project.  The bot's main.py sets a style and calls run().

What it keeps between turns (per dragon process):
  * a whole-map edge memory: kelp and portal edges seen so far are walls;
  * the trajectory of our own head, so our whole body is known even outside the
    7x7 window (segment i is where the head was i moves ago);
  * remembered pearls and pearl spawn times.
The planner works in flat tile indices (y * W + x) on the wrapped map.  Unknown
tiles count as free.  Our own segments free up as the tail moves away (timed
flood fill); other dragons' segments are walls, except that a visible tail frees
after a delay.
"""
from collections import deque

import helper as unswbc
from helper import Direction, EdgeType

DIRS = Direction.get_direction_list()  # N, E, S, W
INF = 1 << 30
EREACH = 8
_DEBUG = None  # set to a file path to log exceptions and trapped turns

ct = None
game = None
W = H = N = 0
walls = None      # bytearray, bit k set: edge k of that tile is kelp or portal
seen_at = None    # round each tile was last inside the window (0 = never)
pearls = {}       # idx -> round the pearl was last seen
spawn_at = {}     # idx -> round a pearl is expected to spawn
traj = []         # our head's past tiles, oldest first
last_round = -1


def nb(i, k):
    """Neighbour of tile index i in direction k (0 N, 1 E, 2 S, 3 W), wrapped."""
    if k == 0:
        return i - W if i >= W else i + N - W
    if k == 2:
        return i + W if i < N - W else i - N + W
    if k == 1:
        return i + 1 if (i + 1) % W else i + 1 - W
    return i - 1 if i % W else i + W - 1


def mdist(a, b):
    """Manhattan distance on the torus."""
    ax, ay = a % W, a // W
    bx, by = b % W, b // W
    dx = abs(ax - bx)
    dy = abs(ay - by)
    return min(dx, W - dx) + min(dy, H - dy)


class View:
    """Everything the planner needs about this turn."""
    __slots__ = ("round", "me", "team", "L", "units", "head", "facing", "occ", "heads",
                 "seg_count", "block", "enemy_adj", "body", "visible", "edist")


def scan():
    """Reads the helper's vision into a View and updates the memories."""
    global traj
    v = View()
    v.round = game.get_round_num()
    v.me = ct.get_id()
    v.team = ct.get_team()
    v.L = ct.get_length()
    v.units = ct.get_unit_count()
    here = ct.get_position()
    v.head = here.y * W + here.x
    v.facing = DIRS.index(ct.get_dir())
    occ = {}          # idx -> DragonPart
    heads = []        # (idx, part) for other heads
    seg_count = {}    # dragon id -> visible segments
    visible = set()
    rnd = v.round
    for tile in ct.get_tiles():
        p = tile.get_position()
        i = p.y * W + p.x
        visible.add(i)
        seen_at[i] = rnd
        e = tile._edges
        m = 0
        for k in range(4):
            if e[k].edge_type != EdgeType.EMPTY:
                m |= 1 << k
        if m:
            walls[i] |= m
            for k in range(4):
                if m >> k & 1:
                    walls[nb(i, k)] |= 1 << ((k + 2) & 3)
        part = tile.dragon_part
        if part is not None:
            occ[i] = part
            did = part.dragon_id
            seg_count[did] = seg_count.get(did, 0) + 1
            if part.is_dragon_head and did != v.me:
                heads.append((i, part))
        if tile.pearl and part is None:
            pearls[i] = rnd
        else:
            pearls.pop(i, None)
        pt = tile.pearl_time
        if pt >= 0 and not tile.pearl:
            spawn_at[i] = rnd + pt
        else:
            spawn_at.pop(i, None)
    v.occ, v.heads, v.seg_count, v.visible = occ, heads, seg_count, visible

    # our body inside the window, head first
    chain = [v.head]
    cur = v.head
    while True:
        nxt = None
        for k in range(4):
            q = nb(cur, k)
            part = occ.get(q)
            if part is not None and part.dragon_id == v.me and not part.is_dragon_head \
                    and DIRS.index(part.dir) == ((k + 2) & 3) and q not in chain:
                nxt = q
                break
        if nxt is None:
            break
        chain.append(nxt)
        cur = nxt
        if len(chain) >= v.L:
            break
    # trajectory memory
    if traj and traj[-1] != v.head and any(nb(traj[-1], k) == v.head for k in range(4)):
        traj.append(v.head)
    elif not traj or traj[-1] != v.head:
        traj = chain[::-1]
    ok = len(traj) >= len(chain) and all(traj[-1 - i] == chain[i] for i in range(len(chain)))
    if not ok:
        traj = chain[::-1]
    if len(traj) > v.L + 8:
        traj = traj[-(v.L + 8):]
    body = [traj[-1 - i] for i in range(min(v.L, len(traj)))]
    v.body = body

    # block[i] = first step number at which tile i may be entered
    block = {}
    for i in occ:
        block[i] = INF
    Lb = len(body)
    for idx in range(Lb):
        t = v.L - idx + 1  # exact for a step with no pearl eaten
        i = body[idx]
        if i not in visible:
            block[i] = t
        else:
            part = occ.get(i)
            if part is not None and part.dragon_id == v.me:
                block[i] = t
    block[v.head] = INF
    # other dragons' visible tails free up after a delay
    for hi, part in heads:
        _mark_tail(v, hi, part, block)
    v.block = block
    enemy_adj = {}
    for hi, part in heads:
        if part.team != v.team:
            for k in range(4):
                if not walls[hi] >> k & 1:
                    q = nb(hi, k)
                    enemy_adj[q] = max(enemy_adj.get(q, 0), seg_count.get(part.dragon_id, 1))
    v.enemy_adj = enemy_adj
    # how soon an enemy head could reach each tile (bodies block it), up to EREACH steps
    edist = {}
    frontier = []
    for hi, part in heads:
        if part.team != v.team:
            edist[hi] = 0
            frontier.append(hi)
    d = 0
    while frontier and d < EREACH:
        d += 1
        nxt = []
        for i in frontier:
            w = walls[i]
            for k in range(4):
                if w >> k & 1:
                    continue
                q = nb(i, k)
                if q in edist or q in occ:
                    continue
                edist[q] = d
                nxt.append(q)
        frontier = nxt
    v.edist = edist
    v.facing = DIRS.index(ct.get_dir())
    return v


def _mark_tail(v, hi, part, block):
    did = part.dragon_id
    chain = [hi]
    cur = hi
    while len(chain) < 60:
        nxt = None
        for k in range(4):
            q = nb(cur, k)
            p = v.occ.get(q)
            if p is not None and p.dragon_id == did and not p.is_dragon_head \
                    and DIRS.index(p.dir) == ((k + 2) & 3) and q not in chain:
                nxt = q
                break
        if nxt is None:
            break
        chain.append(nxt)
        cur = nxt
    # the last segment is the tail only if the tile behind it is visible and not a continuation
    if len(chain) < 2:
        return
    tail = chain[-1]
    if not all(nb(tail, k) in v.visible for k in range(4)):
        return
    n = len(chain)
    for j in range(1, n):
        block[chain[n - j]] = j + 2  # j-th from the tail frees after j moves, +1 margin


def can_enter(v, i, k, t):
    """Tile nb(i, k) enterable at step t (walls and timed occupancy)."""
    if walls[i] >> k & 1:
        return False
    return v.block.get(nb(i, k), 0) <= t


def space(v, start, cap, extra=None, margin=1):
    """Tiles reachable from start (entered at step 1), timed, stopping at cap."""
    block = v.block
    edist = v.edist
    seen = {start}
    if extra:
        seen |= extra
    frontier = [start]
    count = 1
    t = 1
    while frontier and count < cap:
        t += 1
        nxt = []
        for i in frontier:
            w = walls[i]
            for k in range(4):
                if w >> k & 1:
                    continue
                q = nb(i, k)
                if q in seen:
                    continue
                if block.get(q, 0) > t - margin + 1:
                    continue
                if edist.get(q, INF) <= t:
                    continue
                seen.add(q)
                nxt.append(q)
                count += 1
        frontier = nxt
    return count


def bfs_first(v, starts, goal, limit=500, avoid=None):
    """BFS from the candidate first tiles {tile: dir}; returns (dir, dist, tile) of the first goal or None."""
    first = dict(starts)
    frontier = list(starts)
    for s in frontier:
        if goal(s, 1):
            return first[s], 1, s
    block = v.block
    t = 1
    n = len(frontier)
    while frontier and n < limit:
        t += 1
        nxt = []
        for i in frontier:
            w = walls[i]
            f = first[i]
            for k in range(4):
                if w >> k & 1:
                    continue
                q = nb(i, k)
                if q in first or block.get(q, 0) > t:
                    continue
                if avoid is not None and q in avoid:
                    continue
                first[q] = f
                if goal(q, t):
                    return f, t, q
                nxt.append(q)
                n += 1
        frontier = nxt
    return None


def pearl_goal(v, max_age=40):
    rnd = v.round

    def goal(i, t):
        s = pearls.get(i)
        if s is not None and rnd - s <= max_age:
            return True
        sp = spawn_at.get(i)
        if sp is not None and sp <= rnd + t and rnd + t - sp <= max_age and i not in v.visible:
            return True
        if sp is not None and i in v.visible and sp == rnd + t:
            return True
        return False
    return goal


def candidates(v, danger_len=None):
    """Legal first steps: dict k -> info.  danger_len(enemy_len) says whether a tile
    next to an enemy head of that visible length counts as dangerous."""
    out = {}
    L = v.L
    for k in range(4):
        if walls[v.head] >> k & 1:
            continue
        q = nb(v.head, k)
        if v.block.get(q, 0) > 1:
            continue
        el = v.enemy_adj.get(q)
        danger = el is not None and (danger_len is None or danger_len(el))
        out[k] = {"tile": q, "danger": danger, "pearl": q in pearls}
    return out


def liberties(v, tile):
    """Exits from tile after we step there: open edge, free by step 2, no enemy head can take it first."""
    n = 0
    for k in range(4):
        if walls[tile] >> k & 1:
            continue
        q = nb(tile, k)
        if q == v.head or v.block.get(q, 0) > 2 or v.edist.get(q, INF) <= 1:
            continue
        n += 1
    return n


def rank_safe(v, cands, need, cap):
    """Fills in 'space' and returns the pool of acceptable directions."""
    for k, c in cands.items():
        m = 1 if not c["pearl"] else 2
        c["space"] = space(v, c["tile"], cap, margin=m)
    for k, c in cands.items():
        c["libs"] = liberties(v, c["tile"])
    safe = [k for k, c in cands.items() if not c["danger"] and c["space"] >= need]
    if safe:
        best = max(min(cands[k]["libs"], 2) for k in safe)
        return [k for k in safe if min(cands[k]["libs"], 2) == best]
    nd = [k for k in cands if not cands[k]["danger"]]
    if nd:
        best = max(cands[k]["space"] for k in nd)
        return [k for k in nd if cands[k]["space"] == best]
    if cands:
        best = max(c["space"] for c in cands.values())
        return [k for k in cands if cands[k]["space"] == best]
    return []


def last_resort(v):
    """No legal step: try a portal (unknown far side), else keep the heading."""
    if _DEBUG:
        with open(_DEBUG, "a") as fh:
            fh.write("last_resort r%d id%d L%d head%d,%d f%d\n" % (v.round, v.me, v.L, v.head % W, v.head // W, v.facing))
            fh.write(dump(v))
    here = ct.get_tile(ct.get_position())
    for k in range(4):
        if k != (v.facing + 2) & 3 and here is not None \
                and here.get_edge(DIRS[k]).get_edge_type() == EdgeType.PORTAL:
            return k
    return v.facing


def safe_fallback():
    """Used when the planner raised: any free neighbour, else straight on."""
    try:
        here = ct.get_position()
        tile = ct.get_tile(here)
        for d in [ct.get_dir(), ct.get_dir().get_left(), ct.get_dir().get_right()]:
            if tile.get_edge(d).get_edge_type() != EdgeType.EMPTY:
                continue
            t2 = ct.get_tile(here.add_dir(d))
            if t2 is not None and t2.get_dragon() is None:
                return d
        return ct.get_dir()
    except Exception:
        return Direction.NORTH


def run(choose):
    """Main loop.  choose(v) returns ('move', k) or ('split', n)."""
    global ct, game, W, H, N, walls, seen_at
    ct, game = unswbc.init()
    W, H = game.get_map_size()
    N = W * H
    walls = bytearray(N)
    seen_at = [0] * N
    while unswbc.update(ct, game):
        try:
            v = scan()
            kind, arg = choose(v)
            if kind == "split" and ct.can_split(arg):
                ct.do_split(arg)
            else:
                if kind == "split":
                    arg = v.facing
                ct.make_move(DIRS[arg])
        except Exception:
            if _DEBUG:
                import traceback
                with open(_DEBUG, "a") as fh:
                    fh.write(traceback.format_exc())
            ct.make_move(safe_fallback())
        unswbc.end_turn()


def eat_or_explore(v, pool, cands, avoid=None, limit=250):
    """First step towards the nearest (remembered) pearl, else towards stale ground."""
    if not pool:
        return last_resort(v)
    for k in pool:
        if cands[k]["pearl"]:
            return k
    starts = {cands[k]["tile"]: k for k in pool}
    vis = v.visible
    found = bfs_first(v, starts, lambda i, t: i in pearls and i in vis, limit=120, avoid=avoid)
    if found is None:
        found = bfs_first(v, starts, pearl_goal(v, 20), limit=limit, avoid=avoid)
    if found is not None:
        return found[0]
    rnd = v.round

    def stale(i, t):
        return rnd - seen_at[i] > 30 or seen_at[i] == 0
    found = bfs_first(v, starts, stale, limit=100, avoid=avoid)
    if found is not None:
        return found[0]
    if v.facing in pool:
        return v.facing
    return max(pool, key=lambda k: cands[k]["space"])


def split_ok(v, child):
    """The child (our rear `child` segments, head at our tail) has a free first step."""
    if len(v.body) < v.L or not ct.can_split(child):
        return False
    tail = v.body[-1]
    prev = v.body[-2]
    for k in range(4):
        if walls[tail] >> k & 1:
            continue
        q = nb(tail, k)
        if q != prev and q not in v.occ and q not in v.enemy_adj:
            return True
    return False


def dump(v):
    hx, hy = v.head % W, v.head // W
    rows = []
    for dy in range(-3, 4):
        r = []
        for dx in range(-3, 4):
            i = ((hy + dy) % H) * W + (hx + dx) % W
            p = v.occ.get(i)
            c = "."
            if p is not None:
                c = ("H" if p.is_dragon_head else "o") if p.dragon_id == v.me else (("E" if p.is_dragon_head else "x") if p.team != v.team else ("T" if p.is_dragon_head else "t"))
            if i in pearls:
                c = "*" if c == "." else c
            w = walls[i]
            r.append(c + ("|" if w & 2 else " "))
        rows.append("".join(r) + "   " + " ".join(str(walls[((hy + dy) % H) * W + (hx + dx) % W]) for dx in range(-3, 4)))
    return "\n".join(rows) + "\n"
