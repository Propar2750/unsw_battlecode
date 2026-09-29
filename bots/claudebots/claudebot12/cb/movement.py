"""The single owner of move legality and safety.

Everything that can kill a dragon by moving is decided here and nowhere else:
kelp, unlinked portals, any segment still present when we arrive (own tail included),
another head on the destination, head-on risk from a neighbouring head, sprint
affordability, and dead-end pockets (flood fill): for this turn's step (trap_rank) and
for the end of a planned path, with the body we would have there (after_path).
Splits too: whether a SPLIT is legal (split_legal) and whether the child it creates
has a survivable first step (child_occupancy, split_child_viable); split.py decides
when to split, this module decides whether a split is safe.

Time convention: t = 1 is the step decided this turn; t = k is the k-th step along a
planned path (or the k-th step of a sprint). A tile holding a segment with
vacate_after == v is blocked at step t iff v >= t.

Eating: our tail does not advance on a step that eats a pearl, so every own segment
stays one step longer per pearl eaten before step t. With `eaten` pearls on the path
so far, an own segment is blocked at step t iff v + eaten >= t. Other dragons may eat
too, but we cannot know, so their vacate times are used as reconstructed.
"""
from .dragons import UNKNOWN_VACATE, hidden_segments
from .geometry import DIRS, manhattan, opposite
from .world import EDGE_PORTAL, WorldMap

BLOCKED, RISKY, SAFE = 0, 1, 2


class Occupancy:
    """Answers blocked_at(idx, t, eaten) from the merged vacate tables, and knows where heads are.

    `vacate` is the merged table (own segments override visible/remembered ones);
    `own` holds only our own segments, whose vacate times shift by the pearls we eat;
    `now` is the current round, so planners can tell which spawns land before they arrive;
    `remembered` are tiles outside the window whose segment is only remembered (their
    short vacate time is a guess, so the survival flood does not trust it); `visible`
    is this turn's window, so a portal step onto an unseen tile can be flagged;
    `seen_only` makes the survival flood stop at tiles never seen (see flood);
    `team_heads` are the head tiles (a subset of head_tiles) of our own other dragons,
    so the all-blocked fallback never trades a head-on with a teammate;
    `team_len` maps each of those heads to the number of that teammate's segments in view
    (a lower bound on its length, see closes_teammate);
    `contested` are the tiles next to the head of a lower-id teammate: it has already
    moved this round, so they are free for this turn's step, but it moves again before
    our next one and may take any of them, so the survival flood does not count on them
    (see build_occupancy).
    `slack` delays every foreign segment's vacate time in the survival flood by that
    many steps (0 by default; strategy sets cfg.crowd_body_slack): another dragon's
    tail stays put on every turn it eats or splits, which we cannot see coming.
    `flood_risky` are the risky tiles the survival flood treats as blocked: all of
    risky_tiles unless the caller narrows it (strategy, cfg.crowd_calm_heads).
    """
    __slots__ = ("vacate", "own", "head_tiles", "risky_tiles", "now", "remembered", "visible",
                 "seen_only", "team_heads", "contested", "team_len", "flood_risky", "slack")

    def __init__(self, vacate: dict[int, int], head_tiles: set[int], risky_tiles: set[int],
                 own: dict[int, int] | None = None, now: int = 0, remembered: set[int] | None = None,
                 visible: set[int] | None = None, seen_only: bool = False,
                 team_heads: set[int] | None = None, contested: set[int] | None = None,
                 team_len: dict[int, int] | None = None):
        self.vacate = vacate
        self.own = own if own is not None else {}
        self.head_tiles = head_tiles
        self.risky_tiles = risky_tiles
        self.now = now
        self.remembered = remembered if remembered is not None else set()
        self.visible = visible if visible is not None else set()
        self.seen_only = seen_only
        self.team_heads = team_heads if team_heads is not None else set()
        self.contested = contested if contested is not None else set()
        self.team_len = team_len if team_len is not None else {}
        self.flood_risky = risky_tiles
        self.slack = 0

    def blocked_at(self, idx: int, t: int, eaten: int = 0) -> bool:
        """Whether a segment is still on idx when we would step onto it as step t,
        having eaten `eaten` pearls on steps 1..t-1 (delays our own body only)."""
        v = self.vacate.get(idx)
        if v is None:
            return False
        if eaten and idx in self.own:
            return v + eaten >= t
        return v >= t


def pearl_at(world: WorldMap, idx: int, rnd: int) -> int:
    """1 if stepping onto idx in round rnd would (probably) eat a pearl, else 0.

    A pearl seen there, or a spawn attempt scheduled at or before rnd that we have not
    looked at since (the attempt fails only if the tile is occupied at the tick). Tiles
    never seen are 0: unexplored space is not assumed to be food.
    """
    if world.pearl[idx]:
        return 1
    ns = world.next_spawn[idx]
    return 1 if 0 < ns <= rnd and world.last_seen[idx] < ns else 0


