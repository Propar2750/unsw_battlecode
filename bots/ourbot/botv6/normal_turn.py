"""A normal dragon's turn: attack, defend the queen, pearl or split, explore, fallback.

Every process that isn't the queen imports this (main.py). Everything runs
with policy.NORMAL. Spec docs/specs/2026-10-02-splitting.md §5; the order is
the user's (2026-10-02).

Order (the first step that sends an action wins):
  D. distress (docs/specs/2026-10-02-distress.md §2): the queen, trapped by
     us, named our id this round (intel.board.doomed) -> send nothing, so we
     die and free her a tile;
  E. endgame (merge.merging): a longer ally's head within vision range ->
     send nothing, so it eats our pearls (merge.suicide_now); the queen
     always counts as longest (her QUEEN_POS word counts as the max length);
  0. a process's first turn, round 0 included (the dragons the game starts
     with, and split children): a cheap first turn (first_turn), since its
     imports already cost ~50M of the judge's 100M; full planning on top ran
     out of CPU in round 0 (cpucheck, 2026-10-02);
  1. attack (attacking.md): kill the enemy queen if a sprint reaches her head
     (any length); else a trade into an enemy head definitely longer than us
     (attacking.find_attack); else, with her head in view, chase it
     (attacking.chase_path, sent as a free-step sprint with our normal checks,
     ignoring her as a threat); her body is never used;
  2. defend the queen: defendqueen.defend (a trade into an enemy head that
     sees the queen and can or might reach her; her position from sonar);
  2b. endgame: walk towards the longer ally heard lately, the queen first (merge.walk);
  3. pearl or split: splitting.decide (rule E inside it decides between
     eating and splitting); with no split, routes.plan (room routes only,
     no pockets), else find_nearest_pearl, else find_remembered_pearl, sent
     with movement.sprint (free steps, paced);
  4. explore: explorer.explore_dir, sent with movement.sprint(room_check=True);
  5. fallback (botv4's): fallback.fallback_dir; its SPLIT answer (every step
     worth taking is in reach of an enemy head) splits off all but 2 if
     legal, else takes fallback_dir(avoid_heads=False); no legal step at all:
     movement.trapped (split off all but 2 if legal, else a trade into an
     adjacent enemy head, else nothing; never into a friendly, and never
     onto the ring next to our queen's head: it rather dies).

Every step above treats the ring next to our queen's head this round
(m.reserved, filled by intel.board.update) as a wall: can_move, the path
and room searches and sprints all refuse it (spec
docs/specs/2026-10-02-queen-survival.md §3; user: "basically never go
adjacent to queens head"). A dragon already next to her may move away.

Lazy imports (spec docs/specs/2026-10-02-first-turn-cpu.md §4): attacking,
defendqueen, explorer, fallback, pearls, routes and splitting are imported by
_load_rest on the process's second turn, since steps D, E and 0 never use
them; a fresh process's first turn doesn't pay for them.
"""
import actions
import config
import hyperparameters
import intel
import merge
import movement
import policy
import safety

POL = policy.NORMAL
_first = True      # this process hasn't played a turn yet
_rest = False      # _load_rest has run


def _load_rest() -> None:
    """Import the modules only full planning uses, as this module's globals. Once:
    later calls return at once. execute_turn calls it on every turn but the first."""
    global _rest, attacking, defendqueen, explorer, fallback, pearls, routes, splitting
    if _rest:
        return
    _rest = True
    import attacking
    import defendqueen
    import explorer
    import fallback
    import pearls
    import routes
    import splitting


