"""Corridor harvest (feat/c10-sacrifice): eating the pearls of a dead-end pocket.

The trap check (movement.after_path) never lets a dragon target a pearl at the end of
a dead end: at the end it has no room. stronghold/trauma have 7-tile dead-end corridors
of every-round pearl tiles; botv3 walks in (one pearl a step), then splits off all but
2 at the end: the child, its head on the old tail outside the corridor, walks out with
the pearls, the 2 left at the front die. Net: pearls - 2 per visit.

harvest_ok says whether such a visit is worth it and survivable; the exit is
split.emergency_choice's sacrifice (cfg.emergency_sacrifice_front) at the dead end.
harvest_step finds a pocket step next to our head that passes harvest_ok, for the turns
where the BFS never looks into the pocket (its first step fails the trap check).
"""
from .geometry import DIRS, manhattan
from .movement import (SAFE, child_occupancy, classify_step, flood, future_state, pearl_at, split_legal)
from .pathing import bfs, path_to
from .split import emergency_allowed

_BIG = 1 << 20


class _Future:
    """The fields of a snapshot split.emergency_allowed reads, at the end of a path."""
    __slots__ = ("length", "unit_count", "unit_limit", "round")

    def __init__(self, length, unit_count, unit_limit, rnd):
        self.length, self.unit_count, self.unit_limit, self.round = length, unit_count, unit_limit, rnd


def dead_end_pocket(world, chain: list[int], max_depth: int):
    """(tiles, mouth) of the largest dead-end pocket around chain[0], or None.

    `chain` starts at the pocket's far end and walks back the way we come in (the path
    reversed, then our head and body). For j = 1, 2, ... the mouth is chain[j]: a flood
    from chain[0] over open edges (world.nbr: kelp and unlinked portals closed, unknown
    edges open) that never enters the mouth must run dry with at most `max_depth` tiles.
    The last j that closes wins; the first that does not ends the search. Bodies are
    ignored (they move); unseen space counts as open, so a pocket is always one whose
    walls we have seen. Cost: at most max_depth floods of max_depth + 1 tiles.
    """
    nbr = world.nbr
    best = None
    for j in range(1, min(len(chain), max_depth + 1)):
        mouth = chain[j]
        if mouth < 0 or mouth == chain[0]:
            break
        seen = {chain[0]}
        stack = [chain[0]]
        closed = True
        while stack and closed:
            cur = stack.pop()
            for n in nbr[cur * 4:cur * 4 + 4]:
                if n < 0 or n == mouth or n in seen:
                    continue
                seen.add(n)
                if len(seen) > max_depth:
                    closed = False
                    break
                stack.append(n)
        if not closed:
            break
        best = (seen, mouth)
    return best


def harvest_ok(world, occ, snap, dragons, segments: list[int], path: list[int], cfg, min_net=None,
               budget=None) -> bool:
    """Whether following `path` (tiles, start excluded, as movement.after_path takes it)
    into a dead-end pocket to eat its pearls pays and can be left alive. All must hold:
      - our whole body is known (the child of the exit split is our rear)
      - the path end lies in a dead-end pocket of at most cfg.harvest_max_depth tiles
        (dead_end_pocket along the path and our body)
      - pearls in the pocket (pearl_at when we have walked the path: seen, or a spawn
        due by then) - 2 >= min_net (default cfg.harvest_min_net): the exit costs the 2
        segments left at the front
      - an emergency split will be legal at the end, with the length we will have there
        (split.emergency_allowed: below the unit limit, the unit reserve; length >= 4)
      - the tile our tail will be on at the end (the child's head) has a SAFE step whose
        flood, with the pocket closed, reaches child length + cfg.harvest_child_margin
        pearl-free tiles (or the child's tail, or runs open)
      - no enemy head within cfg.harvest_enemy_radius (Manhattan) of the pocket mouth
      - no enemy part, and fewer than cfg.harvest_max_per_farm of our other dragons,
        inside the pocket or within 2 tiles of its mouth; no remembered body in it
    Edge cases: an empty path is False; a pocket that holds our tail at the end (a
    short dragon) closes nothing for the child (its head is inside).
    """
    if not path or len(segments) != snap.length:
        return False
    w, h = world.w, world.h
    chain = path[::-1] + [snap.head] + segments[1:]
    pocket = dead_end_pocket(world, chain, cfg.harvest_max_depth)
    if pocket is None:
        return False
    tiles, mouth = pocket
    if occ.remembered and not occ.remembered.isdisjoint(tiles):
        return False
    radius = cfg.harvest_enemy_radius
    team = 0
    for dv in dragons.values():
        if dv.dragon_id == snap.my_id:
            continue
        if not dv.is_mine and dv.head is not None and manhattan(dv.head, mouth, w, h) <= radius:
            return False
        if any(p in tiles or manhattan(p, mouth, w, h) <= 2 for p in dv.parts):
            if not dv.is_mine:
                return False
            team += 1
    if team >= cfg.harvest_max_per_farm:
        return False
    k = len(path)
    now = occ.now
    pearls = 0
    for t in tiles:
        pearls += pearl_at(world, t, now + k)
    if pearls - 2 < (cfg.harvest_min_net if min_net is None else min_net):
        return False
    future, segs, new_len = future_state(world, occ, segments, snap.length, path)
    if (len(segs) != new_len or not split_legal(new_len, new_len - 2, snap.unit_count, snap.unit_limit)
            or not emergency_allowed(_Future(new_len, snap.unit_count, snap.unit_limit, now + k), cfg)):
        return False
    child = new_len - 2
    cocc = child_occupancy(future, segs, child)
    head = segs[-1]
    want = segs[-child]
    if head not in tiles:
        # the child leaves through the mouth: the pocket (its own rear included, which
        # the flood would otherwise follow back in as it frees) is no room
        vac = cocc.vacate
        for t in tiles:
            vac[t] = _BIG
        if want in tiles:
            want = None
    need = child + cfg.harvest_child_margin
    for d in DIRS:
        status, dest = classify_step(world, cocc, head, d, 1)
        if status != SAFE:
            continue
        count, room, slack, is_open = flood(world, cocc, dest, 1, need, cfg.trap_fill_cap, want, budget, True)
        if room >= need or is_open or slack >= cfg.trap_tail_slack:
            return True
    return False


def harvest_step(world, occ, snap, dragons, segments: list[int], open_steps, safe_dirs, cfg, min_net=None,
                 budget=None):
    """A SAFE first step that failed the trap check (a pocket) but leads into a dead end
    worth harvesting (harvest_ok on the path to the deepest tile a small BFS through that
    step reaches), or None. Cost: one BFS of 2 * cfg.harvest_max_depth nodes per such step.
    """
    head = snap.head
    for s, d, _ in open_steps:
        if s != SAFE or d in safe_dirs:
            continue
        res = bfs(world, occ, head, 2 * cfg.harvest_max_depth, allowed_first=(d,))
        if res.exhausted or not res.order:
            continue
        path = path_to(world, res, res.order[-1])
        if path and harvest_ok(world, occ, snap, dragons, segments, path, cfg, min_net, budget):
            return d
    return None
