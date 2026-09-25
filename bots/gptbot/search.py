"""Anytime local routes. Future states are estimates; emitted moves use strict physics."""
from collections import deque
from heapq import heappush, heappop
from config import (GRAPH_NODES, MAX_SPRINT, LOOKAHEAD, BEAM_WIDTH, LAST_ROUND,
                    THREAT_SCALE, LENGTH_VALUE, GROWER_LENGTH_VALUE)
from model import Action
from physics import move


class Candidate:
    __slots__ = ("action", "result", "score", "depth", "exits", "area", "goal", "attack_target",
                 "resource_value", "growth_value", "space_metrics", "plan", "rescue_lengths")

    def __init__(self, action, result, score=-1000):
        self.action, self.result, self.score = action, result, score
        self.depth, self.exits, self.area, self.goal = -1, 0, 0, None
        self.attack_target = None
        self.resource_value, self.growth_value = 0., LENGTH_VALUE
        self.space_metrics = None
        self.plan = None
        self.rescue_lengths = ()


def ordinary(world, snapshot, body):
    candidates, uncertain, trades = [], [], []
    for d in range(4):
        action = Action((d,))
        result = move(world, snapshot, body, action.moves, allow_trade=True)
        if result.safe:
            candidates.append(Candidate(action, result))
        elif result.status == "unknown":
            action.intent = "unknown"
            uncertain.append(Candidate(action, result))
        elif result.status == "trade":
            action.intent = "trade"
            trades.append(Candidate(action, result))
    return candidates, uncertain, trades


def local_goal_field(world, snapshot, body, previous_goal, budget):
    """Cheap food direction on the current 49-cell window, every turn.

    Local resource decisions must not disappear when threat/body search consumes
    the budget for the larger remembered-map planner. All adjacency here is read
    directly from observed neighbour slots; no symmetry work in this hot loop.
    """
    blocked = set(body[1:]) | set(snapshot.parts)
    blocked.discard(snapshot.head)
    field, owners, heap = {}, {}, []
    for cell, (pearl, countdown) in snapshot.tiles.items():
        if cell in blocked or cell == snapshot.head:
            continue
        value = 9.0 if pearl else (3.0 / (1 + countdown) if 0 <= countdown <= 5 else 0.0)
        # Frontiers still give direction on sparse maps with no current resources.
        if value < 1.2:
            base = cell * 4
            if any(world.nbr[base+d] >= 0 and world.nbr[base+d] not in snapshot.tiles for d in range(4)):
                value = 1.2
        if cell == previous_goal and value > 2:
            value += .45
        if value:
            field[cell], owners[cell] = value, cell
            heappush(heap, (-value, cell, cell))
    expanded = 0
    while heap and expanded < 64 and budget.available(.006):
        negative, cell, goal = heappop(heap)
        value = -negative
        if value < field.get(cell, 0):
            continue
        expanded += 1
        base = cell * 4
        for d in range(4):
            pred = world.nbr[base+d]
            if pred < 0 or pred not in snapshot.tiles or pred in blocked:
                continue
            proposal = value * .81
            if proposal > max(.1, field.get(pred, 0)):
                field[pred], owners[pred] = proposal, goal
                heappush(heap, (-proposal, pred, goal))
    return field, owners


def goal_field(world, snapshot, body, threats, previous_goal, hints, budget):
    """Find nearby resources/frontiers, then propagate their discounted utilities.

    Backward traversal works because portal transitions retain orientation and
    reverse through the opposite direction. Unknown edges are provisional.
    """
    queue = deque([(snapshot.head, 0)])
    visited = {snapshot.head}
    blocked = set(body[1:]) | set(snapshot.parts)
    blocked.discard(snapshot.head)
    goals = []
    while queue and len(visited) <= GRAPH_NODES and budget.available(0.012):
        cell, dist = queue.popleft()
        if cell != snapshot.head:
            probability = world.pearl_probability(cell, snapshot.round + max(0, dist - 1))
            probability *= 1 - threats.competition(world, snapshot, cell, dist)
            age = snapshot.round - world.last_seen[cell]
            resource = 9 * probability
            exploration = 2.4 if world.last_seen[cell] < 0 else min(1.4, age * .045)
            value = max(resource, exploration)
            if cell in hints and cell not in snapshot.tiles:
                value = max(value, 1.8)  # never competes with a fresh nearby pearl
            if cell == previous_goal and resource > 0.1:
                value += 0.45
            if value > .2:
                goals.append((value / (1 + .20 * dist), cell, value))
        for d in range(4):
            dest, confidence = world.transition(cell, d, infer=True, optimistic=True)
            if dest >= 0 and dest not in visited and dest not in blocked:
                visited.add(dest)
                queue.append((dest, dist + 1))
    # Diversity: multiple targets, not only the highest-scoring pearl.
    goals.sort(reverse=True)
    heap, field, owners = [], {}, {}
    for _, cell, value in goals[:12]:
        if value > field.get(cell, -1):
            field[cell], owners[cell] = value, cell
            heappush(heap, (-value, cell, cell))
    expanded = 0
    while heap and expanded < GRAPH_NODES and budget.available(0.010):
        negative, cell, goal = heappop(heap)
        value = -negative
        if value < field.get(cell, 0):
            continue
        expanded += 1
        for d in range(4):
            pred, confidence = world.transition(cell, d, infer=True, optimistic=True)
            if pred < 0 or pred in blocked:
                continue
            proposal = value * (.81 if confidence else .70)
            if proposal > max(.1, field.get(pred, 0)):
                field[pred], owners[pred] = proposal, goal
                heappush(heap, (-proposal, pred, goal))
    return field, owners