def execute_turn(ct, m, body, now: int) -> str:
    """Play a normal dragon's turn. Returns what it did, for logs and tests:
    "first", "attack", "defendqueen", "split", "route", "pearl", "explore",
    "fallback", "trapped", "none", "merge-suicide" or "distress-die".

    Edge cases: the first-turn flag is used up first, even by a turn that
    ends in distress or merge-suicide; every later turn loads the planning
    modules (_load_rest) before anything else, so a second turn that dies
    by distress has loaded them too.
    """
    global _first
    fresh = _first                                 # every new process, round 0 included: imports cost ~50M
    _first = False
    if not fresh:
        _load_rest()
    if intel.board.doomed:
        if config.DEBUG:
            ct.output_log("DISTRESS die", now, ct.get_id())
        return "distress-die"                      # no action: we die and the queen gets room
    if merge.merging(now) and merge.suicide_now(ct, m, now):
        return "merge-suicide"                     # no action: we die and a longer ally (the queen first) eats us
    pos = ct.get_position()
    head = m.idx(pos.x, pos.y)
    tiles = body.tiles
    heading = movement.DIR_INT[ct.get_dir()]
    if fresh:
        return first_turn(ct, m, tiles, head, now, heading)
    dirs = attacking.kill_queen(m, tiles, head, now)
    if dirs:
        if config.DEBUG:
            ct.output_log("ATTACK queen", now, dirs)
        attacking.attack(ct, dirs)
        return "attack-queen"
    dirs = attacking.find_attack(m, tiles, head, now, ct.get_length())
    if dirs:
        if config.DEBUG:
            ct.output_log("ATTACK", now, dirs)
        attacking.attack(ct, dirs)
        return "attack"
    q = attacking.enemy_queen_head(m, now)
    if q >= 0 and tiles:
        path = attacking.chase_path(m, head, now, q)
        if path and movement.sprint_steps(m, tiles, head, path, now, room_check=True, pol=POL,
                                          ignore_heads={q}):
            if config.DEBUG:
                ct.output_log("CHASE queen", now, q, len(path))
            movement.sprint(ct, m, tiles, head, path, now, room_check=True, pol=POL, ignore_heads={q})
            return "chase"
    if defendqueen.defend(ct, m, body, now):
        return "defendqueen"
    if merge.merging(now) and head >= 0 and merge.walk(ct, m, tiles, head, now):
        return "merge-walk"
    k = splitting.decide(ct, m, body, now, pol=POL)
    if k:
        actions.split(ct, k)
        return "split"
    if head >= 0 and tiles:
        if hyperparameters.ROUTES:
            r = routes.plan(m, head, now, tiles, False, False, pol=POL)
            if r is not None and movement.sprint(ct, m, tiles, head, r.path, now,
                                                 targets=set(r.targets), pol=POL):
                return "route"
        t = (pearls.find_nearest_pearl(m, head, now, tiles, pol=POL)
             or pearls.find_remembered_pearl(m, head, now, tiles, pol=POL))
        if t and movement.sprint(ct, m, tiles, head, t[2], now, targets={t[0]}, pol=POL):
            return "pearl"
        if hyperparameters.EXPLORE:
            p = explorer.explore_dir(m, tiles, head, now, heading, pol=POL)
            if p and movement.sprint(ct, m, tiles, head, p, now, room_check=True, pol=POL):
                return "explore"
    return _fallback(ct, m, tiles, head, now, heading)


def first_turn(ct, m, tiles, head: int, now: int, heading: int) -> str:
    """A split child's first turn: cheap, but it takes a pearl next to it if it safely can.

    Of the legal steps (heading, right, left, back; movement.can_move) that
    safety.enemy_check doesn't flag, one onto a pearl (m.pearl) if any, so a
    child split off for a pearl next to our old tail eats it; else the first.
    Every legal step flagged: split off all but 2 if legal, else
    movement.first_safe. No legal step: movement.trapped (split, else
    trade, else nothing; never onto her ring). A child born next to the queen's
    head (her split) avoids her ring from this first turn: can_move refuses
    ring tiles.
    """
    if head < 0:
        return "none"
    base = head * 4
    order = (heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3)
    legal = [d for d in order if movement.can_move(m, head, d, now, pol=POL)]
    clear = [d for d in legal if not safety.enemy_check(m, m.nbr[base + d], now, tiles, pol=POL)]
    if clear:
        pearl = m.pearl
        d = next((d for d in clear if m.nbr[base + d] >= 0 and pearl[m.nbr[base + d]]), clear[0])
        movement.step(ct, m, head, d, now, pol=POL)
        return "first"
    if legal:
        child = ct.get_length() - 2
        if ct.can_split(child):
            if config.DEBUG:
                ct.output_log("FIRST split", now, child)
            actions.split(ct, child)
            return "split"
        movement.step(ct, m, head, movement.first_safe(m, head, heading, now, pol=POL), now, pol=POL)
        return "first"
    return _trapped(ct, m, head, now)


def _fallback(ct, m, tiles, head: int, now: int, heading: int) -> str:
    """Step 5 of the module docstring."""
    d = fallback.fallback_dir(m, tiles, head, now, heading, pol=POL)
    if d == fallback.SPLIT:
        child = ct.get_length() - 2
        if ct.can_split(child):
            if config.DEBUG:
                ct.output_log("HEAD split", now, child)
            actions.split(ct, child)
            return "split"
        d = fallback.fallback_dir(m, tiles, head, now, heading, avoid_heads=False, pol=POL)
    if d >= 0:
        movement.step(ct, m, head, d, now, pol=POL)
        return "fallback"
    return _trapped(ct, m, head, now)


def _trapped(ct, m, head: int, now: int) -> str:
    """No legal step: movement.trapped (split off all but 2, else a trade into an
    adjacent enemy head, else nothing; never onto the queen's ring).
    Returns "split", "trapped" or "none"."""
    what = movement.trapped(ct, m, head, now, pol=POL)
    if config.DEBUG:
        ct.output_log("TRAPPED", now, what, ct.get_length())
    return what
