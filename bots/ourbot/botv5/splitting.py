"""When a dragon (normal or the queen) splits, and how big the child is.

Strategy docs/strategy/splitting.md; spec docs/specs/2026-10-02-splitting.md.
decide() is called once per turn by normal_turn, before the pearl search, and
by queen_turn (step 1b, which adds her own guard: her head tile must be safe
to stand on; spec docs/specs/2026-10-02-queen-split.md); it sends nothing
itself. The rules are the same for both policies. Rules, first match wins
(L = our length):
  0. not pol.may_split: no split (both NORMAL and QUEEN set it now);
  1. now < SPLIT_FREE_UNTIL_ROUND and L >= SPLIT_MIN_LEN_EARLY: child SPLIT_CHILD_LEN;
  2. now < SPLIT_UNTIL_ROUND and L >= SPLIT_MIN_LEN: child SPLIT_CHILD_LEN;
  3. now < SPLIT_UNTIL_ROUND and SPLIT_MIN_LEN_EARLY <= L < SPLIT_MIN_LEN and our
     tail wins a pearl race (race_child): the smallest child size that wins.
Then rule E (eat first): no split if the head would eat more than
EAT_FIRST_MARGIN pearls more this turn than the child would on its first turn.
Then legality: ct.can_split(k).

Nothing assumes the default numbers: child sizes run from SPLIT_CHILD_LEN to
L - 2 and free steps come from pathfinding.free_steps, so a larger
SPLIT_MIN_LEN lets rule 3 give a child of 5+ segments its 2nd free step.
"""
import config
import hyperparameters as hp
import pathfinding


def decide(ct, m, body, now: int, *, pol) -> int:
    """Segments to split off as a child this turn, or 0 for no split. Logs under DEBUG.

    The queen gets the same answer as a normal dragon on the same board (pol
    is only read for may_split, True for both).

    Edge cases: a policy with may_split False -> 0. Length 2-3 -> 0. Unknown tail (or empty body):
    rule 3 can't be checked (no split by it); rules 1 and 2 still apply, with
    T = 0. A split the engine wouldn't allow (ct.can_split false, e.g. 64
    dragons) -> 0.
    """
    if not pol.may_split:
        return 0
    L = ct.get_length()
    tiles = body.tiles
    pos = ct.get_position()
    head = m.idx(pos.x, pos.y)
    k, rule = 0, 0
    if now < hp.SPLIT_FREE_UNTIL_ROUND and L >= hp.SPLIT_MIN_LEN_EARLY:
        k, rule = hp.SPLIT_CHILD_LEN, 1
    elif now < hp.SPLIT_UNTIL_ROUND and L >= hp.SPLIT_MIN_LEN:
        k, rule = hp.SPLIT_CHILD_LEN, 2
    elif now < hp.SPLIT_UNTIL_ROUND and hp.SPLIT_MIN_LEN_EARLY <= L < hp.SPLIT_MIN_LEN:
        k, rule = race_child(m, tiles, head, now, L), 3
    if not k:
        return 0
    h = head_pearls(m, tiles, head, now, L)
    t = tail_pearls(m, tiles, now, k)
    if h - t > hp.EAT_FIRST_MARGIN:
        if config.DEBUG:
            ct.output_log("SPLIT eat-first", now, h, t)
        return 0
    if not ct.can_split(k):
        return 0
    if config.DEBUG:
        ct.output_log(f"SPLIT rule{rule}", now, k, L, f"H={h}", f"T={t}")
    return k


def is_candidate(m, idx: int, now: int, arrive: int) -> bool:
    """A pearl will be on idx when the child arrives in round `arrive` (splitting.md rule 3, §1).

    Any of: a pearl seen there at most PAST_FEW_ROUNDS rounds ago; a spawn due
    by `arrive` (0 < next_spawn <= arrive), which also covers the probable
    pearl from memory (a spawn that came due while the tile was out of view:
    next_spawn is only ever <= now for a tile not seen since).
    """
    if m.pearl[idx] and now - m.last_seen[idx] <= hp.PAST_FEW_ROUNDS:
        return True
    ns = m.next_spawn[idx]
    return 0 < ns <= arrive