def build_occupancy(world: WorldMap, snap, dragons: dict, vacate: dict[int, int], own_vacate: dict[int, int],
                    stale_turns: int, seen_only: bool = False) -> Occupancy:
    """Merges what we see, what we remember, and our exact own body into one Occupancy.

    - visible segments use the reconstructed vacate times
    - a tile just outside the window that a visible segment's facing points at holds the
      next segment (dragons.hidden_segments) and blocks like a visible one
    - our own segments (also the ones outside the window) use the exact table
    - remembered segments just outside the window, seen within `stale_turns`, block for
      a couple of steps for pathing (a body rarely clears that fast) and are listed in
      `remembered`, which the survival flood treats as blocked (we cannot see them)
    - head tiles of every other dragon are recorded, and every tile a foreign head could
      step onto next is `risky` (a head-on collision kills both dragons). Dragons move in
      id order, so a teammate with a lower id has already moved this round: its head is
      blocked but its neighbours are not risky (it sees our head and will not enter it
      next round). Enemies and higher-id teammates move after us, so their neighbours are
      risky; the lower-id dragon is the one that yields, which breaks ties between two
      dragons running the same code.
    - `contested`: the tiles next to a lower-id teammate's head. They are not risky for
      this turn's step, but that teammate moves again before our next step and may take
      one, and it does not know our plans. The survival flood treats them as blocked,
      like risky tiles, so every other dragon's next step counts against a pocket, not
      only the enemies' and the higher-id teammates'. (claudebot6/VERSION.md, "Diagnosis":
      lower-id teammates were the last to close more of our dragons' pockets than
      higher-id ones, and the flood did not count on them at all.)
    - `seen_only` is passed through to the Occupancy (the survival flood's frontier rule).
    - `team_heads`: the head tiles of our other dragons (see fallback_direction), and
      `team_len` their visible segment counts (see closes_teammate).
    """
    merged = dict(vacate)
    now = snap.round
    visible = set(snap.visible)
    for idx, v in hidden_segments(dragons, vacate, visible, snap.my_id, world.nbr, world.w, world.h).items():
        if merged.get(idx, 0) < v:
            merged[idx] = v
    merged.update(own_vacate)
    occ, occ_seen = world.occ, world.occ_seen
    remembered = set()
    if stale_turns > 0:
        # cheap scan of the recently seen ring: only tiles seen in the last `stale_turns` rounds
        for idx in _recent_ring(world, snap, stale_turns):
            if idx in visible or idx in merged:
                continue
            if occ[idx] and now - occ_seen[idx] <= stale_turns:
                merged[idx] = 2
                remembered.add(idx)
    head_tiles = set()
    team_heads = set()
    risky = set()
    contested = set()
    team_len = {}
    my_id = snap.my_id
    for dv in dragons.values():
        if dv.dragon_id == my_id or dv.head is None:
            continue
        head_tiles.add(dv.head)
        if dv.is_mine:
            team_heads.add(dv.head)
            team_len[dv.head] = len(dv.parts)
        merged[dv.head] = max(merged.get(dv.head, 0), UNKNOWN_VACATE if not dv.complete else merged.get(dv.head, 1))
        base = dv.head * 4
        into = contested if dv.is_mine and dv.dragon_id < my_id else risky
        for d in DIRS:
            dest = world.nbr[base + d]
            if dest >= 0:
                into.add(dest)
    contested.discard(snap.head)
    return Occupancy(merged, head_tiles, risky, own_vacate, now, remembered, visible, seen_only, team_heads,
                     contested, team_len)


def _recent_ring(world: WorldMap, snap, stale_turns: int):
    """Tiles within stale_turns of the window edge (Chebyshev radius 3 + stale_turns), excluding the window."""
    from .geometry import window_indices
    r = 3 + stale_turns
    return window_indices(snap.head, r, world.w, world.h)


def classify_step(world: WorldMap, occ: Occupancy, from_idx: int, d: int, t: int) -> tuple[int, int]:
    """(status, destination) for stepping from from_idx in direction d as step t.

    BLOCKED: kelp, an unlinked portal, a segment still there at t, or another head.
    RISKY:   free, but a foreign head could move onto it as well (head-on), or the step
             crosses a portal whose far side is outside this turn's window (occ.visible),
             so nothing is known about what stands there.
    SAFE:    free and no head next to it.
    Destination is -1 when BLOCKED by an edge.
    """
    slot = from_idx * 4 + (d & 3)
    dest = world.nbr[slot]
    if dest < 0:
        return BLOCKED, -1
    if dest in occ.head_tiles or occ.blocked_at(dest, t):
        return BLOCKED, dest
    if dest in occ.risky_tiles or blind_step(world, occ, from_idx, d):
        return RISKY, dest
    return SAFE, dest


def blind_step(world: WorldMap, occ: Occupancy, from_idx: int, d: int) -> bool:
    """Whether stepping d from from_idx crosses a linked portal onto a tile outside this
    turn's window (occ.visible), so a head standing there cannot be seen. Such a step is
    never SAFE (see classify_step) and the strategy takes it only when nothing SAFE is
    left. With an empty occ.visible (hand-built occupancies) nothing is blind."""
    slot = from_idx * 4 + (d & 3)
    if world.edge[slot] != EDGE_PORTAL or not occ.visible:
        return False
    dest = world.nbr[slot]
    return dest >= 0 and dest not in occ.visible


def first_steps(world: WorldMap, occ: Occupancy, head: int) -> list[tuple[int, int, int]]:
    """All four directions as (status, direction, destination), for the step decided this turn."""
    out = []
    for d in DIRS:
        status, dest = classify_step(world, occ, head, d, 1)
        out.append((status, d, dest))
    return out


