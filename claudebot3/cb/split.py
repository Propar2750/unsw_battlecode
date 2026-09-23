"""Split policy: when to split and how many segments the child takes. strategy.py only
asks this module; whether a split is legal and whether its child can survive its first
move is decided by movement.py (split_legal, split_child_viable), never here.

Why split at all (see VERSION.md, "Rules"): about nine games in ten end by elimination,
so a team of several dragons is far harder to wipe out than one, and a SPLIT is the one
action that does not move the head. The round-500 tiebreak is the LONGEST living
dragon, then total length, so splitting also costs length where it matters most: a
split never makes our longest dragon longer.

Voluntary split (choose_split): a dragon of at least cfg.split_min_length splits off a
short child (child_length) while the team is under cfg.split_max_units, before round
cfg.split_stop_round, at most once per cfg.split_cooldown rounds, only when it knows its
whole body, has a survivable step itself, no foreign head is next to its head (the
parent stands still for a turn), and the child has a safe, survivable first step.
The parent keeps the bulk, so the longest dragon stays long; the children are cheap
extra lives that grow and later split in turn.

Emergency split (emergency_split): when every step this turn is fatal, split instead,
so the parent lives through the turn and the child carries on.
"""
from .movement import split_child_viable, split_legal


def child_length(length: int, cfg) -> int:
    """Segments a voluntary split gives the child: max(cfg.split_child_length,
    int(length * cfg.split_child_ratio)), clipped so the parent keeps at least as many
    as the child and never fewer than 2. 0 when no legal split exists (length < 4).

    Edge cases: length 4 gives 2 (2 + 2 is the only legal split); a ratio of 0 means
    the fixed length; a child length above length // 2 is cut to length // 2 (the
    parent keeps the bulk: it is the one that already knows the map).
    """
    if length < 4:
        return 0
    k = max(2, cfg.split_child_length, int(length * cfg.split_child_ratio))
    return min(k, length // 2)


def choose_split(world, occ, snap, segments: list[int], cfg, rounds_since_split: int,
                 parent_safe: bool, budget=None) -> int:
    """Segments to split off this turn as a voluntary split, or 0 for none. A non-zero
    answer is always legal (movement.split_legal) and its child has at least
    cfg.split_child_exits safe, survivable first steps (movement.split_child_viable).

    Returns 0 when any of these fails (checked cheapest first):
      - cfg.split_voluntary is on
      - snap.round < cfg.split_stop_round (late game: the length tiebreak counts the
        longest dragon, and a split only shortens us)
      - snap.unit_count < min(cfg.split_max_units, snap.unit_limit)
      - cfg.split_min_length <= snap.length <= cfg.split_max_length (a dragon past
        the maximum is left to grow: the round-500 tiebreak is the longest dragon)
      - rounds_since_split >= cfg.split_cooldown (a new process starts at 0 turns: a
        fresh child waits too)
      - `segments` is our whole body (len == snap.length): the child is built from the
        rear segments, so an unknown rear means an unknown child
      - parent_safe: the parent has at least one survivable step this turn (strategy's
        trap check); a split in a pocket is the emergency split's job, not this one
      - our head is not next to a foreign head (occ.risky_tiles): standing still for a
        turn beside an enemy head invites a head-on
      - the child is viable (movement.split_child_viable with
        margin cfg.split_child_margin)
    """
    if not cfg.split_voluntary or snap.round >= cfg.split_stop_round:
        return 0
    if snap.unit_count >= min(cfg.split_max_units, snap.unit_limit):
        return 0
    length = snap.length
    if not cfg.split_min_length <= length <= cfg.split_max_length or rounds_since_split < cfg.split_cooldown:
        return 0
    if len(segments) != length or not parent_safe or snap.head in occ.risky_tiles:
        return 0
    k = child_length(length, cfg)
    if not split_legal(length, k, snap.unit_count, snap.unit_limit):
        return 0
    if not split_child_viable(world, occ, segments, k, cfg.split_child_margin, cfg.trap_fill_cap,
                              cfg.trap_tail_slack, cfg.split_child_exits, budget):
        return 0
    return k


def emergency_split(snap, segments: list[int], neighbours) -> int:
    """How many rear segments to split off when every step this turn is fatal, or 0.

    A split moves nothing, so the parent survives the turn; the child (the rear segments
    reversed, its head on our old tail) takes its turn later this round and moves away,
    which frees the tile of its own tail: the segment just behind the parent's new tail.
    So if one of our own segments s_j (segments[j], head is segments[0]) lies on one of
    the head's `neighbours` (the destinations of this turn's four steps), splitting off
    length - j segments makes s_j the child's tail, and it is free for our next move
    (unless the child dies first or eats). Among such j the most even split wins
    (largest min(j, length - j)), then the smaller j. With no such segment (walled in by
    kelp or other dragons) the rear half is split off: the parent still lives this turn
    and the child keeps half of our length alive whatever happens next.

    Edge cases (0 = no split possible, the caller dies anyway): length < 4 (child and
    parent both need 2); snap.unit_count >= snap.unit_limit (the split would be illegal
    and kill us with "no valid action"); only j in [2, length - 2] are candidates (parent
    keeps j >= 2 segments, child length - j >= 2); `segments` may be shorter than the
    true length (only the part of us we have seen), then only the known ones are used.
    Every non-zero answer passes movement.split_legal.
    (help: dragons spawn coiled round their head and die at round 0 without this.)
    """
    length = snap.length
    if length < 4 or snap.unit_count >= snap.unit_limit:
        return 0
    near = set(n for n in neighbours if n >= 0)
    best_j, best_key = 0, None
    for j in range(2, min(len(segments), length - 1)):
        if segments[j] in near:
            key = (min(j, length - j), -j)
            if best_key is None or key > best_key:
                best_j, best_key = j, key
    k = length - best_j if best_j else length // 2
    return k if split_legal(length, k, snap.unit_count, snap.unit_limit) else 0
