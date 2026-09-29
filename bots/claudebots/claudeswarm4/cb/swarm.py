"""The swarm's team play (claudeswarm1): spreading out to explore, converging on big
enemy dragons to trade them off, and merging into one champion at the end.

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

Turn plan (plan_turn, before the pipeline runs): a role and an optional goal tile.
  - hunting (cfg.hunt_enabled): a short dragon (one that could sprint-trade: at most
    cfg.sprint_attack_max_length) of a team of at least cfg.hunt_min_units heads for the
    longest fresh enemy sighting (comms.Gossip.big_enemies: seen by us or heard over
    sonar, at most cfg.hunt_max_age rounds old) that is at least
    max(cfg.hunt_min_enemy, our length + cfg.sprint_min_gain) long and within
    cfg.hunt_radius (wrapped Manhattan) of our head; ties to the nearer. Every dragon
    that hears the sighting converges; the sprint trade (hunt.sprint_trade) fires as
    soon as one of them can reach the enemy head in one MOVE.
  - the merge (cfg.merge_enabled; the round-500 tiebreak is our LONGEST living dragon):
    the champion is the best claim in the gossip (comms.Gossip: the longest dragon
    known, ties to the lower id; every dragon claims the place when it is longer).
    From cfg.merge_start every other dragon is a feeder (ROLE_FEEDER): it walks towards
    the tile cfg.merge_front steps in front of the champion's head (its own view when
    the champion is in the window, else the gossiped position), and once the champion's
    head is in view and within cfg.merge_feed_radius (Manhattan) it dies on purpose
    (Plan.feed): its body turns into ceil(L/2) pearls at its head and every second
    segment, right where the champion can see and eat them. The champion eats at most one
    pearl a turn (a sprint pays a segment per extra step), so a feeder in range waits
    alive ("feed-wait") while it sees cfg.merge_feed_pile or more pearls within
    cfg.merge_pile_radius of the champion's head; and no feeder targets a pearl within
    cfg.merge_reserve_radius of it (Plan.reserve), which is the champion's food. A feeder
    within cfg.merge_block_radius of the champion's head feeds whatever the pile (alive
    there it only boxes the champion in), unless the pile is a carpet of at least
    cfg.merge_carpet_pile pearls (claudeswarm2 anti-coil: more pearls there only coil a
    long champion). A champion at least cfg.merge_max_champion long
    (> 0) is not fed at all: its gain is at most a pearl a turn, and on help a 240-long
    champion coiled in the feeders' pearl carpet and paid 116 segments in emergency splits. A feeder farther away leaves
    earlier, once round + distance * cfg.merge_travel_factor >= merge_start (never before
    cfg.merge_travel_earliest). No feeding when the pearls could not be eaten in time
    (round + distance + cfg.merge_eat_slack > cfg.merge_last_round) or when the team has
    cfg.merge_keep_units dragons or fewer (a champion that dies alone loses the game by
    elimination). During the merge a feeder short enough to trade hunts an enemy sighting
    at least cfg.merge_hunt_ratio of the champion's length instead (the enemy's longest
    decides the tiebreak too). The champion (ROLE_CHAMPION, from
    cfg.merge_champion_round, which may be well before merge_start so that it grows
    first) plays safe: no trades, no voluntary split, and it keeps its head out of every
    visible enemy head's sprint reach when it can (sprint_threats / threatened: in the
    first runs claudebot10's 4-long dragons sprint-traded a 36-long champion at round 491). A champion seen dead (champion_gone) is dropped from
    the gossip and a death notice spreads, so the next longest claims the place.
The goal is walked to with goal_target over this turn's BFS (strategy.py), which keeps
the pipeline's trap check at the end of the path.

claudeswarm2 (VERSION.md):
  - bodyguards (guard_targets): once the champion plays as the champion every other
    dragon that sees its head trades (hunt.guard_trade) any shorter enemy head in view
    whose sprint could reach it, whatever the lengths: the champion is the tiebreak. The
    champion itself defends with cb/threat.py (strategy.py).
  - adaptive start (merge_start_for, leave_round): the merge starts early enough for the
    champion to eat what the team would drop (never before cfg.merge_start_earliest), at
    cfg.merge_start while the champion's claim carries a threat flag or the champion is
    already well ahead of every enemy seen; feeders leave spread over the rounds up to
    cfg.merge_start.
  - feeding: no feeding behind the champion's head (behind), a step's wait when the pearls
    near it are mostly of our head's colour (colour_ok), no feeding into a pearl carpet
    from the block radius (cfg.merge_carpet_pile); feeders keep off the champion's food
    and out of its way (Plan.reserve and Plan.space, applied in strategy.py).
  - food-poor maps (scarce): a team that stays small keeps fewer, longer dragons.
"""
from .geometry import signed_delta
from .world import SPAWN_NEVER, SPAWN_YES

