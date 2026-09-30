"""Safety (spec: docs/specs/2026-09-27-pearl-search-rework-design.md): a goal is
only worth taking if, from the body we'll have when we get there, the snake has
room to keep moving. safe_check answers with one of three codes:
  ROOM            ROOM_TILES tiles reached, or a way back along our own trail;
  UNKNOWN_NO_PATH no room through seen edges, but some edge was unseen;
  NO_WAY_BACK     no room, and every edge met was seen: a certain trap.
A snake trapped after all can still split its way out (main.py), so the check
only asks for a little room, not room for the whole body. Tunable numbers
live in hyperparameters.py.
"""
import enemy_length
import hyperparameters
import pathfinding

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


def clear_cache() -> None:
    """Forget cached safety results.

    Needed only if the Map is edited mid-turn after a check (and in tests).
    """
    global _safety_m, _safety_now
    _safety_cache.clear()
    _safety_m = None
    _safety_now = None


def _safety(m, body_tiles, path_tiles, now: int, eat: bool = True):
    """(code, tiles reached) for the state after walking path_tiles. See safe_check.

    Cached for the turn: asking again about the same final body gives the
    stored answer without searching.
    """
    if not body_tiles:
        return NO_WAY_BACK, 0
    final = final_body(body_tiles, path_tiles, eat)
    head = final[-1]
    if head < 0:
        return NO_WAY_BACK, 0
    global _safety_m, _safety_now
    if _safety_m is not m or _safety_now != now:
        _safety_cache.clear()
        _safety_m = m
        _safety_now = now
    key = tuple(final)
    hit = _safety_cache.get(key)
    if hit is not None:
        return hit
    room = hyperparameters.ROOM_TILES
    gap = hyperparameters.TRAIL_GAP
    vb = pathfinding.VirtualBody(final)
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

    search = pathfinding.Search(m, head, now, 0, vb, True)
    search.run(goal=trail)
    if search.found >= 0:
        code = ROOM
    elif search.unseen_skipped:
        code = UNKNOWN_NO_PATH
    else:
        code = NO_WAY_BACK
    res = _safety_cache[key] = (code, count)
    return res


def safe_check(m, body_tiles, path_tiles, now: int, eat: bool = True) -> int:
    """ROOM, UNKNOWN_NO_PATH or NO_WAY_BACK for the state after walking path_tiles.

    The body after the walk (final_body, eating at the end if eat) becomes a
    pathfinding.VirtualBody, so the tail frees its tiles as the head moves
    on. A BFS from its head over seen edges only (unseen edges count as kelp)
    returns ROOM at the first of:
      - trail: a tile holding final segment k >= 1, reached at step t with
        (t - 1) - (L' - k) >= TRAIL_GAP, segments 0..k-1 all known. From
        there the snake can follow its old trail back round;
      - room: ROOM_TILES tiles reached (the start tile not counted).
    Running out of tiles first gives UNKNOWN_NO_PATH if the search left out
    an unseen edge, else NO_WAY_BACK. Blocked tiles include other dragons
    seen this round, so a space closed off by other dragons is a trap, the
    same as kelp. Cost: at most ROOM_TILES tiles per check.

    Known risk: a 1-wide dead end longer than ROOM_TILES counts as ROOM;
    splitting is the way out if the snake does get trapped.

    Edge cases: empty body_tiles or an unknown final head -> NO_WAY_BACK.
    An empty path checks the current state.
    """
    return _safety(m, body_tiles, path_tiles, now, eat)[0]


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
    does: step j >= 2 fails at length <= 2, and entering a tile other than
    idx changes the length by +1 for a pearl there (m.pearl), -1 when
    j >= 2. So a 1-step reach is always affordable and a pearl on the way
    pays for one step. The dragon's own body shape is unknown and ignored,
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
    layer = {h: length}
    best = {}                                   # tile -> best length on entering it
    for j in range(1, max_steps + 1):
        nxt = {}
        cost = 1 if j >= 2 else 0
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


def enemy_check(m, idx: int, now: int) -> bool:
    """True if an enemy dragon's head seen this round could reach idx this turn.

    1 step: a head next to idx. "Next to" means one step away over idx's 4
    edges as m.nbr has them: a linked portal counts (its exit tile is
    adjacent), kelp and unlinked portals don't, and diagonals don't. Only a
    head counts, of an enemy (not a teammate), seen this round
    (last_seen == now).

    2 steps: a head two steps away over m.nbr (straight, round a corner, or
    through a linked portal) that can sprint 2 steps, when the middle tile is
    passable for it: no dragon segment seen there this round and none of our
    own body (m.blocked_by_dragon). nbr links are symmetric, so a head we
    reach from idx in 2 steps reaches idx in 2 steps. It can sprint 2 steps
    once its length is at least SPRINT_KILL_MIN_LENGTH (a sprint of x steps
    costs x-1 segments); the length is the minimum in enemy_length.enemies
    (main updates it before planning), ignoring `sure`. A head with no record
    there doesn't count.

    Only applies once we are HEAD_SPLIT_MIN_LENGTH long: then a split is the
    alternative to stepping there. Shorter than that it is always False.
    Cost: at most 4 + 16 lookups, no cache.

    Edge cases: idx < 0 (unknown or unlinked portal step) -> False. An enemy
    head on idx itself doesn't count (can_move already refuses that step).
    A 2-step route back through idx itself doesn't count.

    Known limit: our own tail tile counts as blocked though it moves away
    this turn, so a sprint route through our tail is missed.
    """
    if idx < 0 or m.my_length < hyperparameters.HEAD_SPLIT_MIN_LENGTH:
        return False
    nbr = m.nbr
    occ = m.occ
    base = idx * 4
    for d in range(4):
        n = nbr[base + d]
        if n >= 0 and occ[n] & 4 and m.is_enemy(n, now, 0):   # bit 2: is_head (mapping.pack_occ)
            return True
    # 2 steps: an enemy head behind a passable middle tile, long enough to sprint to idx
    table = enemy_length.enemies.table
    min_len = hyperparameters.SPRINT_KILL_MIN_LENGTH
    for d in range(4):
        n = nbr[base + d]
        if n < 0 or m.blocked_by_dragon(n, now, 0):
            continue
        nb = n * 4
        for d2 in range(4):
            n2 = nbr[nb + d2]
            if n2 < 0 or n2 == idx:
                continue
            v = occ[n2]
            if v & 4 and m.is_enemy(n2, now, 0):
                rec = table.get(v >> 5)                        # occ >> 5: dragon id
                if rec is not None and rec[2] >= min_len:      # (last_seen, sure, est_length_min)
                    return True
    return False
