"""Survival-first economy: shortlist cheaply, check the actual arrival body.

Uses the release-time and local-space approach observed in Claude Bot 9, with
our simulator and explicit predecessor paths. No voluntary enemy attack here.
"""
from time import perf_counter
from navigation import space, score_space, closes_friend
from population import proposals, thresholds
from physics import move
from search import continuation
from routes import Plan


def targets(world,snapshot,body,choices,foreign_release,budget):
    stop = min(budget.deadline-.012,perf_counter()+.010)
    release = {c:len(body)-i for i,c in enumerate(body) if c >= 0}
    nodes,seen,found = [],set(),[]
    for c in choices:
        d = c.action.moves[0]
        nodes.append((c.result.body[0],1,d,len(c.result.eaten),-1,d))
        seen.add((c.result.body[0],d))
    qi = 0
    while qi < len(nodes) and qi < 160 and perf_counter() < stop and budget.available(.012):
        index = qi
        cell,eta,first,growth,parent,direction = nodes[qi]
        qi += 1
        probability = world.pearl_probability(cell,snapshot.round+eta-1)
        wait = 0 if probability > 0 else max(0,world.next_spawn[cell]-(snapshot.round+eta-1))
        if probability <= 0 and world.spawns[cell] != 2:
            if world.next_spawn[cell] > snapshot.round and wait <= 8:
                probability = .55
            elif world.last_seen[cell] < 0 or snapshot.round-world.last_seen[cell] >= 12:
                probability,wait = .25,0
        if probability > 0:
            value = probability/(eta+wait+1)
            if first == snapshot.facing:
                value += .015
            found.append((value,index,first))
        if eta >= 12:
            continue
        for d in range(4):
            slot = cell*4+d
            dest = world.nbr[slot]
            if dest < 0:
                if world.edge[slot] != 0:
                    continue
                dest = world.geometric(cell,d)
            if (dest,first) in seen:
                continue
            arrival = eta+1
            if dest in release:
                if release[dest]+growth >= arrival:
                    continue
            elif foreign_release.get(dest,0) >= arrival:
                continue
            eaten = world.pearl[dest] or snapshot.round < world.next_spawn[dest] <= snapshot.round+eta
            seen.add((dest,first))
            nodes.append((dest,arrival,first,growth+eaten,index,d))
    found.sort(reverse=True)
    return found,nodes


def choose(world,snapshot,body,candidates,threats,foreign_release,recent,grower,budget):
    if not candidates or not budget.available(.015):
        return None
    if all(c.result.body[0] in threats.danger for c in candidates):
        return None  # let the rescue layer compare defensive sprints and splitting
    need = min(90,len(body)+8)
    for c in candidates:
        metrics = space(world,snapshot,c.result.body,c.result.eaten,foreign_release,
                        threats.space_danger,budget)
        c.space_metrics,c.area = metrics,metrics[0]
        c.depth,c.exits = continuation(world,snapshot,c.result,budget,depth=1)
        count,room,slack,frontier = metrics
        c.score = (100*(slack >= 1)+min(count,need)+.1*min(room,need)
                   +.01*(c.action.moves[0] == snapshot.facing))
    comfortable = [c for c in candidates if score_space(c.space_metrics,len(c.result.body)) >= 0]
    if not comfortable:
        return None  # a short sprint may escape an otherwise cramped first step
    choices = comfortable or candidates
    if comfortable:
        clear = [c for c in choices if c.result.body[0] not in threats.danger]
        choices = clear or choices
        polite = [c for c in choices if not closes_friend(world,snapshot,body,c.result.body)]
        choices = polite or choices
    # The parent's ordinary route is credible; splitting still checks both
    # descendants and the stationary parent against the current observation.
    if comfortable and len(body) >= 4 and budget.available(.015):
        splits = proposals(world,snapshot,body,threats,recent,grower,False,budget)
        if splits:
            return max(splits,key=lambda c:c.score)
    fallback = max(choices,key=lambda c:c.score)
    if not comfortable or not budget.available(.015):
        return fallback
    found,nodes = targets(world,snapshot,body,choices,foreign_release,budget)
    found = sorted(((v*(1-threats.competition(world,snapshot,nodes[i][0],nodes[i][1])),i,d)
                    for v,i,d in found[:16]),reverse=True)
    by_first = {c.action.moves[0]:c for c in choices}
    for value,index,first in found[:4]:
        if not budget.available(.009):
            break
        path,at = [],index
        while at >= 0:
            node = nodes[at]
            path.append(node[5])
            at = node[4]
        path.reverse()
        c = by_first[first]
        state = c.result
        states = [state]
        for offset,d in enumerate(path[1:],1):
            state = move(world,snapshot,state.body,(d,),state.eaten,future=offset)
            if not state.safe:
                break
            states.append(state)
        if not state.safe:
            continue
        metrics = space(world,snapshot,state.body,state.eaten,foreign_release,
                        threats.space_danger,budget,time_offset=len(path)-1)
        depth,_ = continuation(world,snapshot,state,budget,depth=1,start_future=len(path))
        if depth and score_space(metrics,len(state.body)) >= 0:
            c.goal = nodes[index][0]
            c.plan = Plan(c.goal,tuple((d,) for d in path),tuple(states),depth,value)
            return c
    return fallback