def sprint_affordable(length: int, steps: int) -> bool:
    """n steps cost n - 1 segments and the dragon must keep at least 2, so length - (n - 1) >= 2."""
    return steps >= 1 and length - (steps - 1) >= 2


def flood(world: WorldMap, occ: Occupancy, start: int, t0: int, need: int, cap: int,
          want: int | None = None, budget=None, report_open: bool = False):
    """Time-aware, eating-aware flood fill from `start` (which we occupy at step t0).

    Returns (count, room, want_slack):
      count       reachable tiles, start included
      room        those that hold no pearl when we would arrive. A pearl tile is not
                  room: eating it freezes our tail, so it buys no free move; a region
                  carpeted with pearls counts as nothing
      want_slack  -1 if tile `want` (typically our own tail) was not reached, else the
                  number of steps to spare when we entered it after it became free
                  (0: entered the very step it frees up; k: k more pearls could be eaten
                  on the way and it would still be free)
    Respects vacate times; pearls on the flooded tiles count as eaten, present ones and
    spawns that land before arrival (see pearl_at), and each one delays our own segments
    by a step, so a start with a pearl (t0 >= 1 means we step onto it) already holds the
    tail in place for a turn. Tiles a foreign head can step onto next (occ.risky_tiles)
    and tiles whose segment is only remembered (occ.remembered) are treated as blocked:
    a pocket whose only exit an enemy can seal, or that leads through an unseen body,
    is no room.
    With occ.seen_only, a tile never seen (world.last_seen < 0) is counted but not
    expanded: its edges are unknown (unseen kelp is optimistic "open" everywhere else),
    so room behind the edge of what we have seen does not make a pocket safe (default
    vs claudebot1 round 298: a portal led into an unseen kelp room full of pearls; the
    flood saw open space and we died there 14 turns later). Our own tail is always seen.
    Stops early once `room` reaches `need` or `cap` nodes were expanded.
    A start that is itself blocked still counts as 1 (we are standing on it).
    report_open: return (count, room, want_slack, open) instead, where `open` is True
    when the fill stopped at `cap` with tiles still queued, i.e. it never found the
    region's boundary (not when it stopped at `need`, ran dry, or ran out of budget).
    budget: an optional budget.Budget; after 16 expanded nodes the fill also stops as
    soon as budget.over_soft() is true (checked every 16 nodes), which undercounts.

    Written for the judge's pricing (~0.5k points per bytecode, ~4k per call; this loop
    runs up to 4 * cap times per candidate): Occupancy.blocked_at and pearl_at are
    inlined with the same rules, and the tiles never entered (risky, remembered) are
    pre-seeded into `dist` so one membership test skips them and reached tiles alike.
    Tiles in occ.contested (next to a lower-id teammate's head) are blocked like risky ones.
    Foreign segments (not in occ.own) vacate occ.slack steps later than their table says.
    Only occ.flood_risky of the risky tiles are pre-seeded (all of them unless strategy
    narrows it with movement.pressing_risky).
    """
    nbr = world.nbr
    pearl, next_spawn, last_seen = world.pearl, world.next_spawn, world.last_seen
    vacate = occ.vacate
    own = occ.own
    now = occ.now
    seen_only = occ.seen_only
    dist = dict.fromkeys(occ.flood_risky, 0)
    if occ.remembered:
        dist.update(dict.fromkeys(occ.remembered, 0))
    if occ.contested:
        dist.update(dict.fromkeys(occ.contested, 0))
    slack = occ.slack
    dist[start] = t0
    e0 = pearl_at(world, start, now + t0 - 1) if t0 >= 1 else 0
    eaten = {start: e0}
    queue = [start]
    push = queue.append
    qi = 0
    count = 1
    room = 1 - e0
    want_slack = 0 if start == want else -1
    limit = max(need, 1)
    while qi < len(queue) and room < limit and qi < cap:
        if budget is not None and qi >= 16 and not qi & 15 and budget.over_soft():
            break
        cur = queue[qi]
        qi += 1
        t = dist[cur] + 1
        e = eaten[cur]
        rnd = now + t - 1       # the round in which step t happens
        base = cur * 4
        for nxt in nbr[base:base + 4]:
            if nxt < 0 or nxt in dist:
                continue
            if nxt in vacate:
                v = vacate[nxt]
                if nxt in own:
                    v += e
                else:
                    v += slack
                if v >= t:
                    continue
            dist[nxt] = t
            if pearl[nxt]:
                p = 1
            else:
                ns = next_spawn[nxt]
                p = 1 if 0 < ns <= rnd and last_seen[nxt] < ns else 0
            eaten[nxt] = e + p
            count += 1
            room += 1 - p
            if seen_only and last_seen[nxt] < 0:
                if room >= limit:
                    break
                continue        # counted, but its edges are unknown: the fill stops here
            push(nxt)
            if nxt == want:
                v = own.get(want)
                want_slack = max(want_slack, (t - (v + e) - 1) if v is not None else t)
            if room >= limit:
                break
    if report_open:
        return count, room, want_slack, room < limit and qi >= cap and qi < len(queue)
    return count, room, want_slack