def race_child(m, tiles, head: int, now: int, length: int) -> int:
    """The smallest child size whose head (our tail) eats a pearl strictly before our head could, or 0.

    For each k from SPLIT_CHILD_LEN to length - 2: the child's nearest
    candidate c within TAIL_PEARL_RADIUS steps (tail_nearest), eaten in round
    now + ceil(d_tail / free_steps(k)) - 1; our head's round for c is
    head_round. Strictly earlier wins; a tie goes to the head.

    Edge cases: unknown tail or head, or no body -> 0.
    """
    if head < 0 or not tiles or tiles[0] < 0:
        return 0
    for k in range(hp.SPLIT_CHILD_LEN, length - 1):
        c, d = tail_nearest(m, tiles, k, now)
        if c < 0:
            continue
        child_round = now + -(-d // pathfinding.free_steps(k)) - 1
        if child_round < head_round(m, head, c, now, length):
            return k
    return 0


def tail_nearest(m, tiles, k: int, now: int):
    """(c, d): the child's nearest candidate pearl and its distance from our tail, or (-1, -1).

    A BFS from tiles[0] (the child's head) over m.nbr, at most
    TAIL_PEARL_RADIUS steps, never into kelp, an unknown portal, any other
    tile of our body (the parent's tiles[k:] stay still this turn; the child's
    own tiles[1:k] are its body), or a dragon seen this round. A tile at
    distance d counts if is_candidate for the child's arrival round
    now + ceil(d / free_steps(k)) - 1. Ties: BFS order (N, E, S, W).
    """
    start = tiles[0]
    nbr, occ, last_seen = m.nbr, m.occ, m.last_seen
    free = pathfinding.free_steps(k)
    seen = {t for t in tiles if t >= 0}
    layer = [start]
    for d in range(1, hp.TAIL_PEARL_RADIUS + 1):
        nxt_layer = []
        arrive = now + -(-d // free) - 1
        for t in layer:
            b = t * 4
            for e in range(4):
                n = nbr[b + e]
                if n < 0 or n in seen or (occ[n] and last_seen[n] == now):
                    continue
                seen.add(n)
                if is_candidate(m, n, now, arrive):
                    return n, d
                nxt_layer.append(n)
        layer = nxt_layer
    return -1, -1


def head_round(m, head: int, c: int, now: int, length: int) -> float:
    """The round our head would eat c if we moved instead of splitting; inf if it can't reach c.

    Distance from this turn's cached head BFS (normal movement rules), at
    most PEARL_RADIUS + TAIL_PEARL_RADIUS steps; turns count free steps.
    If c has no pearl now, the head can't eat before its spawn round.
    """
    s = pathfinding.bfs(m, head, now, goal=lambda idx, _t: idx == c,
                        max_dist=hp.PEARL_RADIUS + hp.TAIL_PEARL_RADIUS)
    d = s.dist.get(c)
    if d is None:
        return float("inf")
    rnd = now + -(-d // pathfinding.free_steps(length)) - 1
    ns = m.next_spawn[c]
    if not m.pearl[c] and ns > rnd:
        rnd = ns
    return rnd


def head_pearls(m, tiles, head: int, now: int, length: int) -> int:
    """Pearls our head can eat this turn: the most on any free-step path (rule E's H).

    Paths of at most min(free_steps(length), EAT_FIRST_MAX_STEPS) steps, by
    the sprint rules: no kelp or unknown portal, no unseen edge after the
    first step, only tiles seen this round, not our body (simulated: a pearl
    keeps the tail) nor a dragon. Counts m.pearl on the tiles walked.
    """
    if head < 0 or not tiles:
        return 0
    depth = min(pathfinding.free_steps(length), hp.EAT_FIRST_MAX_STEPS)
    pearl, last_seen = m.pearl, m.last_seen

    def eats(idx):
        return 1 if pearl[idx] else 0

    def ok(idx, step, slot):
        return last_seen[idx] == now and (step == 0 or m.edge[slot] != 0)

    return _most_pearls(m, head, list(tiles), set(), depth, now, eats, ok)


def tail_pearls(m, tiles, now: int, k: int) -> int:
    """Pearls the child of size k would eat on its first turn, later this round (rule E's T).

    From our tail (the child's head), paths of at most
    min(free_steps(k), EAT_FIRST_MAX_STEPS) steps, never into the parent's
    tiles[k:] (still this turn) or the child's own body (simulated), kelp, an
    unknown portal or a dragon seen this round. Counts is_candidate tiles for
    arrival this round. Unknown tail -> 0.
    """
    if not tiles or tiles[0] < 0:
        return 0
    depth = min(pathfinding.free_steps(k), hp.EAT_FIRST_MAX_STEPS)
    child = [t for t in reversed(tiles[:k])]          # tail first, its head = our old tail last
    parent = {t for t in tiles[k:] if t >= 0}

    def eats(idx):
        return 1 if is_candidate(m, idx, now, now) else 0

    return _most_pearls(m, tiles[0], child, parent, depth, now, eats, lambda idx, step, slot: True)


def _most_pearls(m, start: int, body, blocked, depth: int, now: int, eats, ok) -> int:
    """The most pearls (eats(tile) per tile) on any path of up to depth steps from start.

    body: the walker's body, tail first (its head is start), simulated per step:
    the head is added and the tail moves on unless the tile had a pearl.
    blocked: tiles never entered. ok(idx, step, slot): an extra per-step rule.
    """
    nbr, occ, last_seen = m.nbr, m.occ, m.last_seen
    best = 0

    def walk(cur, body, step, got):
        nonlocal best
        if got > best:
            best = got
        if step == depth:
            return
        b = cur * 4
        for e in range(4):
            n = nbr[b + e]
            if (n < 0 or n in blocked or n in body or (occ[n] and last_seen[n] == now)
                    or not ok(n, step, b + e)):
                continue
            g = eats(n)
            nb = body + [n]
            if not g:
                del nb[0]
            walk(n, nb, step + 1, got + g)

    walk(start, body, 0, 0)
    return best
