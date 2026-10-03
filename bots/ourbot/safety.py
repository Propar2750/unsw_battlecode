"""Safety (spec: docs/specs/2026-09-27-pearl-search-rework-design.md): a goal is
only worth taking if, from the body we'll have when we get there, the snake has
room to keep moving. safe_check answers with one of three codes:
  ROOM            ROOM_TILES tiles reached, or a way back along our own trail;
  UNKNOWN_NO_PATH no room through seen edges, but some edge was unseen;
  NO_WAY_BACK     no room, and every edge met was seen: a certain trap.
A snake trapped after all can still split its way out (main.py), so the check
only asks for a little room, not room for the whole body. Tunable numbers
live in hyperparameters.py.

Two flags on a single move (our head onto idx), asked by the planners:
  enemy_check     an enemy head that sees us as longer could sprint into us there;
  friendly_check  the move takes an ally head's last free neighbour (Level 1,
                  spec docs/specs/2026-10-02-friendly-check.md): NORMAL only,
                  switched by hyperparameters.FRIENDLY_CHECK.
Both are cached for the turn; clear_cache forgets every cache here.
"""
import config
import enemy_length
import hyperparameters
import intel
import pathfinding
import portalprobe
from helper import Constants

ROOM = 0
UNKNOWN_NO_PATH = 1
NO_WAY_BACK = 2


def final_body(body_tiles, path_tiles, eat: bool = True) -> list:
    """Our body (tail first) after walking path_tiles, eating a pearl on the last step if eat.

    Assumes nothing is eaten earlier on the path. Without eating the length
    stays len(body_tiles); eating adds one.
    """
    keep = len(body_tiles) + (1 if eat else 0)
    tiles = list(body_tiles) + list(path_tiles)
    return tiles[-keep:] if keep else []


# This turn's _safety results, keyed by final body. A result depends only on
# the Map, the round and the final body, and some checks repeat within a turn
# (find_nearest_pearl's first-step check and fallback_dir's one-step check
# often test the same state). Reset whenever the Map or the round changes,
# like pathfinding's search cache.
_safety_cache: dict = {}
_safety_m = None
_safety_now = None

# This turn's enemy_check results, keyed by (idx, our body): pearls, the
# explorer and fallback often ask about the same first steps. Reset the same
# way, with its own Map/round so the two caches never reset each other.
_enemy_cache: dict = {}
_enemy_m = None
_enemy_now = None

# This turn's friendly_check state: _friendly_heads, the ally heads our move
# could box in, each with its neighbours that aren't blocked whatever we do
# (built once per turn, see _ally_heads), and _friendly_cache, the results
# keyed by (idx, our body). Own Map/round reset, like enemy_check's.
_friendly_cache: dict = {}
_friendly_heads: list = []
_friendly_m = None
_friendly_now = None

# DEBUG only: ("FRIENDLY", round, idx, "x,y") per new flag, for main.py to log
# (safety has no controller); empty and never filled outside DEBUG.
friendly_log: list = []


def clear_cache() -> None:
    """Forget cached safety, enemy_check and friendly_check results.

    Needed only if the Map (or the enemy length table) is edited mid-turn
    after a check (and in tests).
    """
    global _safety_m, _safety_now, _enemy_m, _enemy_now, _friendly_m, _friendly_now
    _safety_cache.clear()
    _safety_m = None
    _safety_now = None
    _enemy_cache.clear()
    _enemy_m = None
    _enemy_now = None
    _friendly_cache.clear()
    _friendly_heads.clear()
    _friendly_m = None
    _friendly_now = None


def _turn_cache(m, now: int) -> dict:
    """_safety_cache, emptied first if the Map or the round changed since it was filled."""
    global _safety_m, _safety_now
    if _safety_m is not m or _safety_now != now:
        _safety_cache.clear()
        _safety_m = m
        _safety_now = now
    return _safety_cache


