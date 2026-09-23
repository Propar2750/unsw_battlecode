"""Split policy. Voluntary splits: never yet (one long dragon wins the length tiebreak and
a child starts with no memory). Emergency splits: when every step is fatal, a SPLIT is
the one action that does not move the head, so the dragon lives through the turn.
Kept as a module so later versions can change only this file."""


def choose_split(snap, cfg) -> int:
    """Number of segments to split off this turn, or 0 for none. Always legal when non-zero:
    child >= 2, parent keeps >= 2, and the team is under its unit limit."""
    return 0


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
    if best_j:
        return length - best_j
    return length // 2
