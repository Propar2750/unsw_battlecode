"""Time-aware food shortlist with a separate route for each legal first move.

Inspired by Claude's efficient release-time BFS. Unlike a fixed blocked-tile
field this can plan behind a moving tail. It remains provisional until the
ordered-body goal checker verifies an arrival.
"""
from collections import deque
from time import perf_counter


def rank(world, snapshot, body, candidates, threats, foreign_release, budget):
    if not budget.available(.024) or not candidates:
        return
    stop = min(budget.deadline-.017,perf_counter()+.010)
    own_release = {c:len(body)-i for i,c in enumerate(body) if c >= 0}
    queue,seen,best = deque(),set(),{}
    by_direction = {}
    for c in candidates:
        d = c.action.moves[0]
        head = c.result.body[0]
        by_direction[d] = c
        growth = len(c.result.eaten)
        queue.append((head,1,d,growth,float(growth)))
        seen.add((head,d))
        best[d] = (0.,None)
    expanded = 0
    while queue and expanded < 160 and perf_counter() < stop and budget.available(.017):
        cell,eta,first,growth,food = queue.popleft()
        expanded += 1
        c = by_direction[first]
        extra_food = food-len(c.result.eaten)
        race = threats.competition(world,snapshot,cell,eta)
        exploration = 1.5 if world.last_seen[cell] < 0 else min(.7,.025*(snapshot.round-world.last_seen[cell]))
        value = c.growth_value*extra_food*(1-race)/eta+exploration/eta
        if value > best[first][0]:
            best[first] = (value,cell)
        if eta >= 12:
            continue
        arrival = eta+1
        for d in range(4):
            slot = 4*cell+d
            dest = world.nbr[slot]
            if dest < 0:
                if world.edge[slot] != 0:
                    continue
                dest = world.geometric(cell,d)
            if (dest,first) in seen:
                continue
            if dest in own_release:
                if own_release[dest]+growth >= arrival:
                    continue
            elif foreign_release.get(dest,0) >= arrival:
                continue
            pearl = (world.pearl[dest] or snapshot.round < world.next_spawn[dest] <= snapshot.round+arrival-1)
            probability = world.pearl_probability(dest,snapshot.round+arrival-1)
            seen.add((dest,first))
            queue.append((dest,arrival,first,growth+pearl,food+probability))
    for first,c in by_direction.items():
        value,goal = best[first]
        if goal is not None:
            c.score += value-c.resource_value
            c.resource_value,c.goal = value,goal