def reachable_area(world: WorldMap, occ: Occupancy, start: int, t0: int, need: int, cap: int,
                   want: int | None = None, want_slack: int = 0) -> tuple[int, bool]:
    """(count, want_reached) from `flood`: the reachable tile count (the fill stops once
    the pearl-free room reaches `need`) and whether `want` was entered with at least
    `want_slack` steps to spare. See `flood` for every rule."""
    count, _, slack = flood(world, occ, start, t0, need, cap, want)
    return count, slack >= want_slack


def trap_limits(length: int, margin: int, cap: int, big_length: int, big_ratio: float,
                big_cap_max: int) -> tuple[int, int]:
    """(margin, cap) for the survival flood (trap_rank, after_path) of a dragon `length`
    long, given the base margin and flood cap.

    A dragon at least `big_length` long (> 0; 0 = off) gets a stricter check:
    margin + int(length * big_ratio), and a cap of max(cap, min(big_cap_max, 2 * length)),
    so its pocket test sees a region about twice its size before calling it "open".
    Why (feat/c10-champion, vs botv3): our 100-180 long dragons coil into their own
    zig-zags in pearl rooms (g06 r232: a 183-long dragon walled itself in), and with a cap
    of 140 a region is "open" as soon as 140 tiles were counted, which is less than the
    dragon. Only big dragons, which are few, pay for the larger floods.

    Edge cases: a cap already above big_cap_max is kept; big_ratio 0 leaves the margin.
    """
    if 0 < big_length <= length:
        margin += int(length * big_ratio)
        cap = max(cap, min(big_cap_max, 2 * length))
    return margin, cap


def trap_rank(world: WorldMap, occ: Occupancy, dest: int, length: int, margin: int, cap: int,
              own_tail: int | None, tail_slack: int = 0, budget=None, fill: int = 0,
              report_open: bool = False):
    """How survivable moving onto `dest` this turn is: (safe, tail_slack_reached, room, count).

    Safe if the pearl-free room reachable from dest is at least length + margin, or if
    our own tail is reachable with `tail_slack` steps to spare (following the tail is
    survivable while nothing else interferes and we eat at most `tail_slack` more pearls
    than the flood already counted), or if the flood expanded `cap` tiles and still had
    more queued: the region is bigger than we are willing to measure, so it is not a
    pocket. Without that last rule a dragon longer than about cap - margin could never
    be safe in a region with pearls (room stays below need however big the region), and
    it would fall back to local moves every turn and eat itself to death (help vs greedy:
    73 turns "all-trapped", length 114 -> 187, then hit itself).
    A pearl on `dest` keeps the tail in place for a turn, so a pocket whose only exit is
    the tail's tile is NOT safe when dest holds a pearl; and a sealed region carpeted
    with pearls is not room, however large.
    tail_slack_reached is -1 when the tail was not reached at all; the remaining fields
    rank unsafe options (see strategy._best_local).
    fill (feat/c12-robust-path, growth control): the flood keeps going until the room
    reaches max(need, fill) (still bounded by `cap`), so room and count describe a region
    up to `fill` big; the verdict is still judged against need. report_open: append
    flood's `open` (the fill stopped at `cap` with tiles queued) as a fifth field.
    """
    need = max(2, length + margin)
    count, room, slack, is_open = flood(world, occ, dest, 1, max(need, fill), cap, own_tail, budget, True)
    ok = room >= need or slack >= tail_slack or is_open
    if report_open:
        return ok, slack, room, count, is_open
    return ok, slack, room, count


def after_path(world: WorldMap, occ: Occupancy, body: list[int], length: int, path: list[int],
               margin: int, cap: int, tail_slack: int = 0, budget=None, headroom: int = 0,
               headroom_ratio: float = 0.0, head_reach: int = 0,
               head_near: int = 0, strict_length: int = 0, cap_max: int = 0) -> tuple[bool, int, int, int]:
    """How survivable it is to have followed `path` (tiles, start excluded, the last one
    is where the head ends): trap_rank's (safe, tail_slack_reached, room, count), judged
    from the end of the path with the body we would have then.

    The one-step trap check only asks whether the first step has room; a path into a
    pocket full of pearls passes it and then grows us until the pocket cannot hold us
    (schooltime vs hunter: four deaths in one kelp classroom). This asks the question
    again where the path ends:
      - pearls on the path (present, or spawning before we pass: pearl_at) are eaten, so
        the length becomes length + eaten and the body is the path reversed followed by
        the front of `body` (our segments, head first), cut to that length
      - every other segment has moved on len(path) turns: its vacate time drops by that
        much, and those that reach 0 are gone; unknown times stay unknown
      - heads have moved, but we do not know where, so no tile is `risky`; remembered
        and contested tiles stay blocked; occ.now advances by len(path)
    Safe (as trap_rank) if the pearl-free room from the end is at least the new length
    + margin, or the new tail is reachable with `tail_slack` steps to spare, or the
    flood hit `cap` with tiles still queued.

    Edge cases: an empty path judges the head where it stands (t0 = 0, nothing eaten);
    a `body` shorter than `length` (we have not seen all of ourselves) keeps what is
    known, the tail is then unknown and only room can make the end safe; a path longer
    than the body leaves only path tiles; budget as in flood.

    Robust end check (feat/c12-robust-path; all 0 = claudebot11's check). Half of the
    bad runs (trapped / emergency split, all-blocked) came one turn after a target whose
    end passed with room exactly == need, or "open" at the cap, and the pocket then shrank
    ~90% as other heads moved in (claudebot12/VERSION.md):
      - headroom / headroom_ratio: the room must reach need + max(headroom,
        int(new_len * headroom_ratio)) (the flood keeps going that far, within `cap`)
      - head_reach / head_near: tiles within head_reach steps of a foreign head (teammates
        included) whose head is within head_near (wrapped Manhattan) of the path end count
        as taken (future_state): heads move while we walk the path
      - strict_length (> 0): from that new length on, hitting the cap is not "open" (only
        room or the tail make the end safe) and the cap rises to
        max(cap, min(cap_max, 2 * new_len)), so a giant measures a region twice its size
        (a 140-tile cap called "open" regions smaller than the dragon itself)
    """
    k = len(path)
    future, segs, new_len = future_state(world, occ, body, length, path, head_reach, head_near)
    tail = segs[-1] if len(segs) == new_len and segs else None
    end = path[-1] if k else (body[0] if body else -1)
    if end < 0:
        return False, -1, 0, 0
    need = max(2, new_len + margin)
    if headroom > 0 or headroom_ratio > 0:
        need += max(headroom, int(new_len * headroom_ratio))
    strict = 0 < strict_length <= new_len
    if strict:
        cap = max(cap, min(cap_max, 2 * new_len))
    count, room, slack, is_open = flood(world, future, end, 0, need, cap, tail, budget, True)
    return (room >= need or slack >= tail_slack or (is_open and not strict)), slack, room, count


