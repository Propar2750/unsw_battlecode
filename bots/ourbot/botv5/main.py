import actions
import attacking
import communication
import config
import enemy_length
import explorer
import fallback
import helper as unswbc
import hyperparameters
import movement
import pathfinding
import pearls
import routes
import safety
from mapping import Map
from selfbody import SelfBody

ct: unswbc.Controller
game: unswbc.Game
m: Map
body: SelfBody
enemies: enemy_length.EnemyLengths   # the shared enemy_length.enemies (safety reads it too)
first_turn = True   # this process hasn't played yet; after round 0 that means a split child
pocket_left = 0       # pocket tag (spec 2026-09-30 §5): turns left on a pocket route, the split turn included
pocket_start_len = 0  # our length when we walked into the pocket (for the POCKET split log)


def execute_turn() -> None:
    """Step towards the nearest pearl we can survive eating; otherwise somewhere we can keep moving.

    Idle split first: before SPLIT_BEFORE_ROUND, a dragon at least
    SPLIT_MIN_LENGTH long splits its tail half off (if legal) before any pearl
    search, pearl or not; it goes for the pearl from the next turn.
    With no pearl in PEARL_RADIUS, a pearl we saw earlier further out is the
    target (pearls.find_remembered_pearl).
    With no pearl target the explorer heads for unseen
    territory if EXPLORE is on, and fallback_dir picks a step when it can't.
    If fallback_dir answers SPLIT (every step worth taking is in reach of an enemy
    head: safety.enemy_check, an enemy head that sees us as longer than itself
    and can sprint there), split off all but 2 segments; if that isn't legal,
    take fallback's plain answer (avoid_heads=False).

    A split child's first turn (first turn of the process, round > 0) has already
    paid for the imports, so it skips the searches and takes the first legal step
    not in reach of an enemy head (fallback.first_turn_dir); if every legal step
    is, it splits off all but 2 segments, or if it can't, takes any legal step.
    Trapped (no safe step, or head unknown): split off all but 2 segments so the
    tail lives on as a new dragon; if the split isn't legal, movement.last_resort:
    into an adjacent enemy head, else send no action (never into a teammate's head).

    Attack: if an enemy in view is definitely longer than us (its known minimum
    length) and a sprint can reach its head this turn, sprint into it (a trade:
    both die). Otherwise the rest below runs as before.

    Pearl target: routes.plan (spec docs/specs/2026-09-30-multi-pearl-route-design.md)
    picks an order of up to ROUTE_MAX_PEARLS pearls and we take its first step.
    With no route, find_nearest_pearl then find_remembered_pearl, as before.
    A pocket route (its end is a trap, >= POCKET_MIN_PEARLS pearls, the tail
    half can walk out: safety.escape_check) sets pocket_left to its steps + 1.
    Every turn starts by counting it down; while it was set and we are trapped
    (safe_check of where we stand now is not ROOM), the merge walk and the idle
    split wait, we re-plan with 1 pearl enough, and once no route is left we
    split off all but 2 segments (the planned split). Tagged but not trapped
    (still on the way in, or the pocket's pearls went) clears the tag and the
    turn runs as usual. If that split
    isn't legal, the turn goes on as below with no route. A room route clears
    the tag.

    Endgame merge (last MERGE_ROUNDS rounds): if a longer ally's sonar says its
    head is within vision range of ours, send no action, so we die and it eats us.
    If a longer ally was heard lately (communication.merge_target, within
    MERGE_TARGET_MAX_AGE rounds) and we didn't suicide, walk towards its head
    (merge_walk_dir) before the idle split and pearl search; if there's no such
    step, the rest runs as usual.
    """
    global first_turn, pocket_left
    now = game.get_round_num()
    pos = ct.get_position()
    if merging(now):
        msgs = communication.read(ct)
        communication.merge_target.hear(msgs, now, ct.get_length())
        if communication.should_suicide(msgs, pos.x, pos.y, ct.get_length(), *game.get_map_size()):
            # No action this turn: the engine kills us, and the longer ally in view eats our pearls.
            if config.DEBUG:
                ct.output_log("MERGE suicide", now, ct.get_length())
            return
    head = m.idx(pos.x, pos.y)
    heading = movement.DIR_INT[ct.get_dir()]
    fresh = first_turn and now != 0
    first_turn = False
    in_pocket = pocket_left > 0
    if in_pocket:
        pocket_left -= 1
    # An enemy in view definitely longer than us that we can sprint into: trade heads.
    dirs = attacking.find_attack(m, body.tiles, head, now, ct.get_length())
    if dirs:
        if config.DEBUG:
            ct.output_log("ATTACK", now, dirs)
        attacking.attack(ct, dirs)
        return
    if fresh:
        d = fallback.first_turn_dir(m, body.tiles, head, now, heading)
        if d == fallback.SPLIT:
            child_size = ct.get_length() - 2
            if ct.can_split(child_size):
                if config.DEBUG:
                    ct.output_log("FIRST split", now, child_size)
                actions.split(ct, child_size)
                return
            d = movement.first_safe(m, head, heading, now)
    else:
        length = ct.get_length()
        d = -1
        if in_pocket and safety.safe_check(m, body.tiles, [], now, eat=False) == safety.ROOM:
            # Tagged but not trapped (still on the way in, or the pocket's pearls went): plan as usual.
            in_pocket = False
            pocket_left = 0
        if in_pocket:
            # In a pocket: keep eating while the tail half can still walk out; then split it off.
            route = plan_route(now, head, length, True)
            if route:
                d = route.first_dir
            elif pocket_split(now, length):
                return
        else:
            # Endgame: walk towards a longer ally we heard, so we die where it can eat us.
            if merging(now):
                t = communication.merge_target.get(now, length)
                if t:
                    d = merge_walk_dir(m, body.tiles, head, now, t[0], t[1])
                    if d >= 0:
                        if config.DEBUG:
                            ct.output_log("MERGE walk", now, t[0], t[1], d)
                        movement.step(ct, m, head, d, now)
                        return
                    d = -1
            # Early on, a long enough dragon splits first; the pearl search waits until next turn.
            if (hyperparameters.IDLE_SPLIT and now < hyperparameters.SPLIT_BEFORE_ROUND
                    and length >= hyperparameters.SPLIT_MIN_LENGTH and ct.can_split(length // 2)):
                if config.DEBUG:
                    ct.output_log("IDLE split", now, length // 2)
                actions.split(ct, length // 2)
                return
            route = plan_route(now, head, length, False)
            if route:
                d = route.first_dir
        if d < 0:
            target = (pearls.find_nearest_pearl(m, head, now, body.tiles)
                      or pearls.find_remembered_pearl(m, head, now, body.tiles))
            if target:
                d = target[2]
            else:
                if hyperparameters.EXPLORE:
                    d = explorer.explore_dir(m, body.tiles, head, now, heading)
                if d < 0:
                    # No pearl worth taking, so no planner bug to report: quietly pick a way to keep moving.
                    d = fallback.fallback_dir(m, body.tiles, head, now, heading)
                    if d == fallback.SPLIT:
                        child_size = ct.get_length() - 2
                        if ct.can_split(child_size):
                            if config.DEBUG:
                                ct.output_log("HEAD split", now, child_size)
                            actions.split(ct, child_size)
                            return
                        d = fallback.fallback_dir(m, body.tiles, head, now, heading, avoid_heads=False)
    if d < 0:
        child_size = ct.get_length() - 2
        if ct.can_split(child_size):
            if config.DEBUG:
                ct.output_log("TRAPPED split", now, child_size)
            actions.split(ct, child_size)
            return
        # Doomed: into an adjacent enemy head (a trade), else no action (die alone), never a teammate's head.
        d = movement.last_resort(m, head, now)
        if config.DEBUG:
            ct.output_log("TRAPPED last resort", now, d)
        if d >= 0:
            actions.move(ct, movement.DIRS[d])
        return
    movement.step(ct, m, head, d, now)


def plan_route(now: int, head: int, length: int, in_pocket: bool):
    """This turn's routes.plan (None if ROUTES is off or nothing passes); sets the pocket tag and logs.

    A pocket route sets pocket_left to its steps + 1 (and, on the way in,
    remembers our length for the log); a room route clears it.
    """
    global pocket_left, pocket_start_len
    if not hyperparameters.ROUTES:
        return None
    r = routes.plan(m, head, now, body.tiles, in_pocket,
                    ct.get_unit_count() < game.get_unit_limit())
    if config.DEBUG and routes.escape_fails and not in_pocket:
        taken = "none" if r is None else ("pocket" if r.kind == routes.POCKET else "room")
        ct.output_log("ESCAPE fail plan", now, routes.escape_fails, f"taken={taken}")
    if r is None:
        return None
    if r.kind == routes.POCKET:
        if not in_pocket:
            pocket_start_len = length
        pocket_left = r.steps + 1
    else:
        pocket_left = 0
    if config.DEBUG and (r.pearls >= 2 or r.kind == routes.POCKET):
        ct.output_log("ROUTE", now, "pocket" if r.kind == routes.POCKET else "room",
                      r.pearls, r.steps, f"{r.score:.3f}", routes.checks)
    return r


def pocket_split(now: int, length: int) -> bool:
    """The planned split (spec §5): split off all but 2 segments. Clears the tag.

    Returns False (and logs POCKET split blocked) if the split isn't legal.
    Logs ESCAPE fail pocket first if pearls were in reach but every route
    to them failed the escape check (so we split early).
    """
    global pocket_left
    pocket_left = 0
    child = length - 2
    if config.DEBUG and routes.escape_fails:
        ct.output_log("ESCAPE fail pocket", now, routes.escape_fails)
    if ct.can_split(child):
        if config.DEBUG:
            ct.output_log("POCKET split", now, f"eaten={length - pocket_start_len}", child)
        actions.split(ct, child)
        return True
    if config.DEBUG:
        ct.output_log("POCKET split blocked", now, child)
    return False


def merge_walk_dir(m, body_tiles, head: int, now: int, tx: int, ty: int) -> int:
    """First direction of a capped A* walk from head towards an ally's head at (tx, ty), or -1.

    Out of vision range (wrapped Chebyshev distance > VISION_RADIUS), the goal
    is the nearest tile within VISION_RADIUS of (tx, ty): there we hear its
    sonar and suicide. Already in range (so we didn't hear it this turn), the
    goal is the nearest tile within 1 of (tx, ty), the last tile we heard.

    The search is pathfinding.astar_toward, capped at MERGE_WALK_MAX_NODES
    nodes: if the cap is hit it answers the step that got closest to the
    target, and we re-plan every turn. The first step is not flagged by
    safety.enemy_check (avoid_first), and safe_check after it must not be
    NO_WAY_BACK, like pearls.find_remembered_pearl.

    Edge cases:
      - head < 0 or no body_tiles: -1;
      - already within 1 of (tx, ty): -1 (nothing left to walk to);
      - boxed in (astar_toward -1), or the first step fails safe_check: -1.
    """
    if head < 0 or not body_tiles:
        return -1
    w, h = m.w, m.h

    def cheb(idx):
        dx = abs(idx % w - tx)
        dy = abs(idx // w - ty)
        return max(min(dx, w - dx), min(dy, h - dy))

    near = cheb(head)
    r = unswbc.Constants.VISION_RADIUS
    if near <= 1:
        return -1
    reach = r if near > r else 1
    hb = head * 4
    avoid = {n for n in m.nbr[hb:hb + 4] if safety.enemy_check(m, n, now, body_tiles)}
    d = pathfinding.astar_toward(m, head, m.idx(tx, ty), now, lambda idx: cheb(idx) <= reach,
                                 hyperparameters.MERGE_WALK_MAX_NODES, avoid)
    if d < 0:
        return -1
    step = m.nbr[hb + d]
    if safety.safe_check(m, body_tiles, [step], now, eat=bool(m.pearl[step])) == safety.NO_WAY_BACK:
        return -1
    return d


def merging(now: int) -> bool:
    """In the last MERGE_ROUNDS rounds: broadcast our head and length, and die next to a longer ally."""
    return now >= unswbc.Constants.MAX_ROUNDS - hyperparameters.MERGE_ROUNDS


def send_status(now: int) -> None:
    """While merging, sonar our head and length after this turn's action (sonars are cast after it).
    Call after body.predict. Sends nothing if the head after the move is unknown."""
    if not merging(now):
        return
    tiles = body.predicted
    if not tiles or tiles[-1] < 0:
        return
    x, y = m.xy(tiles[-1])
    communication.send_all(ct, x, y, len(tiles))


def main() -> None:
    global ct, game, m, body, enemies
    ct, game = unswbc.init()
    m = Map(*game.get_map_size())
    body = SelfBody()
    enemies = enemy_length.enemies

    while unswbc.update(ct, game):
        m.update(ct, game.get_round_num())   # vision -> map (pearls, edges, other dragons)
        body.update(ct, m)                   # last turn's prediction, checked -> self layer
        enemies.update(ct, m)                # enemy segments in view -> length estimates
        if config.DEBUG and enemies.table:
            ct.output_log("ENEMY LEN", game.get_round_num(),
                          " ".join(f"{i}:{'=' if s else '>='}{n}@{r}"
                                   for i, (r, s, n) in enemies.table.items()))
        execute_turn()                       # planner: reads m + body, sends via actions
        body.predict(ct, m)                  # must run before end_turn: needs this turn's pearls
        send_status(game.get_round_num())    # endgame merge: after predict (needs the post-move head)
        unswbc.end_turn()


if __name__ == "__main__":
    main()
