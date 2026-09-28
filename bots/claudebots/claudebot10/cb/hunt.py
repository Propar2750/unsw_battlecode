"""Offence: when to spend one of our dragons on an enemy one (head-on trades).

Every other module is defensive. This one answers a single question per turn:
is there an enemy head on a tile our head can step onto *this turn*, and is it
worth both lives? Moving onto another dragon's head kills both dragons
(documentation/official/movement.md, death.md), and the window shows the board as it
stands at the start of our turn, so a head seen next to ours is still there when our
move is applied: the trade is certain, not a guess about where the enemy will go.

Why it pays (lab/hunt/VERSION.md, "Measurements"): between strong bots games end at
round 500 on the longest living dragon, then total length. On the crowded maps an
enemy head is next to one of our heads hundreds of times a game, and in about 40% of
those the enemy dragon is longer than ours. A short dragon of ours trading with a
long enemy one removes more enemy length than ours, and near the end it can remove the
enemy's longest dragon, which is the first tiebreak.

What a dragon can know: the enemy's length only from its segments in our 7x7 window
(a lower bound; exact when its whole body is in view, DragonView.complete). Its own
length exactly. Not whether either dragon is its team's longest.

Rules (trade_direction):
  - cfg.trade_enabled is on, and we are at most cfg.trade_max_length long (a long
    dragon of ours is probably one of the tiebreak candidates and is never traded);
  - the target is an enemy head (never a teammate) on the destination of one of our
    four steps (across portals too: WorldMap.nbr);
  - its known length (visible segments) is at least our length + cfg.trade_min_gain,
    and at least cfg.trade_min_enemy;
  - our team has at least cfg.trade_min_units dragons (a trade costs one of our lives:
    with 1 or 2 left it can end the game by elimination, lab/tight/VERSION.md);
  - at most cfg.trade_max_enemy_heads enemy heads are in view (0: no limit). In a crowd
    of enemy heads the enemy has lives to spare (swarm-like teams of 40-64 short dragons
    re-split at once), so a 1-for-1 trade only thins our own team;
  - the most valuable target wins (largest known enemy length), ties in N, E, S, W order.
Edge cases: no enemy head adjacent, or none worth it, returns None. The step is always
fatal for us by design; strategy takes it only from this function's answer.

Sprint trades (sprint_trade, used instead of trade_direction when cfg.sprint_attack is
on; cfg.trade_enabled stays the master switch for both): the same idea over a MOVE of
several steps (documentation/official/movement.md "Sprinting"). Nothing moves during
our turn, so an enemy head we can reach by a legal sprint is still there when we
arrive: the head-on is as certain as an adjacent one. Every step is simulated exactly
(cb/sprint.py: the pay rule, our own body as each step leaves it, pearls eaten on the
way, portals), and only tiles in the window are entered.
Rules:
  - we are at most cfg.sprint_attack_max_length long, and our team has at least
    cfg.sprint_min_units dragons;
  - at most cfg.sprint_max_enemy_heads enemy heads are in view (0: no limit);
  - giants (cfg.sprint_giant): a target whose known length is at least
    min(cfg.sprint_giant_length, 2 * our length + 10) relaxes the three gates above: any
    number of enemy heads in view (in a crowd only giants are targets), a team of
    cfg.sprint_giant_min_units dragons, and our length up to cfg.sprint_giant_max_length
    as long as the giant is at least 3x our length. Between strong bots the round-500
    tiebreak is the longest dragon, and a team of many short dragons loses little by
    spending one on a dragon many times its length;
  - the target is an enemy head whose known length is at least
    max(cfg.sprint_min_enemy, our length + cfg.sprint_min_gain); known length is its
    visible segment count, or with cfg.enemy_memory the larger of that and this
    dragon's remembered lower bound for its id (cb/enemies.py: bigger counts seen on
    earlier turns, and the trail bound that sees giants);
  - the path has at most min(cfg.sprint_max_steps, what we can pay) steps: a dragon
    of length L pays for L - 1 steps, plus one per pearl eaten on the way (a pearl
    detour is allowed); it never enters a teammate's head, another enemy's head or
    any body, and ends on the target's head;
  - search: best-first over body states (A*, the heuristic a BFS distance from the
    target over free visible tiles, which ignores our own moving body so it never
    overestimates), capped at cfg.sprint_max_nodes simulated steps and by
    budget.over_soft(); a search cut short returns the best found so far or None;
  - choice: the largest known enemy length, then the fewest steps, then the first
    directions in N, E, S, W order.
Approach (approach_target, cfg.giant_approach): a giant enemy head (as above) in view but
out of sprint reach is worth walking towards: a target on the reached tile next to its
head nearest to us, valued cfg.giant_approach_value / (distance + 1) against the pearl and
explore targets of cb/targets.py (a visible pearl is 1.0). Strategy trap-checks it like any
other target. Only a dragon that could sprint-trade with it (short, team of
cfg.sprint_giant_min_units) approaches. Next to its head, a later turn's sprint trade (or
its own step into us) takes it.
Edge cases: own_segments that do not start at our head (no history yet) are replaced
by the head alone, and our visible segments not in the list then count as static
bodies (conservative); an empty window or no qualifying head returns None.
"""
from heapq import heappop, heappush