def future_state(world: WorldMap, occ: Occupancy, body: list[int], length: int,
                 path: list[int], head_reach: int = 0, head_near: int = 0) -> tuple[Occupancy, list[int], int]:
    """(occupancy, segments, length) once `path` is followed, as after_path judges it:
    pearls on the path are eaten (pearl_at), our body is the path reversed followed by the
    front of `body` cut to the new length (own vacate times exact), every other segment's
    vacate time drops by len(path) (gone at 0, unknown stays unknown), no tile is risky,
    and occ.now advances by len(path). An empty path keeps `body` as it is.
    With head_reach > 0 the tiles within head_reach steps (world.nbr, so kelp stops it and
    portals carry it) of every head in occ.head_tiles within head_near (wrapped Manhattan)
    of the path end are risky instead (the flood treats them as blocked); the end itself
    never is. Cost: at most 13 tiles per nearby head at reach 2."""
    k = len(path)
    now = occ.now
    eaten = 0
    for i, idx in enumerate(path):
        eaten += pearl_at(world, idx, now + i)
    new_len = length + eaten
    segs = path[::-1] + body[:max(0, new_len - k)] if k else list(body)
    segs = segs[:new_len]
    own = {idx: new_len - i for i, idx in enumerate(segs)}
    vac = {}
    own_old = occ.own
    for idx, v in occ.vacate.items():
        if idx in own_old:
            continue
        if v >= UNKNOWN_VACATE:
            vac[idx] = v
        elif v > k:
            vac[idx] = v - k
    vac.update(own)
    risky = set()
    end = path[-1] if k else (body[0] if body else -1)
    if head_reach > 0 and end >= 0 and occ.head_tiles:
        nbr = world.nbr
        w, h = world.w, world.h
        for hd in occ.head_tiles:
            if manhattan(hd, end, w, h) > head_near:
                continue
            ring = [hd]
            seen = {hd}
            for _ in range(head_reach):
                nxt = []
                for c in ring:
                    for n in nbr[c * 4:c * 4 + 4]:
                        if n >= 0 and n not in seen:
                            seen.add(n)
                            nxt.append(n)
                ring = nxt
            risky |= seen
        risky.discard(end)
    future = Occupancy(vac, occ.head_tiles, risky, own, now + k, occ.remembered, occ.visible,
                       occ.seen_only, None, occ.contested)
    return future, segs, new_len


def pocket_certain(world: WorldMap, occ: Occupancy, dest: int, length: int, cap: int,
                   own_tail: int | None, budget=None) -> bool:
    """Whether stepping onto `dest` is a pocket even when nobody else closes it: a flood
    from dest (as trap_rank's, t0 = 1) that does not block the tiles next to foreign
    heads (occ.risky_tiles) or lower-id teammates (occ.contested), and lets other bodies
    leave on their reconstructed times (no occ.slack), reaches fewer than `length` tiles
    and not our own tail (`own_tail`; None = unknown, never reached).
    The survival flood is pessimistic on purpose (a step is safe only if it stays safe
    whatever the heads next to it do); this is the other side: True only when the pocket
    is too small for us even if every other dragon moves out of the way. Remembered and
    unseen tiles stay as the survival flood treats them.
    Edge cases: length <= 1 is False (any tile holds us); budget as in flood (an early
    stop undercounts, which can only make this True, so callers should check the budget)."""
    if length <= 1:
        return False
    free = Occupancy(occ.vacate, occ.head_tiles, set(), occ.own, occ.now, occ.remembered, occ.visible,
                     occ.seen_only)
    count, _, slack, is_open = flood(world, free, dest, 1, length + 1, cap, own_tail, budget, True)
    return count < length and slack < 0 and not is_open