def sprints(world, snapshot, body, initial, budget):
    """Enumerate short verified current-turn sequences, including pearl-then-trade."""
    found, trades = [], []
    queue = deque(c.action.moves for c in initial)
    expanded = 0
    while queue and expanded < 40 and budget.available(0.013):
        prefix = queue.popleft()
        if len(prefix) >= MAX_SPRINT:
            continue
        for d in range(4):
            expanded += 1
            budget.spend()
            path = prefix + (d,)
            result = move(world, snapshot, body, path, allow_trade=True)
            if result.safe:
                found.append(Candidate(Action(path), result))
                queue.append(path)
            elif result.status == "trade":
                trades.append(Candidate(Action(path, intent="trade"), result))
    return found, trades


def local_space(world, snapshot, body, limit=45, extra_blocked=frozenset()):
    """Capped static free area, used only as a warning/tie-breaker."""
    blocked = set(body[1:]) | set(extra_blocked)
    blocked.update(c for c, p in snapshot.parts.items() if p[0] != snapshot.id)
    queue, seen = deque([body[0]]), {body[0]}
    while queue and len(seen) < limit:
        cell = queue.popleft()
        for d in range(4):
            dest, confidence = world.transition(cell, d, infer=True)
            if dest >= 0 and dest not in blocked and dest not in seen:
                seen.add(dest)
                queue.append(dest)
    return len(seen)


def continuation(world, snapshot, result, budget, depth=LOOKAHEAD,
                 extra_blocked=frozenset(), threats=None, start_future=1):
    """Beam search over ordered bodies and consumed pearls. Returns depth, exits.

    Growth at a known upcoming attempt is pessimistically included. Other bodies
    remain frozen; no guarantee about enemy actions or unseen future pearls.
    """
    frontier = [(result.body, result.eaten)]
    reached, exits = 0, 0
    for offset in range(start_future, start_future + depth):
        following, seen = [], set()
        for body, eaten in frontier:
            if not budget.available(0.006):
                return reached, exits
            for d in range(4):
                budget.spend()
                nxt = move(world, snapshot, body, (d,), eaten, future=offset,
                           extra_blocked=extra_blocked)
                if not nxt.safe:
                    continue
                if offset == start_future:
                    exits += 1
                key = (nxt.body, nxt.eaten)
                if key in seen:
                    continue
                seen.add(key)
                risk = threats.at(nxt.body[0]) if threats and offset == start_future else 0
                rank = len(nxt.eaten) - .1 * nxt.uncertainty - .08 * risk
                following.append((rank, nxt.body, nxt.eaten))
        if not following:
            break
        reached += 1
        following.sort(key=lambda item: item[0], reverse=True)
        frontier = [(b, e) for _, b, e in following[:BEAM_WIDTH]]
    return reached, exits


def space_score(area, length):
    """Strong pocket warning without claiming area proves eventual death.

    A body can straddle an exit and its tail moves; therefore no hard rejection.
    Count enough cells to distinguish a comfortable chamber from a tiny pocket.
    """
    need = min(64, length + 3)
    return min(3, area * .08) - 24 * max(0, 1 - area / need)


def basic_score(candidate, world, snapshot, threats, field, grower, visits):
    result = candidate.result
    gain = len(result.body) - snapshot.length
    length_value = GROWER_LENGTH_VALUE if grower or snapshot.round >= 400 else LENGTH_VALUE
    candidate.growth_value = length_value
    endpoint = result.body[0]
    risk = threats.at(endpoint) * THREAT_SCALE
    if snapshot.round >= LAST_ROUND:
        # No future ordinary turn remains. Only later-ID attacks matter.
        return length_value * gain - risk + .01 * len(result.body)
    goal_bonus = field.get(endpoint, 0)
    if endpoint in result.eaten:
        goal_bonus *= .15  # resource reward is already counted in length gain
    candidate.resource_value = goal_bonus
    repetition = visits.get(endpoint, 0) * .40
    return (length_value * gain + goal_bonus - risk * (1.25 if grower else .80)
            - repetition - .12 * (len(candidate.action.moves) - 1))
