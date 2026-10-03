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
  P. portal peer (docs/specs/2026-10-03-portal-probe.md §2.3, §5.3): a level-2
     probe was heard (portalprobe.probe.peers; a peer's head is on the exit of
     a portal next to us): a crossing peer (stuck, or short with its intent
     bit) and no legal step or we are shorter -> send nothing; else step
     aside with a real move, never a split (_portal_yield);
  0. a process's first turn, round 0 included (the dragons the game starts
     with, and split children): a cheap first turn (first_turn), since its
     imports already cost ~50M of the judge's 100M; full planning on top ran
     out of CPU in round 0 (cpucheck, 2026-10-02);
  1. attack (attacking.md): kill the enemy queen if a sprint reaches her head
     (any length); else a trade into an enemy head definitely longer than us
     (attacking.find_attack); else, with her head in view, chase it
     (attacking.chase_path, sent as a free-step sprint with our normal checks,
     ignoring her as a threat and ignoring the friendly check); her body is
     never used;
  2. defend the queen: defendqueen.defend (a trade into an enemy head that
     sees the queen and can or might reach her; her position from sonar);
  2c. in a pocket (tagged: pocket_left was > 0 at the start of the turn;
     spec docs/specs/2026-10-02-pocket-routes.md §2.3): routes.plan with
     in_pocket=True (1 pearl is enough for a pocket route) -> sent as a
     route. No route sent: safe_check of where we stand is ROOM (still on
     the way in, or the pocket's pearls went) -> the tag is cleared and the
     turn goes on at 2b; anything else -> the planned split, all but 2
     segments ("POCKET split"), or, if that isn't legal, "POCKET split
     blocked", the tag cleared and the turn goes on at 2b;
  2b. endgame: walk towards the longer ally heard lately, the queen first (merge.walk);
  3. pearl or split: splitting.decide (rule E inside it decides between
     eating and splitting); with no split, routes.plan (room routes, and
     pocket routes if POCKET_ROUTES and our team is below the unit limit),
     else find_nearest_pearl, else find_remembered_pearl, sent with
     movement.sprint (free steps, paced);
  4. explore: explorer.explore_dir, sent with movement.sprint(room_check=True);
     it prefers fog no ally head in view is closer to (DEBUG: EXPLORE ally);
  5. fallback (botv4's): fallback.fallback_dir; its SPLIT answer (every step
     worth taking is in reach of an enemy head) splits off all but 2 if
     legal, else takes fallback_dir(avoid_heads=False); no legal step at all:
     movement.trapped (split off all but 2 if legal, else a trade into an
     adjacent enemy head, else nothing; never into a friendly, and never
     onto the ring next to our queen's head: it rather dies).

The pocket tag (pocket_left, per process; a split child starts at 0): a
sent POCKET route sets it to the route's steps + 1, a sent ROOM route, the
planned split and step 2c's ROOM answer clear it. Every tagged turn takes
1 off before step 1, so a tag that stops being refreshed (attack, chase or
defendqueen sent the action) runs out by itself. The gate: steps 2b and
3's splitting.decide never run while tagged, since step 2c either sends
an action or clears the tag first (without it, split rule 1 would cut the
body after the 2nd pearl of a 3-pearl pocket).

Allies (spec docs/specs/2026-10-02-friendly-check.md §5): a move that takes
an ally head's last free neighbour (safety.friendly_check, Level 1) is
avoided by steps 0, 3, 4 and 5: pearls and routes leave such first steps
out of their search, the explorer rejects them, every sprint end that does
it is cut shorter, and first_turn and the fallback prefer an unflagged step
but still take a flagged one when it is their only safe move (our survival
first). Distress, the endgame merge (E, 2b), attacks, the chase, defending
the queen and splits ignore it, and so does step 2c: while the pocket tag
is on the check does not apply (its re-plan and route sprint pass
friendly=False), so it can never make a tagged dragon split early.

Pearl claims (spec docs/specs/2026-10-02-pearl-claims.md §2): a sent route
(steps 2c and 3, pocket routes included) claims its first pearl
(route.targets[0]) and a sent pearl move (step 3) its pearl, as
intel.board.claim; intel.board.send casts it after the action, last in
priority. intel.board.update set it to -1 before this turn, so every other
step (D, E, 0, 1, 2, 2b, splits, 4, 5) claims nothing. Step 3's searches
skip pearls an ally claimed lately (pearls.claimed); step 2c's re-plan
ignores them, like the friendly check.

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
import gc
import hyperparameters
import intel
import merge
import movement
import policy
import portalprobe
import safety

POL = policy.NORMAL
_first = True      # this process hasn't played a turn yet
_rest = False      # _load_rest has run
pocket_left = 0    # turns left on a pocket route, the split turn included; 0 = not in a pocket
unit_limit = 0     # the most dragons our team may have; main.py sets it once (game.get_unit_limit()); 0 = no pocket routes


def _load_rest() -> None:
    """Import the modules only full planning uses, as this module's globals. Once:
    later calls return at once. execute_turn calls it on every turn but the first."""
    global _rest, attacking, defendqueen, explorer, fallback, pearls, routes, splitting
    if _rest:
        return
    _rest = True
    gc.disable()                                   # no GC pass while importing (spec cpu-cuts §G2)
    import attacking
    import defendqueen
    import explorer
    import fallback
    import pearls
    import routes
    import splitting
    gc.freeze()                                    # the modules live all game: never scanned again
    gc.enable()


def _portal_yield(ct, m, tiles, head: int, now: int, heading: int) -> str:
    """Step P (spec docs/specs/2026-10-03-portal-probe.md §2.3, §5.3): a level-2 peer's head is on
    the exit of a portal next to us (its probe reached us, and it hasn't acted since).

    A peer "will cross" if it is stuck, or short (<= PORTAL_SMALL_LENGTH) with its intent bit.
      - a crossing peer and (no legal step, or we are shorter than the longest crossing peer):
        send nothing -> "portal-suicide" (it comes through and eats our head pearl);
      - no legal step and no crossing peer: "" (the turn goes on; the trapped handling decides);
      - otherwise step aside now with a real move -> "portal-aside": never a split, which would
        leave our head on the tile for a crossing peer to hit (both would die).
    The portal edges with peers are already walls (portalprobe.read), so can_move refuses them.
    Step aside = the first legal step in heading order that portal_check (a portal to avoid),
    enemy_check and friendly_check don't flag, else the first legal step.
    """
    small = hyperparameters.PORTAL_SMALL_LENGTH
    crossing = [p for p in portalprobe.probe.peers if p[2] or (p[1] <= small and p[3])]
    order = (heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3)
    legal = [d for d in order if movement.can_move(m, head, d, now, pol=POL)]
    if crossing and (not legal or ct.get_length() < max(p[1] for p in crossing)):
        if config.DEBUG:
            ct.output_log("PORTAL suicide", now, ct.get_length(), legal, crossing)
        return "portal-suicide"
    if not legal:
        return ""
    base = head * 4
    pick = next((d for d in legal if not safety.portal_check(d)
                 and not safety.enemy_check(m, m.nbr[base + d], now, tiles, pol=POL)
                 and not safety.friendly_check(m, m.nbr[base + d], now, tiles, pol=POL)), legal[0])
    actions.move(ct, movement.DIRS[pick])
    if config.DEBUG:
        ct.output_log("PORTAL aside", now, ct.get_length(), pick, crossing)
    return "portal-aside"


def execute_turn(ct, m, body, now: int) -> str:
    """Play a normal dragon's turn. Returns what it did, for logs and tests:
    "first", "attack", "defendqueen", "split", "route", "pearl", "explore",
    "fallback", "trapped", "none", "merge-suicide", "portal-suicide", "portal-aside" or "distress-die".

    Pocket routes (module docstring, steps 2c and 3): a tagged turn
    (pocket_left > 0 at its start) takes 1 off the tag before step 1, then,
    if steps 1-2 sent nothing, runs step 2c: a route sent -> "route"; else
    the planned split -> "split"; else (not trapped, or the split blocked)
    the tag is cleared and the rest of the turn runs untagged. "Below the
    unit limit" is ct.get_unit_count() < unit_limit.

    Edge cases: the first-turn flag is used up first, even by a turn that
    ends in distress or merge-suicide; step P (_portal_yield) returns before
    the pocket tag is decremented, like D, E and the first turn; every later turn loads the planning
    modules (_load_rest) before anything else, so a second turn that dies
    by distress has loaded them too. Distress, merge-suicide and first
    turns leave the tag as it is (a fresh process's is 0). Tagged with an
    unknown head or no body: the tag is cleared and the turn runs untagged
    (no planned split on a body we can't see). The team reaching the unit
    limit after the pocket was planned: the in-pocket re-plan takes room
    routes only, and once trapped the planned split is blocked; the whole
    dragon stays in the pocket (botv4's gap, accepted by the spec §4).
    unit_limit 0 (main.py hasn't set it, e.g. in a test): never below it,
    so no pocket route is planned and no tag is ever set.
    """
    global _first, pocket_left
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
    if portalprobe.probe.peers and head >= 0:
        did = _portal_yield(ct, m, tiles, head, now, heading)
        if did:
            return did
    if fresh:
        return first_turn(ct, m, tiles, head, now, heading)
    tagged = pocket_left > 0
    if tagged:
        pocket_left -= 1                           # before attack etc.: a tag nobody refreshes runs out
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
                                          ignore_heads={q}, friendly=False):   # the attack ignores the friendly flag
            if config.DEBUG:
                ct.output_log("CHASE queen", now, q, len(path))
            movement.sprint(ct, m, tiles, head, path, now, room_check=True, pol=POL, ignore_heads={q},
                            friendly=False)
            return "chase"
    if defendqueen.defend(ct, m, body, now):
        return "defendqueen"
    if tagged:
        what = _in_pocket(ct, m, tiles, head, now)
        if what:
            return what
    # Not tagged from here on: _in_pocket sent an action or cleared the tag.
    if merge.merging(now) and head >= 0 and merge.walk(ct, m, tiles, head, now):
        return "merge-walk"
    k = splitting.decide(ct, m, body, now, pol=POL)
    if k:
        actions.split(ct, k)
        return "split"
    if head >= 0 and tiles:
        if hyperparameters.ROUTES:
            r = routes.plan(m, head, now, tiles, False,
                            hyperparameters.POCKET_ROUTES and _below_limit(ct), pol=POL)
            if _send_route(ct, m, tiles, head, now, r):
                return "route"
        # routes.no_pearl: the plan just run found no candidate, so find_nearest_pearl (the same
        # search and test) would return None: skip it (spec docs/specs/2026-10-03-cpu-cuts.md §D2)
        t = ((None if hyperparameters.ROUTES and routes.no_pearl
              else pearls.find_nearest_pearl(m, head, now, tiles, pol=POL))
             or pearls.find_remembered_pearl(m, head, now, tiles, pol=POL))
        if t and movement.sprint(ct, m, tiles, head, t[2], now, targets={t[0]}, pol=POL):
            _claim(t[0])
            return "pearl"
        if hyperparameters.EXPLORE:
            p = explorer.explore_dir(m, tiles, head, now, heading, pol=POL)
            if config.DEBUG:
                for line in explorer.ally_log:
                    ct.output_log(*line)         # EXPLORE ally <round> <old target x,y> -> <new target x,y>
                explorer.ally_log.clear()
            if p and movement.sprint(ct, m, tiles, head, p, now, room_check=True, pol=POL):
                return "explore"
    return _fallback(ct, m, tiles, head, now, heading)


def first_turn(ct, m, tiles, head: int, now: int, heading: int) -> str:
    """A split child's first turn: cheap, but it takes a pearl next to it if it safely can.

    Of the legal steps (heading, right, left, back; movement.can_move) that
    safety.enemy_check doesn't flag (clear), only those safety.friendly_check
    doesn't flag either (they don't take an ally head's last free neighbour,
    often the parent's, born next to us) if at least one is left; then one
    onto a pearl (m.pearl) if any, so a child split off for a pearl next to
    our old tail eats it; else the first. Every clear step friendly-flagged:
    clear as it is (our survival first; spec
    docs/specs/2026-10-02-friendly-check.md §5); a step into a portal the probe
    flags (safety.portal_check) counts like a friendly-flagged one. CPU: at most 4
    friendly_checks over the ~2 ally heads in view, no search.
    Every legal step flagged by enemy_check: split off all but 2 if legal, else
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
        unboxed = [d for d in clear if not safety.portal_check(d) and not safety.friendly_check(m, m.nbr[base + d], now, tiles, pol=POL)]
        if unboxed:
            clear = unboxed                        # else every clear step boxes an ally in: take one anyway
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


def _in_pocket(ct, m, tiles, head: int, now: int) -> str:
    """Step 2c of the module docstring: "route", "split", or "" with the tag cleared (the turn goes on).

    Re-plans with in_pocket=True (1 pearl is enough for a pocket route;
    can_split_later is our team below the unit limit). A route sent ->
    "route", the tag set from its kind (_send_route). Else safe_check of
    where we stand now: ROOM (not trapped) -> ""; anything else,
    UNKNOWN_NO_PATH included -> the planned split, all but 2 segments
    (DEBUG log "POCKET split <round> <child>") -> "split"; that split not
    legal (length 3, or the team at the unit limit) -> DEBUG log "POCKET
    split blocked <round> <child>" -> "". The tag is 0 whenever this
    returns something other than "route".

    Edge cases: head < 0 or no body -> "" (no planned split on a body we
    can't see). A route sprint can't send (the board changed since plan
    ran) counts as no route. With pearls in reach but every pocket end
    state rejected only by escape_check (routes.escape_fails), DEBUG logs
    "ESCAPE fail pocket <round> <fails>" before the planned split: we
    split early. A 1-pearl route scores below 0 but is still taken when
    it is the only one (routes.plan picks the best, not a positive one).
    The friendly check doesn't apply while tagged (spec
    docs/specs/2026-10-02-friendly-check.md §5, user: "if pocket flag is on
    this check does not matter"): plan's in-pocket re-plan and the route's
    sprint (friendly=False) both ignore it, so it can never make us miss
    the route and split early.
    """
    global pocket_left
    if head < 0 or not tiles:
        pocket_left = 0
        return ""
    r = routes.plan(m, head, now, tiles, True, _below_limit(ct), pol=POL)     # in_pocket: no friendly flag
    if _send_route(ct, m, tiles, head, now, r, friendly=False):
        return "route"
    pocket_left = 0
    if safety.safe_check(m, tiles, [], now, eat=False, pol=POL) == safety.ROOM:
        return ""                                  # not trapped: still on the way in, or the pearls went
    if config.DEBUG and routes.escape_fails:
        ct.output_log("ESCAPE fail pocket", now, routes.escape_fails)
    child = ct.get_length() - 2
    if ct.can_split(child):
        if config.DEBUG:
            ct.output_log("POCKET split", now, child)
        actions.split(ct, child)                   # the old tail walks out; 2 segments stay in the pocket
        return "split"
    if config.DEBUG:
        ct.output_log("POCKET split blocked", now, child)
    return ""


def _send_route(ct, m, tiles, head: int, now: int, r, friendly: bool = True) -> bool:
    """Send route r with movement.sprint (no room check); True if sent. Sets the pocket tag from r.kind.

    friendly: passed to movement.sprint (False from _in_pocket: a sprint end
    that boxes in an ally isn't cut shorter while tagged).

    A POCKET route sets pocket_left to r.steps + 1 (DEBUG log "ROUTE pocket
    <round> <pearls> <steps> <score> <checks>"); a ROOM route clears it.

    Edge cases: r None, or sprint sends nothing (the board changed since
    plan ran) -> False, and the tag is left as it is. sprint's one-step
    safety net may send a replacement direction instead of r's first step:
    that still counts as sent and tags as above (the next turn re-plans),
    and claims r.targets[0] all the same.

    A sent route claims its first pearl, r.targets[0] (_claim), POCKET
    routes included (spec docs/specs/2026-10-02-pearl-claims.md §2).
    """
    global pocket_left
    if r is None or not movement.sprint(ct, m, tiles, head, r.path, now, targets=set(r.targets), pol=POL,
                                        friendly=friendly):
        return False
    _claim(r.targets[0])
    if r.kind == routes.POCKET:
        pocket_left = r.steps + 1
        if config.DEBUG:
            ct.output_log("ROUTE pocket", now, r.pearls, r.steps, f"{r.score:.3f}", routes.checks)
    else:
        pocket_left = 0
    return True


def _claim(idx: int) -> None:
    """This turn's pearl claim (intel.board.claim = idx), sent by intel.board.send after the action.

    Called only once a route or a pearl move is sent (spec
    docs/specs/2026-10-02-pearl-claims.md §2): the one pearl we move towards
    this turn. Every other turn keeps the -1 intel.board.update set.

    Edge case: PEARL_CLAIMS False -> nothing is set, so the words sent are
    the same as before claims existed.
    """
    if hyperparameters.PEARL_CLAIMS:
        intel.board.claim = idx


def _below_limit(ct) -> bool:
    """Our team has fewer dragons than the unit limit (botv4's test), so a later split is legal team-wise.

    Edge case: unit_limit 0 (main.py hasn't set it) -> False: no pocket routes.
    """
    return ct.get_unit_count() < unit_limit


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