def split_legal(length: int, k: int, unit_count: int, unit_limit: int) -> bool:
    """Whether `SPLIT k` is legal (documentation/official/splitting.md): the child keeps
    k >= 2 segments, the parent keeps length - k >= 2, and the team has fewer than
    unit_limit living dragons. An illegal split kills the parent ("no valid action"), so
    every SPLIT the bot emits must pass this. unit_count is the engine's UNIT_COUNT for
    this turn (it already includes children split off earlier this round)."""
    return k >= 2 and length - k >= 2 and unit_count < unit_limit


def child_occupancy(occ: Occupancy, segments: list[int], k: int) -> Occupancy:
    """The Occupancy the child of `SPLIT k` will face on its first move, seen from here.

    segments: our whole body, head first (len == our length). The child is the rear k
    segments reversed: its head is our tail segments[-1], its tail is segments[-k]. It
    moves later this same round (it gets the highest id), so, as for any step t = 1:
      - child segment j (0 = its head) is its own, vacate k - j (its tail frees at t = 2)
      - the parent (segments[:P], P = length - k) does not move this round: segment i
        vacates P - i (its new tail is blocked at t = 1 and free at t = 2); its head is
        a head tile (blocked)
      - every other tile keeps occ's vacate time; occ's own segments are replaced by
        the two tables above
      - risky tiles stay as they are: enemy (and higher-id teammate) heads can still move
        next to the child before it moves. The parent is a lower id than the child and
        has already acted, so its neighbours are not risky for the child; contested
        tiles (next to lower-id teammates) stay contested.
    Edge cases: k outside [2, len(segments) - 2] or a body shorter than k + 2 returns
    None (no legal child to judge).
    """
    n = len(segments)
    if k < 2 or n - k < 2:
        return None
    p = n - k
    own_old = occ.own
    vac = {idx: v for idx, v in occ.vacate.items() if idx not in own_old}
    for i in range(p):
        vac[segments[i]] = p - i
    child = {}
    for j in range(k):
        child[segments[n - 1 - j]] = k - j
    vac.update(child)
    heads = set(occ.head_tiles)
    heads.add(segments[0])
    return Occupancy(vac, heads, occ.risky_tiles, child, occ.now, occ.remembered, occ.visible,
                     occ.seen_only, None, occ.contested)


def split_child_viable(world: WorldMap, occ: Occupancy, segments: list[int], k: int, margin: int,
                       cap: int, tail_slack: int = 0, exits: int = 1, budget=None,
                       exits_unseen: int | None = None) -> bool:
    """Whether the child of `SPLIT k` would spawn with at least `exits` first steps that
    are SAFE (no kelp, no segment, no head, no foreign head next to it; see classify_step)
    and survivable (trap_rank with the child's length k, its tail segments[-k], and
    child_occupancy). A split must never create an immediately trapped child.

    With `exits_unseen` given, a child whose head (our tail) lies outside this turn's
    window (occ.visible; ignored when that is empty, as in hand-built occupancies) needs
    that many exits instead of `exits`: around a tail out of view, behind a portal or
    beyond a long body, we see neither the edges nor the heads that may move next to it
    before the child's first move (lab/crowd: queen_of_spades, a child born behind a
    portal with one exit found a teammate's head on it, kelp on two sides, and died on
    its first turn).
    Edge cases: an illegal k (see child_occupancy) or an empty body is False; exits <= 0
    is True whenever k is legal (the caller opted out of the check); the child's reverse
    step is its own neck and is always BLOCKED; a portal step onto a tile outside this
    turn's window is RISKY, so never counted.
    """
    cocc = child_occupancy(occ, segments, k)
    if cocc is None:
        return False
    if exits <= 0:
        return True
    head = segments[-1]
    tail = segments[-k]
    if exits_unseen is not None and occ.visible and head not in occ.visible:
        exits = exits_unseen
    good = 0
    for d in DIRS:
        status, dest = classify_step(world, cocc, head, d, 1)
        if status != SAFE:
            continue
        if trap_rank(world, cocc, dest, k, margin, cap, tail, tail_slack, budget)[0]:
            good += 1
            if good >= exits:
                return True
    return False


def split_child_safe_steps(world: WorldMap, occ: Occupancy, segments: list[int], k: int) -> list[int]:
    """The destinations of the SAFE first steps (classify_step on child_occupancy, t = 1)
    of the child of `SPLIT k`, whose head is our tail segments[-1]; no room check.
    feat/c10-sacrifice: a child running down a dead-end corridor full of pearls has a
    first step but never trap_rank's room (it eats, grows and splits again at the end).
    Edge cases: an illegal k (child_occupancy None) or a body shorter than k + 2 is []."""
    cocc = child_occupancy(occ, segments, k)
    if cocc is None:
        return []
    head = segments[-1]
    out = []
    for d in DIRS:
        status, dest = classify_step(world, cocc, head, d, 1)
        if status == SAFE:
            out.append(dest)
    return out


def split_child_loose(world: WorldMap, occ: Occupancy, segments: list[int], k: int, min_pearls: int,
                      reach: int, budget=None) -> bool:
    """The loose child test of trapped_split (cfg.trapped_split_loose_child): the child of
    `SPLIT k` has a SAFE first step (split_child_safe_steps) and either can split again
    itself (k >= 4) or finds at least `min_pearls` pearls (pearl_at: seen, or a spawn due
    before it gets there) among the first `reach` tiles of a flood from one of those steps,
    with the child's occupancy. Cost: at most one flood of `reach` nodes per SAFE step.
    Edge cases: no SAFE step is False; min_pearls <= 0 accepts any SAFE step."""
    dests = split_child_safe_steps(world, occ, segments, k)
    if not dests:
        return False
    if k >= 4 or min_pearls <= 0:
        return True
    cocc = child_occupancy(occ, segments, k)
    for dest in dests:
        count, room, _ = flood(world, cocc, dest, 1, reach + 1, reach, None, budget)
        if count - room >= min_pearls:
            return True
    return False


