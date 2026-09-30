"""Choosing this turn's single step (rules 3-6): survive, stay out of diving enemy
heads' reach, go for the nearest pearl no teammate is closer to, keep a mesh with
teammates, and explore (unlinked portals first, else towards a roaming goal) when
there is nothing to eat.

Every first step gets one score; the highest wins. Fatal steps (kelp, any dragon
part) are never candidates. A step into a pocket too small for us is a "trap": it
scores below every non-trap step, so it is only taken when nothing else is left.
"""
from .grid import manhattan
from .search import distances, reach, room
from .world import EDGE_PORTAL

REACH_NODES = 160          # the head's search reaches at most this many tiles
REVERSE_SLACK = 40         # the search back from the target labels at most this many more
SMALL_ROOM = 10            # a dragon of length <= 3 never enters a pocket smaller than this
TRAP = 10000
STEP_COST = 10             # per step of distance to the target
NO_ROUTE = 300             # a step from which the target cannot be reached
ALLY_SPACING = 20          # per missing step of distance (below 3) to a teammate's head
ENEMY_NEAR = 20            # per enemy head within Manhattan distance 3
PEARL_HERE = 15            # the step eats a pearl
POCKET_PEARLS = 2          # food (pearls, or spawns due next round) a pocket must hold to be farmed
POCKET_MAX_LEN = 8         # longer dragons never farm pockets: in a maze every nook looks
                           # like one, and a 25-long split its way through ten of them
FARM_UNIT_MARGIN = 2       # the way out of a farmed pocket is a split: the team must be at
                           # least this far below the unit cap when we go in
MOMENTUM = 3               # the step keeps our heading
BLIND_PORTAL = 50          # an idle step through an unlinked portal
BLIND_PENALTY = 200        # a step through an unlinked portal when there is something to do
UNSEEN_EXIT = 300          # a step through a linked portal onto a tile out of view (a
                           # teammate's head may sit there: vision stops at portals)
FEED_PEARL = 2             # a feeder still eats a pearl this close before walking on
FEED_SLACK = 6             # extra radius of the search back from a feeder's teammate


def room_needed(length: int) -> int:
    """How many tiles a step must lead to for it not to be a trap. Short dragons cannot
    split their way out of a dead end, so they keep a wide margin; longer ones need
    room for their body plus two, except that a pocket shorter than their body is not
    a trap for them (see choose_step)."""
    if length <= 3:
        return SMALL_ROOM
    return min(length + 2, 24)


class Choice:
    """d        the chosen direction, None when every step is fatal
    score    its score
    trapped  True when the chosen step is a trap (or there is none)
    room     the room the chosen step leads to (counted up to max(need, SMALL_ROOM))
    food     food (see pocket_food) in the pocket the chosen step leads into; 0 when
             the step does not lead into a pocket
    roomy    True when some step leads to at least SMALL_ROOM tiles, so a 2-long
             piece left here after a split can still get away
    target   the tile we are heading for, or None
    """
    __slots__ = ("d", "score", "trapped", "room", "food", "roomy", "target")

    def __init__(self):
        self.d = None
        self.score = -1 << 40
        self.trapped = True
        self.room = 0
        self.food = 0
        self.roomy = False
        self.target = None


def pocket_food(world, pocket, now: int) -> int:
    """Tiles of `pocket` that hold a pearl, or will have one by next round (a spawn
    tile whose countdown runs out; the fountain tiles of Autarky, Trauma and Prisoners
    Dilemma spawn every round they are empty)."""
    has = world.has_pearl
    return sum(1 for t in pocket if has(t, now + 1))


def farmable(length: int, food: int, units: int, limit: int) -> bool:
    """Whether a dragon may walk into a pocket too small for it to turn in (analysis
    of B: its dragons farm the dead ends that hold the fountain tiles, and walk out by
    a "keep 2" split at the end). It needs food >= POCKET_PEARLS (the 2-long stub left
    at the dead end dies and costs 1 net), enough length after eating to split
    (length + food >= 4), a free unit slot for that split, and length <= POCKET_MAX_LEN.
    """
    return (food >= POCKET_PEARLS and length + food >= 4 and length <= POCKET_MAX_LEN
            and units <= limit - FARM_UNIT_MARGIN)


def ally_claims(view, world, allies) -> dict:
    """pearl tile -> (distance, id) of the teammate that will take it: each teammate head
    in view claims the visible pearl nearest to it (Manhattan; ties by tile index), and
    a pearl claimed by several keeps the closest (then the lowest id). A teammate with
    no visible pearl claims nothing."""
    w, h = view.w, view.h
    pearls = [t for t in view.window if world.pearl[t]]
    out = {}
    if not pearls:
        return out
    for ally in allies:
        best, best_d = -1, 1 << 30
        for t in pearls:
            d = manhattan(ally.head, t, w, h)
            if d < best_d or (d == best_d and t < best):
                best, best_d = t, d
        prev = out.get(best)
        if prev is None or (best_d, ally.id) < prev:
            out[best] = (best_d, ally.id)
    return out


def claimed(tile: int, my_dist: int, claims: dict, my_id: int) -> bool:
    """True when a teammate heading for `tile` (see ally_claims) is closer to it than we
    are (its Manhattan distance against our path length), or as close with a lower id."""
    c = claims.get(tile)
    return c is not None and (c[0] < my_dist or (c[0] == my_dist and c[1] < my_id))