def _room_search(m, vb, head: int, now: int, max_age: int, room: int, portals: bool = True):
    """(code, tiles reached) of the room search from head for the body vb (see safe_check).

    Seen edges only; with portals False (the queen, pol.cross_portals) no
    portal edge either, linked or not, so room is only space she can use
    (an unlinked portal then counts as kelp, not as an unseen way out). ROOM at the first trail tile or at `room` tiles (the
    policy's room_tiles: ROOM_TILES, or QUEEN_ROOM_TILES for the queen); else
    UNKNOWN_NO_PATH if an unseen edge was left out, else NO_WAY_BACK. Other
    dragons block a tile if seen within max_age rounds (0: this round, as
    safe_check; -1: never, as escape_check).
    """
    gap = hyperparameters.TRAIL_GAP
    length = vb.length
    seg = vb.seg
    known = vb.known_prefix
    count = 0

    def trail(idx, t):
        # a trail tile our body has already left, with spare steps: follow the trail back round
        # or ROOM_TILES tiles reached: room to keep moving
        nonlocal count
        count += 1
        k = seg.get(idx)
        if k is not None and 1 <= k <= known and (t - 1) - (length - k) >= gap:
            return True
        return count >= room

    search = pathfinding.Search(m, head, now, max_age, vb, True, portals=portals)
    search.run(goal=trail)
    if search.found >= 0:
        code = ROOM
    elif search.unseen_skipped:
        code = UNKNOWN_NO_PATH
    else:
        code = NO_WAY_BACK
    return code, count


def _safety(m, body_tiles, path_tiles, now: int, eat: bool = True, *, pol):
    """(code, tiles reached) for the state after walking path_tiles. See safe_check.

    Cached for the turn by final body, pol.room_tiles and pol.cross_portals:
    asking again about the same state gives the stored answer without
    searching, and a queen check never reuses a normal one. Without
    pol.cross_portals the room search doesn't cross portals. Without pol.allow_unknown_no_path (the
    queen), UNKNOWN_NO_PATH comes back as ROOM if the search reached
    pol.fog_room_tiles tiles before unseen edges stopped it (wide fog counts
    as room), else as NO_WAY_BACK.
    """
    if not body_tiles:
        return NO_WAY_BACK, 0
    res = _raw(m, final_body(body_tiles, path_tiles, eat), now, pol)
    if res[0] == UNKNOWN_NO_PATH and not pol.allow_unknown_no_path:
        return (ROOM if res[1] >= pol.fog_room_tiles else NO_WAY_BACK), res[1]
    return res


def _raw(m, final, now: int, pol):
    """(code, tiles reached) of the room search from the body `final` (tail first), unmapped, cached for the turn.

    Shared by _safety (which then maps UNKNOWN_NO_PATH for the queen) and
    trap_class (which doesn't): the cache key is the body, pol.room_tiles
    and pol.cross_portals. Empty final or an unknown head -> (NO_WAY_BACK, 0).
    """
    if not final:
        return NO_WAY_BACK, 0
    head = final[-1]
    if head < 0:
        return NO_WAY_BACK, 0
    cache = _turn_cache(m, now)
    key = (tuple(final), pol.room_tiles, pol.cross_portals)
    res = cache.get(key)
    if res is None:
        res = cache[key] = _room_search(m, pathfinding.VirtualBody(final), head, now, 0, pol.room_tiles,
                                        pol.cross_portals)
    return res


def trap_class(m, body_tiles, now: int, *, pol):
    """(code, tiles reached) for the body body_tiles (tail first, head last) as it stands: how trapped it is.

    The raw room search of safe_check (pol.room_tiles, pol.cross_portals),
    without mapping the queen's UNKNOWN_NO_PATH to ROOM or NO_WAY_BACK
    (spec docs/specs/2026-10-02-queen-survival.md §4):
      ROOM            room found (a trail tile, or pol.room_tiles reached);
      UNKNOWN_NO_PATH no room, but an unseen edge was left out: maybe trapped;
      NO_WAY_BACK     no room and nothing unseen: definitely trapped.
    tiles reached: how many tiles the search reached (more = a bigger
    pocket, for ranking traps against each other). Cached for the turn with
    safe_check's searches (same key: a body already checked costs nothing).

    Edge cases: empty body_tiles or an unknown head (-1) -> (NO_WAY_BACK, 0).
    """
    return _raw(m, list(body_tiles), now, pol)


