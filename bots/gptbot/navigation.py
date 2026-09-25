"""Time-aware space estimates and cooperative clearance.

Inspired by the observed strengths of claudebot6; implemented against GPTBot's
own post-action body model. Release times are planning estimates, never permission
to enter an occupied tile in the emitted action.
"""
from collections import deque


def visible_chains(world, snapshot):
    groups = {}
    for cell, part in snapshot.parts.items():
        groups.setdefault(part[0], {})[cell] = part
    result = {}
    for did, parts in groups.items():
        head = next((c for c,p in parts.items() if p[2]), None)
        if head is None:
            continue
        behind = {}
        for cell, part in parts.items():
            if not part[2]:
                destination = world.nbr[cell*4+part[3]]
                if destination >= 0:
                    behind.setdefault(destination, []).append(cell)
        chain, used = [head], {head}
        while len(behind.get(chain[-1], ())) == 1:
            cell = behind[chain[-1]][0]
            if cell in used:
                break
            chain.append(cell)
            used.add(cell)
        complete = len(chain) == len(parts)
        # No hidden predecessor may enter the visible tail via a portal or fog.
        if complete:
            tail = chain[-1]
            for d in range(4):
                predecessor = world.nbr[4*tail+d]
                if predecessor == -2 or (predecessor >= 0 and predecessor not in snapshot.tiles):
                    complete = False
                    break
        result[did] = (tuple(chain), complete)
    return result


def releases(snapshot, chains, world=None):
    result = {c: 10000 for c,p in snapshot.parts.items() if p[0] != snapshot.id}
    for did, (chain, complete) in chains.items():
        if did == snapshot.id or not complete:
            continue
        for i, cell in enumerate(chain):
            result[cell] = len(chain) - i + 1  # allow one extra growth/delay turn
    if world is not None:
        # A visible tail can prove release order even when its head is in fog.
        # Missing heads must not turn a clearly observed departing tail into a
        # permanent wall. Do not infer a tail beside fog or an unknown portal.
        groups = {}
        for cell,part in snapshot.parts.items():
            if part[0] != snapshot.id and not chains.get(part[0],((),False))[1]:
                groups.setdefault(part[0],{})[cell] = part
        for parts in groups.values():
            incoming = {world.nbr[c*4+p[3]] for c,p in parts.items() if not p[2]}
            for tail,part in parts.items():
                if part[2] or tail in incoming:
                    continue
                adjacent = world.nbr[4*tail:4*tail+4]
                if any(c == -2 or (c >= 0 and c not in snapshot.tiles) for c in adjacent):
                    continue
                cell,delay,seen = tail,2,set()
                while cell in parts and cell not in seen:
                    result[cell] = min(result[cell],delay)
                    seen.add(cell)
                    p = parts[cell]
                    if p[2]:
                        break
                    cell = world.nbr[cell*4+p[3]]
                    delay += 1
    return result


def space(world, snapshot, body, eaten, foreign_release, danger, budget, cap=100, time_offset=0):
    """(reachable cells, pearl-free cells, tail slack, frontier count).

    Every path carries accumulated growth, delaying own tail release. BFS may
    merge paths with distinct bodies, so this is a warning/ranking heuristic.
    """
    start = body[0]
    partial = -1 in body
    own_release = {c: len(body)-i for i,c in enumerate(body) if c >= 0}
    tail = body[-1] if body[-1] >= 0 else None
    queue = deque([(start, 0, 0)])
    seen, empty, slack, frontier = {start}, 0, -1, 0
    target = min(cap, len(body) + 6)
    expanded = 0
    while queue and len(seen) < cap:
        if expanded % 8 == 0 and not budget.available(.008):
            break
        cell, distance, growth = queue.popleft()
        expanded += 1
        if world.last_seen[cell] < 0:
            frontier += 1
            continue
        for d in range(4):
            destination = world.nbr[4*cell+d]
            if destination < 0 or destination in seen or destination in danger:
                continue
            arrival = distance + 1
            if destination in own_release:
                release = own_release[destination] + growth
                if arrival <= release:
                    continue
                if destination == tail:
                    slack = max(slack, arrival - release)
            elif foreign_release.get(destination, 0) >= arrival + time_offset:
                continue
            if partial and destination not in snapshot.tiles:
                continue
            pearl = (destination not in eaten and (world.pearl[destination]
                      or snapshot.round < world.next_spawn[destination] <= snapshot.round + time_offset + arrival))
            seen.add(destination)
            empty += not pearl
            queue.append((destination, arrival, growth + pearl))
        if empty >= target or slack >= 1:
            break
    return len(seen), empty, slack, frontier


def score_space(metrics, length):
    count, room, slack, frontier = metrics
    need = min(90, length + 6)
    if slack >= 1:
        return 6.0
    if room >= need:
        return 4.0
    if frontier >= 2 and (length <= 8 or room + 2*frontier >= need):
        # A few fog cells cannot justify committing a long body to a pocket.
        # Broad frontiers still provide bounded exploratory room, not a proof.
        return 1.0
    return 3 * min(1, count/need) - 32 * max(0, 1 - count/need) - 8 * max(0, 1-room/need)


def closes_friend(world, snapshot, before, after):
    """Count allies whose last known clear first step our new body removes."""
    after_set = set(after)
    others = {c for c,p in snapshot.parts.items() if p[0] != snapshot.id}
    before_set = set(before)
    trapped = 0
    for head, part in snapshot.parts.items():
        if part[0] == snapshot.id or part[1] != snapshot.team or not part[2]:
            continue
        old_options, new_options = 0, 0
        for d in range(4):
            dest = world.nbr[4*head+d]
            if dest == -2:
                # An unseen portal is not known to be their only deadly option.
                old_options += 1
                new_options += 1
            elif dest >= 0 and dest not in others:
                old_options += dest not in before_set
                new_options += dest not in after_set
        if old_options > 0 and new_options == 0:
            trapped += 1
    return trapped
