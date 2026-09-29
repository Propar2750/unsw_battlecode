"""Defence against sprint head-ons (copied from claudebot12 at f112e7d; claudeswarm2 adds the
champion's own gate, see defence_threats and decoy_split): which tiles a shorter enemy could sprint its head
onto before our next turn, and the decoy split for when every good step is one of them.

Why (documentation/official/movement.md, execution-order.md): a dragon may MOVE up to
E - 1 steps in one turn (k steps cost k - 1 segments), and a head moving onto another
head kills both. Between two of our turns every other living dragon acts exactly once.
At round 500 the longest living dragon wins, so an enemy SHORTER than our long dragon
gains by sprinting onto its head (bots/gptbot/combat.py does exactly this, up to 12
steps; botv3's safety.enemy_check guards against 1- and 2-step sprints).
movement.py only knows the 1-step neighbours of enemy heads (Occupancy.risky_tiles).

Use (strategy.decide, only for a dragon at least cfg.threat_min_length long: a valuable
dragon; a short one loses little and the defence costs it food and room):
  - a SAFE first step onto a threatened tile becomes RISKY (mark_steps), so it is only
    taken when no SAFE step survives the trap check. The survival flood does NOT treat
    threatened tiles as walls (lab-notes/guard.md: filtering steps near enemy heads cost
    the bench 88-106);
  - a voluntary split never happens while our head is threatened (we would stand still);
  - decoy_split (cfg.threat_split): when every survivable step is threatened, split
    off all but 2 segments so the enemy can only trade with a 2-long head while the bulk
    lives on as the child, whose head is at our old tail (botv3's HEAD split for dragons
    >= 7; here for dragons >= cfg.threat_split_min_length, with the child's head well
    clear of every enemy head). This is the part that matters: gptbot's attackers strike
    from 1-2 tiles, where every step we have is in reach and the marking changes nothing.

What a dragon can know: enemy lengths only from their segments in our 7x7 window (a
lower bound, exact when the whole body is in view: DragonView.complete); the board
only inside the window, so every sprint is traced over visible tiles only.
"""
from .geometry import manhattan
from .movement import split_child_viable, split_legal
from .split import reserve_blocks

LAST_ROUND = 499   # rounds are 0-indexed; after our turn in it only higher ids act