from .geometry import DIRS
from .sprint import HEAD_ON, OK, advance
from .targets import KIND_APPROACH, Target


def trade_direction(world, snap, dragons: dict, cfg) -> int | None:
    """The direction of an adjacent enemy head worth a head-on trade, or None.
    See the module docstring for the rules."""
    if not cfg.trade_enabled:
        return None
    if snap.length > cfg.trade_max_length or snap.unit_count < cfg.trade_min_units:
        return None
    heads = {}
    for dv in dragons.values():
        if not dv.is_mine and dv.head is not None:
            heads[dv.head] = dv
    if not heads:
        return None
    if cfg.trade_max_enemy_heads and len(heads) > cfg.trade_max_enemy_heads:
        return None
    nbr = world.nbr
    base = snap.head * 4
    need = max(cfg.trade_min_enemy, snap.length + cfg.trade_min_gain)
    best, best_len = None, -1
    for d in DIRS:
        dest = nbr[base + d]
        dv = heads.get(dest) if dest >= 0 else None
        if dv is None:
            continue
        known = len(dv.parts)
        if known >= need and known > best_len:
            best, best_len = d, known
    return best



def sprint_trade(world, snap, dragons: dict, own_segments, cfg, budget=None, memory=None) -> list[int] | None:
    """The directions of the best certain (sprint) head-on with a worthwhile enemy head,
    or None. See the module docstring for the rules."""
    if not (cfg.trade_enabled and cfg.sprint_attack):
        return None
    length = snap.length
    short = length <= cfg.sprint_attack_max_length
    normal = short and snap.unit_count >= cfg.sprint_min_units
    giant = (cfg.sprint_giant and snap.unit_count >= cfg.sprint_giant_min_units
             and (short or length <= cfg.sprint_giant_max_length))
    if not (normal or giant):
        return None
    my_id = snap.my_id
    targets = []
    n_enemy = n_giant = 0
    need = max(cfg.sprint_min_enemy, length + cfg.sprint_min_gain)
    giant_at = min(cfg.sprint_giant_length, 2 * length + 10)
    rnd, keep = snap.round, cfg.enemy_memory_rounds
    for dv in dragons.values():
        if not dv.is_mine and dv.head is not None:
            n_enemy += 1
            known = memory.estimate(dv, rnd, keep) if memory is not None else len(dv.parts)
            if known < need:
                continue
            if giant and known >= giant_at and (short or known >= 3 * length):
                n_giant += 1
                targets.append((-known, dv.dragon_id, dv.head, True))
            elif normal:
                targets.append((-known, dv.dragon_id, dv.head, False))
    if not targets:
        return None
    if cfg.sprint_max_enemy_heads and n_enemy > cfg.sprint_max_enemy_heads:
        if not n_giant:
            return None
        targets = [t for t in targets if t[3]]     # a crowd: only a giant is worth a life
    visible = set(snap.visible)
    head = snap.head
    if not own_segments or own_segments[0] != head:
        own_segments = (head,)
    body = tuple(own_segments[:length])
    own = set(body)
    heads = {}
    blocked = set()
    for p in snap.parts:
        if p.dragon_id == my_id:
            if p.idx not in own:
                blocked.add(p.idx)
        else:
            blocked.add(p.idx)
            if p.is_head:
                heads[p.idx] = p.dragon_id
    pearl = world.pearl
    pearls = {i for i in visible if pearl[i]}
    max_steps = min(cfg.sprint_max_steps, length - 1 + len(pearls))
    if max_steps < 1:
        return None
    targets.sort()
    nbr = world.nbr
    nodes = [cfg.sprint_max_nodes]
    best = None                     # (-known, steps, dirs)
    for neg_known, did, thead, _ in targets:
        if best is not None and neg_known > best[0]:
            break                   # a longer target already has a path
        if nodes[0] <= 0 or (budget is not None and budget.over_soft()):
            break
        dist = _distances(nbr, thead, visible, blocked, max_steps)
        h0 = dist.get(head)
        if h0 is None or h0 > max_steps:
            continue
        found = _search(nbr, body, length, did, dist, h0, max_steps, len(pearls), blocked, heads,
                        pearls, visible, nodes, budget)
        if found is not None:
            key = (neg_known, len(found), found)
            if best is None or key < best:
                best = key
    return list(best[2]) if best is not None else None


