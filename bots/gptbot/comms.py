"""Unauthenticated hints. Never feed received data into collision or terrain facts."""
TAG = 0xB


def encode(cell, width, round_num, kind=0, quality=1):
    x, y = cell % width, cell // width
    # tag:4 kind:2 round:9 x:6 y:6 quality:5 = 32 bits
    return ((TAG << 28) | ((kind & 3) << 26) | ((round_num & 511) << 17)
            | (x << 11) | (y << 5) | (quality & 31))


def receive(snapshot, memory):
    for value in snapshot.messages[:64]:
        if not isinstance(value, int) or not 0 <= value < 2 ** 32 or value >> 28 != TAG:
            continue
        kind, stamp = (value >> 26) & 3, (value >> 17) & 511
        x, y = (value >> 11) & 63, (value >> 5) & 63
        age = (snapshot.round - stamp) & 511
        if kind != 0 or age > 3 or x >= snapshot.w or y >= snapshot.h:
            continue
        cell = y * snapshot.w + x
        if cell not in snapshot.tiles:
            memory[cell] = snapshot.round - age
    for cell, stamp in tuple(memory.items()):
        if snapshot.round - stamp > 3 or cell in snapshot.tiles:
            del memory[cell]
    # An enemy may forge plausible messages. Bound memory and utility regardless.
    if len(memory) > 24:
        for cell in sorted(memory, key=lambda c: (memory[c], c))[:-24]:
            del memory[cell]


def choose(world, snapshot, result):
    if not result.safe or snapshot.round % 4 != snapshot.id % 4:
        return None
    # Only transmit if the known post-action ray first reaches another friendly.
    occupied = {c: p for c, p in snapshot.parts.items() if p[0] != snapshot.id}
    own_body = set(result.body) | set(result.child)
    cell = result.body[0]
    found = False
    for _ in range(snapshot.w + snapshot.h):
        cell, confidence = world.transition(cell, result.facing)
        if cell < 0 or cell not in snapshot.tiles or cell in own_body:
            break
        part = occupied.get(cell)
        if part:
            found = part[1] == snapshot.team
            break
    if not found:
        return None
    pearls = [c for c, (present, _) in snapshot.tiles.items() if present and c not in result.eaten]
    if not pearls:
        return None
    target = min(pearls, key=lambda c: world.distance(c, cell))
    return encode(target, snapshot.w, snapshot.round)
