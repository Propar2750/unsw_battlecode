"""The late-game merge (ported from claudeswarm1's cb/swarm.py, without its split rush,
spread and hunting): at round 500 the game goes to the team with the LONGEST living
dragon (then total length), so from cfg.merge_start every dragon but one, the champion,
dies in front of the champion's head and turns into ceil(L/2) pearls for it to eat
(documentation/official/death.md: a dead dragon drops every second segment, starting at
its head).

Every dragon runs this alone; the only shared knowledge is what it sees in its window
and what arrives over sonar (cb/comms.py, which must be on: plan_turn with gossip None
is always ROLE_NORMAL). This module turns that into a per-turn Plan the pipeline in
strategy.py consumes. It never decides whether a move is legal or survivable
(movement.py does), and it never decides the champion's safety (cb/threat.py does:
strategy defends the champion at any length, see Config.merge_champion_threat_length).

Roles (plan_turn):
  - ROLE_CHAMPION: we are the gossip's best claim (comms.Gossip: the longest dragon
    known, ties to the lower id; every dragon claims the place when it is longer), from
    cfg.merge_champion_round on. It plays safe: no trades, no voluntary split, no
    blind-portal exploring, and the sprint defence (cb/threat.py) marks and dodges
    shorter enemies' sprint reach whatever our length.
  - ROLE_FEEDER: another dragon, once the merge has started for it (round >=
    cfg.merge_start, or earlier when far away: round + distance *
    cfg.merge_travel_factor >= merge_start, never before cfg.merge_travel_earliest).
    It walks to the tile cfg.merge_front steps in front of the champion's head (its own
    view of the champion when that head is in the window, else the gossiped position;
    reason "feed-travel"), and once the champion's head is in view within
    cfg.merge_feed_radius (wrapped Manhattan) it dies on purpose (Plan.feed, reason
    "feed"; feed_direction: a step into its own neck). The champion eats at most one
    pearl a turn, so a feeder in range waits alive ("feed-wait") while it sees
    cfg.merge_feed_pile or more pearls within cfg.merge_pile_radius of the champion's
    head, unless it is within cfg.merge_block_radius of that head (alive there it only
    boxes the champion in). Feeders never target pearls within cfg.merge_reserve_radius
    of the champion's head (Plan.reserve, targets.score_targets `forbid`).
  - ROLE_NORMAL: everything else, including a would-be feeder when feeding makes no
    sense: the pearls could not be eaten in time (round + distance +
    cfg.merge_eat_slack > cfg.merge_last_round), the team has cfg.merge_keep_units
    dragons or fewer (a lone champion that is traded loses the game by elimination), or
    the champion is already cfg.merge_max_champion long (> 0; a pearl carpet can coil a
    giant).
A champion seen dead (champion_gone) is dropped from the gossip, a death notice spreads
(comms.T_DEAD), and we claim the place ourselves, so the next longest takes over.

Measured in claudeswarm1 (VERSION.md there): our longest at round 500 rose from 28.0
(round 399) to 43.6 on average; merging at 330 instead of 400 lost (a lone champion gets
sprint-traded). claudebot13 merges from 380 (swept 380 / 400 / 420, see its VERSION.md).
"""

ROLE_NORMAL, ROLE_CHAMPION, ROLE_FEEDER = 0, 1, 2


class Plan:
    """This turn's role and goal. goal is a tile index or -1 (none); reason names the goal
    for the Decision ("feed-travel", "feed-wait"); feed is set when this turn's action is
    to die on purpose; reserve is the champion's head tile when the pearls around it are
    the champion's food (a feeder never targets them), else -1."""
    __slots__ = ("role", "goal", "reason", "feed", "reserve")

    def __init__(self, role: int = ROLE_NORMAL, goal: int = -1, reason: str = "", feed: bool = False,
                 reserve: int = -1):
        self.role = role
        self.goal = goal
        self.reason = reason
        self.feed = feed
        self.reserve = reserve

    def __repr__(self) -> str:
        return f"Plan(role={self.role}, goal={self.goal}, reason={self.reason!r}, feed={self.feed}, reserve={self.reserve})"


