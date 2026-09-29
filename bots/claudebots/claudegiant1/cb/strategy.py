"""Per-turn decision pipeline. `Brain.decide` is the only entry point.

    observe (done by caller) -> reconstruct dragons -> occupancy (+ the flood's crowd
    rules: foreign body slack, calm heads on small maps) -> legal first steps
    -> head-on trade (hunt.sprint_trade, or trade_direction) -> trap check per step -> BFS -> score
    targets -> trap check at the end of the path to each of the best cfg.target_checks
    targets -> pick -> Action

A target is taken only if we would still be safe where its path ends, with the body and
length we would have then (movement.after_path); if none of the checked targets passes,
the most survivable safe step is taken ("targets-trap"). When the budget is past soft,
the best target is taken unchecked.

Corridor harvest (cfg.corridor_harvest, cb/harvest.py): a target whose path fails
after_path is still taken ("harvest") when harvest.harvest_ok says its end is a dead-end
pocket worth eating out and leaving by the sacrifice split; a pocket step next to the
head is checked the same way before the BFS and on all-trapped turns (harvest_step).

A voluntary split (split.choose_split) is considered once the trap check has run: it
needs a survivable step for the parent and a viable child, and replaces the move.

Sprint defence (cb/threat.py, a dragon of cfg.threat_min_length or more): a SAFE first
step a shorter enemy could sprint onto is RISKY; no voluntary split while our own head is
in sprint reach; with cfg.threat_split, a dragon of cfg.threat_split_min_length or more
whose every survivable step is such a tile splits off all but 2 segments
("threat-split"), so a head-on only takes the 2-long head.

A step through a portal onto a tile outside the window ("blind", movement.blind_step)
is only considered when no other step is open (cfg.avoid_blind_portals).

When every first step is fatal, a split (split.emergency_split) keeps the head where it
is for a turn instead ("emergency-split", when split.emergency_allowed: a small team,
or a long dragon whatever the team size); otherwise the least bad step is
taken ("all-blocked"; an unlinked portal ranks above a body or kelp with
cfg.crowd_blind_portal_fallback, and our own neck below everything but a teammate's head
with cfg.fallback_avoid_neck). A long dragon boxed in by a body that moves on
soon splits off only 2 segments and waits (cfg.emergency_wait_max). When every step is open but a pocket ("all-trapped"), the step
with the most turns left is taken (_best_local), unless that pocket holds fewer tiles
than our length and a split whose child is viable is allowed: then the front stays in
the pocket and the rear leaves as the child ("trapped-split", split.trapped_split,
cfg.trapped_split).

A short dragon with a longer enemy head next to its own steps onto it ("trade": both
die, see cb/hunt.py) before anything else is considered; with cfg.sprint_attack an
enemy head a few steps away is reached by one sprinting MOVE ("sprint-trade",
hunt.sprint_trade). That is the one deliberately fatal move, and it is decided in
hunt.py, never here. _commit records every direction of a sprint, so OwnBody.update
follows it should the engine let us live.

Sonar gossip (cfg.comms_enabled, cb/comms.py): before the pipeline Brain.decide merges
the sonar inbox, claims the champion's place when we are the longest it knows of, and
the Decision carries the words to send (Decision.sonar).

The merge (cfg.merge_enabled, cb/merge.py): from the gossip Brain.decide makes the turn's
Plan. The champion (ROLE_CHAMPION) never trades, never splits voluntarily, never explores
blind portals, and runs the sprint defence at any length (cfg.merge_champion_threat_length).
A feeder (ROLE_FEEDER) never splits voluntarily or explores blind portals; with
Plan.feed it steps into its own neck ("feed", right after the trade check), else it
walks to Plan.goal (merge.goal_target over the BFS, the usual trap check at the end of
the path; a visible pearl within cfg.goal_pearl_detour first) and never targets the
pearls around the champion (Plan.reserve, targets.score_targets `forbid`).

Every phase has a fallback so a turn always ends with a legal action, and the budget
is checked between phases so an expensive search degrades to a safe local move.
"""
from .actions import Move, Split
from .budget import Budget
from .comms import Gossip
from .config import Config, split_cooldown_now
from .dragons import OwnBody, reconstruct
from .harvest import harvest_ok, harvest_step
from .merge import ROLE_CHAMPION, ROLE_NORMAL, Plan, diamond, feed_direction, goal_target, plan_turn
from .geometry import DIRS, opposite
from .giant import may_explore, scout_ok
from .hunt import sprint_trade, trade_direction
from .movement import (BLOCKED, RISKY, SAFE, after_path, blind_step, build_occupancy, closes_teammate,
                       fallback_direction, first_steps, giant_threat, neck_directions, pearl_at, pressing_risky,
                       trap_limits, trap_rank)