ROLE_NORMAL, ROLE_CHAMPION, ROLE_FEEDER = 0, 1, 2


class Plan:
    """This turn's role and goal. goal is a tile index or -1 (none); reason names the goal
    for the Decision ("hunt", "feed-travel"); feed is set when this turn's action is to die
    on purpose; reserve is the champion's head tile when the pearls around it are the
    champion's food (a feeder never targets them, targets.score_targets `forbid`), else -1.
    guard (claudeswarm2) is the set of enemy head tiles a bodyguard trades this turn
    (guard_targets; set by Brain.decide, empty by default). space (claudeswarm2) is the
    champion's head tile when it is in view and this feeder must keep out of its way
    (strategy: no first step within cfg.merge_space of it while another is open), else -1."""
    __slots__ = ("role", "goal", "reason", "feed", "reserve", "guard", "space")

    def __init__(self, role: int = ROLE_NORMAL, goal: int = -1, reason: str = "", feed: bool = False,
                 reserve: int = -1):
        self.role = role
        self.goal = goal
        self.reason = reason
        self.feed = feed
        self.reserve = reserve
        self.guard = ()
        self.space = -1


def diamond(center: int, r: int, w: int, h: int) -> set:
    """The tiles within wrapped Manhattan distance r of `center` (walls ignored); r < 0: empty."""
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
    """Pearls in this turn's window within Manhattan distance r of `center`."""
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