def closes_teammate(world: WorldMap, occ: Occupancy, dest: int, eats: bool = False,
                    cap: int = 10) -> bool:
    """Whether moving our head onto `dest` this turn shuts a teammate into a pocket it
    cannot fit, when leaving `dest` free would not have (claudebot6/VERSION.md, "Diagnosis":
    most teammate-closed pockets were closed by a teammate stepping into, or next to, the
    dying dragon's last free tile).

    Checked for every head in occ.team_heads within two steps of `dest` (across edges, so
    portals count): a small time-aware flood from that head, as the teammate would move,
    must reach `need` tiles, where need = min(cap, visible length + 1) with the visible
    length from occ.team_len (at least 2: every dragon is 2 long; a teammate longer than
    its visible part is judged by the part we see). It is True for the first teammate
    whose flood falls short of `need` with `dest` blocked (our new head, and our tail kept
    if `eats`) but reaches it with `dest` free and our tail moving: our step is what
    closes it.

    Timing, one teammate step t (t = 1 is its next move, after ours): every dragon moves
    once between two of its steps, so
      - our own segment with vacate v is gone once we have moved v times: blocked iff
        v + eats > t (a pearl on `dest` keeps our tail one more step);
      - any other segment (the teammate's own included) is blocked iff v >= t, as in
        Occupancy.blocked_at; unknown segments never vacate; other heads are blocked;
      - kelp and unlinked portals are closed; risky and contested tiles are not
        counted against the teammate (it may take them).

    Edge cases: dest < 0, no teammates, or none within two steps of dest is False; a
    teammate already shut in whether or not we take `dest` is not our doing (False).
    What a dragon can know: only teammates whose head is in its window or memory this
    turn; a remembered segment is treated like a visible one.
    Cost: at most one flood of `cap` tiles per nearby teammate head, twice.
    """
    if dest < 0 or not occ.team_heads:
        return False
    nbr = world.nbr
    near = set()
    for a in nbr[dest * 4:dest * 4 + 4]:
        if a < 0:
            continue
        if a in occ.team_heads:
            near.add(a)
        for b in nbr[a * 4:a * 4 + 4]:
            if b >= 0 and b in occ.team_heads:
                near.add(b)
    if not near:
        return False
    for h in near:
        need = min(cap, max(2, occ.team_len.get(h, 1)) + 1)
        if _team_room(nbr, occ, h, dest, eats, need) < need <= _team_room(nbr, occ, h, -1, False, need):
            return True
    return False


def _team_room(nbr, occ: Occupancy, h: int, blocked: int, eats: bool, need: int) -> int:
    """Tiles a teammate whose head is on `h` can reach (its head excluded), up to `need`,
    with `blocked` closed as well; see closes_teammate for the timing rules."""
    vacate, own, heads = occ.vacate, occ.own, occ.head_tiles
    shift = 1 if eats else 0
    dist = {h: 0}
    queue = [h]
    qi = 0
    count = 0
    while qi < len(queue) and count < need:
        cur = queue[qi]
        qi += 1
        t = dist[cur] + 1
        for n in nbr[cur * 4:cur * 4 + 4]:
            if n < 0 or n in dist or n == blocked or n in heads:
                continue
            v = vacate.get(n)
            if v is not None:
                if n in own:
                    if v + shift > t:
                        continue
                elif v >= t:
                    continue
            dist[n] = t
            queue.append(n)
            count += 1
    return count


def head_free_steps(world: WorldMap, occ: Occupancy, h: int) -> list[int]:
    """The free steps of the head on tile h as that dragon sees them before it moves:
    neighbours across open edges and linked portals (world.nbr >= 0) that hold no head
    and are not blocked at t = 1 (Occupancy.blocked_at). Our own head counts as a head
    only if it is in occ.head_tiles (it is not: our body is in occ.vacate, so our
    current head tile is blocked as a segment)."""
    nbr = world.nbr
    heads = occ.head_tiles
    return [n for n in nbr[h * 4:h * 4 + 4] if n >= 0 and n not in heads and not occ.blocked_at(n, 1)]


def pressing_risky(world: WorldMap, occ: Occupancy, max_free: int, tiles: set[int] | None = None) -> set[int]:
    """The tiles of `tiles` (default occ.risky_tiles) next to a head with at most
    `max_free` free steps (head_free_steps). A head with more choices takes one tile of
    several and leaves the rest; a head with one or none is likely to take the one we
    count on. The survival flood may block only these (strategy, cfg.crowd_calm_heads and
    cfg.crowd_calm_max_free) instead of every tile next to a head. Cost: one short list
    per head in view (at most 4 blocked_at lookups each).
    max_free >= 4 returns `tiles` itself; an empty set returns it too."""
    tiles = occ.risky_tiles if tiles is None else tiles
    if max_free >= 4 or not tiles:
        return tiles
    out = set()
    nbr = world.nbr
    for h in occ.head_tiles:
        near = [n for n in nbr[h * 4:h * 4 + 4] if n >= 0 and n in tiles]
        if near and len(head_free_steps(world, occ, h)) <= max_free:
            out.update(near)
    return out