def safe_check(m, body_tiles, path_tiles, now: int, eat: bool = True, *, pol) -> int:
    """ROOM, UNKNOWN_NO_PATH or NO_WAY_BACK for the state after walking path_tiles.

    The body after the walk (final_body, eating at the end if eat) becomes a
    pathfinding.VirtualBody, so the tail frees its tiles as the head moves
    on. A BFS from its head over seen edges only (unseen edges count as kelp)
    returns ROOM at the first of:
      - trail: a tile holding final segment k >= 1, reached at step t with
        (t - 1) - (L' - k) >= TRAIL_GAP, segments 0..k-1 all known. From
        there the snake can follow its old trail back round;
      - room: pol.room_tiles tiles reached (the start tile not counted):
        ROOM_TILES, or QUEEN_ROOM_TILES for the queen.
    Running out of tiles first gives UNKNOWN_NO_PATH if the search left out
    an unseen edge, else NO_WAY_BACK. The queen (pol.allow_unknown_no_path
    False) never gets UNKNOWN_NO_PATH: fog the search reached after at least
    pol.fog_room_tiles (QUEEN_FOG_TILES) tiles counts as ROOM, narrower fog
    as NO_WAY_BACK. Without pol.cross_portals (the queen) the search never
    crosses a portal, linked or not (spec docs/specs/2026-10-02-queen-bubble.md
    §2), and an unlinked one is kelp to it, not an unseen edge.
    Blocked tiles include other dragons
    seen this round, so a space closed off by other dragons is a trap, the
    same as kelp. Cost: at most ROOM_TILES tiles per check.

    Known risk: a 1-wide dead end longer than ROOM_TILES counts as ROOM;
    splitting is the way out if the snake does get trapped.

    Edge cases: empty body_tiles or an unknown final head -> NO_WAY_BACK.
    An empty path checks the current state.
    """
    return _safety(m, body_tiles, path_tiles, now, eat, pol=pol)[0]


# Segment index given to the parent's tiles in escape_check's search: blen - BLOCKED is always
# more than the step, so the tile never frees (and the trail rule never counts it).
BLOCKED = -(1 << 30)


def escape_check(m, final_tiles, now: int, *, pol) -> bool:
    """True if, after the planned split, the tail half has room to walk out (spec 2026-09-30 §4).

    final_tiles: our body (tail first) the turn after the last bite. The planned
    split keeps the 2 head segments (the parent) and splits the rest off as a
    child, whose head is our old tail final_tiles[0], facing away from
    final_tiles[1]. The child's first turn is fallback.first_turn_dir: of
    heading, right, left, back, it takes the first step that isn't kelp, its
    own body or the parent (an unlinked portal counts as a step). That step is
    modelled here, then the room search (_room_search) runs from the child's
    body after it, with the parent's 2 tiles blocked for good. It passes on
    ROOM, or on UNKNOWN_NO_PATH once it has reached ESCAPE_FOG_TILES tiles
    (the child walks out over tiles we have seen; fog that far out is taken
    as a way on) if pol.unseen_counts_as_room. The room needed is
    pol.room_tiles; without pol.cross_portals the room search doesn't cross
    portals (only the queen's policy has that, and she never plans pockets,
    so in play this always crosses them).

    Other dragons are ignored everywhere here, teammates and enemies alike
    (no occupancy, no enemy_check, max_age=-1 in the room search): the split
    comes turns after the plan, and by then they have moved (user, 2026-09-30).
    So only kelp, unlinked portals, the child's own body and the parent count.

    Cached for the turn by final body and policy, like _safety.

    Edge cases: fewer than 4 tiles (a half would be under 2) -> False; the
    child's head unknown (-1) -> False; no step that isn't kelp, own body or
    parent -> False; the step first_turn_dir would take is an unlinked portal
    (can't follow it) -> False. Heading: the direction from final_tiles[1] to
    final_tiles[0], or N if final_tiles[1] is unknown or not a neighbour.
    """
    L = len(final_tiles)
    if L < 4 or final_tiles[0] < 0:
        return False
    cache = _turn_cache(m, now)
    key = ("escape", tuple(final_tiles), pol.room_tiles, pol.unseen_counts_as_room, pol.cross_portals)
    hit = cache.get(key)
    if hit is not None:
        return hit
    ch = final_tiles[0]
    child = list(final_tiles[L - 3::-1])            # tail first; its head is our old tail
    child_set = set(child)
    parent = {t for t in final_tiles[L - 2:] if t >= 0}
    nbr, pearl = m.nbr, m.pearl
    neck = final_tiles[1]
    heading = 0
    if neck >= 0:
        for d in range(4):
            if nbr[neck * 4 + d] == ch:
                heading = d
                break
    res = False
    base = ch * 4
    for d in (heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3):
        nxt = nbr[base + d]
        if nxt == -1:
            continue                                # kelp
        if nxt == -2:
            break                                   # first_turn_dir takes an unlinked portal: can't follow
        if nxt in child_set or nxt in parent:
            continue
        after = final_body(child, [nxt], eat=bool(pearl[nxt]))
        vb = pathfinding.VirtualBody(after)
        for p in parent:
            vb.seg[p] = BLOCKED
        code, count = _room_search(m, vb, nxt, now, -1, pol.room_tiles, pol.cross_portals)
        res = code == ROOM or (pol.unseen_counts_as_room and code == UNKNOWN_NO_PATH
                               and count >= hyperparameters.ESCAPE_FOG_TILES)
        break
    cache[key] = res
    return res


