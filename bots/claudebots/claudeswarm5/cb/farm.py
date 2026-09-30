"""Every-round tile farming (claudeswarm3).

Some maps hide their food in "hot" tiles (spawn range 1-1: a pearl every round the tile
is free; world.WorldMap.note_countdowns learns them from the countdowns in view) lined up
in 1-wide dead-end corridors (trauma, stronghold: two 7-tile corridors hold 12 of them,
the rest of the map spawns once in ~100 rounds per tile). The ordinary trap check never
enters such a corridor: it is a pocket smaller than the dragon will be once it has eaten
its way in. botv3 wins those maps by doing exactly that: it walks in, eats a pearl per
step, and at the dead end splits so that the parent keeps 2 segments (which die there)
and the child, the rest of the body with its head on the old tail, walks out facing
away. The split reverses the dragon for free; each trip is worth ~7 pearls - 2.

This module decides:
  - eligible: whether this dragon may farm at all this turn (role, unit slots, length)
  - pocket: the static dead end behind one step (kelp and the map only, never-seen tiles
    counted but not expanded, as the survival flood does), its hot tiles and food (hot
    tiles and probable pearls), and whether a dragon part other than ours was seen in it
  - farm_steps: which of this turn's open steps (that failed the trap check) lead into a
    farm pocket: closed within cfg.farm_max_pocket tiles, at least cfg.farm_min_hot hot
    tiles or cfg.farm_min_food food (1 once we are farming: the corridor's last tiles),
    nothing else in it, and no teammate's claim on it (comms.Gossip.farm_blocked)
  - pocket_target: whether a pearl target whose path fails the after-path trap check lies
    in such a pocket (trauma's maze: hundreds of pearls pile up in small dead ends that
    the trap check never enters), so it may be walked to all the same
  - farm_split: the exit split (keep 2 at the front, the child takes the rest), when it is
    legal and the child has a way out
  - approach: the nearest hot tile the BFS reaches, to walk towards (its path ends in a
    pocket, so the ordinary after-path trap check would refuse it)
strategy.py wires these into the pipeline; movement.py still owns every legality check.

One farmer per corridor: a dragon that approaches or enters claims the corridor over sonar
(comms T_HOT with the claimant's id and length; F_INSIDE once inside), and the others keep
away while that claim is fresh (a second dragon in a 1-wide dead end blocks the first
one's way out, and both die there).
"""
from .movement import SAFE, pearl_at, split_child_viable, split_legal
from .world import SPAWN_NEVER, SPAWN_YES, part_id


def lean_map(cfg, world, gossip=None) -> bool:
    """Whether this is a lean map (claudeswarm3): the food comes from few tiles (and the
    pearls pile up in the dead ends of mazes, which farming harvests), so the team keeps
    few, long dragons (strategy: no voluntary split once the team has cfg.farm_lean_units
    dragons). True when cfg.farm_lean_units > 0 and either a teammate said so (gossip.lean,
    from the F_LEAN flag of a T_HOT or T_CHAMP word; a split child learns it that way) or
    at most cfg.farm_lean_fraction of the tiles we have seen (at least cfg.scarce_min_seen
    of them) can spawn at all. Official maps: trauma 12%, schooltime 14%, dilemma 17%,
    stronghold 18%, autarky 19% (the maps botv3 beat claudeswarm2 on); devil 34%, the rest
    and every bench map 35% or more.
    Sticky: once True it is recorded in the gossip (and sent on)."""
    if cfg.farm_lean_units <= 0:
        return False
    if gossip is not None and gossip.lean:
        return True
    spawns = world.spawns
    yes = spawns.count(SPAWN_YES)
    n = yes + spawns.count(SPAWN_NEVER)
    if n < cfg.scarce_min_seen or yes > cfg.farm_lean_fraction * n:
        return False
    if gossip is not None:
        gossip.lean = True
    return True


