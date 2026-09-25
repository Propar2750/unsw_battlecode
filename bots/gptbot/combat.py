"""Targeted current-turn sprint attacks and provisional multi-turn approaches.

Every executed attack is a deliberate head-to-head death. Future head positions
are scenarios only; the target and its visible length are re-evaluated every turn.
"""
from collections import deque
from heapq import heappush, heappop
from time import perf_counter
from config import COMBAT_SECONDS, ATTACK_NODES, MAX_ATTACK_STEPS, ENEMY_REMOVAL_VALUE, LENGTH_VALUE, LAST_ROUND, EMERGENCY_RESERVE
from model import Action, Result, Snapshot, Budget
from physics import move, split
from search import Candidate, continuation


def enemies(snapshot, our_length, forced=False):
    counts, heads = {}, {}
    for cell, part in snapshot.parts.items():
        did, team, is_head, direction = part
        if team != snapshot.team:
            counts[did] = counts.get(did, 0) + 1
            if is_head:
                heads[did] = (cell, direction)
    return [(counts[did], did, head, facing) for did, (head, facing) in heads.items()
            if forced or counts[did] > our_length]


def distances(world, snapshot, target, blocked=frozenset()):
    """Optimistic for own moving tail, strict observed terrain and other bodies."""
    forbidden = {c for c, p in snapshot.parts.items() if p[0] != snapshot.id and c != target}
    forbidden.update(blocked)
    queue, found = deque([target]), {target: 0}
    while queue and len(found) <= 49:
        cell = queue.popleft()
        for d in range(4):
            pred = world.nbr[4 * cell + d]
            if pred >= 0 and pred in snapshot.tiles and pred not in found and pred not in forbidden:
                found[pred] = found[cell] + 1
                queue.append(pred)
    return found


def immediate_attacks(world, snapshot, body, grower, budget, extra_blocked=frozenset(), forced=False,
                      eligible=None):
    """A* in body+consumed-pearl states, capped independently of general sprints."""
    if not forced and (snapshot.units <= 1 or grower):
        return []
    targets = sorted(enemies(snapshot, len(body), forced), reverse=True)
    if eligible is not None:
        targets = [target for target in targets if target[1] in eligible]
    if not targets or not budget.available(.014):
        return []
    deadline = min(budget.deadline - .012, perf_counter() + COMBAT_SECONDS)
    maximum = min(MAX_ATTACK_STEPS, len(body) - 1 + sum(p for p, _ in snapshot.tiles.values()))
    attacks, expanded, serial = [], 0, 0
    for lower_bound, did, head, facing in targets[:3]:
        if perf_counter() >= deadline:
            break
        heuristic = distances(world, snapshot, head, extra_blocked)
        if heuristic.get(body[0], maximum + 1) > maximum:
            continue
        start = Result("safe", body)
        heap = [(heuristic[body[0]], 0, (), start)]
        seen = {(tuple(body), frozenset()): 0}
        while heap and expanded < ATTACK_NODES and perf_counter() < deadline and budget.available(.009):
            _, _, path, state = heappop(heap)
            if len(path) >= maximum:
                continue
            # Nearest-to-target letters first; alternative pearl detours remain in
            # the queue when the direct route cannot afford its next paid step.
            directions = sorted(range(4), key=lambda d: heuristic.get(world.nbr[state.body[0]*4+d], 999))
            for d in directions:
                budget.spend()
                expanded += 1
                result = move(world, snapshot, state.body, (d,), state.eaten,
                              extra_blocked=extra_blocked, allow_trade=True, step_offset=len(path))
                extended = path + (d,)
                if result.status == "trade" and result.victim == did:
                    candidate = Candidate(Action(extended, intent="trade"), result)
                    candidate.attack_target = did
                    attacks.append(candidate)
                    heap.clear()
                    break
                if not result.safe:
                    continue
                remaining = heuristic.get(result.body[0], 999)
                if len(extended) + remaining > maximum:
                    continue
                key = (result.body, result.eaten)
                if seen.get(key, 999) <= len(extended):
                    continue
                seen[key] = len(extended)
                serial += 1
                priority = len(extended) + remaining - .25 * len(result.eaten) + .01 * remaining
                heappush(heap, (priority, serial, extended, result))
    return attacks