def _seen_length(m, tiles_set, h: int) -> int:
    """How many tiles of tiles_set lie in the 7x7 window centred on tile h.

    That is what a dragon with its head on h sees of a body on tiles_set:
    vision is a Chebyshev radius of 3 round the head, wrapping round the
    board, so a tile counts when its wrapped dx and dy from h are both at
    most 3.

    Edge cases: boards narrower (or shorter) than 7 make the window repeat
    tiles; each tile of the set is counted once all the same. -1
    placeholders must not be in tiles_set (callers leave them out). An empty
    set -> 0.
    """
    w, bh = m.w, m.h
    hy, hx = divmod(h, w)
    count = 0
    for t in tiles_set:
        ty, tx = divmod(t, w)
        dx = (tx - hx) % w
        if dx > 3 and w - dx > 3:
            continue
        dy = (ty - hy) % bh
        if dy > 3 and bh - dy > 3:
            continue
        count += 1
    return count


def _can_reach(m, h: int, idx: int, length: int, post_set, now: int) -> bool:
    """True if a dragon with its head on h, `length` long, can sprint onto idx this turn.

    A layered BFS over m.nbr from h, at most SPRINT_ATTACK_MAX_STEPS steps,
    the last one onto idx. A step along slot s is usable iff nbr[s] >= 0:
    kelp (-1) and unlinked portals (-2) are not, but an edge we haven't seen
    (edge 0) whose nbr is a real tile is, since the dragon on h sees its own
    surroundings even where we don't. Every tile entered before idx must be
    passable for it: not in post_set (our body after our move) and no other
    dragon segment seen there this round (occ != 0 and last_seen == now;
    post_set is tested first, as occ can be stale under our own body). idx
    itself is the target and is not tested.

    Paying follows the sprint rules (attacking.py) as attacking.simulate
    does: the first ceil(length/4) steps are free (length as the move
    starts); a paid step fails at length <= 2, and entering a tile other
    than idx changes the length by +1 for a pearl there (m.pearl), -1 when
    the step was paid. So a reach within the free steps is always
    affordable and a pearl on the way pays for one step. The dragon's own body shape is unknown and ignored,
    apart from its segments in occ blocking like any other dragon's.
    Each tile keeps its best length so far: a state reached no later with
    at least as much length can do all the other can.

    Cost: at most the tiles within SPRINT_ATTACK_MAX_STEPS - 1 steps of h,
    4 edges each.

    Edge cases: h == idx is not a sprint -> False (the caller skips it). A
    route through h itself is blocked by the head's own occ entry.
    """
    if h == idx:
        return False
    nbr, occ, last_seen, pearl = m.nbr, m.occ, m.last_seen, m.pearl
    max_steps = hyperparameters.SPRINT_ATTACK_MAX_STEPS
    free = max(1, (length + 3) // 4)            # ceil(length/4) free steps; a single step is always free
    layer = {h: length}
    best = {}                                   # tile -> best length on entering it
    for j in range(1, max_steps + 1):
        nxt = {}
        cost = 1 if j > free else 0
        for t, ln in layer.items():
            if cost and ln <= 2:
                continue                        # can't pay for step j
            b = t * 4
            for d in range(4):
                n = nbr[b + d]
                if n < 0:
                    continue                    # kelp or unlinked portal
                if n == idx:
                    return True
                if j == max_steps or n in post_set or (occ[n] and last_seen[n] == now):
                    continue
                nl = ln + (1 if pearl[n] else 0) - cost
                if nl > best.get(n, -1):
                    best[n] = nl
                    nxt[n] = nl
        if not nxt:
            return False
        layer = nxt
    return False


def reach_set(m, h: int, length: int, blocked, now: int) -> set:
    """Every tile the dragon with its head on h, `length` long, can sprint onto this turn.

    The same search as _can_reach (same steps, paying, pearls, barriers and
    length pruning), with no target: every tile a step could enter is
    recorded, so reach_set(...) contains idx iff _can_reach(m, h, idx,
    length, blocked, now). h itself is never in it (_can_reach(h, h) is
    False). blocked plays post_set's part: tiles that can't be passed
    through (they can still be the last step).

    Blocking fewer tiles only ever reaches more, so with blocked a subset of
    our body after any move we might make, the set is a superset of what the
    head can reach whichever move we make (spec 2026-10-02-queen-cpu.md §1a).
    """
    nbr, occ, last_seen, pearl = m.nbr, m.occ, m.last_seen, m.pearl
    max_steps = hyperparameters.SPRINT_ATTACK_MAX_STEPS
    free = max(1, (length + 3) // 4)
    layer = {h: length}
    best = {}
    out = set()
    for j in range(1, max_steps + 1):
        nxt = {}
        cost = 1 if j > free else 0
        for t, ln in layer.items():
            if cost and ln <= 2:
                continue
            b = t * 4
            for d in range(4):
                n = nbr[b + d]
                if n < 0:
                    continue
                out.add(n)
                if j == max_steps or n in blocked or (occ[n] and last_seen[n] == now):
                    continue
                nl = ln + (1 if pearl[n] else 0) - cost
                if nl > best.get(n, -1):
                    best[n] = nl
                    nxt[n] = nl
        if not nxt:
            break
        layer = nxt
    out.discard(h)
    return out


def reach_length(m, h: int, pol):
    """The length to assume for the enemy head on h when asking how far it can sprint, or None to skip it.

    Its minimum length from enemy_length.enemies; an unsure one ("at least n")
    plus pol.unsure_enemy_extra. With no record: None for NORMAL (skipped),
    and for the queen (pol.fear_all_enemy_heads) a length whose every step up
    to SPRINT_ATTACK_MAX_STEPS is free.
    """
    rec = enemy_length.enemies.table.get(m.occ[h] >> 5)          # occ >> 5: dragon id
    if rec is None:
        return 4 * hyperparameters.SPRINT_ATTACK_MAX_STEPS if pol.fear_all_enemy_heads else None
    length = rec[2]                                               # (last_seen, sure, est_length_min)
    if not rec[1]:
        length += pol.unsure_enemy_extra
    return length


def reported_danger(m, idx: int) -> bool:
    """True if idx is within VISION_RADIUS (wrapped Chebyshev) of an enemy head reported by sonar.

    The reports are intel.board.reported: enemy heads near the queen that our
    other dragons saw this round or last, outside her own view (spec
    docs/specs/2026-10-02-sonar.md §6). That enemy could see her on idx. Only
    the queen ever has reports.

    Cost: a few distance tests per report (at most a handful of reports), no
    search; the reports are fixed for the turn, so it isn't cached.

    Edge cases: idx < 0 or no reports -> False.
    """
    rep = intel.board.reported
    if idx < 0 or not rep:
        return False
    w, h = m.w, m.h
    iy, ix = divmod(idx, w)
    r = Constants.VISION_RADIUS
    for t in rep:
        ty, tx = divmod(t, w)
        dx = abs(tx - ix)
        if dx > r and w - dx > r:
            continue
        dy = abs(ty - iy)
        if dy > r and h - dy > r:
            continue
        return True
    return False


def portal_side(m, idx: int) -> bool:
    """True if tile idx has a portal edge on any of its 4 sides (m.edge == 3).

    An enemy can come out of that portal next to the queen without ever
    being in her view (spec docs/specs/2026-10-02-queen-survival.md §1).
    Linked or not, the portal counts.

    Cost: 4 edge lookups, no search; not cached.

    Edge cases: idx < 0 -> False. An edge we haven't seen (edge 0) is not
    treated as a portal.
    """
    if idx < 0:
        return False
    edge = m.edge
    b = idx * 4
    return edge[b] == 3 or edge[b + 1] == 3 or edge[b + 2] == 3 or edge[b + 3] == 3


def enemy_check(m, idx: int, now: int, body_tiles, *, pol, ignore_heads=()) -> bool:
    """True if an enemy head seen this round would sprint into our head once it is on idx.

    Runs after a move is picked: we step our head onto idx, then look at it
    from each enemy head H in view this round (m.enemy_view, occ bit 2,
    last_seen == now; each tile once). H attacks (a head-to-head trade, see
    attacking.py) if both hold:
      - it sees us as longer than itself: its length L is the minimum in
        enemy_length.enemies (main updates it before planning), and what it
        sees of us is how many tiles of our body after the move lie in its
        7x7 window (_seen_length). The body after the move is
        final_body(body_tiles, [idx]), eating if m.pearl[idx] (the tail
        stays). Seen <= L: H won't attack;
      - it can sprint onto idx this turn (_can_reach): at most
        SPRINT_ATTACK_MAX_STEPS steps over m.nbr, through tiles free of our
        body after the move and of every dragon seen this round, paying per
        step from L as the sprint rules say.
    The cheap length test comes first. There is no length gate: this applies
    at any length of ours, and a head next to idx goes through the same rule
    (a neighbour that doesn't see us as longer is no threat).

    body_tiles: our body, tail first, head last (SelfBody.tiles); -1
    placeholders are left out.

    Cached for the turn by (idx, body_tiles). Cost: one BFS per enemy head
    that sees us as longer, at most the tiles within
    SPRINT_ATTACK_MAX_STEPS - 1 steps of it.

    The queen (pol.fear_all_enemy_heads) fears every enemy head that can
    physically reach idx, whether or not attacking is worth it to them: no
    length test, an unsure length ("at least n") is taken as
    n + pol.unsure_enemy_extra, and a head with no length record is assumed
    to reach SPRINT_ATTACK_MAX_STEPS with every step free.

    Edge cases: idx < 0 (unknown or unlinked portal step) -> False. Empty
    body_tiles: our body after the move is just [idx]. An enemy head on idx
    itself is skipped (can_move already refuses that step). A head with no
    record in enemy_length.enemies is skipped (NORMAL). Teammates are never in
    enemy_view. ignore_heads: enemy head tiles not counted as threats (the
    chase ignores the enemy queen: her moving into us is the trade we want).
    Cached per (idx, body, policy, ignore_heads).

    Extra non-sighting dangers (the queen), tested first, outside the turn
    cache and before the no-enemy-in-view exit, so the cached in-view
    answers are unchanged:
      - pol.avoid_reported_enemies: idx is flagged if a sonar-reported enemy
        head could see her there (reported_danger, spec
        docs/specs/2026-10-02-sonar.md §6);
      - pol.avoid_portal_tiles: idx is flagged if it is portal-side
        (portal_side: a portal edge on any side; spec
        docs/specs/2026-10-02-queen-survival.md §1). Every planner that asks
        enemy_check about where she ends the turn then avoids it, and takes
        it only when nothing else passes. The tile she stands on now doesn't
        matter (only idx, the tile asked about).
    """
    if idx < 0:
        return False
    if pol.avoid_reported_enemies and reported_danger(m, idx):
        return True
    if pol.avoid_portal_tiles and portal_side(m, idx):
        return True
    enemy_view = m.enemy_view
    if not enemy_view:
        return False
    global _enemy_m, _enemy_now
    if _enemy_m is not m or _enemy_now != now:
        _enemy_cache.clear()
        _enemy_m = m
        _enemy_now = now
    key = (idx, tuple(body_tiles), pol.name, tuple(sorted(ignore_heads)))
    hit = _enemy_cache.get(key)
    if hit is not None:
        return hit
    if body_tiles:
        post = final_body(body_tiles, [idx], eat=bool(m.pearl[idx]))
        post_set = {t for t in post if t >= 0}
    else:
        post_set = {idx}
    occ, last_seen = m.occ, m.last_seen
    fear_all = pol.fear_all_enemy_heads
    done = set()
    res = False
    for h in enemy_view:
        v = occ[h]
        if not v & 4 or h in done or h == idx or last_seen[h] != now or h in ignore_heads:   # bit 2: is_head
            continue
        done.add(h)
        length = reach_length(m, h, pol)
        if length is None:
            continue
        if not fear_all and _seen_length(m, post_set, h) <= length:
            continue
        if _can_reach(m, h, idx, length, post_set, now):
            res = True
            break
    _enemy_cache[key] = res
    return res


def enemy_reaches(m, now: int, blocked, *, pol, ignore_heads=()) -> list:
    """[(h, length, reach_set)] for every enemy head enemy_check would test this turn.

    The heads: in m.enemy_view, head bit set, seen this round, each tile
    once, not in ignore_heads, reach_length not None (enemy_check's filter).
    blocked: tiles of our body that stay put whatever move we make (see
    reach_set); -1 entries must be left out. One search per head, for
    enemy_check_pre to test many tiles against.
    """
    occ, last_seen = m.occ, m.last_seen
    out, done = [], set()
    for h in m.enemy_view:
        if not occ[h] & 4 or h in done or last_seen[h] != now or h in ignore_heads:   # bit 2: is_head
            continue
        done.add(h)
        length = reach_length(m, h, pol)
        if length is None:
            continue
        out.append((h, length, reach_set(m, h, length, blocked, now)))
    return out


def enemy_check_pre(m, idx: int, now: int, body_tiles, reaches, *, pol, reported: bool = True) -> bool:
    """enemy_check(m, idx, now, body_tiles, pol=pol), skipping heads whose reach set lacks idx.

    reaches: enemy_reaches(m, now, blocked, pol=pol) for this turn, with
    blocked a subset of our body after the move to idx. Then each reach set
    is a superset of what its head can really reach, so a head without idx
    in it can't reach idx; the others get enemy_check's exact test (the
    length test for NORMAL, then _can_reach with the body after the move).
    Same answer as enemy_check, and the same turn cache (key with no
    ignore_heads: callers wanting ignore_heads use enemy_check).

    reported: also flag idx for the extra non-sighting dangers, as
    enemy_check does (outside the cache): reported enemies
    (pol.avoid_reported_enemies, reported_danger) and portal sides
    (pol.avoid_portal_tiles, portal_side). False leaves both out and gives
    exactly the in-view test (defense's trigger: a reported enemy or a
    portal side alone doesn't make the queen hide).

    Edge cases: as enemy_check (idx < 0 or no enemy in view -> False, unless
    an extra danger with reported True; a head on idx itself is skipped).
    """
    if idx < 0:
        return False
    if reported and ((pol.avoid_reported_enemies and reported_danger(m, idx))
                     or (pol.avoid_portal_tiles and portal_side(m, idx))):
        return True
    if not m.enemy_view:
        return False
    global _enemy_m, _enemy_now
    if _enemy_m is not m or _enemy_now != now:
        _enemy_cache.clear()
        _enemy_m = m
        _enemy_now = now
    key = (idx, tuple(body_tiles), pol.name, ())
    hit = _enemy_cache.get(key)
    if hit is not None:
        return hit
    cands = [(h, length) for h, length, reach in reaches if idx in reach]
    res = False
    if cands:
        if body_tiles:
            post = final_body(body_tiles, [idx], eat=bool(m.pearl[idx]))
            post_set = {t for t in post if t >= 0}
        else:
            post_set = {idx}
        fear_all = pol.fear_all_enemy_heads
        for h, length in cands:
            if not fear_all and _seen_length(m, post_set, h) <= length:
                continue
            if _can_reach(m, h, idx, length, post_set, now):
                res = True
                break
    _enemy_cache[key] = res
    return res


def _ally_heads(m, now: int) -> list:
    """[(H, open)] for every ally head H in view this round that has a free neighbour now (friendly_check's "before").

    The heads: m.ally_heads, re-tested as the spec reads (occ, our team, head
    bit, last_seen == now), each tile once. open: H's neighbours
    (m.nbr[H*4 + d], linked portals to their exit) that are not blocked
    whatever we do this turn, i.e. not
      - -1 (kelp, or a row the lazy map hasn't built),
      - a dragon segment seen this round (any team; H's own body and tail
        included: other dragons' tails are taken to stay put),
      - in m.reserved (the ring round our queen's head) when H isn't our
        queen (ally id 0 or 1): a normal ally refuses the ring.
    A -2 neighbour (a portal whose exit we've never seen) and one not seen
    this round stay in open (they might be a way out). A neighbour in open
    is free before our move unless our body is on it now (m.is_self). Heads
    whose every open neighbour is ours now (or that have none) are left
    out: already boxed in, our move can't be the cause.

    Cost: once per turn, 4 neighbours per ally head in view (~2.3 heads).
    """
    occ, last_seen, nbr, reserved = m.occ, m.last_seen, m.nbr, m.reserved
    team = m.my_team
    is_self = m.is_self
    out, done = [], set()
    for h in m.ally_heads:
        v = occ[h]
        if h in done or not v & 4 or (v >> 1) & 1 != team or last_seen[h] != now:   # bit 2: is_head; bit 1: team
            continue
        done.add(h)
        ring = reserved if (v >> 5) > 1 else ()             # our queen (id 0/1) may use her ring
        b = h * 4
        open_ = [n for n in nbr[b:b + 4]
                 if n != -1 and not (n >= 0 and occ[n] and last_seen[n] == now) and n not in ring]
        if any(n < 0 or not is_self(n) for n in open_):
            out.append((h, open_))
    return out


def portal_check(d: int) -> bool:
    """True if a first step in direction d crosses a portal the probe says to avoid this turn.

    Spec docs/specs/2026-10-03-portal-probe.md §5.2: level 1 (our probe echoed off
    a dragon) and we are longer than PORTAL_SMALL_LENGTH. Callers treat it like
    friendly_check: skip the step if anything else exists, else still take it.
    One emptiness test when nothing is flagged (almost every turn).
    """
    avoid = portalprobe.probe.avoid_dirs
    return bool(avoid) and d in avoid


def friendly_check(m, idx: int, now: int, body_tiles, *, pol) -> bool:
    """True if stepping our head onto idx takes an ally head's last free neighbour (Level 1).

    Spec docs/specs/2026-10-02-friendly-check.md §1-2. An ally head H
    (m.ally_heads: our team, not us, seen this round) is boxed in by the move
    if it had at least 1 free neighbour before it and has 0 after it. A
    neighbour n of H (m.nbr, linked portals to their exit) is blocked if it
    is -1 (kelp or an unbuilt lazy row), holds a dragon segment seen this
    round (any team, H's own body included), holds our body, or is in
    m.reserved (the ring round our queen's head) and H isn't our queen;
    otherwise it is free, an unlinked portal (-2) and a tile not seen this
    round included.
      - before: the board at the start of our turn, our body read from the
        self layer (m.is_self), not from body_tiles;
      - after: the same board with our body replaced by
        final_body(body_tiles, [idx]), eating if m.pearl[idx] (the tail
        stays).
    Same shape as enemy_check: for a sprint the caller passes the body from
    before the last step. "Before" is still the turn start, so an ally boxed
    in by an earlier step of the sprint counts as boxed in by our move.

    Order (cheap first): False without pol.avoid_boxing_allies (the queen),
    without hyperparameters.FRIENDLY_CHECK, for idx < 0, or with no ally
    head in view; then the per-turn "before" (_ally_heads, built once); then
    the turn cache, keyed by (idx, body_tiles); then one set of our body
    after the move, and per ally head one C-level issuperset: H is boxed in
    iff every neighbour of it that isn't blocked whatever we do is in our
    body after the move.

    Cost: a few bytecodes per call when no ally head is in view; else one
    tuple and one set of the body (C-level, no Python loop over the body)
    and a few bytecodes per ally head (~2.3 in view on average).

    DEBUG: each new True result adds ("FRIENDLY", now, idx, "x,y" of the
    first ally head boxed in) to friendly_log; main.py logs and empties it.

    Edge cases: H already boxed in before the move (0 free neighbours) ->
    not flagged, we didn't cause it. Several allies: True if any one is
    boxed in. Our tail moving off a neighbour of H frees it (the engine
    moves our tail before H plays); eating on the move keeps the tail.
    An ally head out of our 7x7 view isn't in m.ally_heads: never flagged.
    Our queen as H: the ring isn't a wall for her (in practice normals
    can't box her in: the ring is a wall to them). An ally that could split
    its way out is still flagged. Enemies are never allies: boxing one in
    is never flagged. Empty body_tiles: our body after the move is [idx].
    -1 entries of body_tiles never match a neighbour.
    """
    if not pol.avoid_boxing_allies or not hyperparameters.FRIENDLY_CHECK or idx < 0 or not m.ally_heads:
        return False
    global _friendly_m, _friendly_now
    if _friendly_m is not m or _friendly_now != now:
        _friendly_cache.clear()
        _friendly_heads[:] = _ally_heads(m, now)
        _friendly_m = m
        _friendly_now = now
    heads = _friendly_heads
    if not heads:
        return False
    key = (idx, tuple(body_tiles))
    hit = _friendly_cache.get(key)
    if hit is not None:
        return hit
    post = set(final_body(body_tiles, [idx], eat=bool(m.pearl[idx]))) if body_tiles else {idx}
    res = False
    for h, open_ in heads:
        if post.issuperset(open_):
            res = True
            if config.DEBUG:
                friendly_log.append(("FRIENDLY", now, idx, "%d,%d" % (h % m.w, h // m.w)))
            break
    _friendly_cache[key] = res
    return res