def eligible(cfg, snap, role_feeder: bool) -> bool:
    """Whether this dragon may farm this turn: cfg.farm_enabled, not a merge feeder nor
    the merge's champion (`role_feeder` is True for both: the champion's exit split would
    hand its body to a new process with a new id, and the feeders on their way lose it;
    trauma: a 14-long champion fed from 7 farm-split down to 3), at least cfg.farm_min_length long, and at least cfg.farm_unit_slack free unit slots (the
    exit split needs one; a team at the unit limit cannot split and the farmer would die
    at the dead end), and not on a small map (cfg.small_map_active) unless
    cfg.farm_small_maps: there elimination decides and every unit counts.
    Edge cases: a unit_limit <= 0 (malformed) is read as 64."""
    if not cfg.farm_enabled or role_feeder or snap.length < cfg.farm_min_length:
        return False
    if cfg.small_map_active and not cfg.farm_small_maps:
        return False
    limit = snap.unit_limit if snap.unit_limit > 0 else 64
    return snap.unit_count + cfg.farm_unit_slack <= limit


def pocket(world, start: int, head: int, cap: int, my_id: int, now: int, recent: int):
    """The static region reachable from `start` without passing `head` (our head tile):
    (tiles, hot, closed, busy, food).

    tiles   the tiles found, `start` first, in BFS order over world.nbr (kelp, portals and
            the wrap as known; an unknown edge is open, as everywhere in world)
    hot     how many of them are hot (world.hot)
    food    how many of them are hot or probably hold a pearl now (movement.pearl_at)
    closed  True when the region ran out within `cap` tiles: a dead end behind `start`.
            A never-seen tile is counted but not expanded (its edges are unknown), as the
            survival flood does, so a corridor seen only up to the edge of our window is
            closed at its first unseen tile.
    busy    a dragon part other than ours was seen on one of the tiles within the last
            `recent` rounds (world.occ / occ_seen): someone else is in there, or was
    Edge cases: start == head or start < 0 gives ([], 0, False, False, 0); cap < 1 gives an
    open region. Only the map is used: bodies block nothing here (the corridor is judged,
    not this turn's traffic, which the pipeline's own checks handle)."""
    if start < 0 or start == head:
        return [], 0, False, False, 0
    nbr, hot, last_seen = world.nbr, world.hot, world.last_seen
    pearl, next_spawn = world.pearl, world.next_spawn
    occ, occ_seen = world.occ, world.occ_seen
    seen = {head, start}
    tiles = [start]
    nhot = food = 0
    busy = False
    qi = 0
    while qi < len(tiles):
        if len(tiles) > cap:
            return tiles, nhot, False, busy, food
        cur = tiles[qi]
        qi += 1
        if hot[cur]:
            nhot += 1
            food += 1
        elif pearl[cur] or 0 < next_spawn[cur] <= now and last_seen[cur] < next_spawn[cur]:
            food += 1
        packed = occ[cur]
        if packed and occ_seen[cur] >= now - recent and part_id(packed) != my_id:
            busy = True
        if last_seen[cur] < 0:
            continue
        base = cur * 4
        for nxt in nbr[base:base + 4]:
            if nxt >= 0 and nxt not in seen:
                seen.add(nxt)
                tiles.append(nxt)
    return tiles, nhot, len(tiles) <= cap, busy, food


def qualifies(cfg, nhot: int, food: int, active: bool) -> bool:
    """Whether a closed, quiet pocket is worth farming: at least cfg.farm_min_hot hot tiles
    or cfg.farm_min_food food (hot tiles and pearls), or, when `active` (already farming),
    any food at all. The exit split costs 2 segments (and a unit for a turn), so a pocket
    of fewer pearls than about 4 is not worth it unless it refills every round."""
    if active:
        return food > 0
    return nhot >= cfg.farm_min_hot or food >= cfg.farm_min_food


