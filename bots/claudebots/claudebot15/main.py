import budget   # first: a fresh process's clock starts at its imports (budget.py)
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
import pearls
import safety
from mapping import Map
from selfbody import SelfBody

ct: unswbc.Controller
game: unswbc.Game
m: Map
body: SelfBody
enemies: enemy_length.EnemyLengths   # the shared enemy_length.enemies (safety reads it too)
first_turn = True   # this process hasn't played yet: round 0, or a split child
probe = None        # (head tile, portal dirs) of last turn's portal warning: its echoes are this turn's probe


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
    head), split off all but 2 segments; if that isn't legal, take fallback's
    plain answer (avoid_heads=False).

    The first turn of a process (round 0, or a split child) has already paid
    ~60M points for the imports and a Map, so it skips the searches and takes the first legal step
    not in reach of an enemy head (fallback.first_turn_dir); if every legal step
    is, it splits off all but 2 segments, or if it can't, takes any legal step.
    Except at round 0: a starter at least SPLIT_MIN_LENGTH long does the idle
    split first (no search either).
    Trapped (no safe step, or head unknown): split off all but 2 segments so the
    tail lives on as a new dragon; if the split isn't legal, movement.last_resort:
    into an adjacent enemy head, else send no action (never into a teammate's head).

    Attack: if an enemy in view is definitely longer than us (its known minimum
    length) and a sprint can reach its head this turn, sprint into it (a trade:
    both die). Otherwise the rest below runs as before.

    Endgame merge (last MERGE_ROUNDS rounds): if a longer ally's sonar says its
    head is within vision range of ours, send no action, so we die and it eats us.
    """
    global first_turn
    now = game.get_round_num()
    pos = ct.get_position()
    if merging(now) and communication.should_suicide(
            communication.read(ct), pos.x, pos.y, ct.get_length(), *game.get_map_size()):
        # No action this turn: the engine kills us, and the longer ally in view eats our pearls.
        if config.DEBUG:
            ct.output_log("MERGE suicide", now, ct.get_length())
        return
    head = m.idx(pos.x, pos.y)
    heading = movement.DIR_INT[ct.get_dir()]
    # grower mode: a long dragon late enough keeps further from enemy heads (safety.enemy_check)
    safety.STRICT = (now >= hyperparameters.GROWER_FROM
                     and ct.get_length() >= hyperparameters.GROWER_MIN_LENGTH)
    fresh = first_turn
    first_turn = False
    # An enemy in view definitely longer than us that we can sprint into: trade heads.
    dirs = attacking.find_attack(m, body.tiles, head, now, ct.get_length())
    if dirs:
        if config.DEBUG:
            ct.output_log("ATTACK", now, dirs)
        attacking.attack(ct, dirs)
        return
    if fresh and now == 0 and ct.get_length() >= hyperparameters.SPLIT_MIN_LENGTH \
            and hyperparameters.IDLE_SPLIT and ct.can_split(ct.get_length() // 2):
        # Round 0: the idle split right away (no search, so no CPU cost), as botv4 did.
        # claudebot14 took a first-turn step here and split a round later (claudebot15 change 2).
        actions.split(ct, ct.get_length() // 2)
        return
    if fresh:
        d = fallback.first_turn_dir(m, head, now, heading)
        if d == fallback.SPLIT:
            child_size = ct.get_length() - 2
            if ct.can_split(child_size):
                if config.DEBUG:
                    ct.output_log("FIRST split", now, child_size)
                actions.split(ct, child_size)
                return
            d = movement.first_safe(m, head, heading, now)
    else:
        # Early on, a long enough dragon splits first; the pearl search waits until next turn.
        length = ct.get_length()
        if (hyperparameters.IDLE_SPLIT and now < hyperparameters.SPLIT_BEFORE_ROUND
                and length >= hyperparameters.SPLIT_MIN_LENGTH and ct.can_split(length // 2)):
            if config.DEBUG:
                ct.output_log("IDLE split", now, length // 2)
            actions.split(ct, length // 2)
            return
        target = pearls.find_nearest_pearl(m, head, now, body.tiles)
        src = "pearl"
        if not target and budget.ok():
            target = pearls.find_remembered_pearl(m, head, now, body.tiles)
            src = "remembered"
        if target:
            d = target[2]
        else:
            src = "explore"
            d = -1
            if hyperparameters.EXPLORE and budget.ok():
                d = explorer.explore_dir(m, body.tiles, head, now, heading)
            if d < 0:
                src = "fallback"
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
    if config.DEBUG:
        ct.output_log("SRC", now, "fresh" if fresh else src, d)
    movement.step(ct, m, head, d, now)


def merging(now: int) -> bool:
    """In the last MERGE_ROUNDS rounds: broadcast our head and length, and die next to a longer ally."""
    return now >= unswbc.Constants.MAX_ROUNDS - hyperparameters.MERGE_ROUNDS


def send_status(now: int) -> None:
    """Sonar our head and length after this turn's action (sonars are cast after it).

    While merging: all four directions. Otherwise the portal warning: only
    through the portal edges of the head tile (communication.portal_dirs), so
    an ally about to cross onto our head knows we are there.
    Call after body.predict. Sends nothing if the head after the move is unknown."""
    tiles = body.predicted
    if not tiles or tiles[-1] < 0:
        return
    head = tiles[-1]
    x, y = m.xy(head)
    if merging(now):
        communication.send_all(ct, x, y, len(tiles))
        return
    act = body.last_action
    facing = (movement.DIR_INT[act[1][-1]] if act is not None and act[0] == "move"
              else movement.DIR_INT[ct.get_dir()])
    dirs = communication.portal_dirs(m, head, facing)
    if dirs:
        communication.send_dirs(ct, dirs, x, y, len(tiles))
        global probe
        probe = (head, dirs)


def read_probe() -> None:
    """Last turn's portal warning doubles as a probe: its echoes -> m.portal_hit.

    A sonar passes through a portal and stops at the first dragon part or kelp; the
    echo counts arrive at the start of our next turn, before we step through
    (arriving on a portal tile and crossing are always two turns). If any warning
    ray stopped on a dragon, every portal edge it went through is marked: the far
    tile may hold a body. Blind portal steps killed ~12 of our dragons a game (10
    into a body, 46 segments; 5% of a long dragon's blind steps), since vision
    never shows the far side (claudebot15).

    The echoes don't say how far the ray went, so a hit may be further down the
    line; the planners only prefer other steps (pearls: first step avoided;
    explorer: skipped; fallback_dir: last choice). Kelp or nothing: no mark.
    Only while the head is still on the tile the probe left from (it always is,
    unless something reset our body). Call after body.update, before planning."""
    global probe
    m.portal_hit = set()
    p, probe = probe, None
    pos = ct.get_position()
    if p is None or m.idx(pos.x, pos.y) != p[0]:
        return
    e = ct.get_sonar_echoes()
    if e.ally + e.ally_head + e.enemy + e.enemy_head:
        m.portal_hit = {p[0] * 4 + d for d in p[1]}


def read_inbox() -> None:
    """This turn's ally messages -> m.ally_heads (heads we may not see, e.g. across a portal).

    Call after m.update, before planning."""
    m.ally_heads = communication.heads(communication.read(ct), m.w)


def main() -> None:
    global ct, game, m, body, enemies
    ct, game = unswbc.init()
    m = Map(*game.get_map_size())
    body = SelfBody()
    enemies = enemy_length.enemies

    started = False
    while unswbc.update(ct, game):
        if started:                          # a fresh process's first turn counts from its imports
            budget.start()
        started = True
        m.update(ct, game.get_round_num())   # vision -> map (pearls, edges, other dragons)
        body.update(ct, m)                   # last turn's prediction, checked -> self layer
        enemies.update(ct, m)                # enemy segments in view -> length estimates
        read_inbox()                         # ally heads from sonar (portal warnings, merge status)
        read_probe()                         # our own portal warnings' echoes -> m.portal_hit
        if config.DEBUG and enemies.table:
            ct.output_log("ENEMY LEN", game.get_round_num(),
                          " ".join(f"{i}:{'=' if s else '>='}{n}@{r}"
                                   for i, (r, s, n) in enemies.table.items()))
        execute_turn()                       # planner: reads m + body, sends via actions
        body.predict(ct, m)                  # must run before end_turn: needs this turn's pearls
        send_status(game.get_round_num())    # portal warning / merge: after predict (needs the post-move head)
        unswbc.end_turn()


if __name__ == "__main__":
    main()