def approach_scores(world, snapshot, body, candidates, grower, budget, previous_enemy=None):
    """Reward a safe step towards a possible next-turn attack, never a saved route.

    Consider the enemy staying to split plus each legal normal heading. Facing is
    weighted more, but is not treated as a forced move. Hidden sprints are handled
    by the threat penalty, not predicted as one certain destination.
    """
    if snapshot.units <= 1 or grower or not budget.available(.014):
        return
    targets = sorted(enemies(snapshot, len(body)), reverse=True)
    if not targets:
        return
    deadline = min(budget.deadline - .009, perf_counter() + .005)
    for lower_bound, did, head, facing in targets[:2]:
        if perf_counter() >= deadline:
            break
        scenarios = [(head, .25)]  # split: parent stays at its current head
        for d in range(4):
            dest = world.nbr[4*head+d]
            if dest >= 0 and dest in snapshot.tiles and dest not in snapshot.parts:
                scenarios.append((dest, .5 if d == facing else .25))
        fields = []
        for future_head, weight in scenarios:
            if perf_counter() >= deadline:
                break
            fields.append((distances(world, snapshot, future_head), weight))
        for candidate in candidates:
            if candidate.action.child or candidate.depth < 1:
                continue
            head_after = candidate.result.body[0]
            capacity = min(MAX_ATTACK_STEPS, len(candidate.result.body) - 1)
            score, mass = 0., 0.
            for field, weight in fields:
                old, new = field.get(body[0], 99), field.get(head_after, 99)
                if new <= capacity + 2 and new < old:
                    score += weight * (old - new) * (1 + min(2, (lower_bound - len(body)) / 8))
                mass += weight
            value = min(4., score / max(.1, mass))
            if value > 0:
                if did == previous_enemy:
                    value += .25
                candidate.score += value
                candidate.attack_target = did


def split_attacks(world, snapshot, body, threats, budget):
    """Propose a small rear attacker while retaining a viable parent.

    Only already-acted enemies are stationary until the new child's same-round
    turn. Its own vision, reversed body and fresh-process attack eligibility are
    used. Other later actors can still disrupt the plan; the child must replan.
    """
    if len(body) < 5 or -1 in body or snapshot.units >= snapshot.limit:
        return []
    if not budget.available(.020):
        return []
    tail = body[-1]
    visible = {c for c in snapshot.tiles if world.in_vision(tail, c)}
    targets = {p[0] for c,p in snapshot.parts.items()
               if c in visible and p[2] and p[1] != snapshot.team and p[0] < snapshot.id}
    if not targets:
        return []
    deadline = min(budget.deadline-.010, perf_counter()+.009)
    choices = []
    for size in range(2, min(8, len(body)-2)+1):
        if perf_counter() >= deadline or not budget.available(.015):
            break
        result = split(snapshot, body, size)
        if not all(c in visible for c in result.child):
            continue
        child_id = max(p[0] for p in snapshot.parts.values()) + 1
        parts = {c:p for c,p in snapshot.parts.items() if c in visible}
        for i,c in enumerate(result.child):
            parts[c] = (child_id, snapshot.team, i == 0, 0)
        child_snapshot = Snapshot(snapshot.round, child_id, snapshot.team, snapshot.w,
                                  snapshot.h, snapshot.limit, size, snapshot.units+1,
                                  tail, 0, {c:snapshot.tiles[c] for c in visible}, parts, [])
        # The enclosing deadline is tighter; retain immediate_attacks' reserve.
        attack_budget = Budget(perf_counter(), max(0, deadline-perf_counter())+.014,
                               min(48, budget.nodes))
        attacks = immediate_attacks(world, child_snapshot, result.child, False,
                                    attack_budget, frozenset(result.body))
        budget.spend(min(48, budget.nodes)-attack_budget.nodes)
        attacks = [a for a in attacks if a.result.victim in targets]
        if not attacks:
            continue
        pd, pe = continuation(world, snapshot, Result("safe", result.body), budget, depth=2)
        if pd < 2:
            continue
        attack = max(attacks, key=lambda a: threats.bounds.get(a.result.victim, 0))
        enemy_length = sum(p[0] == attack.result.victim for p in parts.values())
        # The child must prefer this trade over its ordinary survival plan.
        if 3*(enemy_length-size)-8 < 25:
            continue
        candidate = Candidate(Action(child=size, intent="launch attacker"), result)
        candidate.attack_target = attack.result.victim
        candidate.depth, candidate.exits = pd, pe
        candidate.score = 3*enemy_length - 5*size - 8 - threats.at(body[0])
        choices.append(candidate)
        break  # the cheapest verified attacker preserves the most parent length
    return choices


