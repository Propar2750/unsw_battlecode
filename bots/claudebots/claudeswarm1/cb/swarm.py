"""The swarm's team play (claudeswarm1): spreading out to explore.

Every dragon runs this alone; the only shared knowledge is what it sees in its window
and what arrives over sonar (cb/comms.py). This module turns that into small per-turn
tables and decisions the pipeline in strategy.py consumes. It never decides whether a
move is legal or survivable: movement.py does.

Exploration spread (spread_tables, used by targets.score_targets):
  - teammates in view repel: a pearl a teammate head is strictly closer to (Manhattan,
    ignoring walls, within cfg.spread_team_radius) is probably theirs, and an explore
    target next to a teammate head will be explored by it;
  - each dragon prefers one side of the map (sector_dir: by id, so split siblings,
    whose ids are consecutive, head different ways; rotating every
    cfg.spread_sector_period rounds so nobody presses against one wall all game).
"""
from .geometry import signed_delta


def sector_dir(my_id: int, rnd: int, period: int) -> int:
    """The direction (N, E, S, W = 0..3) this dragon prefers to explore this round:
    (my_id + rnd // period) mod 4; period <= 0 never rotates."""
    turn = rnd // period if period > 0 else 0
    return (my_id + turn) & 3


def team_heads(dragons: dict, my_id: int, limit: int) -> list[int]:
    """Head tiles of our other dragons in view (at most `limit`, in dict order; limit <= 0
    gives none)."""
    out = []
    if limit <= 0:
        return out
    for dv in dragons.values():
        if dv.is_mine and dv.dragon_id != my_id and dv.head is not None:
            out.append(dv.head)
            if len(out) >= limit:
                break
    return out


def spread_tables(cfg, snap, heads: list[int]):
    """(near, sector, on_x) for targets.score_targets, or None when cfg.spread_enabled is off.

    near    dict tile -> Manhattan distance (wrapped, ignoring walls) to the nearest head
            in `heads`, for tiles within cfg.spread_team_radius of one (empty with no heads)
    sector  per-column (on_x) or per-row factor for explore targets: 1 + cfg.spread_sector_bonus
            on our preferred side of the head (sector_dir), 1.0 elsewhere; None when the
            bonus is 0
    on_x    True when sector is indexed by column (preferred side E or W), else by row

    Edge cases: a radius < 0 gives an empty near; on a tiny map the diamond wraps onto
    itself and keeps the smaller distance; the head's own column/row is never preferred.
    """
    if not cfg.spread_enabled:
        return None
    w, h = snap.w, snap.h
    near = {}
    r = cfg.spread_team_radius
    if heads and r >= 0:
        offsets = [(dx, dy, abs(dx) + abs(dy)) for dx in range(-r, r + 1) for dy in range(-r, r + 1)
                   if abs(dx) + abs(dy) <= r]
        get = near.get
        for head in heads:
            hx, hy = head % w, head // w
            for dx, dy, dd in offsets:
                t = ((hy + dy) % h) * w + (hx + dx) % w
                old = get(t)
                if old is None or dd < old:
                    near[t] = dd
    sector = None
    on_x = False
    bonus = cfg.spread_sector_bonus
    if bonus:
        d = sector_dir(snap.my_id, snap.round, cfg.spread_sector_period)
        hi = 1.0 + bonus
        if d == 1 or d == 3:                # E / W: by column
            on_x = True
            hx = snap.head % w
            sign = 1 if d == 1 else -1
            sector = [hi if signed_delta(hx, x, w) * sign > 0 else 1.0 for x in range(w)]
        else:                               # N / S: by row (N is y decreasing)
            hy = snap.head // w
            sign = 1 if d == 2 else -1
            sector = [hi if signed_delta(hy, y, h) * sign > 0 else 1.0 for y in range(h)]
    return near, sector, on_x
