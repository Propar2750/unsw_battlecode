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
  - the target is an enemy head whose known length (visible segments) is at least
    max(cfg.sprint_min_enemy, our length + cfg.sprint_min_gain); while our team has
    fewer than cfg.sprint_small_team dragons (0: off) the gain is at least
    cfg.sprint_small_team_gain (claudeswarm1: a small team cannot spend lives);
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
Edge cases: own_segments that do not start at our head (no history yet) are replaced
by the head alone, and our visible segments not in the list then count as static
bodies (conservative); an empty window or no qualifying head returns None.
"""
from heapq import heappop, heappush

from .geometry import DIRS
from .sprint import HEAD_ON, OK, advance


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


def even_trade(world, snap, dragons: dict, cfg) -> int | None:
    """claudeswarm4 (cfg.safety_trade_first): the direction of an adjacent enemy head that is
    at least as long as we are, or None. The ladder teams step onto an adjacent head 35-64%
    of the time when equal and 73-88% when shorter, so a head next to ours that is not
    shorter will often take the trade anyway; taking it first makes the 1-for-1 certain and
    never costs us more length than it takes. "At least as long": its visible segment count,
    plus cfg.threat_hidden_extra when it is not wholly in view, is >= our length.
    Only while our team has at least cfg.safety_trade_min_units dragons (a trade by our last
    dragons can end the game by elimination). Ties: the longest known enemy, then N, E, S, W.
    Edge cases: cfg.trade_enabled off, no adjacent enemy head, or only shorter ones: None."""
    if not cfg.trade_enabled or not cfg.safety_trade_first or snap.unit_count < cfg.safety_trade_min_units:
        return None
    heads = {}
    for dv in dragons.values():
        if not dv.is_mine and dv.head is not None:
            heads[dv.head] = dv
    if not heads:
        return None
    nbr = world.nbr
    base = snap.head * 4
    best, best_len = None, -1
    for d in DIRS:
        dest = nbr[base + d]
        dv = heads.get(dest) if dest >= 0 else None
        if dv is None:
            continue
        known = len(dv.parts)
        est = known if dv.complete else known + cfg.threat_hidden_extra
        if est >= snap.length and known > best_len:
            best, best_len = d, known
    return best


def sprint_trade(world, snap, dragons: dict, own_segments, cfg, budget=None) -> list[int] | None:
    """The directions of the best certain (sprint) head-on with a worthwhile enemy head,
    or None. See the module docstring for the rules."""
    if not (cfg.trade_enabled and cfg.sprint_attack):
        return None
    length = snap.length
    if length > cfg.sprint_attack_max_length or snap.unit_count < cfg.sprint_min_units:
        return None
    targets = []
    n_enemy = 0
    gain = cfg.sprint_min_gain
    if snap.unit_count < cfg.sprint_small_team:
        gain = max(gain, cfg.sprint_small_team_gain)
    need = max(cfg.sprint_min_enemy, length + gain)
    for dv in dragons.values():
        if not dv.is_mine and dv.head is not None:
            n_enemy += 1
            known = len(dv.parts)
            if known >= need:
                targets.append((-known, dv.dragon_id, dv.head))
    if not targets:
        return None
    if cfg.sprint_max_enemy_heads and n_enemy > cfg.sprint_max_enemy_heads:
        return None
    return _best_sprint(world, snap, own_segments, targets, cfg, budget)


def guard_trade(world, snap, dragons: dict, own_segments, cfg, guard_heads, budget=None) -> list[int] | None:
    """The directions of a certain (sprint) head-on with one of the enemy heads in
    `guard_heads` (tiles), or None: the bodyguard's trade (claudeswarm2, cb/swarm.py
    guard_targets picks the enemy heads that threaten our champion).

    Unlike sprint_trade there is no length gate on either side and no crowd or team-size
    gate: an enemy that can sprint onto the champion's head is worth any one of our
    dragons (the champion is the round-500 tiebreak). cfg.trade_enabled and
    cfg.sprint_attack stay the master switches. Targets are ranked like sprint_trade's
    (the longest known enemy first, then the fewest steps); the path rules and the
    search are the same (_best_sprint).
    Edge cases: an empty `guard_heads`, or a tile in it that holds no enemy head this
    turn, gives no target; a dragon of length 2 can still trade an adjacent head (one
    step costs nothing)."""
    if not (cfg.trade_enabled and cfg.sprint_attack) or not guard_heads:
        return None
    targets = []
    for dv in dragons.values():
        if not dv.is_mine and dv.head is not None and dv.head in guard_heads:
            targets.append((-len(dv.parts), dv.dragon_id, dv.head))
    if not targets:
        return None
    return _best_sprint(world, snap, own_segments, targets, cfg, budget)


def _best_sprint(world, snap, own_segments, targets: list, cfg, budget=None) -> list[int] | None:
    """The best certain sprint head-on with one of `targets` ((-known length, id, head
    tile) tuples), or None; the shared search of sprint_trade and guard_trade (see the
    module docstring for the path rules and the choice)."""
    length = snap.length
    my_id = snap.my_id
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
    for neg_known, did, thead in targets:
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
