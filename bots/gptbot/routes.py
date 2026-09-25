"""Goal-directed search retaining intermediate and arrival bodies.

Only the first action is emitted. Later turns assume frozen foreign bodies and
conservative known pearl growth; a found plan is conditional evidence.
"""
from heapq import heappush, heappop
from time import perf_counter
from combat import distances
from physics import move
from navigation import space, score_space
from search import continuation
from config import GOAL_ROUTE_BONUS, REPLACE_GOAL_ESTIMATE


class Plan:
    __slots__ = ("goal", "actions", "states", "arrival", "eta", "escape", "value")

    def __init__(self, goal, actions, states, escape, value=0.):
        self.goal, self.actions, self.states = goal, actions, states
        self.arrival, self.eta = states[-1], len(actions)
        self.escape, self.value = escape, value


def to_goal(world, snapshot, candidate, goal, budget, max_nodes=32):
    """A* over distinct ordered bodies, consumed pearls and arrival time."""
    heuristic = distances(world, snapshot, goal)
    first = candidate.result
    if first.body[0] not in heuristic:
        return None
    heap = [(heuristic[first.body[0]], 0, (candidate.action.moves,), (first,))]
    seen, serial, expanded, best = set(), 0, 0, None
    while heap and expanded < max_nodes and budget.available(.012):
        _, _, actions, states = heappop(heap)
        state = states[-1]
        if state.body[0] == goal:
            escape, _ = continuation(world, snapshot, state, budget, depth=2,
                                      start_future=len(actions))
            if not budget.available(.006):
                return None  # an interrupted escape check is not a trap proof
            plan = Plan(goal, actions, states, escape)
            if escape >= 2:
                return plan
            if best is None or escape > best.escape:
                best = plan
            # Other arrival bodies may leave an exit even at the same goal.
            continue
        if len(actions) >= 12:
            continue
        expanded += 1
        budget.spend()
        for d in range(4):
            nxt = move(world, snapshot, state.body, (d,), state.eaten, future=len(actions))
            if not nxt.safe or nxt.body[0] not in heuristic:
                continue
            key = (nxt.body, nxt.eaten, len(actions))
            if key in seen:
                continue
            seen.add(key)
            serial += 1
            estimate = len(actions) + heuristic[nxt.body[0]] + .02*nxt.uncertainty
            heappush(heap, (estimate, serial, actions+((d,),), states+(nxt,)))
    return best


def score_routes(world, snapshot, candidates, threats, foreign_release, budget):
    """Validate promising resource arrival states, including pocket escape."""
    plans = []
    if not budget.available(.024):
        return plans
    deadline = min(budget.deadline-.015, perf_counter()+.007)
    for candidate in sorted(candidates, key=lambda c:c.score, reverse=True)[:3]:
        if not budget.available(.020) or perf_counter() >= deadline:
            break
        goal = candidate.goal
        if goal not in snapshot.tiles or candidate.depth < 2:
            continue
        pearl, countdown = snapshot.tiles[goal]
        if not pearl and not 0 <= countdown <= 5:
            continue
        plan = to_goal(world, snapshot, candidate, goal, budget, max_nodes=20)
        if plan is None:
            continue  # exhaustion is not evidence that a route is bad
        metrics = space(world, snapshot, plan.arrival.body, plan.arrival.eaten,
                        foreign_release, threats.space_danger, budget, cap=64,time_offset=plan.eta-1)
        if plan.escape < 2:
            plan.value = -12
        elif REPLACE_GOAL_ESTIMATE:
            # Replace the coarse field's utility, rather than paying twice for
            # the same pearl. The immediate action's gain is already in score.
            expected_gain = 0.
            for offset in range(1,plan.eta):
                for cell in plan.states[offset].eaten-plan.states[offset-1].eaten:
                    expected_gain += world.pearl_probability(cell,snapshot.round+offset)
            expected_gain *= 1-threats.competition(world,snapshot,goal,plan.eta)
            route_risk = max((threats.at(state.body[0])/(offset+1)
                              for offset,state in enumerate(plan.states[1:],1)),default=0)
            plan.value = (candidate.growth_value*expected_gain/plan.eta-candidate.resource_value
                          -.10*route_risk+min(0,score_space(metrics,len(plan.arrival.body))))
        else:
            probability = world.pearl_probability(goal, snapshot.round+plan.eta-1)
            plan.value = GOAL_ROUTE_BONUS*probability/(1+.25*(plan.eta-1)) + min(0,score_space(metrics,len(plan.arrival.body)))
        candidate.score += plan.value
        candidate.plan = plan
        plans.append(plan)
    return plans