def wrapped_manhattan(a: int, b: int, w: int, h: int) -> int:
    """Manhattan distance on the wrapped board, ignoring walls and portals."""
    dx = abs(a % w - b % w)
    dy = abs(a // w - b // w)
    return min(dx, w - dx) + min(dy, h - dy)


def diamond(center: int, r: int, w: int, h: int) -> set:
    """The tiles within wrapped Manhattan distance r of `center` (walls ignored); r < 0:
    empty. On a map smaller than the diamond the tiles wrap onto each other (a set)."""
    out = set()
    if r < 0:
        return out
    cx, cy = center % w, center // w
    for dy in range(-r, r + 1):
        row = ((cy + dy) % h) * w
        k = r - abs(dy)
        for dx in range(-k, k + 1):
            out.add(row + (cx + dx) % w)
    return out


def pile_near(world, snap, center: int, r: int) -> int:
    """Pearls in this turn's window within wrapped Manhattan distance r of `center`
    (each tile counted once, even when a tiny map repeats it in the window)."""
    pearl = world.pearl
    w, h = snap.w, snap.h
    cx, cy = center % w, center // w
    n = 0
    for t in set(snap.visible):
        if pearl[t]:
            dx = abs(t % w - cx)
            dy = abs(t // w - cy)
            if min(dx, w - dx) + min(dy, h - dy) <= r:
                n += 1
    return n


def ahead(tile: int, facing: int, k: int, w: int, h: int) -> int:
    """The tile k geometric steps from `tile` along `facing` (N E S W = 0-3; wrapped,
    walls and portals ignored: a goal to walk towards, not a path)."""
    x, y = tile % w, tile // w
    x = (x + (0, 1, 0, -1)[facing & 3] * k) % w
    y = (y + (-1, 0, 1, 0)[facing & 3] * k) % h
    return y * w + x


def champion_view(dragons, champ_id: int):
    """(head, facing) of the champion when its head is in our window, else None (also for
    no dragons, or an id that is not ours)."""
    dv = dragons.get(champ_id) if dragons else None
    if dv is None or not dv.is_mine or dv.head is None:
        return None
    return dv.head, dv.parts[dv.head].facing


def champion_gone(snap, dragons, champ) -> bool:
    """Whether the champion record `champ` (id, length, head, round, facing) is surely
    dead: the record is at most one round old, its head tile is well inside our window
    (Chebyshev distance <= 2 from our head, so a head that moved one step would still be
    in view), and no segment of that dragon is in view. Never for our own id. `dragons`
    None counts as nothing in view."""
    if champ[0] == snap.my_id or snap.round - champ[3] > 1:
        return False
    w, h = snap.w, snap.h
    dx = abs(champ[2] % w - snap.head % w)
    dy = abs(champ[2] // w - snap.head // w)
    if min(dx, w - dx) > 2 or min(dy, h - dy) > 2:
        return False
    return not dragons or champ[0] not in dragons


def plan_turn(cfg, snap, gossip, dragons=None, world=None) -> Plan:
    """This turn's Plan (see the module docstring). `gossip` is the Brain's comms.Gossip
    (None, or cfg.merge_enabled off: ROLE_NORMAL); `dragons` this turn's
    dragons.reconstruct result (None: nothing in view); `world` the WorldMap for the
    pearls around the champion (None: no pile check, feeders in range always feed).

    Side effect: a champion seen dead is marked dead in the gossip and we offer our own
    claim, so the election moves on this very turn."""
    now = snap.round
    if not cfg.merge_enabled or gossip is None or now < min(cfg.merge_travel_earliest, cfg.merge_champion_round):
        return Plan()
    champ = gossip.champion(now)
    if champ is not None and champion_gone(snap, dragons, champ):
        gossip.mark_dead(champ[0], now)
        gossip.offer_champ(snap.my_id, snap.length, snap.head, now, snap.facing, now)
        champ = gossip.champion(now)
    if champ is None or champ[0] == snap.my_id:
        return Plan(ROLE_CHAMPION if now >= cfg.merge_champion_round else ROLE_NORMAL)
    if now < cfg.merge_travel_earliest:
        return Plan()               # the champion is growing; the rest play on
    if 0 < cfg.merge_max_champion <= champ[1]:
        return Plan()               # a giant champion needs no feeding (and a pearl carpet coils it)
    w, h = snap.w, snap.h
    seen = champion_view(dragons, champ[0])
    chead, cface = seen if seen is not None else (champ[2], champ[4])
    dist = wrapped_manhattan(snap.head, chead, w, h)
    if now < cfg.merge_start and now + dist * cfg.merge_travel_factor < cfg.merge_start:
        return Plan()               # near enough to leave later
    if now + dist + cfg.merge_eat_slack > cfg.merge_last_round or snap.unit_count <= cfg.merge_keep_units:
        return Plan()
    reserve = chead if cfg.merge_reserve_radius >= 0 else -1
    if now >= cfg.merge_start and seen is not None and dist <= cfg.merge_feed_radius:
        if (world is None or cfg.merge_feed_pile <= 0 or dist <= cfg.merge_block_radius
                or pile_near(world, snap, chead, cfg.merge_pile_radius) < cfg.merge_feed_pile):
            return Plan(ROLE_FEEDER, feed=True, reason="feed")
        # the champion has food enough in front of it: wait nearby, alive
        return Plan(ROLE_FEEDER, reason="feed-wait", reserve=reserve)
    return Plan(ROLE_FEEDER, ahead(chead, cface, cfg.merge_front, w, h), "feed-travel", reserve=reserve)


def feed_direction(nbr, snap, segments) -> int:
    """A step that kills us for sure without touching anyone else: back into our own neck
    (the step across the edge we last crossed; the self-collision check runs before the
    body moves, so the neck, or the tail of a 2-long dragon, is always there). The neck
    comes from `segments` (our body, head first) when it is known and adjacent, else
    it is opposite our facing, which crosses that same edge back (portals included).
    Death drops ceil(L/2) pearls: at the head and every second segment."""
    if len(segments) > 1 and segments[0] == snap.head:
        neck = segments[1]
        base = snap.head * 4
        for d in range(4):
            if nbr[base + d] == neck:
                return d
    return (snap.facing + 2) & 3


def goal_target(res, goal: int, w: int, h: int) -> int:
    """The tile reached by this turn's BFS (res.order) closest to `goal` in wrapped
    Manhattan distance, ties to the earlier one in BFS order (the nearer); -1 when no
    reached tile is closer to the goal than the BFS start (no progress), nothing was
    reached, or goal < 0. The goal itself, when reached, is at distance 0 and wins.

    Written for the judge's pricing: the distance is two table lookups per tile."""
    order = res.order
    if not order or goal < 0:
        return -1
    gx, gy = goal % w, goal // w
    col = [min(abs(x - gx), w - abs(x - gx)) for x in range(w)]
    row = [min(abs(y - gy), h - abs(y - gy)) for y in range(h)]
    start = res.start
    best = start
    best_d = col[start % w] + row[start // w]
    for idx in order:
        d = col[idx % w] + row[idx // w]
        if d < best_d:
            best, best_d = idx, d
            if not d:
                break
    return -1 if best == start else best