from .pathing import bfs, path_to
from .split import choose_split, emergency_allowed, emergency_choice, trapped_split
from .targets import KIND_VISIBLE, score_targets
from .threat import decoy_split, defence_threats, mark_steps
from .world import EDGE_PORTAL, NBR_UNLINKED, WorldMap


class Decision:
    """The action plus what led to it, for logging and tests. `sonar` holds the words to
    send N, E, S, W (None: that ray stays silent; empty: send nothing), set by
    Brain.decide when cfg.comms_enabled."""
    __slots__ = ("action", "reason", "target", "steps", "areas", "sonar")

    def __init__(self, action, reason: str, target=None, steps=None, areas=None):
        self.sonar = ()
        self.action = action
        self.reason = reason
        self.target = target
        self.steps = steps
        self.areas = areas


class Brain:
    def __init__(self, cfg: Config, world: WorldMap):
        self.cfg = cfg
        self.world = world
        self.body = OwnBody(world.w, world.h, world.nbr)
        self.last_moves: list[int] = []
        self.last_split = 0
        self.split_round = None     # round of our last split (see decide); None before the first turn
        self.harvest_round = -99    # round we last stepped towards a harvest (cb/harvest.py)
        self.fed_round = None       # last round we grew or targeted a visible pearl (cfg.blind_portal_explore)
        self.prev_length = 0
        self.gossip = Gossip(world.w, world.h, cfg) if cfg.comms_enabled else None
        self.plan = Plan()          # this turn's merge role and goal (cb/merge.py plan_turn)
        self.first_round = None     # round of this process's first turn (giant.scout_ok)
        self.scouts_made = 0        # scout splits made by this process (giant.scout_ok)

    def decide(self, snap, budget: Budget) -> Decision:
        """This turn's Decision. With cfg.comms_enabled the sonar inbox is merged into the
        gossip first (cb/comms.py), every teammate whose whole body is in view is offered
        as champion (cfg.comms_view_claims), then this dragon offers itself (last, so a
        champion seen shorter than the gossip says never outranks us), the enemy dragons
        in view are recorded, and the Decision carries the words to send
        (Decision.sonar, from Gossip.outgoing). Without comms Decision.sonar stays empty.
        The merge's Plan for the turn (self.plan, merge.plan_turn) is made from the gossip
        before the pipeline runs; without comms it is always ROLE_NORMAL."""
        dragons, vacate = reconstruct(snap, self.world.nbr)
        gossip = self.gossip
        if gossip is None:
            self.plan = Plan()
            return self._decide(snap, budget, dragons, vacate)
        now = snap.round
        if snap.sonar:
            gossip.hear(snap.sonar, now)
        enemy_min = gossip.enemy_min
        view_claims = self.cfg.comms_view_claims
        for dv in dragons.values():
            if dv.head is None:
                continue
            if not dv.is_mine:
                if len(dv.parts) >= enemy_min:
                    gossip.see_enemy(dv.dragon_id, len(dv.parts), dv.head, now, dv.parts[dv.head].facing, now)
            elif view_claims and dv.complete and dv.dragon_id != snap.my_id:
                # a teammate whose whole body we see: its exact length competes for champion
                gossip.offer_champ(dv.dragon_id, len(dv.parts), dv.head, now, dv.parts[dv.head].facing, now)
        # our own claim last: a view claim can lower the known champion's length (a champion
        # that just decoy-split is 2 long now), and then we are the longer one
        gossip.offer_champ(snap.my_id, snap.length, snap.head, now, snap.facing, now)
        self.plan = plan_turn(self.cfg, snap, gossip, dragons, self.world)
        decision = self._decide(snap, budget, dragons, vacate)
        decision.sonar = gossip.outgoing(now, snap.my_id + now)
        return decision

    def _decide(self, snap, budget: Budget, dragons, vacate) -> Decision:
        cfg, world = self.cfg, self.world
        self.body.update(snap, dragons, self.last_moves, self.last_split)
        self.last_moves, self.last_split = [], 0
        if self.first_round is None:
            self.first_round = snap.round
        if self.fed_round is None or snap.length > self.prev_length:
            self.fed_round = snap.round
        self.prev_length = snap.length
        occ = build_occupancy(world, snap, dragons, vacate, self.body.vacate_table(), cfg.occupancy_stale_turns,
                              cfg.flood_seen_only)
        # Survival flood tuning (lab/crowd/VERSION.md): other bodies vacate a step later
        # (they may eat or split), and on small maps only the tiles next to a head with
        # few free steps count as taken (movement.pressing_risky).
        occ.slack = cfg.crowd_body_slack
        if (cfg.crowd_calm_heads and occ.risky_tiles
                and (not cfg.crowd_calm_max_area or snap.w * snap.h <= cfg.crowd_calm_max_area)):
            occ.flood_risky = pressing_risky(world, occ, cfg.crowd_calm_max_free)
        steps = first_steps(world, occ, snap.head)
        plan = self.plan
        champion = plan.role == ROLE_CHAMPION
        # sprint defence (cb/threat.py): a step a shorter enemy can sprint onto is RISKY;
        # the merge's champion defends at any length
        threats = defence_threats(world, snap, dragons, occ, self.body.segments, cfg, budget,
                                  cfg.merge_champion_threat_length if champion else None)
        steps = mark_steps(steps, threats, SAFE, RISKY)
        open_steps = [(s, d, dest) for s, d, dest in steps if s != BLOCKED]
        # exploring (cfg.blind_portal_explore): idle for a while, or in a crowd of teammates
        # (never the merge's champion or feeders: they have a place to be)
        # (giant profile: any role but a feeder, while shorter than cfg.giant_portal_max_length)
        explore = (cfg.blind_portal_explore and may_explore(cfg, plan.role, snap.length)
                   and (snap.round - self.fed_round >= cfg.blind_portal_idle_rounds
                        or len(occ.team_heads) >= cfg.blind_portal_crowd))
        if cfg.avoid_blind_portals and len(open_steps) > 1 and not explore:
            # a portal step onto an unseen tile is the last resort before a fatal one:
            # the room behind it is counted from stale memory (no bodies), so it passes
            # the trap check far too easily and then dies (see Config.avoid_blind_portals)
            sighted = [x for x in open_steps if not blind_step(world, occ, snap.head, x[1])]
            if sighted:
                open_steps = sighted

        if champion:
            pass                    # the merge's champion never trades itself away
        elif cfg.sprint_attack:
            # a certain head-on with a longer enemy dragon, in one step or a sprint (cb/hunt.py)
            trade = sprint_trade(world, snap, dragons, self.body.segments, cfg, budget)
            if trade:
                return self._commit(Decision(Move(trade), "trade" if len(trade) == 1 else "sprint-trade",
                                             steps=steps))
        else:
            trade = trade_direction(world, snap, dragons, cfg)
            if trade is not None:
                # a certain head-on with a longer, adjacent enemy dragon (cb/hunt.py)
                return self._commit(Decision(Move([trade]), "trade", steps=steps))
        if plan.feed:
            # the merge: a feeder next to the champion dies here, so its body becomes
            # pearls in the champion's view (cb/merge.py)
            return self._commit(Decision(Move([feed_direction(world.nbr, snap, self.body.segments)]), "feed",
                                         steps=steps))

        if not open_steps:
            k = 0
            if emergency_allowed(snap, cfg):
                # keep_front, wait and the stuck-child rule are decided in split.py
                k = emergency_choice(world, occ, snap, self.body.segments, [dest for _, _, dest in steps],
                                     cfg, budget)
            if k:
                self.last_split = k
                self.split_round = snap.round
                return Decision(Split(k), "emergency-split", steps=steps)
            portals = None
            if cfg.crowd_blind_portal_fallback:
                portals = [d for _, d, dest in steps if dest < 0 and world.edge[snap.head * 4 + d] == EDGE_PORTAL]
            necks = None
            if cfg.fallback_avoid_neck:
                segs = self.body.segments
                necks = neck_directions(steps, snap.facing, segs[1] if len(segs) > 1 else None)
            return self._commit(Decision(Move([fallback_direction(steps, snap.facing, occ.head_tiles, occ.team_heads,
                                                                  portals, necks)]), "all-blocked", steps=steps))

        # trap check per open step
        areas = {}
        safe_dirs = []
        own_tail = self.body.tail() if self.body.complete else None
        margin, cap = trap_limits(snap.length, cfg.trap_fill_margin + int(snap.length * cfg.trap_fill_ratio),
                                  cfg.trap_fill_cap, cfg.big_length, cfg.big_trap_margin_ratio, cfg.big_trap_cap_max)
        need = max(2, snap.length + margin)
        for s, d, dest in open_steps:
            ok, slack, room, count = trap_rank(world, occ, dest, snap.length, margin,
                                               cap, own_tail, cfg.trap_tail_slack, budget)
            areas[d] = (1 if slack >= 0 else 0, room, count)
            if ok:
                safe_dirs.append(d)
        if budget.over_hard():
            return self._commit(Decision(Move([self._best_local(open_steps, areas, snap.facing, need)]), "budget-hard", steps=steps, areas=areas))
        # choose_split compares against cfg.split_cooldown; the small-map rush's shorter
        # cooldown (config.split_cooldown_now) is passed as extra rounds since the split
        cooldown = split_cooldown_now(cfg, snap)
        if self.split_round is None:
            # a dragon of the opening may split at once; a new process (a split child, or a
            # restart) waits the cooldown first
            self.split_round = snap.round - (cooldown if snap.round == 0 else 0)
        split = decoy_split(world, occ, snap, self.body.segments, cfg, threats, open_steps, safe_dirs,
                            [dv.head for dv in dragons.values() if not dv.is_mine and dv.head is not None], budget)
        if split:
            self.last_split = split
            self.split_round = snap.round
            return Decision(Split(split), "threat-split", steps=steps, areas=areas)
        # the merge's champion and feeders never split voluntarily; the giant profile's
        # scouts (giant.scout_ok) are the one exception, and they ignore split_voluntary
        scout = scout_ok(cfg, snap.round, self.first_round, self.scouts_made)
        split = 0 if snap.head in threats or (plan.role != ROLE_NORMAL and not scout) else choose_split(
            world, occ, snap, self.body.segments, cfg,
            snap.round - self.split_round + cfg.split_cooldown - cooldown, bool(safe_dirs), budget,
            True if scout else None)
        if split and scout:
            self.scouts_made += 1
        if split:
            self.last_split = split
            self.split_round = snap.round
            return Decision(Split(split), "split", steps=steps, areas=areas)
        if not safe_dirs:
            # every direction is a pocket: take the roomiest and hope it opens, unless it
            # is too small to hold us and a split saves the rear (split.trapped_split)
            harvest = self._harvest(occ, snap, dragons, open_steps, safe_dirs, budget)
            if harvest is not None:
                return self._commit(Decision(Move([harvest]), "harvest", steps=steps, areas=areas))
            best = self._best_local(open_steps, areas, snap.facing, need)
            dest_of = {d: dest for _, d, dest in open_steps}
            k = trapped_split(world, occ, snap, self.body.segments, cfg, areas.get(best), dest_of.get(best, -1),
                              budget)
            if k:
                self.last_split = k
                self.split_round = snap.round
                return Decision(Split(k), "trapped-split", steps=steps, areas=areas)
            return self._commit(Decision(Move([best]), "all-trapped", steps=steps, areas=areas))

        if occ.team_heads:
            # never take a teammate's last exit while we have another survivable step
            # (movement.closes_teammate; the teammate would find every step fatal)
            dest_of = {d: dest for _, d, dest in steps}
            polite = [d for d in safe_dirs
                      if not closes_teammate(world, occ, dest_of[d], pearl_at(world, dest_of[d], snap.round) > 0)]
            if polite:
                safe_dirs = polite
        status_by_dir = {d: s for s, d, _ in steps}
        # A RISKY first step (a head could enter the tile too, or a portal whose far side
        # is unseen) is only taken when no SAFE step survives the trap check: a head-on
        # kills us, and a remembered pearl behind a blind portal may hide a teammate.
        # (queen_of_spades round 117: both of our dragons died on the far side of one.)
        first_dirs = [d for d in safe_dirs if status_by_dir[d] == SAFE] or safe_dirs
        enemy_heads = [dv.head for dv in dragons.values() if not dv.is_mine and dv.head is not None]
        if 0 < cfg.giant_risky_length <= snap.length and status_by_dir[first_dirs[0]] != SAFE:
            # a giant takes a roomy SAFE pocket over a survivable step an enemy head could
            # also take (g06 r259: a 145-long dragon traded by a 2-long one; feat/c10-champion)
            calm = [d for d in first_dirs if not giant_threat(world, occ, snap.head, d, enemy_heads)]
            if calm:
                first_dirs = calm
            else:
                pockets = [x for x in open_steps if x[0] == SAFE and areas[x[1]][2] >= cfg.giant_pocket_min_count]
                if pockets:
                    return self._commit(Decision(Move([self._best_local(pockets, areas, snap.facing, need)]),
                                                 "giant-pocket", steps=steps, areas=areas))
        harvest = self._harvest(occ, snap, dragons, open_steps, safe_dirs, budget)
        if harvest is not None:
            return self._commit(Decision(Move([harvest]), "harvest", steps=steps, areas=areas))
        res = bfs(world, occ, snap.head, cfg.bfs_max_nodes, allowed_first=first_dirs,
                  budget=budget, min_nodes=cfg.bfs_min_nodes)
        if budget.over_soft():
            return self._commit(Decision(Move([self._best_local([x for x in open_steps if x[1] in safe_dirs], areas, snap.facing, need)]), "budget-soft", steps=steps, areas=areas))
        portals = world.unlinked_portal_tiles() if explore and world.portals else None
        forbid = None
        if plan.reserve >= 0:
            forbid = diamond(plan.reserve, cfg.merge_reserve_radius, world.w, world.h)
        targets = score_targets(world, snap, res, cfg, enemy_heads, status_by_dir,
                                limit=max(1, cfg.target_checks), portals=portals, forbid=forbid)
        if plan.goal >= 0 and not (targets and targets[0].kind == KIND_VISIBLE
                                   and targets[0].dist <= cfg.goal_pearl_detour):
            # the merge: walk towards the plan's goal (in front of the champion), keeping
            # the trap check at the end of the path; a pearl right next to us is eaten first
            tgt = goal_target(res, plan.goal, world.w, world.h)
            if tgt >= 0:
                path = path_to(world, res, tgt)
                if path is not None and (budget.over_soft() or after_path(
                        world, occ, self.body.segments, snap.length, path, margin, cap,
                        cfg.trap_tail_slack, budget)[0]):
                    return self._commit(Decision(Move([res.first[tgt]]), plan.reason, steps=steps, areas=areas))
        chosen = None
        for best in targets:
            if cfg.target_checks <= 0 or budget.over_soft():
                chosen = best
                break
            path = path_to(world, res, best.idx)
            if path is None:
                continue
            ok = after_path(world, occ, self.body.segments, snap.length, path, margin,
                            cap, cfg.trap_tail_slack, budget)[0]
            if ok:
                chosen = best
                break
            if cfg.corridor_harvest and harvest_ok(world, occ, snap, dragons, self.body.segments, path, cfg,
                                                   None, budget):
                self.harvest_round = snap.round
                return self._commit(Decision(Move([best.first]), "harvest", target=best, steps=steps, areas=areas))
        if portals and snap.head in portals:
            # step through the unlinked portal here when that beats the target we would
            # take (worth value_portal_explore at distance 1): where we land is unknown,
            # but it is not in this pocket of the map
            base = snap.head * 4
            cross = [d for d in DIRS if world.nbr[base + d] == NBR_UNLINKED and world.edge[base + d] == EDGE_PORTAL]
            if cross and (chosen is None or chosen.score < cfg.value_portal_explore / 2.0):
                d = snap.facing if snap.facing in cross else cross[0]
                return self._commit(Decision(Move([d]), "portal-explore", steps=steps, areas=areas))
        if chosen is not None:
            if chosen.kind == KIND_VISIBLE:
                self.fed_round = snap.round     # heading for a pearl we can see: not idle
            return self._commit(Decision(Move([chosen.first]), "target", target=chosen, steps=steps, areas=areas))
        safe_open = [x for x in open_steps if x[1] in safe_dirs]
        reason = "wander" if not targets else "targets-trap"
        return self._commit(Decision(Move([self._best_local(safe_open, areas, snap.facing, need)]), reason, steps=steps, areas=areas))

    def _harvest(self, occ, snap, dragons, open_steps, safe_dirs, budget):
        """A pocket step into a dead end worth harvesting (harvest.harvest_step), or None.
        Once we stepped towards a harvest in the last cfg.harvest_max_depth + 2 rounds we
        are inside: the pearls already eaten no longer count, so any net is enough."""
        cfg = self.cfg
        if not cfg.corridor_harvest or budget.over_soft():
            return None
        committed = snap.round - self.harvest_round <= cfg.harvest_max_depth + 2
        d = harvest_step(self.world, occ, snap, dragons, self.body.segments, open_steps, safe_dirs, cfg,
                         -2 if committed else None, budget)
        if d is not None:
            self.harvest_round = snap.round
        return d

    def _best_local(self, open_steps, areas, facing, need: int = 0) -> int:
        """The most survivable of open_steps, from areas[d] = (tail reached, pearl-free
        room, reachable tiles) as trap_rank reports them (missing: (0, 0, 0)).

        Order: reaching our tail first (following it is sustainable); then the reachable
        tile count capped at `need` (length + margin: roughly how many more turns we can
        move before the pocket runs out, pearls or not); then SAFE over RISKY; then the
        pearl-free room capped at `need`; then, when that room is full, fewer pearls on
        the way (count - room: the flood stops once room reaches need, so a higher count
        only means more pearls passed, i.e. a region that will grow us), else the larger
        count; then keeping facing.
        Count comes before status: a RISKY step dies only if an enemy head picks the same
        tile, a pocket of 1 dies for sure. Count comes before room: a pocket of 23 pearl
        tiles has room 0 but is 23 turns alive, a room of 1 is one turn (schooltime vs
        hunter round 180 took the room of 1 and died the next turn). Fewer pearls when
        room is full: schooltime vs hunter round 72 wandered east, count 30 against 23,
        into a kelp classroom carpeted with pearls and ate itself to death there.
        Empty open_steps returns `facing`.
        """
        best, key = None, None
        for s, d, _ in open_steps:
            tail, room, count = areas.get(d, (0, 0, 0))
            last = room - count if room >= need else count
            k = (tail, min(count, need), s, min(room, need), last, 1 if d == facing else 0)
            if key is None or k > key:
                best, key = d, k
        return best if best is not None else facing

    def _commit(self, decision: Decision) -> Decision:
        if isinstance(decision.action, Move):
            self.last_moves = list(decision.action.dirs)
        return decision