def wrapped_manhattan(a: int, b: int, w: int, h: int) -> int:
    """Manhattan distance on the wrapped board, ignoring walls and portals."""
    dx = abs(a % w - b % w)
    dy = abs(a // w - b // w)
    return min(dx, w - dx) + min(dy, h - dy)


def hunt_goal(cfg, snap, gossip, min_enemy: int = 0) -> int:
    """The head tile of the enemy to hunt this turn, or -1 (see the module docstring).
    None gossip (comms off) never hunts. `min_enemy` raises the enemy's minimum length
    (the merge hunts only enemies that threaten the champion)."""
    if not cfg.hunt_enabled or gossip is None or snap.unit_count < cfg.hunt_min_units:
        return -1
    length = snap.length
    if length > cfg.sprint_attack_max_length:
        return -1
    now = snap.round
    need = max(cfg.hunt_min_enemy, length + cfg.sprint_min_gain, min_enemy)
    w, h, head = snap.w, snap.h, snap.head
    best, best_key = -1, None
    for elen, _eid, ehead, eround, _ef in gossip.big_enemies(now):
        if elen < need or now - eround > cfg.hunt_max_age:
            continue
        dist = wrapped_manhattan(head, ehead, w, h)
        if dist > cfg.hunt_radius:
            continue
        key = (-elen, dist)
        if best_key is None or key < best_key:
            best, best_key = ehead, key
    return best


def ahead(tile: int, facing: int, k: int, w: int, h: int) -> int:
    """The tile k geometric steps from `tile` along `facing` (wrapped; walls ignored)."""
    x, y = tile % w, tile // w
    x = (x + (0, 1, 0, -1)[facing & 3] * k) % w
    y = (y + (-1, 0, 1, 0)[facing & 3] * k) % h
    return y * w + x


def behind(tile: int, chead: int, cface: int, w: int, h: int) -> bool:
    """Whether `tile` is strictly behind the champion's head: its wrapped offset from
    `chead` points against the champion's facing `cface` (N E S W = 0-3). A tile level
    with the head (sideways) or ahead of it is not behind. Pearls dropped behind the
    champion are mostly left there: it rarely turns back over its own body."""
    dx = signed_delta(chead % w, tile % w, w)
    dy = signed_delta(chead // w, tile // w, h)
    return dx * (0, 1, 0, -1)[cface & 3] + dy * (-1, 0, 1, 0)[cface & 3] < 0


def colour_ok(world, snap, chead: int, r: int) -> bool:
    """Whether dying now drops our pearls on a useful colour (claudeswarm2).

    A dead dragon's pearls lie on its head and every second segment, which on the grid
    are all tiles of one colour ((x + y) mod 2, our head's), and the champion's head
    changes colour every step, so pearls of one colour feed it at most every second turn.
    True unless the visible pearls within Manhattan r of the champion's head are mostly
    of our head's colour: at least 2 of it and more than twice those of the other colour.
    Edge cases: no pearls near the champion is True; odd map sizes break the colouring
    across the wrap (harmless: it only delays a feed by a turn)."""
    pearl = world.pearl
    w, h = snap.w, snap.h
    cx, cy = chead % w, chead // w
    mine = (snap.head % w + snap.head // w) & 1
    same = other = 0
    for t in set(snap.visible):
        if pearl[t]:
            x, y = t % w, t // w
            dx = abs(x - cx)
            dy = abs(y - cy)
            if min(dx, w - dx) + min(dy, h - dy) <= r:
                if (x + y) & 1 == mine:
                    same += 1
                else:
                    other += 1
    return same < 2 or same <= 2 * other


def _spaced(plan: Plan, space: int) -> Plan:
    """`plan` with its space (the champion's head to keep clear of) set; returns it."""
    plan.space = space
    return plan


def champion_view(dragons: dict, champ_id: int):
    """(head, facing) of the champion when its head is in our window, else None."""
    dv = dragons.get(champ_id) if dragons else None
    if dv is None or not dv.is_mine or dv.head is None:
        return None
    return dv.head, dv.parts[dv.head].facing


def champion_gone(snap, dragons: dict, champ) -> bool:
    """Whether the champion record `champ` (id, length, head, round, facing) is surely
    dead: the record is at most one round old, its head tile is well inside our window
    (Chebyshev distance <= 2 from our head, so a head that moved one step would still be
    in view), and no segment of that dragon is in view. Never for our own id."""
    if champ[0] == snap.my_id or snap.round - champ[3] > 1:
        return False
    w, h = snap.w, snap.h
    dx = abs(champ[2] % w - snap.head % w)
    dy = abs(champ[2] // w - snap.head // w)
    if min(dx, w - dx) > 2 or min(dy, h - dy) > 2:
        return False
    return champ[0] not in dragons


def merge_start_for(cfg, snap, gossip, threat: bool = True) -> int:
    """The round from which the merge runs for this dragon's team (claudeswarm2, the
    adaptive start): cfg.merge_start (400) unless cfg.merge_adaptive is on, then

        need  = unit_count * max(2, length) / 2 / cfg.merge_eat_rate + cfg.merge_travel_rounds
        start = cfg.merge_last_round - cfg.merge_eat_slack - need, clamped to
                [cfg.merge_start_earliest, cfg.merge_start]

    i.e. early enough for the champion, eating cfg.merge_eat_rate pearls a turn, to eat
    what the team would drop (a dying dragon drops half its length; our own length stands
    for the team's typical one: a dragon sees no other lengths). A threatened champion
    (gossip.champion_threatened: a shorter enemy head near it within
    cfg.merge_threat_hold rounds) delays the merge to cfg.merge_start: a lone champion
    among enemy attackers is the merge's worst case (claudeswarm1: merging at 330 lost to
    claudebot10's sprint traders).
    threat=False ignores the flag (plan_turn: once the champion plays as the champion it
    stays one; only the feeders wait). A champion already well ahead (its claimed length at
    least cfg.merge_lead_min and cfg.merge_lead_ratio x the longest enemy sighting,
    gossip.longest_enemy) needs no early merge either: cfg.merge_start (the early merge
    stops the swarm's farming and fighting, which such a team is winning).
    Edge cases: gossip None ignores the threat; a unit_count <= 1 gives the latest start
    (the clamp); the result never exceeds cfg.merge_start (400 stays the fallback)."""
    if not cfg.merge_adaptive:
        return cfg.merge_start
    if threat and gossip is not None and gossip.champion_threatened(snap.round):
        return cfg.merge_start
    if gossip is not None and cfg.merge_lead_ratio > 0:
        champ = gossip.champion(snap.round)
        if champ is not None and champ[1] >= max(cfg.merge_lead_min,
                                                 gossip.longest_enemy(snap.round) * cfg.merge_lead_ratio):
            return cfg.merge_start          # the champion is well ahead: no hurry
    need = snap.unit_count * max(2, snap.length) * 0.5 / max(0.05, cfg.merge_eat_rate) + cfg.merge_travel_rounds
    start = cfg.merge_last_round - cfg.merge_eat_slack - int(need)
    return min(cfg.merge_start, max(cfg.merge_start_earliest, start))


def leave_round(cfg, my_id: int, start: int) -> int:
    """The round this feeder starts feeding (claudeswarm2): `start` plus a share of the
    rounds up to cfg.merge_start picked by our id (a multiplicative hash, so split siblings
    with consecutive ids spread out), scaled by cfg.merge_spread (0: everyone at `start`).
    Spreading the feeders' departures spreads their pearls over the merge, at about the
    rate the champion eats (one a turn at best) instead of a pile it cannot eat.
    Edge cases: start >= cfg.merge_start gives start (nothing to spread)."""
    span = cfg.merge_start - start
    if span <= 0 or cfg.merge_spread <= 0:
        return start
    frac = ((my_id * 2654435761) >> 8 & 1023) / 1024.0
    return start + int(span * cfg.merge_spread * frac)


def spawn_fraction(world) -> tuple[int, float]:
    """(tiles classified, fraction of them that can spawn pearls) over every tile this
    dragon has seen (WorldMap.spawns: a countdown of -1 means never). (0, 1.0) before
    any tile is classified. Two C-level list counts: cheap even on 64x64."""
    yes = world.spawns.count(SPAWN_YES)
    never = world.spawns.count(SPAWN_NEVER)
    n = yes + never
    return n, (yes / n if n else 1.0)


def scarce(cfg, snap, small_since, world=None) -> bool:
    """Whether the team looks food-poor to this dragon (claudeswarm2): cfg.scarce_units > 0,
    the swarm profile is on and the map is not a small one (there the rush and elimination
    decide), our team has had at most cfg.scarce_units dragons for at least
    cfg.scarce_window rounds of this process's life (`small_since`: the first round of
    that run, None when the team is bigger now; Brain tracks it), and, with `world`, at
    most cfg.scarce_spawn_fraction of the tiles we have seen (at least
    cfg.scarce_min_seen of them) can spawn pearls at all (spawn_fraction).
    On rooms-and-kelp maps whose pearls come from a few tiles (trauma, dilemma, autarky,
    stronghold: 12-19% of tiles spawn) a team of short dragons cannot hold the pearl
    tiles against long enemies; such a team keeps fewer, longer dragons (strategy: no
    voluntary split below cfg.scarce_split_min_length). The spawn test keeps the rule off
    maps where every tile spawns but slowly (default: there the swarm's numbers win, and
    the units test alone feeds itself: no splits keep the team small).
    Edge cases: a fresh process (a split child) needs its own window of observation;
    world None skips the spawn test."""
    if cfg.scarce_units <= 0 or small_since is None or not cfg.swarm_active or cfg.small_map_active:
        return False
    if snap.round - small_since < cfg.scarce_window:
        return False
    if world is not None and cfg.scarce_spawn_fraction < 1.0:
        n, frac = spawn_fraction(world)
        if n < cfg.scarce_min_seen or frac > cfg.scarce_spawn_fraction:
            return False
    return True


def plan_turn(cfg, snap, gossip, dragons=None, world=None) -> Plan:
    """This turn's Plan (see the module docstring): the merge's role, feeding and travel
    first, then hunting; ROLE_NORMAL with no goal when nothing applies. `dragons` is this
    turn's dragons.reconstruct result (None: nothing in view); `world` (the WorldMap, for
    the pearls around the champion; None: no pile check).

    claudeswarm2: the merge's rounds come from merge_start_for (start), the champion's
    role from min(cfg.merge_champion_round, start), and a feeder's own start is
    leave_round(start); far feeders still leave earlier by distance
    (cfg.merge_travel_factor), never before min(cfg.merge_travel_earliest, start)."""
    now = snap.round
    start = merge_start_for(cfg, snap, gossip)
    champ_round = min(cfg.merge_champion_round, merge_start_for(cfg, snap, gossip, threat=False))
    travel_earliest = min(cfg.merge_travel_earliest, start)
    if (cfg.merge_enabled and gossip is not None
            and now >= min(travel_earliest, champ_round)):
        champ = gossip.champion(now)
        if champ is not None and dragons is not None and champion_gone(snap, dragons, champ):
            gossip.mark_dead(champ[0], now)
            gossip.offer_champ(snap.my_id, snap.length, snap.head, now, snap.facing, now)
            champ = gossip.champion(now)
        if champ is None or champ[0] == snap.my_id:
            return Plan(ROLE_CHAMPION if now >= champ_round else ROLE_NORMAL)
        if now < travel_earliest:
            champ = None            # the champion is growing; the rest play on (hunting below)
    else:
        champ = None
    if champ is not None and 0 < cfg.merge_max_champion <= champ[1]:
        champ = None                # a giant champion needs no feeding (and a pearl carpet coils it)
    if champ is not None:
        w, h = snap.w, snap.h
        seen = champion_view(dragons, champ[0])
        chead, cface = seen if seen is not None else (champ[2], champ[4])
        dist = wrapped_manhattan(snap.head, chead, w, h)
        mine = leave_round(cfg, snap.my_id, start)
        if now >= mine or (now + dist * cfg.merge_travel_factor >= mine):
            in_time = now + dist + cfg.merge_eat_slack <= cfg.merge_last_round
            if not in_time or snap.unit_count <= cfg.merge_keep_units:
                return Plan(ROLE_NORMAL)
            reserve = chead if cfg.merge_reserve_radius >= 0 else -1
            space = chead if seen is not None and cfg.merge_space > 0 else -1
            if (now >= mine and seen is not None and dist <= cfg.merge_feed_radius
                    and not (cfg.merge_feed_front and behind(snap.head, chead, cface, w, h))):
                pile = pile_near(world, snap, chead, cfg.merge_pile_radius) if world is not None else 0
                if (world is None or cfg.merge_feed_pile <= 0
                        or (dist <= cfg.merge_block_radius
                            and not (0 < cfg.merge_carpet_pile <= pile))
                        or pile < cfg.merge_feed_pile):
                    if (cfg.merge_feed_colour and world is not None
                            and not colour_ok(world, snap, chead, cfg.merge_pile_radius)):
                        # our pearls would all sit on the colour the champion already has
                        # plenty of: one more step flips our head's colour
                        return _spaced(Plan(ROLE_FEEDER, reason="feed-colour", reserve=reserve), space)
                    return Plan(ROLE_FEEDER, feed=True, reason="feed")
                # the champion has food enough in front of it: wait nearby, alive
                return _spaced(Plan(ROLE_FEEDER, reason="feed-wait", reserve=reserve), space)
            if now >= mine and cfg.merge_hunt_ratio > 0:
                goal = hunt_goal(cfg, snap, gossip, min_enemy=int(champ[1] * cfg.merge_hunt_ratio))
                if goal >= 0:
                    return _spaced(Plan(ROLE_FEEDER, goal, "hunt", reserve=reserve), space)
            return _spaced(Plan(ROLE_FEEDER, ahead(chead, cface, cfg.merge_front, w, h), "feed-travel",
                                reserve=reserve), space)
    goal = hunt_goal(cfg, snap, gossip)
    if goal >= 0:
        return Plan(ROLE_NORMAL, goal, "hunt")
    return Plan()


def cascade_feed(cfg, snap, dragons, gossip=None) -> bool:
    """claudeswarm4, the ladder teams' merge (cfg.cascade_enabled): whether this dragon dies
    now so that a longer teammate next to it eats its body (ceil(L/2) pearls at its head and
    every second segment). True when all of these hold:
      - snap.round >= cfg.cascade_start, or the team is at the unit limit (then it also
        recycles: the freed slot lets a longer dragon split again);
      - snap.round <= cfg.cascade_last_round (the pearls must be eaten before round 500) and
        the team has more than cfg.merge_keep_units dragons (never cascade into elimination);
      - a teammate's head is in view within Chebyshev distance cfg.cascade_radius of ours, and
        that teammate is strictly longer than us: more of its segments are in view than our
        length (a lower bound on its length, so "longer" is certain).
    Small feeds medium, medium feeds large: no champion, no travel (on the ladder 95-100% of
    the teams' deliberate deaths had a strictly longer ally within 3; 85-95% were more than
    4 tiles from their longest dragon). Edge cases: dragons None or empty gives False; our
    own id never counts as the teammate.
    With cfg.cascade_lead_hold and `gossip` (comms.Gossip), no cascade below the unit limit
    while our champion claim is already longer than the longest enemy seen (> 0) in the last
    cfg.comms_enemy_best_stale rounds: a tied longest goes to total length, which a merge
    only spends (docs/ladder-analysis-2: we lost 6 of 7 such ties)."""
    if not cfg.cascade_enabled or not dragons:
        return False
    now = snap.round
    if now > cfg.cascade_last_round or snap.unit_count <= cfg.merge_keep_units:
        return False
    at_limit = snap.unit_count >= snap.unit_limit
    if now < cfg.cascade_start and (not at_limit or snap.length > cfg.cascade_recycle_max_length):
        # before the start only the unit limit recycles, and only dragons this short (in the
        # fed ladder games recycling every length burnt ~55 dragons a game in r100-299)
        return False
    if cfg.cascade_lead_hold and gossip is not None and not at_limit:
        champ = gossip.champion(now)
        best = gossip.longest_enemy(now)
        if champ is not None and 0 < best < champ[1]:
            return False
    w, h = snap.w, snap.h
    hx, hy = snap.head % w, snap.head // w
    r = cfg.cascade_radius
    length = snap.length
    for dv in dragons.values():
        if not dv.is_mine or dv.head is None or dv.dragon_id == snap.my_id or len(dv.parts) <= length:
            continue
        dx = abs(dv.head % w - hx)
        dy = abs(dv.head // w - hy)
        if min(dx, w - dx) <= r and min(dy, h - dy) <= r:
            return True
    return False


def sprint_threats(dragons: dict, unknown_reach: int, cap: int) -> list:
    """(head, reach) of every enemy head in view: the enemy can move its head up to reach
    steps in its next MOVE (a sprint of k steps costs k - 1 segments, so a dragon of
    length L reaches L - 1). L is its visible segment count when its whole body is in view
    (DragonView.complete), else at least unknown_reach + 1 is assumed; reach is capped at
    `cap` (longer sprints cost the attacker most of its body)."""
    out = []
    for dv in dragons.values():
        if dv.is_mine or dv.head is None:
            continue
        reach = len(dv.parts) - 1
        if not dv.complete and reach < unknown_reach:
            reach = unknown_reach
        if reach > cap:
            reach = cap
        if reach >= 1:
            out.append((dv.head, reach))
    return out


def guard_targets(cfg, snap, champ, dragons, start_round: int | None = None) -> set:
    """Enemy head tiles a bodyguard should trade this turn (claudeswarm2; hunt.guard_trade).

    Empty unless cfg.guard_enabled, the round is at least `start_round` (default
    cfg.merge_champion_round; Brain passes the adaptive champion round: the champion plays
    as the champion), `champ` (the gossip's (id, length, head, round,
    facing) record) is another dragon than us, and its head is in our window this turn
    (champion_view: the only position we can trust). An enemy head in our window counts
    when the enemy gains by a head-on with the champion (its known length, the visible
    segment count, is below the champion's: the larger of the claimed length and the
    segments we see) and the champion's head is within its sprint reach + cfg.guard_margin
    (wrapped Manhattan, walls ignored: never less than the real path). The reach is
    min(cfg.threat_max_steps, E - 1 + cfg.threat_pearl_slack), E the known length plus
    cfg.threat_hidden_extra when the enemy is not wholly in view (as cb/threat.py).
    Edge cases: dragons None or empty, or champ None, gives an empty set; our own id as
    the champion gives an empty set (the champion defends itself, cb/threat.py)."""
    out = set()
    if (not cfg.guard_enabled or champ is None or not dragons or champ[0] == snap.my_id
            or snap.round < (cfg.merge_champion_round if start_round is None else start_round)):
        return out
    seen = champion_view(dragons, champ[0])
    if seen is None:
        return out
    chead = seen[0]
    clen = max(champ[1], len(dragons[champ[0]].parts))
    w, h = snap.w, snap.h
    for dv in dragons.values():
        if dv.is_mine or dv.head is None:
            continue
        e = len(dv.parts)
        if e >= clen:
            continue
        est = e if dv.complete else e + cfg.threat_hidden_extra
        reach = min(cfg.threat_max_steps, est - 1 + cfg.threat_pearl_slack)
        if wrapped_manhattan(dv.head, chead, w, h) <= reach + cfg.guard_margin:
            out.add(dv.head)
    return out


def threatened(tile: int, threats: list, w: int, h: int) -> bool:
    """Whether some (head, reach) in `threats` is within reach of `tile` (wrapped Manhattan,
    ignoring walls: never less than the real path, so this errs on the safe side)."""
    tx, ty = tile % w, tile // w
    for head, reach in threats:
        dx = abs(head % w - tx)
        dy = abs(head // w - ty)
        if min(dx, w - dx) + min(dy, h - dy) <= reach:
            return True
    return False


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
