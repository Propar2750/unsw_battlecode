"""Phase-aware expansion and joint parent/child rescue checks."""
from config import (EXPAND_UNTIL, FINISH_FROM, CELLS_PER_COLLECTOR,
                    POPULATION_CAP, LATE_POPULATION, LATE_SPLIT_LENGTH, MIDDLE_SPLIT_BONUS,
                    RECENT_FRIEND_ROUNDS, EMERGENCY_RESERVE)
from model import Action, Result
from physics import split, move
from search import Candidate, continuation


def thresholds(snapshot):
    opening_target = min(snapshot.limit, POPULATION_CAP,
                         max(2, (snapshot.w * snapshot.h + CELLS_PER_COLLECTOR - 1)
                             // CELLS_PER_COLLECTOR))
    phase = max(0, min(1, (snapshot.round - EXPAND_UNTIL) / (FINISH_FROM - EXPAND_UNTIL)))
    target = int((1 - phase) * opening_target + phase * LATE_POPULATION + .999999)
    length = int(4 + phase * (LATE_SPLIT_LENGTH - 4) + .999999)
    return target, length


def observe_friends(snapshot, recent):
    # Prefer a head; otherwise retain one representative part per distinct ID.
    seen = {}
    for cell, part in snapshot.parts.items():
        if part[1] == snapshot.team and part[0] != snapshot.id:
            if part[0] not in seen or part[2]:
                seen[part[0]] = cell
    for dragon_id, cell in seen.items():
        recent[dragon_id] = (snapshot.round, cell)
    for dragon_id, (when, _) in tuple(recent.items()):
        if snapshot.round - when >= RECENT_FRIEND_ROUNDS:
            del recent[dragon_id]


def density(world, snapshot, recent, tail):
    return sum((1 - (snapshot.round - when) / RECENT_FRIEND_ROUNDS) / (1 + world.distance(tail, cell) / 3)
               for when, cell in recent.values())


def proposals(world, snapshot, body, threats, recent, grower, rescue, budget):
    target, length_threshold = thresholds(snapshot)
    if snapshot.units >= snapshot.limit or len(body) < 4 or -1 in body:
        return []
    if rescue and len(body) < 10 and snapshot.units >= max(1,snapshot.limit-EMERGENCY_RESERVE):
        return []  # reserve applies to checked rescue proposals as well as fallback
    opening = snapshot.round <= EXPAND_UNTIL and snapshot.units < target
    routine = (snapshot.round < FINISH_FROM and snapshot.units < target
               and len(body) >= length_threshold and not grower)
    if not (opening or routine or rescue):
        return []
    # Small children cheaply expand; balanced/large children offer rescue variants.
    long_rescue = rescue and len(body) >= 10
    if long_rescue:
        # Preserve a useful long descendant, rather than repeatedly shedding
        # two segments from a parent whose head has no route out.
        adjacent = {world.nbr[4*body[0]+d] for d in range(4)}
        cuts = [len(body)-i for i in range(2,len(body)-1) if body[i] in adjacent]
        sizes = list(dict.fromkeys([len(body)-3,len(body)//2,len(body)-4,*cuts,2]))
        sizes = [k for k in sizes if 2 <= k <= len(body)-2][:7]
    else:
        sizes = sorted({2, min(3, len(body) - 2), len(body) // 2, len(body) - 2})
    choices = []
    for size in sizes:
        if not budget.available(.008):
            break
        result = split(snapshot, body, size)
        if not result.safe:
            continue
        child, parent = result.child, result.body
        if not rescue and not all(world.in_vision(child[0], c) for c in child):
            continue  # fresh child cannot inherit the parent's body/map memory
        if not rescue and (threats.at(parent[0]) >= 10 or threats.at(child[0]) >= 10):
            continue
        # Use the original ID for collision accounting, explicitly retain the
        # other descendant as blocked. Neither body disappears on splitting.
        child_moves = []
        for d in range(4):
            nxt = move(world, snapshot, child, (d,), extra_blocked=frozenset(parent))
            if (nxt.safe and world.in_vision(child[0], nxt.body[0])
                    and (rescue or threats.at(nxt.body[0]) < 10)):
                child_moves.append(nxt)
        if not child_moves:
            continue
        best = None
        for child_after in child_moves[:3]:
            if not budget.available(.008):
                break
            pd, pe = continuation(world, snapshot, Result("safe", parent, child_after.eaten), budget,
                                  depth=2, extra_blocked=frozenset(child_after.body))
            cd, ce = continuation(world, snapshot, child_after, budget,
                                  depth=2, extra_blocked=frozenset(parent))
            if (pd >= 2 and cd >= 2) or (rescue and cd >= 2):
                best = (pd, pe, cd, ce)
                break
        if best is None:
            continue
        local_density = density(world, snapshot, recent, child[0])
        # Opening priority is still conditional on credible room for descendants.
        if local_density > 1.8 and not rescue and not opening:
            continue
        candidate = Candidate(Action(child=size, intent="rescue" if rescue else "expand"), result)
        candidate.depth = max(best[0],best[2]) if rescue else min(best[0],best[2])
        candidate.exits = min(best[1],best[3])
        if rescue:
            candidate.rescue_lengths = tuple(([len(parent)] if best[0] >= 2 else [])
                                            + ([len(child)] if best[2] >= 2 else []))
        candidate.score = ((55 if opening else MIDDLE_SPLIT_BONUS) - 3 * local_density
                           - 1.5 * size - threats.at(parent[0]) - threats.at(child[0]))
        if long_rescue:
            survivors = candidate.rescue_lengths
            # Score the pieces with credible continuations, not the stationary
            # parent's original length. Crowding makes many tiny lives costly.
            candidate.score = (40 + 2*max(survivors) + .25*sum(survivors)
                               + 2*len(survivors) - 3*local_density
                               - threats.at(parent[0]) - threats.at(child[0]))
        elif rescue:
            candidate.score += 45 if best[0] >= 2 else 20
        choices.append(candidate)
        if opening and not rescue and size == 2 and choices:
            break  # earliest safe 2+2/short-child split; no need to spend more
    return choices


def emergency(world, snapshot, body):
    """Legal survival this turn when no credible move/joint rescue remains.

    Unlike expansion this may risk a child, and may have an unknown rear body.
    The parent stays alive through its action; no promise of later survival.
    Prefer freeing a currently adjacent own segment as the child's old tail.
    """
    if len(body) < 4 or snapshot.units >= snapshot.limit:
        return None
    if len(body) < 10 and snapshot.units >= max(1,snapshot.limit-EMERGENCY_RESERVE):
        return None
    adjacent = {world.nbr[4*body[0]+d] for d in range(4)}
    cuts = [i for i in range(2, len(body)-1) if body[i] >= 0 and body[i] in adjacent]
    if cuts:
        cut = max(cuts, key=lambda i: min(i, len(body)-i))
        size = len(body) - cut
    else:
        size = len(body)//2
    result = split(snapshot, body, size)
    if not result.safe:
        return None
    candidate = Candidate(Action(child=size, intent="uncertain rescue"), result, score=25)
    return candidate