def _distances(nbr, target: int, visible, blocked, limit: int) -> dict:
    """Steps from each visible tile to `target` over tiles holding no foreign segment
    (our own body is ignored: it moves), up to `limit`. Portals and kelp are symmetric,
    so the reverse BFS follows nbr forwards."""
    dist = {target: 0}
    frontier = [target]
    k = 0
    while frontier and k < limit:
        k += 1
        nxt = []
        for c in frontier:
            b = c * 4
            for p in nbr[b:b + 4]:
                if p >= 0 and p not in dist and p in visible and p not in blocked:
                    dist[p] = k
                    nxt.append(p)
        frontier = nxt
    return dist


def _search(nbr, body, length, target_id, dist, h0, max_steps, n_pearls, blocked, heads, pearls,
            visible, nodes, budget):
    """A* over (body, length, eaten) states from `body` to a head-on with target_id.
    Returns the shortest path found (ties: first in N, E, S, W order) or None.
    `nodes` is a one-element list of simulated steps left, shared across targets."""
    heap = [(h0, 0, 0, (), body, length, ())]
    seen = {}
    serial = 0
    best = None
    left = nodes[0]
    while heap:
        f, _, _, path, b, ln, eaten = heappop(heap)
        if best is not None and f > len(best):
            break                   # nothing left can reach the target in fewer steps
        k = len(path) + 1
        for d in DIRS:
            if left <= 0:
                break
            left -= 1
            if not left & 15 and budget is not None and budget.over_soft():
                left = 0
                break
            status, nb, nl, ne, victim = advance(nbr, b, ln, eaten, k, d, blocked, heads, pearls, visible)
            if status == OK:
                h = dist.get(nb[0])
                # one more step needs a paid segment each: nl - 2 more, plus uneaten pearls
                if h is None or k + h > max_steps or h > nl - 2 + n_pearls - len(ne):
                    continue
                key = (nb, nl, ne)
                if seen.get(key, 99) <= k:
                    continue
                seen[key] = k
                serial += 1
                heappush(heap, (k + h, -k, serial, path + (d,), nb, nl, ne))
            elif status == HEAD_ON and victim == target_id:
                cand = path + (d,)
                if best is None or (len(cand), cand) < (len(best), best):
                    best = cand
        if left <= 0:
            break
    nodes[0] = left
    return best


def approach_target(world, snap, dragons: dict, res, cfg, memory=None):
    """A Target next to the head of the nearest reachable giant enemy dragon in view, or
    None. `res` is this turn's pathing.bfs result. See the module docstring."""
    if not (cfg.giant_approach and cfg.trade_enabled and cfg.sprint_attack and cfg.sprint_giant):
        return None
    length = snap.length
    if length > cfg.sprint_attack_max_length or snap.unit_count < cfg.sprint_giant_min_units:
        return None
    giant_at = min(cfg.sprint_giant_length, 2 * length + 10)
    rnd, keep = snap.round, cfg.enemy_memory_rounds
    nbr = world.nbr
    dist = res.dist
    best, best_d = -1, 1 << 30
    for dv in dragons.values():
        if dv.is_mine or dv.head is None:
            continue
        known = memory.estimate(dv, rnd, keep) if memory is not None else len(dv.parts)
        if known < giant_at:
            continue
        b = dv.head * 4
        for p in nbr[b:b + 4]:
            d = dist.get(p) if p >= 0 else None
            if d is not None and 0 < d < best_d:
                best, best_d = p, d
    if best < 0:
        return None
    return Target(cfg.giant_approach_value / (best_d + 1.0), best, KIND_APPROACH, best_d, res.first[best])