def pick_target(view, world, found, allies, goal: int):
    """(tile, is_pearl) we should head for, or (None, False).

    1. the nearest reachable pearl (present, or spawning before we arrive) that no
       closer teammate is heading for (ally_claims);
    2. else an unlinked portal's near tile (rule 6: explore through portals when idle);
    3. else, with a roaming goal (>= 0), the reached tile closest to it (plain
       Manhattan without wrap-around, since many maps have a kelp border; ties by path
       length), so we walk towards it through what we know. Never-seen tiles count as
       reached, so the frontier pulls us outwards. When that tile is our own head the
       goal cannot be approached from here: roam.give_up redraws it.
    """
    now = view.round
    w, h = view.w, view.h
    dist = found.dist
    claims = ally_claims(view, world, allies) if allies else {}
    for tile in found.order:
        t = dist[tile]
        if world.has_pearl(tile, now + t - 1) and not claimed(tile, t, claims, view.my_id):
            return tile, True
    if found.portals:
        return min(found.portals, key=lambda p: dist[p[0]])[0], False
    if goal < 0:
        return None, False
    gx, gy = goal % w, goal // w
    head = view.head
    best, best_score = head, 4 * (abs(head % w - gx) + abs(head // w - gy))
    for tile in found.order:
        score = 4 * (abs(tile % w - gx) + abs(tile // w - gy)) + dist[tile]
        if score < best_score:
            best, best_score = tile, score
    return best, False


def choose_step(view, world, threats, goal: int = -1, feed: int = -1) -> Choice:
    """Scores every non-fatal first step and returns the best (see the module doc).

    feed: the head tile of a longer teammate we are walking to (merge.feed_target), or
    -1. It replaces the pearl target unless a pearl is within FEED_PEARL steps, and
    that teammate's head does not push us away (no spacing penalty for it).

    Edge cases: no non-fatal step gives Choice.d None; a step through an unlinked
    portal has an unknown landing tile, so it is taken on trust (never a trap), is
    preferred only when idle and next to it, and is avoided otherwise.
    """
    head, length = view.head, view.length
    w, h = view.w, view.h
    blocked = view.blocked
    nbr = world.nbr
    allies = view.heads(True)
    found = reach(world, blocked, head, REACH_NODES)
    target, is_pearl = pick_target(view, world, found, allies, goal)
    if feed >= 0 and not (is_pearl and found.dist[target] <= FEED_PEARL):
        target, is_pearl = feed, False
    to_target = None
    if target is not None and target != head:
        steps = [nbr[head * 4 + d] for d in range(4)]
        radius = found.dist[target] + 2 if target in found.dist else manhattan(head, target, w, h) + FEED_SLACK
        to_target = distances(world, blocked, target, radius,
                              wanted={t for t in steps if t >= 0 and blocked.get(t, 0) < 1},
                              max_nodes=len(found.dist) + REVERSE_SLACK)
    need = room_needed(length)
    probe = max(need, SMALL_ROOM)
    penalty = threats.penalty
    enemy_heads = threats.enemy_heads
    now = view.round
    choice = Choice()
    choice.target = target
    back = (view.facing + 2) & 3       # always our own neck, even through a portal
    for d in range(4):
        nxt = nbr[head * 4 + d]
        if d == back:
            continue
        if nxt == -2:
            score = BLIND_PORTAL if (target == head and not is_pearl) else -BLIND_PENALTY
            trapped = False
            food = 0
            space = probe
            choice.roomy = True
        elif nxt < 0 or blocked.get(nxt, 0) >= 1:
            continue
        else:
            pocket = []
            space = room(world, blocked, nxt, probe, pocket)
            unseen_exit = world.edge[head * 4 + d] == EDGE_PORTAL and nxt not in view.window
            if space >= SMALL_ROOM:
                choice.roomy = True
            # a pocket holding 2+ food is worth it: at its end we split off all but 2 and
            # the rest walks out from the tail (B's "keep 2" splits, analysis 4.1); the 2
            # left behind cost 1 net, and the pearl they drop feeds the next visitor
            food = pocket_food(world, pocket, now) if space < need else 0
            trapped = space < need and not farmable(length, food, view.units, view.limit)
            score = -(TRAP - 10 * space) if trapped else 0
            score -= penalty.get(nxt, 0)
            for e in enemy_heads:
                if manhattan(e, nxt, w, h) <= 3:
                    score -= ENEMY_NEAR
            for ally in allies:
                if ally.head == feed:
                    continue
                md = manhattan(ally.head, nxt, w, h)
                if md < 3:
                    score -= ALLY_SPACING * (3 - md)
            if to_target is not None:
                k = to_target.get(nxt)
                score -= NO_ROUTE if k is None else STEP_COST * k
            if world.has_pearl(nxt, now):
                score += PEARL_HERE
            if unseen_exit:
                score -= UNSEEN_EXIT
        if d == view.facing:
            score += MOMENTUM
        if score > choice.score:
            choice.d, choice.score, choice.trapped, choice.room = d, score, trapped, space
            choice.food = food
    return choice