def sprint_threats(world, snap, dragons: dict, occ, own_segments: list[int], cfg,
                   budget=None, min_gain: int | None = None, max_steps: int | None = None,
                   pearl_seen: bool | None = None, max_nodes: int | None = None) -> dict[int, int]:
    """Tiles an enemy head could reach by a sprint before our next turn, mapped to the
    known length of the shortest such enemy.

    min_gain, max_steps, pearl_seen and max_nodes replace cfg.threat_min_gain,
    cfg.threat_max_steps, cfg.threat_pearl_seen and cfg.threat_max_nodes when given
    (claudeswarm4's head safety, near_threats: every enemy not longer than us, 2 steps).

    An enemy dragon counts when:
      - it is not ours (teammates never count) and its head is in view;
      - it acts before our next turn: in round LAST_ROUND a lower-id enemy does not;
      - it gains by the head-on: its known length E = len(dv.parts) (exact when
        dv.complete, else a lower bound) is at most snap.length - cfg.threat_min_gain.
    Its reach is R = min(cfg.threat_max_steps, E_est - 1 + cfg.threat_pearl_slack), with
    E_est = E when complete, else E + cfg.threat_hidden_extra (unseen segments pay for
    more steps; a pearl eaten on the way pays for one more). With cfg.threat_pearl_seen
    the pearl slack only counts once the BFS has passed a remembered pearl (world.pearl)
    within the reach it has so far (E_est - 1 steps without one).

    Distances are BFS steps from its head over world.nbr (portals and wrap; kelp and
    unlinked portals stop it) through tiles of this turn's window (occ.visible, else
    snap.visible) that hold no dragon part seen this turn, except our own tail (we
    vacate it when we move) and the enemy's own confirmed tail (dv.tail). Our own
    segments outside the window do not matter: the BFS never leaves the window.
    A tile at distance <= R is threatened. Our current head tile is a body tile, never
    entered, but it is threatened when a neighbour of it is at distance <= R - 1 (for
    callers that stand still: a split).

    Edge cases: snap.length - threat_min_gain < 2 or no qualifying enemy gives {}; an
    enemy with R < 1 is skipped; own_segments shorter than snap.length (unknown tail)
    frees nothing of ours; tiny maps whose window repeats tiles work (sets).
    Cost: at most cfg.threat_max_nodes expanded tiles over all enemies (each expansion
    is a few set lookups over 4 neighbours), stopped early when budget.over_soft().
    """
    out: dict[int, int] = {}
    gain = cfg.threat_min_gain if min_gain is None else min_gain
    cap_steps = cfg.threat_max_steps if max_steps is None else max_steps
    only_seen = cfg.threat_pearl_seen if pearl_seen is None else pearl_seen
    max_len = snap.length - gain
    if max_len < 2:
        return out
    last = snap.round >= LAST_ROUND
    my_id = snap.my_id
    enemies = []
    for dv in dragons.values():
        if dv.is_mine or dv.head is None or (last and dv.dragon_id < my_id):
            continue
        e = len(dv.parts)
        if e > max_len:
            continue
        est = e if dv.complete else e + cfg.threat_hidden_extra
        reach = min(cap_steps, est - 1 + cfg.threat_pearl_slack)
        base = min(reach, est - 1) if only_seen else reach
        if reach >= 1:
            enemies.append((e, base, reach, dv))
    if not enemies:
        return out
    vis = occ.visible or set(snap.visible)
    walls = {p.idx for p in snap.parts}
    if own_segments and len(own_segments) == snap.length:
        walls.discard(own_segments[-1])
    open_tiles = vis - walls
    nbr = world.nbr
    head = snap.head
    head_nbrs = [n for n in nbr[head * 4:head * 4 + 4] if n >= 0]
    left = cfg.threat_max_nodes if max_nodes is None else max_nodes
    pearl = world.pearl
    for e, stop, reach, dv in sorted(enemies, key=lambda x: x[0]):
        if left <= 0 or (budget is not None and budget.over_soft()):
            break
        free = open_tiles
        if dv.tail is not None and dv.tail in vis:
            free = open_tiles | {dv.tail}
        dist = {dv.head: 0}
        frontier = [dv.head]
        step = 0
        while frontier and step < stop and left > 0:
            step += 1
            nxt_frontier = []
            push = nxt_frontier.append
            for cur in frontier:
                left -= 1
                for nxt in nbr[cur * 4:cur * 4 + 4]:
                    if nxt in free and nxt not in dist:
                        dist[nxt] = step
                        push(nxt)
                        if stop < reach and pearl[nxt]:
                            stop = reach      # a pearl on the way pays for the slack
            frontier = nxt_frontier
        for idx in dist:
            if idx != dv.head and out.get(idx, max_len + 1) > e:
                out[idx] = e
        for n in head_nbrs:
            d = dist.get(n)
            if d is not None and d < stop and out.get(head, max_len + 1) > e:
                out[head] = e
    return out


def defence_threats(world, snap, dragons: dict, occ, own_segments: list[int], cfg,
                    budget=None, champion: bool = False) -> dict[int, int]:
    """sprint_threats when this dragon defends (cfg.threat_defence and snap.length >=
    cfg.threat_min_length, or `champion` with cfg.champion_threat: claudeswarm2's merge
    champion defends at any length), else {}: a short dragon's loss is small, and the
    defence costs it food and room (lab-notes/guard.md)."""
    if not cfg.threat_defence:
        return {}
    if snap.length < cfg.threat_min_length and not (champion and cfg.champion_threat):
        return {}
    return sprint_threats(world, snap, dragons, occ, own_segments, cfg, budget)


