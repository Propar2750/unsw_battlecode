"""Rebuild ordered bodies without assuming geometric adjacency through portals."""


def reconcile(snapshot, world, predicted=None):
    visible_own = {c for c, p in snapshot.parts.items() if p[0] == snapshot.id}
    known = set(predicted or ())
    partial = -1 in known
    known.discard(-1)
    if (predicted and len(predicted) == snapshot.length and predicted[0] == snapshot.head
            and (partial or visible_own <= known)
            and known.intersection(snapshot.tiles) <= visible_own):
        if not partial:
            return predicted
        base = list(predicted)
    else:
        base = [-1] * snapshot.length
        base[0] = snapshot.head

    # Each non-head segment's facing leads toward its predecessor, including
    # across known portals. Multiple predecessors indicate insufficient evidence.
    behind = {}
    for cell in visible_own:
        part = snapshot.parts[cell]
        if part[2]:
            continue
        dest, confidence = world.transition(cell, part[3])
        if dest >= 0 and confidence == 2:
            behind.setdefault(dest, []).append(cell)
    used = set(base)
    used.discard(-1)
    # Partial bodies have a known prefix followed by unknown slots. Walking the
    # thousands of missing slots cannot recover anything and wastes judge points.
    i = 1
    while i < len(base) and base[i - 1] >= 0:
        candidates = behind.get(base[i - 1], ())
        if len(candidates) == 1:
            cell = candidates[0]
            if base[i] == cell:
                i += 1
                continue
            if cell not in used:
                if base[i] >= 0:
                    used.discard(base[i])
                base[i] = cell
                used.add(cell)
        i += 1
    return tuple(base)