def trap_safe(world: WorldMap, occ: Occupancy, dest: int, length: int, margin: int, cap: int,
              own_tail: int | None, tail_slack: int = 0) -> tuple[bool, int]:
    """(safe, count) from `trap_rank`, for callers that only need the verdict."""
    safe, _, _, count = trap_rank(world, occ, dest, length, margin, cap, own_tail, tail_slack)
    return safe, count


def neck_directions(steps: list[tuple[int, int, int]], facing: int, neck: int | None) -> list[int]:
    """The directions of `steps` (first_steps' (status, direction, destination)) that
    squeeze our head into our own neck, the segment right behind it (movement.md: "a move
    which often proves fatal"; it always is: the neck is there during our move).

    `neck` is the neck's tile (OwnBody.segments[1]) or None when unknown. The steps whose
    destination is that tile are the neck; when none is (the head has just come out of a
    portal whose other end we have not linked: the step back crosses it, destination -1),
    the reverse of `facing` is, provided its destination is not a known tile (facing is
    the direction from the neck to the head, so the step back crosses the edge the head
    came in by, portal or not). Edge cases: neck None and a known back destination still
    gives the reverse (we do not know better); an empty `steps` gives []."""
    if neck is not None and neck >= 0:
        dirs = [d for _, d, dest in steps if dest == neck]
        if dirs:
            return dirs
    back = opposite(facing)
    for _, d, dest in steps:
        if d == back and (dest < 0 or neck is None or neck < 0):
            return [back]
    return []


def giant_threat(world: WorldMap, occ: Occupancy, head: int, d: int, enemy_heads) -> bool:
    """Whether the step d from `head` could end in a head-on we did not choose: its
    destination is next to one of `enemy_heads` (an enemy moves after us and may step
    there too), or it crosses a portal onto a tile out of view (blind_step). A RISKY
    status that comes only from a higher-id teammate is no threat: it sees our new head
    before it moves. Edge cases: an edge or unlinked portal (destination < 0) is False.
    """
    dest = world.nbr[head * 4 + (d & 3)]
    if dest < 0:
        return False
    if blind_step(world, occ, head, d):
        return True
    nbr = world.nbr
    for h in enemy_heads:
        base = h * 4
        if dest in nbr[base:base + 4]:
            return True
    return False


def fallback_direction(steps: list[tuple[int, int, int]], facing: int,
                       head_tiles: set[int] | None = None, team_heads: set[int] | None = None,
                       portal_dirs=None, neck_dirs=None) -> int:
    """The least bad direction when planning failed: SAFE before RISKY before BLOCKED,
    keep facing when tied, and never the reverse unless everything else is blocked
    (a RISKY sideways step beats a SAFE reverse: reversing squeezes into our own neck).
    Among BLOCKED steps (all fatal) an enemy head beats a portal whose far end we have
    never seen beats a body segment beats kelp beats a teammate's head: a head-on takes
    the enemy down with us; an unlinked portal (a direction in `portal_dirs`, destination
    -1) leads somewhere unknown, which may be free; kelp takes nobody, and a head-on with
    a teammate (a head in `team_heads`) kills two of our own dragons. (claudebot3 vs
    claudebot2: every one of our 50 head-to-head deaths in 18 games was a teammate pair,
    until teammate heads ranked last. lab/crowd: a split child born with kelp on two
    sides, its parent's head on the third and an unlinked portal on the fourth took the
    kelp, "hit a wall".) With `portal_dirs` empty (cfg.crowd_blind_portal_fallback off)
    an unlinked portal ranks with kelp, below a body: claudebot6's order exactly.

    `neck_dirs` (neck_directions; strategy passes it with cfg.fallback_avoid_neck) are
    the BLOCKED steps into our own neck: they rank below kelp and every body, above only
    a teammate's head. So the full BLOCKED order, best first: enemy head (both die),
    unlinked portal that is not our neck (unknown, may be free), body segment (ours or
    another dragon's: every segment in view is still there while we move, the tail
    included, so a tail about to leave is no better), kelp, our own neck, a teammate's
    head (kills two of ours). Our neck is as fatal as a body or kelp, but it is the one
    move that looks like a bug (claudebot10, documentation/onlyhuman/claudebotproblems.md:
    "moving its head into own neck"), and an unlinked portal behind us is our neck, not an
    unknown (the head just came through it). Ties keep facing, then N, E, S, W order."""
    best, best_key = facing, (-1, -1, -1, -1)
    back = opposite(facing)
    heads = head_tiles or ()
    team = team_heads or ()
    portals = portal_dirs or ()
    necks = neck_dirs or ()
    for status, d, dest in steps:
        if status == BLOCKED:
            if dest in team:
                rank = 0
            elif d in necks:
                rank = 1
            elif dest in heads:
                rank = 5
            elif dest < 0:
                rank = 4 if d in portals else 2
            else:
                rank = 3
            key = (0, rank, 0, 1 if d == facing else 0)
        else:
            key = (1 if d == back else 2, 0, status, 1 if d == facing else 0)
        if key > best_key:
            best, best_key = d, key
    return best
