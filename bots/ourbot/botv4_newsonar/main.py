import budget
if __name__ == "__main__":
    budget.begin()

# Persistent bot state is acyclic (flat arrays, maps and queues). Reference counts
# reclaim turn-local objects; cyclic GC scans caused measured 15M+ point spikes.
import gc
gc.disable()

import actions
import attacking
import pathfinding
from sonar import Sonar, NORMAL
import config
import enemy_length
import explorer
import fallback
import helper as unswbc
import hyperparameters
import movement
import pearls
from mapping import Map
from selfbody import SelfBody

ct: unswbc.Controller
game: unswbc.Game
m: Map
body: SelfBody
enemies: enemy_length.EnemyLengths   # the shared enemy_length.enemies (safety reads it too)
sonar = None
first_turn = True   # this process hasn't played yet; after round 0 that means a split child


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

    Sonar missions and merge decisions are revalidated before normal planning.
    """
    global first_turn
    now = game.get_round_num()
    pos = ct.get_position()
    head = m.idx(pos.x, pos.y)
    heading = movement.DIR_INT[ct.get_dir()]
    fresh = (first_turn and (now != 0 or sonar is not None)) or budget.exhausted()
    first_turn = False
    if sonar is not None:
        decision = None if budget.exhausted() else (sonar.plan_merge(ct, m, body, now) or sonar.plan_role(ct, m, body, now))
        if decision:
            if decision.action == 'MERGE_SACRIFICE':
                if config.DEBUG:
                    ct.output_log('MERGE_SACRIFICE', now)
                return
            if decision.action == 'split':
                size, role, goal = decision.value
                if ct.can_split(size):
                    if split_child(size, now, role, goal):
                        return
            elif decision.action == 'attack':
                attacking.attack(ct, decision.value)
                return
            elif decision.action == 'move':
                movement.step(ct, m, head, decision.value, now)
                return
    # An enemy in view definitely longer than us that we can sprint into: trade heads.
    dirs = (None if sonar is not None and (fresh or sonar.protects_information(now)) else
            attacking.find_attack(m, body.tiles, head, now, ct.get_length()))
    if dirs:
        if config.DEBUG:
            ct.output_log("ATTACK", now, dirs)
        attacking.attack(ct, dirs)
        return
    if fresh:
        d = fallback.first_turn_dir(m, head, now, heading)
        if d == fallback.SPLIT:
            child_size = ct.get_length() - 2
            if ct.can_split(child_size):
                if config.DEBUG:
                    ct.output_log("FIRST split", now, child_size)
                split_child(child_size, now)
                return
            d = movement.first_safe(m, head, heading, now)
    else:
        # Early on, a long enough dragon splits first; the pearl search waits until next turn.
        length = ct.get_length()
        if (hyperparameters.IDLE_SPLIT and now < hyperparameters.SPLIT_BEFORE_ROUND
                and length >= hyperparameters.SPLIT_MIN_LENGTH and ct.can_split(length // 2)):
            if config.DEBUG:
                ct.output_log("IDLE split", now, length // 2)
            split_child(length // 2, now)
            return
        target = (pearls.find_nearest_pearl(m, head, now, body.tiles)
                  or pearls.find_remembered_pearl(m, head, now, body.tiles))
        if target:
            d = target[2]
        else:
            d = -1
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
                        split_child(child_size, now)
                        return
                    d = fallback.fallback_dir(m, body.tiles, head, now, heading, avoid_heads=False)
    if d < 0:
        child_size = ct.get_length() - 2
        if ct.can_split(child_size):
            if config.DEBUG:
                ct.output_log("TRAPPED split", now, child_size)
            split_child(child_size, now)
            return
        # Doomed: into an adjacent enemy head (a trade), else no action (die alone), never a teammate's head.
        d = movement.last_resort(m, head, now)
        if config.DEBUG:
            ct.output_log("TRAPPED last resort", now, d)
        if d >= 0:
            actions.move(ct, movement.DIRS[d])
        return
    movement.step(ct, m, head, d, now)


def split_child(size, now, role=NORMAL, goal=None):
    required = role != NORMAL
    if sonar is not None:
        if role == NORMAL and goal is None:
            role, goal = sonar.child_mission(ct, m, body, size, now)
        prepared = sonar.pass_memory_to_child(m, body, size, role, goal, now)
        if required and not prepared:
            return False
    actions.split(ct, size)
    return True


def play_turn():
    """One receive and one post-prediction flush, including planner early returns."""
    now = game.get_round_num()
    m.update(ct, now)
    body.update(ct, m)
    sonar.receive(ct, m, body, now, first_turn)
    pathfinding.clear_cache()
    enemies.update(ct, m)
    execute_turn()
    body.predict(ct, m)
    sonar.share_static_map(m, now)
    sonar.flush(ct, m, body, now)


def main() -> None:
    global ct, game, m, body, enemies, sonar, first_turn
    ct, game = unswbc.init()
    m = Map(*game.get_map_size())
    body = SelfBody()
    enemies = enemy_length.enemies
    sonar = Sonar(ct.get_team(), m.w, m.h)
    first_turn = True
    while unswbc.update(ct, game):
        play_turn()
        unswbc.end_turn()
        budget.begin()


if __name__ == "__main__":
    main()
