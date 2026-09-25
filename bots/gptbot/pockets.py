"""Small portal chambers: conditional farming value and directional ratings."""
from collections import deque
from physics import move
from routes import to_goal
from search import continuation


def chamber(world, start, budget, cap=24):
    """Find a fully observed open-edge component; portals form its doorways."""
    queue, cells, doors = deque([start]), {start}, []
    while queue:
        if len(cells) > cap or not budget.available(.016):
            return None
        cell = queue.popleft()
        for d in range(4):
            slot = 4*cell+d
            kind, dest = world.edge[slot], world.nbr[slot]
            if kind == 0:
                return None
            if kind == 3:
                if dest >= 0:
                    doors.append((cell,d,dest))
            elif kind == 1 and dest not in cells:
                cells.add(dest)
                queue.append(dest)
    return (cells,doors) if doors else None


def evaluate(world, snapshot, candidates, budget):
    """Reward a fertile small pocket only with a body-state route out.

    Ratings are indexed by entrance cell AND direction, and recomputed for the
    current body. They are not permanent terrain labels or safety guarantees.
    """
    ratings = {}
    if not world.portals or not budget.available(.026):
        return ratings
    checked_regions = {}
    for candidate in sorted(candidates,key=lambda c:c.score,reverse=True)[:2]:
        if candidate.action.child or not candidate.action.moves or not budget.available(.025):
            continue
        result = candidate.result
        direction = candidate.action.moves[0]
        key = (snapshot.head,direction)
        if world.edge[4*snapshot.head+direction] == 3:
            ratings[key] = dict(exit=world.nbr[4*snapshot.head+direction],
                                length=len(result.body), depth=candidate.depth,
                                reachable=candidate.area, farming=False)
        if candidate.depth < 2 or -1 in result.body:
            continue
        region = checked_regions.get(result.body[0])
        if region is None:
            region = chamber(world,result.body[0],budget)
            if region:
                for cell in region[0]:
                    checked_regions[cell] = region
        if region is None:
            continue
        cells,doors = region
        occupied = set(result.body)
        fertile = sum(world.spawns[c] == 1 and c not in occupied for c in cells)
        if fertile < 2 or len(result.body)+3 >= len(cells):
            continue
        for entrance,d,exit_cell in doors[:3]:
            if exit_cell in cells or not budget.available(.022):
                continue
            plan = to_goal(world,snapshot,candidate,entrance,budget,max_nodes=12)
            if plan is None:
                continue
            escaped = move(world,snapshot,plan.arrival.body,(d,),plan.arrival.eaten,future=plan.eta)
            if not escaped.safe:
                continue
            depth,_ = continuation(world,snapshot,escaped,budget,depth=2,start_future=plan.eta+1)
            if depth >= 2:
                candidate.score += min(1.5,3*fertile/len(cells))
                if key in ratings:
                    ratings[key]["farming"] = True
                break
    return ratings
