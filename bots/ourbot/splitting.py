"""When a dragon (normal or the queen) splits, and how big the child is.

Strategy docs/strategy/splitting.md; specs docs/specs/2026-10-02-splitting.md
and docs/specs/2026-10-03-split-rule-v2.md (rule v2: rules 2 and 3 removed).
decide() is called once per turn by normal_turn, before the pearl search, and
by queen_turn (step 1b, which adds her own round cutoff
QUEEN_SPLIT_UNTIL_ROUND and her own guard: her head tile must be safe to stand
on; spec docs/specs/2026-10-02-queen-split.md); it sends nothing itself. The
rules are the same for both policies; decide() knows nothing about the queen's
cutoff. Rules, first match wins (L = our length):
  0. not pol.may_split: no split (both NORMAL and QUEEN set it now);
  1. now < SPLIT_UNTIL_ROUND and L >= SPLIT_MIN_LEN: child SPLIT_CHILD_LEN.
Then rule E (eat first): no split if the head would eat more than
EAT_FIRST_MARGIN pearls more this turn than the child would on its first turn.
Then legality: ct.can_split(k).

Behaviour: before round SPLIT_UNTIL_ROUND (350) any dragon of length >= 4 asks
to split off its rear 2 segments every turn, so a long dragon sheds 2 a turn
until it is length 3; the parent keeps L - 2 >= 2. From round 350 on, no
strategic split. Length 2-3 never splits (4 = 2 + 2 is the smallest legal
split). Other splits (pocket-route tail split, movement.trapped, distress,
merge) are separate code paths and not decided here.
"""
import config
import hyperparameters as hp
import pathfinding


def decide(ct, m, body, now: int, *, pol) -> int:
    """Segments to split off as a child this turn, or 0 for no split. Logs under DEBUG.

    The queen gets the same answer as a normal dragon on the same board at
    any round (pol is only read for may_split, True for both); her round-75
    cutoff lives in queen_turn, not here.

    Edge cases: a policy with may_split False -> 0. Length 2-3 -> 0. Round
    >= SPLIT_UNTIL_ROUND -> 0. Unknown tail (or empty body): rule 1 needs no
    tail; rule E's T is 0 and H still counts. Rule E holding us back is for
    this turn only (decide runs again next turn). A split the engine wouldn't
    allow (ct.can_split false, e.g. 64 dragons) -> 0.
    """
    if not pol.may_split:
        return 0
    L = ct.get_length()
    if not (now < hp.SPLIT_UNTIL_ROUND and L >= hp.SPLIT_MIN_LEN):
        return 0
    k = hp.SPLIT_CHILD_LEN
    tiles = body.tiles
    pos = ct.get_position()
    head = m.idx(pos.x, pos.y)
    h = head_pearls(m, tiles, head, now, L)
    t = tail_pearls(m, tiles, now, k)
    if h - t > hp.EAT_FIRST_MARGIN:
        if config.DEBUG:
            ct.output_log("SPLIT eat-first", now, h, t)
        return 0
    if not ct.can_split(k):
        return 0
    if config.DEBUG:
        ct.output_log("SPLIT rule1", now, k, L, f"H={h}", f"T={t}")
    return k


def is_candidate(m, idx: int, now: int, arrive: int) -> bool:
    """A pearl will be on idx when the child arrives in round `arrive` (rule E's child pearls; splitting.md §1).

    Any of: a pearl seen there at most PAST_FEW_ROUNDS rounds ago; a spawn due
    by `arrive` (0 < next_spawn <= arrive), which also covers the probable
    pearl from memory (a spawn that came due while the tile was out of view:
    next_spawn is only ever <= now for a tile not seen since).
    """
    if m.pearl[idx] and now - m.last_seen[idx] <= hp.PAST_FEW_ROUNDS:
        return True
    ns = m.next_spawn[idx]
    return 0 < ns <= arrive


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