def head_split_attack(world, snapshot, body, threats, budget):
    """Preserve a large rear child and stage a cheap parent attacker.

    This is a setup, not an immediate kill: splitting consumes this turn. The
    current target is only an affordability scenario; policy must replan next turn.
    """
    if (len(body) < 8 or -1 in body or snapshot.units >= snapshot.limit
            or snapshot.round >= LAST_ROUND or not budget.available(.026)):
        return None
    if len(body) < 10 and snapshot.units >= max(1,snapshot.limit-EMERGENCY_RESERVE):
        return None
    targets = {did for did,(_,team,_) in threats.heads.items()
               if team != snapshot.team and threats.bounds.get(did,0) >= 3}
    if not targets or body[0] in threats.danger:
        return None
    # A short parent pays for the attack; never preserve a smaller rear fragment.
    deadline = min(budget.deadline-.018,perf_counter()+.008)
    next_range = {}
    for did in sorted(targets,key=lambda t:threats.bounds[t],reverse=True)[:2]:
        enemy_head = threats.heads[did][0]
        reach = 0
        for d in range(4):
            dest = world.nbr[enemy_head*4+d]
            if dest>=0 and dest in snapshot.tiles and dest not in snapshot.parts:
                # The old enemy head becomes body: distances already blocks it.
                reach = max(reach,distances(world,snapshot,dest).get(body[0],99))
        next_range[did] = reach
    targets.intersection_update(next_range)
    for keep in range(2,min(MAX_ATTACK_STEPS+1,len(body)//2)+1):
        if perf_counter() >= deadline or not budget.available(.021):
            break
        result = split(snapshot,body,len(body)-keep)
        parent,child = result.body,result.child
        worthwhile = {did for did in targets if threats.bounds[did] > keep}
        if not worthwhile:
            continue
        # Relabel the rear so the hypothetical parent cannot sprint through it.
        child_id = max((p[0] for p in snapshot.parts.values()),default=snapshot.id)+1
        parts = dict(snapshot.parts)
        for i,cell in enumerate(child):
            if cell in snapshot.tiles:
                parts[cell] = (child_id,snapshot.team,i==0,0)
        future = Snapshot(snapshot.round,snapshot.id,snapshot.team,snapshot.w,snapshot.h,
                          snapshot.limit,keep,snapshot.units+1,parent[0],snapshot.facing,
                          snapshot.tiles,parts,[])
        allowance = min(32,budget.nodes)
        attack_budget = Budget(perf_counter(),max(0,deadline-perf_counter())+.014,allowance)
        attacks = immediate_attacks(world,future,parent,False,attack_budget,
                                    frozenset(child),eligible=worthwhile)
        budget.spend(allowance-attack_budget.nodes)
        if not attacks:
            continue
        best = max(attacks,key=lambda c:threats.bounds[c.attack_target])
        # Cover the geometric lower bounds for visible ordinary enemy replies,
        # including its old head becoming an obstacle. Exact routes are rebuilt
        # next turn; enemy sprints and hidden transitions can still evade.
        if max(len(best.action.moves),next_range[best.attack_target])>keep-1+len(best.result.eaten):
            continue
        # Both pieces exist throughout the setup. A fresh child's first step must
        # be visible from its head, and from this observation used to certify it.
        child_after = None
        for d in range(4):
            trial = move(world,snapshot,child,(d,),extra_blocked=frozenset(parent))
            if (trial.safe and world.in_vision(child[0],trial.body[0])
                    and trial.body[0] not in threats.danger):
                depth,_ = continuation(world,snapshot,trial,budget,depth=2,
                                       extra_blocked=frozenset(parent))
                if depth >= 2:
                    child_after = trial
                    break
        if child_after is None:
            continue
        # If the target leaves, the stationary parent also needs an escape.
        depth,exits = continuation(world,snapshot,Result('safe',parent),budget,depth=2,
                                  extra_blocked=frozenset(child_after.body))
        if depth < 2:
            continue
        best = max(attacks,key=lambda c:threats.bounds[c.attack_target])
        enemy = threats.bounds[best.attack_target]
        # Value the small sacrifice, not the original dragon. Feasibility is
        # checked above; the next-turn mission handles target movement/failure.
        value = ENEMY_REMOVAL_VALUE*enemy-LENGTH_VALUE*keep-.1*len(best.action.moves)
        if value <= 0:
            continue
        candidate = Candidate(Action(child=len(child),intent='stage head attacker'),result,value)
        candidate.attack_target = best.attack_target
        candidate.depth,candidate.exits = depth,exits
        return candidate
    return None
