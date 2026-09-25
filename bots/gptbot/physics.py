"""Ordered rules. Strict mode proves this action only, not future survival."""
from model import Result


def move(world, snapshot, body, directions, eaten=frozenset(), future=0,
         extra_blocked=frozenset(), allow_trade=False, step_offset=0):
    body = tuple(body)
    consumed = set(eaten)
    facing, uncertainty = snapshot.facing, 0
    partial = -1 in body
    original_known = set(body) if partial else None
    if not directions or any(d not in (0, 1, 2, 3) for d in directions):
        return Result("invalid", body)
    for step, direction in enumerate(directions):
        if step + step_offset > 0 and len(body) <= 2:
            return Result("sprint_budget", body, frozenset(consumed), facing)
        dest, confidence = world.transition(body[0], direction, infer=bool(future),
                                             optimistic=bool(future))
        facing = direction
        if dest == -1:
            return Result("wall", body, frozenset(consumed), facing)
        if dest < 0 or (not future and (confidence != 2 or dest not in snapshot.tiles)):
            return Result("unknown", body, frozenset(consumed), facing)
        if dest in body:
            return Result("self", body, frozenset(consumed), facing)
        if dest in extra_blocked:
            return Result("body", body, frozenset(consumed), facing)
        part = snapshot.parts.get(dest)
        if part is not None:
            # Known own original segments may have vacated in earlier steps or
            # earlier simulated turns. Unrecovered segments stay conservatively blocked.
            if part[0] == snapshot.id:
                if partial and dest not in original_known:
                    return Result("self", body, frozenset(consumed), facing)
            else:
                if part[2] and part[1] != snapshot.team and allow_trade:
                    return Result("trade", body, frozenset(consumed), facing, victim=part[0])
                return Result("head" if part[2] else "body", body,
                              frozenset(consumed), facing, victim=part[0])
        if not future:
            pearl = snapshot.tiles[dest][0] and dest not in consumed
        else:
            # Future growth is an explicit conservative scenario. Consumed pearls
            # never respawn inside this short search (reset intervals are hidden).
            pearl = dest not in consumed and (
                (world.pearl[dest] and world.last_seen[dest] >= snapshot.round - 2)
                or snapshot.round < world.next_spawn[dest] <= snapshot.round + future)
            uncertainty += (confidence < 2) + (dest not in snapshot.tiles)
            if -1 in body and dest not in snapshot.tiles:
                return Result("unknown", body, frozenset(consumed), facing)
        body = (dest,) + body
        if pearl:
            consumed.add(dest)
        else:
            body = body[:-1]
        if step + step_offset > 0:
            body = body[:-1]
    return Result("safe", body, frozenset(consumed), facing, uncertainty=uncertainty)


def split(snapshot, body, child_length):
    if (not isinstance(child_length, int) or isinstance(child_length, bool)
            or child_length < 2 or child_length > len(body) - 2
            or snapshot.units >= snapshot.limit):
        return Result("invalid_split", body)
    return Result("safe", body[:-child_length], facing=snapshot.facing,
                  child=tuple(reversed(body[-child_length:])), uncertainty=int(-1 in body))


def preflight(world, snapshot, body, action):
    if action.child:
        return split(snapshot, body, action.child)
    return move(world, snapshot, body, action.moves, allow_trade=action.intent == "trade")