def farm_steps(world, snap, candidates, cfg, active: bool, gossip=None) -> list:
    """The candidate steps that lead into a farm pocket, as (d, dest, tiles, hot), steps
    whose destination holds a pearl first (then in the given order).

    candidates are (status, d, dest) steps that are open but failed the trap check; only
    SAFE ones are considered (a RISKY step may meet a head). A step qualifies when its
    pocket (see pocket, cap cfg.farm_max_pocket) is closed, not busy, worth it (qualifies:
    hot tiles or food; any food when `active`, already farming), and no teammate's claim
    blocks it (gossip.farm_blocked on the first hot tile of the pocket, when it has one;
    gossip None: no claims).
    Edge cases: no candidates returns [] without a search."""
    if not candidates:
        return []
    now = snap.round
    out = []
    for status, d, dest in candidates:
        if status != SAFE:
            continue
        tiles, nhot, closed, busy, food = pocket(world, dest, snap.head, cfg.farm_max_pocket, snap.my_id, now,
                                                 cfg.farm_recent)
        if not closed or busy or not qualifies(cfg, nhot, food, active):
            continue
        if gossip is not None and not active and nhot:
            first_hot = next(t for t in tiles if world.hot[t])
            if gossip.farm_blocked(first_hot, snap.my_id, snap.length, now):
                continue
        out.append((d, dest, tiles, nhot))
    out.sort(key=lambda s: -pearl_at(world, s[1], now))
    return out


def pocket_target(world, path, snap, cfg, gossip=None) -> bool:
    """Whether the end of `path` (tiles, start excluded, the target last) lies in a farm
    pocket, so that a target whose path fails the after-path trap check may be walked to
    anyway (the step into the pocket is then a farm step, farm_steps).

    Walking back from the target, the pocket behind path[j] (entered from path[j-1], our
    head for j = 0) grows until it is no longer closed within cfg.farm_max_pocket tiles;
    the last closed one is the pocket, and it must be quiet (not busy) and worth it
    (qualifies, not active) and, when it holds a hot tile, not claimed by a teammate.
    Edge cases: an empty path, or a target whose own pocket is open, is False (one small
    search in that common case)."""
    if not path:
        return False
    now, head = snap.round, snap.head
    best = None
    for j in range(len(path) - 1, -1, -1):
        res = pocket(world, path[j], path[j - 1] if j else head, cfg.farm_max_pocket, snap.my_id, now,
                     cfg.farm_recent)
        if not res[2]:
            break
        best = res
    if best is None:
        return False
    tiles, nhot, _closed, busy, food = best
    if busy or not qualifies(cfg, nhot, food, False):
        return False
    if gossip is not None and nhot:
        first_hot = next(t for t in tiles if world.hot[t])
        if gossip.farm_blocked(first_hot, snap.my_id, snap.length, now):
            return False
    return True


def farm_split(world, occ, snap, segments, cfg, budget=None) -> int:
    """The exit split at a farm pocket's end: SPLIT length - 2 (the parent keeps 2 at the
    front, which die there; the child, the rest of us with its head on our tail, walks
    out facing away), or 0 when that is not legal (movement.split_legal: length >= 4, a
    free unit slot) or, with our whole body known (len(segments) == length), when the
    child would have no safe, survivable first step (movement.split_child_viable, one
    exit, margin cfg.split_child_margin): then the caller's ordinary emergency rules
    decide instead. With the body not fully known the split is made anyway: it is only
    asked for when every step is fatal or leads nowhere."""
    length = snap.length
    k = length - 2
    if not split_legal(length, k, snap.unit_count, snap.unit_limit):
        return 0
    if len(segments) == length and not split_child_viable(
            world, occ, segments, k, cfg.split_child_margin, cfg.trap_fill_cap, cfg.trap_tail_slack, 1, budget):
        return 0
    return k


def approach(world, res, snap, cfg, gossip=None) -> int:
    """The hot tile to walk towards this turn, or -1: among world.hot_tiles, the one the
    BFS (`res`) reached nearest, at most cfg.farm_approach_dist steps away, that will
    probably hold a pearl when we get there (movement.pearl_at) and that no teammate's
    claim blocks (gossip.farm_blocked). Ties keep the order the tiles were found in.
    Edge cases: no hot tiles or an empty BFS gives -1; our own head tile is skipped."""
    tiles = world.hot_tiles
    if not tiles:
        return -1
    dist = res.dist
    now = snap.round
    best, best_d = -1, cfg.farm_approach_dist + 1
    for t in tiles:
        d = dist.get(t)
        if d is None or d <= 0 or d >= best_d:
            continue
        if not pearl_at(world, t, now + d - 1):
            continue
        if gossip is not None and gossip.farm_blocked(t, snap.my_id, snap.length, now):
            continue
        best, best_d = t, d
    return best