def near_threats(world, snap, dragons: dict, occ, own_segments: list[int], cfg,
                 budget=None, any_length: bool = False) -> dict[int, int]:
    """claudeswarm4 head safety (cfg.safety_enabled; docs/ladder-analysis-2026-09-29.md): the
    tiles an enemy head not longer than us could take by a step or a short sprint
    (cfg.safety_reach, 2) before our next turn, mapped as sprint_threats maps them. Any length
    of ours: the ladder teams step onto an adjacent head 73-88% of the time when they are the
    shorter and 35-64% when equal (10-35% when longer), and sprint 2-3 tiles to do it.
    An enemy counts when its visible segment count is at most our length (an enemy not wholly
    in view is judged by what we see: unknown counts as not longer); the pearl slack only
    counts with a remembered pearl on the way (a 2-long enemy reaches 1 tile without one).
    {} when cfg.safety_enabled is off or cfg.safety_reach < 1. Cost: at most
    cfg.safety_max_nodes expanded tiles.
    any_length (the protected grower, cfg.champion_avoid_all): every enemy counts, longer
    ones too (docs/ladder-analysis-2: strong teams dive 28-44% of the time even when longer)."""
    if not cfg.safety_enabled or cfg.safety_reach < 1:
        return {}
    return sprint_threats(world, snap, dragons, occ, own_segments, cfg, budget,
                          min_gain=-(1 << 20) if any_length else 0,
                          max_steps=cfg.safety_reach, pearl_seen=True, max_nodes=cfg.safety_max_nodes)


def mark_steps(steps: list[tuple[int, int, int]], threats: dict[int, int], safe: int,
               risky: int) -> list[tuple[int, int, int]]:
    """first_steps' (status, direction, destination) list with every `safe` step whose
    destination is threatened turned `risky`. BLOCKED and RISKY steps are unchanged.
    Empty `threats` returns `steps` itself."""
    if not threats:
        return steps
    return [(risky if s == safe and dest in threats else s, d, dest) for s, d, dest in steps]


def decoy_split(world, occ, snap, segments: list[int], cfg, threats: dict[int, int],
                open_steps, safe_dirs, enemy_heads, budget=None, min_length: int | None = None) -> int:
    """Segments to split off as a decoy against a sprint head-on, or 0.

    Returns snap.length - 2 (the parent keeps its head and one segment, the child is our
    rear, its head on our current tail) when all of these hold:
      - cfg.threat_split is on and snap.length >= cfg.threat_split_min_length;
      - some step survives the trap check (`safe_dirs`), and every one of them leads
        onto a threatened tile (open_steps: (status, d, dest)). An all-trapped turn is
        left to strategy's pocket ranking: there the pocket, not the enemy, is the
        danger (tests/test_regressions.py, schooltime r180);
      - `segments` is our whole body (the child's head must be known), that head (our
        tail) is not threatened and is at least cfg.threat_split_child_clear tiles
        (torus Manhattan) from every head in `enemy_heads`;
      - the split is legal (movement.split_legal) and the unit reserve allows it
        (split.reserve_blocks);
      - the child is viable (movement.split_child_viable, the voluntary split's margins).
    `min_length` (claudeswarm2: the merge's champion passes cfg.champion_split_min_length)
    replaces cfg.threat_split_min_length when given.
    Edge cases: no threats, or length < 4, gives 0.
    """
    length = snap.length
    if min_length is None:
        min_length = cfg.threat_split_min_length
    if not threats or not cfg.threat_split or length < max(4, min_length):
        return 0
    if not safe_dirs:
        return 0
    safe = set(safe_dirs)
    if any(d in safe and dest not in threats for _, d, dest in open_steps):
        return 0
    if len(segments) != length or segments[-1] in threats:
        return 0
    tail = segments[-1]
    clear = cfg.threat_split_child_clear
    if clear > 0 and any(manhattan(tail, h, snap.w, snap.h) < clear for h in enemy_heads):
        return 0
    k = length - 2
    if not split_legal(length, k, snap.unit_count, snap.unit_limit) or reserve_blocks(snap, cfg):
        return 0
    if not split_child_viable(world, occ, segments, k, cfg.split_child_margin, cfg.trap_fill_cap,
                              cfg.trap_tail_slack, cfg.split_child_exits, budget,
                              cfg.crowd_child_exits_unseen or None):
        return 0
    return k
