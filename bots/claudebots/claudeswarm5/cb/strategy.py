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

A voluntary split (split.choose_split) is considered once the trap check has run: it
needs a survivable step for the parent and a viable child, and replaces the move.

A step through a portal onto a tile outside the window ("blind", movement.blind_step)
is only considered when no other step is open (cfg.avoid_blind_portals), except by an
idle swarm dragon (claudeswarm1, cfg.blind_portal_idle_turns: no pearl target for that
many turns in a row, short, a big team, no enemy head in view): it steps through such a
portal, or one whose other end it has never seen, to explore ("blind-portal").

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

claudeswarm1: before the pipeline, Brain.decide merges the sonar gossip (cb/comms.py) and
asks cb/swarm.py for the turn's Plan. A Plan with a goal (a big enemy to converge on,
"hunt") replaces the target choice: after the BFS the reached tile closest to the goal
is walked to (swarm.goal_target), with the same trap check at the end of its path,
unless a visible pearl is at most cfg.goal_pearl_detour steps away.

claudeswarm2, sprint defence (cb/threat.py, from claudebot12): for a dragon of
cfg.threat_min_length or more, and for the merge's champion at any length
(cfg.champion_threat), a SAFE first step a shorter enemy could sprint onto is RISKY; no
voluntary split while our head is in such reach; when every survivable step is threatened
a decoy split keeps a 2-long head and sends the bulk off as the child ("threat-split";
the champion from cfg.champion_split_min_length). Bodyguards: a dragon that sees the
champion's head and an enemy head that could sprint onto it trades that enemy first
("guard-trade", swarm.guard_targets and hunt.guard_trade).

claudeswarm3, every-round tile farming (cb/farm.py, cfg.farm_enabled): an eligible
dragon (not a feeder, free unit slots) whose open step fails the trap check only because
it leads into a dead end holding hot tiles (farm.farm_steps) takes it ("farm") and keeps
farming for cfg.farm_memory rounds; inside, when every step is fatal or leads nowhere,
it splits off all but 2 segments ("farm-split", farm.farm_split: the child, the bulk,
walks out the way we came). Out of the corridor it walks to the nearest hot tile the
BFS reaches ("farm-approach", farm.approach), claiming it over sonar so that one dragon
farms each corridor; a farmer makes no voluntary split.

claudeswarm4, head safety tuned to the ladder teams (cfg.safety_*): tiles an enemy head not
longer than us reaches by a step or a 2-step sprint (threat.near_threats) are RISKY for every
dragon, and no voluntary split while our head is in that reach; with no SAFE survivable step
the least exposed one is taken (_least_exposed); an adjacent enemy head at least as long as us
is traded first ("even-trade", hunt.even_trade); with 2+ enemy heads in view and no more of
ours, the first step backs off (_back_off). Short dragons that can still split count pearls
as room in the survival flood (Occupancy.pearl_room).

A short dragon with a longer enemy head next to its own steps onto it ("trade": both
die, see cb/hunt.py) before anything else is considered; with cfg.sprint_attack an
enemy head a few steps away is reached by one sprinting MOVE ("sprint-trade",
hunt.sprint_trade). That is the one deliberately fatal move, and it is decided in
hunt.py, never here. _commit records every direction of a sprint, so OwnBody.update
follows it should the engine let us live.

Every phase has a fallback so a turn always ends with a legal action, and the budget
is checked between phases so an expensive search degrades to a safe local move.
"""
from .actions import Move, Split
from .budget import Budget
from .comms import Gossip, portal_warning
from . import farm
from .config import Config, split_cooldown_now
from .dragons import OwnBody, reconstruct
from .geometry import DIRS, manhattan, opposite
from .hunt import even_trade, guard_trade, sprint_trade, trade_direction
from .movement import (BLOCKED, RISKY, SAFE, after_path, blind_step, build_occupancy, closes_teammate, dead_end,
                       fallback_direction, first_steps, giant_threat, neck_directions, pearl_at, pressing_risky,
                       trap_limits, trap_rank)
from .pathing import bfs, path_to
from .split import choose_split, emergency_allowed, emergency_choice, trapped_split
from .swarm import (ROLE_CHAMPION, ROLE_FEEDER, ROLE_NORMAL, Plan, cascade_feed, champion_view, diamond, feed_direction, goal_target,
                    guard_targets, merge_start_for, plan_turn, scarce, spread_tables, sprint_threats, team_heads,
                    threatened)
from .targets import KIND_EXPLORE, KIND_VISIBLE, score_targets
from .threat import decoy_split, defence_threats, mark_steps, near_threats
from .world import EDGE_PORTAL, NBR_UNLINKED, WorldMap


class Decision:
    """The action plus what led to it, for logging and tests."""
    __slots__ = ("action", "reason", "target", "steps", "areas", "sonar")

    def __init__(self, action, reason: str, target=None, steps=None, areas=None):
        self.sonar = ()             # words for N, E, S, W (None: silent); set by Brain.decide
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
        self.idle_turns = 0         # turns in a row without a pearl target (idle blind portals)
        self.gossip = Gossip(world.w, world.h, cfg) if cfg.comms_enabled else None
        self.plan = Plan()          # this turn's role and goal (cb/swarm.py plan_turn)
        self.small_since = None     # first round of the current run of small-team rounds (swarm.scarce)
        self.farm_until = -1        # claudeswarm3: farming (farm.py) until this round
        self.farm_goal_round = -100  # claudeswarm3: the last round we walked to a hot tile (farm.approach)
        self.hot_known = 0          # claudeswarm3: len(world.hot_tiles) last copied into the gossip
        self.born = None            # claudeswarm3: the first round this process played
        if self.gossip is not None:
            self.gossip.world = world

    def decide(self, snap, budget: Budget) -> Decision:
        """This turn's Decision. With cfg.comms_enabled (claudeswarm1) the sonar inbox is
        merged into the gossip first, this dragon offers itself as champion (and, with
        cfg.comms_view_claims, so does every teammate whose whole body is in view), the enemy
        dragons in view are recorded, and the Decision carries the words to send
        (Decision.sonar, from Gossip.outgoing)."""
        dragons, vacate = reconstruct(snap, self.world.nbr)
        gossip = self.gossip
        if gossip is None:
            self.plan = plan_turn(self.cfg, snap, None)
            self._cascade(snap, dragons)
            return self._decide(snap, budget, dragons, vacate)
        now = snap.round
        gossip.warned.clear()           # claudeswarm5: portal warnings count for this turn only
        if snap.sonar:
            gossip.hear(snap.sonar, now)
        hot_tiles = self.world.hot_tiles
        if len(hot_tiles) != self.hot_known:
            # claudeswarm3: tell the team about the hot tiles we found (and forget cold ones)
            self.hot_known = len(hot_tiles)
            for t in hot_tiles:
                gossip.note_hot(t, now)
            cold = self.world.cold
            for t in [t for t in gossip.hot if cold[t]]:
                del gossip.hot[t]
        gossip.offer_champ(snap.my_id, snap.length, snap.head, now, snap.facing, now)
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
        self.plan = plan_turn(self.cfg, snap, gossip, dragons, self.world)
        self._cascade(snap, dragons)
        cfg = self.cfg
        if self.plan.role != ROLE_CHAMPION:
            champ = gossip.champion(now)
            champ_round = min(cfg.merge_champion_round, merge_start_for(cfg, snap, gossip, threat=False))
            self.plan.guard = guard_targets(cfg, snap, champ, dragons, champ_round)
            if (self.plan.space < 0 and cfg.merge_space > 0 and champ is not None and now >= champ_round
                    and champ[0] != snap.my_id):
                # claudeswarm2: every other dragon keeps out of the champion's way too
                seen = champion_view(dragons, champ[0])
                if seen is not None:
                    self.plan.space = seen[0]
        elif cfg.merge_adaptive:
            # claudeswarm2: a champion that sees a shorter enemy head flags its claim, which
            # delays the adaptive merge start (swarm.merge_start_for)
            for dv in dragons.values():
                if not dv.is_mine and dv.head is not None and len(dv.parts) < snap.length:
                    gossip.note_threat(snap.my_id, now)
                    break
        decision = self._decide(snap, budget, dragons, vacate)
        decision.sonar = gossip.outgoing(now, snap.my_id + now)
        if self.cfg.portal_warning:
            self._warn(decision, snap)
        return decision

    def _warn(self, decision, snap) -> None:
        """claudeswarm5 portal warning (comms.portal_warning): when this turn's action leaves
        our head on a tile with a portal edge, the word naming it replaces the gossip word of
        each such direction. The head after a Move follows world.nbr step by step (an
        unlinked portal on the way: unknown, nothing is sent); a Split leaves it in place."""
        action = decision.action
        head, facing = snap.head, snap.facing
        nbr = self.world.nbr
        if isinstance(action, Move):
            for d in action.dirs:
                head = nbr[head * 4 + d] if head >= 0 else -1
                facing = d
            length = snap.length - (len(action.dirs) - 1)
        elif isinstance(action, Split):
            length = snap.length - action.count
        else:
            return
        words = portal_warning(self.world, head, facing, snap.my_id, length, snap.round)
        if not words:
            return
        sonar = list(decision.sonar) if decision.sonar else [None, None, None, None]
        for d, word in words.items():
            sonar[d] = word
        decision.sonar = sonar

    def _warned_heads(self, snap, occ) -> bool:
        """claudeswarm5: puts this turn's portal warnings (gossip.warned: ally heads, mostly
        across a portal where vision cannot see them) into `occ` as teammate heads: a step
        onto one is BLOCKED (classify_step), and a sender with a higher id, which moves after
        us this round, makes the tiles next to its head RISKY. Returns whether any named head
        is out of view (then an unlinked portal may lead onto it: no idle blind step through
        one, and the all-blocked fallback does not rank one first). Our own head, or our own
        id, is skipped. No gossip or no warning: False, occ untouched."""
        gossip = self.gossip
        if gossip is None or not gossip.warned:
            return False
        nbr = self.world.nbr
        unseen = False
        for t, (did, length) in gossip.warned.items():
            if t == snap.head or did == snap.my_id:
                continue
            occ.head_tiles.add(t)
            occ.team_heads.add(t)
            if occ.team_len.get(t, 0) < length:
                occ.team_len[t] = length
            if occ.vacate.get(t, 0) < 1:
                occ.vacate[t] = 1
            if did > snap.my_id:
                base = t * 4
                for d in DIRS:
                    n = nbr[base + d]
                    if n >= 0 and n != snap.head:
                        occ.risky_tiles.add(n)
            if t not in occ.visible:
                unseen = True
        return unseen

    def _cascade(self, snap, dragons) -> None:
        """claudeswarm4: turns this turn's plan into a feed ("cascade") when a normal dragon
        has a strictly longer teammate next to it late in the game or at the unit limit
        (swarm.cascade_feed). The champion and the merge's own feeders keep their plans."""
        if self.plan.role == ROLE_NORMAL and cascade_feed(self.cfg, snap, dragons, self.gossip):
            self.plan = Plan(ROLE_FEEDER, feed=True, reason="cascade")

    def _decide(self, snap, budget: Budget, dragons, vacate) -> Decision:
        cfg, world = self.cfg, self.world
        if self.born is None:
            self.born = snap.round
        self.body.update(snap, dragons, self.last_moves, self.last_split)
        self.last_moves, self.last_split = [], 0
        occ = build_occupancy(world, snap, dragons, vacate, self.body.vacate_table(), cfg.occupancy_stale_turns,
                              cfg.flood_seen_only)
        # Survival flood tuning (lab/crowd/VERSION.md): other bodies vacate a step later
        # (they may eat or split), and on small maps only the tiles next to a head with
        # few free steps count as taken (movement.pressing_risky).
        occ.slack = cfg.crowd_body_slack
        warned_unseen = self._warned_heads(snap, occ)   # claudeswarm5: heads across portals
        if 0 < snap.length <= cfg.pearl_room_max_length and snap.unit_count < snap.unit_limit:
            # claudeswarm4: a short dragon that can still split counts pearls as room (it sheds
            # the length it eats as 2-long children), so it walks into the kelp classrooms
            occ.pearl_room = True
        if (cfg.crowd_calm_heads and occ.risky_tiles
                and (not cfg.crowd_calm_max_area or snap.w * snap.h <= cfg.crowd_calm_max_area)):
            occ.flood_risky = pressing_risky(world, occ, cfg.crowd_calm_max_free)
        steps = first_steps(world, occ, snap.head)
        plan = self.plan
        # sprint defence (cb/threat.py): a step a shorter enemy can sprint onto is RISKY
        # (claudeswarm2: the merge's champion defends at any length)
        threats = defence_threats(world, snap, dragons, occ, self.body.segments, cfg, budget,
                                  champion=plan.role == ROLE_CHAMPION)
        steps = mark_steps(steps, threats, SAFE, RISKY)
        # claudeswarm4 head safety: a step or a 2-step sprint of an enemy head not longer
        # than us reaches these tiles (the ladder teams take such trades most of the time)
        near = near_threats(world, snap, dragons, occ, self.body.segments, cfg, budget,
                            any_length=plan.role == ROLE_CHAMPION and cfg.champion_avoid_all)
        if near:
            steps = mark_steps(steps, near, SAFE, RISKY)
        open_steps = [(s, d, dest) for s, d, dest in steps if s != BLOCKED]
        blind_open = ()
        if cfg.avoid_blind_portals and len(open_steps) > 1:
            # a portal step onto an unseen tile is the last resort before a fatal one:
            # the room behind it is counted from stale memory (no bodies), so it passes
            # the trap check far too easily and then dies (see Config.avoid_blind_portals)
            sighted = [x for x in open_steps if not blind_step(world, occ, snap.head, x[1])]
            if sighted:
                if len(sighted) < len(open_steps):
                    blind_open = [x for x in open_steps if x not in sighted]
                open_steps = sighted

        if plan.guard:
            # claudeswarm2: a bodyguard trades an enemy head that threatens our champion
            trade = guard_trade(world, snap, dragons, self.body.segments, cfg, plan.guard, budget)
            if trade:
                return self._commit(Decision(Move(trade), "guard-trade", steps=steps))
        if plan.role != ROLE_CHAMPION and cfg.safety_trade_first:
            # claudeswarm4: an adjacent enemy head at least as long as us is traded first
            d = even_trade(world, snap, dragons, cfg)
            if d is not None:
                return self._commit(Decision(Move([d]), "even-trade", steps=steps))
        if plan.role == ROLE_CHAMPION:
            pass                    # claudeswarm1: the merge's champion never trades itself away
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
            # claudeswarm1: a feeder next to the champion dies here, so its body becomes
            # pearls in the champion's view (cb/swarm.py, the merge)
            return self._commit(Decision(Move([feed_direction(world.nbr, snap, self.body.segments)]), plan.reason or "feed",
                                         steps=steps))

        farming = cfg.farm_enabled and self.farm_until >= snap.round
        if not open_steps:
            if farming:
                # claudeswarm3: the end of a farm corridor: the bulk walks out as the child
                k = farm.farm_split(world, occ, snap, self.body.segments, cfg, budget)
                if k:
                    self.last_split = k
                    self.split_round = snap.round
                    return Decision(Split(k), "farm-split", steps=steps)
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
            if cfg.crowd_blind_portal_fallback and not warned_unseen:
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
        big_length = cfg.big_length
        if plan.role == ROLE_CHAMPION and cfg.champion_big_length > 0:
            # claudeswarm2 anti-coil: the champion judges pockets as a big dragon (a region
            # about twice its size) so it does not coil in the pearls it is fed
            big_length = cfg.champion_big_length if big_length <= 0 else min(big_length, cfg.champion_big_length)
        base_margin = cfg.trap_fill_margin
        late = 0 < cfg.late_caution_round <= snap.round and snap.length >= cfg.late_caution_length
        if late:
            # claudeswarm4: no late pocket dives by long dragons (each costs a keep-2 split and
            # hands the body to a fresh process): the wider margin, no pearls as room, no farming
            base_margin = max(base_margin, cfg.late_trap_margin)
            occ.pearl_room = False
        margin, cap = trap_limits(snap.length, base_margin + int(snap.length * cfg.trap_fill_ratio),
                                  cfg.trap_fill_cap, big_length, cfg.big_trap_margin_ratio, cfg.big_trap_cap_max)
        need = max(2, snap.length + margin)
        short = snap.length <= cfg.deadend_max_length
        for s, d, dest in open_steps:
            ok, slack, room, count = trap_rank(world, occ, dest, snap.length, margin,
                                               cap, own_tail, cfg.trap_tail_slack, budget)
            areas[d] = (1 if slack >= 0 else 0, room, count)
            if short:
                # claudeswarm4: a dragon too short to split out never enters a static dead
                # end (it cannot turn round in it); it lasts as many turns as the pocket has tiles
                n = dead_end(world, snap.head, dest, cfg.deadend_cap)
                if n:
                    ok = False
                    areas[d] = (0, min(room, n), min(count, n))
            if ok:
                safe_dirs.append(d)
        if budget.over_hard():
            return self._commit(Decision(Move([self._best_local(open_steps, areas, snap.facing, need)]), "budget-hard", steps=steps, areas=areas))
        farm_ok = cfg.farm_enabled and not late and farm.eligible(cfg, snap, plan.role != ROLE_NORMAL)
        if farming or farm_ok:
            # claudeswarm3: into (or on through) a dead end of hot tiles or pearls (cb/farm.py)
            failed = [x for x in open_steps if x[1] not in safe_dirs]
            fsteps = farm.farm_steps(world, snap, failed, cfg, farming, self.gossip)
            if fsteps:
                d, _dest, tiles, _nhot = fsteps[0]
                self.farm_until = snap.round + cfg.farm_memory
                self._farm_claim(next((t for t in tiles if world.hot[t]), -1), snap, True)
                return self._commit(Decision(Move([d]), "farm", steps=steps, areas=areas))
            if farming and not safe_dirs and not any(
                    areas[x[1]][0] or areas[x[1]][2] >= snap.length for x in open_steps):
                # every open step is a pocket that cannot hold us (and none reaches our tail)
                k = farm.farm_split(world, occ, snap, self.body.segments, cfg, budget)
                if k:
                    self.last_split = k
                    self.split_round = snap.round
                    return Decision(Split(k), "farm-split", steps=steps, areas=areas)
        # choose_split compares against cfg.split_cooldown; the small-map rush's shorter
        # cooldown (config.split_cooldown_now) is passed as extra rounds since the split
        cooldown = split_cooldown_now(cfg, snap)
        if self.split_round is None:
            # a dragon of the opening may split at once; a new process (a split child, or a
            # restart) waits the cooldown first
            self.split_round = snap.round - (cooldown if snap.round == 0 else 0)
        split = decoy_split(world, occ, snap, self.body.segments, cfg, threats, open_steps, safe_dirs,
                            [dv.head for dv in dragons.values() if not dv.is_mine and dv.head is not None], budget,
                            cfg.champion_split_min_length if plan.role == ROLE_CHAMPION else None)
        if split:
            self.last_split = split
            self.split_round = snap.round
            return Decision(Split(split), "threat-split", steps=steps, areas=areas)
        if cfg.scarce_units > 0:
            if snap.unit_count > cfg.scarce_units:
                self.small_since = None
            elif self.small_since is None:
                self.small_since = snap.round
        lean = scarce(cfg, snap, self.small_since, world)
        farmer = farming or self.farm_goal_round >= snap.round - 1
        if (not farmer and cfg.farm_fresh_rounds > 0 and snap.round > 0 and snap.length >= 5
                and snap.round - self.born < cfg.farm_fresh_rounds):
            # claudeswarm3: a long split child (a farmer's bulk, most likely) first looks at
            # the map before it splits: it may be a lean farm map
            farmer = True
        if not farmer and 0 < cfg.champion_keep_length <= snap.length and self.gossip is not None:
            # claudeswarm3: the longest dragon we know of (our own claim holds) keeps growing
            champ = self.gossip.champion(snap.round)
            farmer = champ is None or champ[0] == snap.my_id
        if not farmer and cfg.farm_lean_units > 0 and snap.unit_count >= cfg.farm_lean_units:
            # claudeswarm3: on a lean farm map a few long dragons, not a swarm
            farmer = farm.lean_map(cfg, world, self.gossip)
        if (plan.role == ROLE_NORMAL and snap.head not in threats and snap.head not in near and not (lean and snap.length < cfg.scarce_split_min_length)
                and not farmer):
            # the merge's champion and feeders never split voluntarily, nor a dragon whose
            # head a shorter enemy can sprint onto (it would stand still), nor a short
            # dragon of a team that stopped growing (claudeswarm2, swarm.scarce), nor a
            # farmer (claudeswarm3: its length is the corridor's harvest), nor anyone on a
            # lean farm map once the team has cfg.farm_lean_units dragons (farm.lean_map)
            split = choose_split(world, occ, snap, self.body.segments, cfg,
                                 snap.round - self.split_round + cfg.split_cooldown - cooldown, bool(safe_dirs),
                                 budget)
        if split:
            self.last_split = split
            self.split_round = snap.round
            return Decision(Split(split), "split", steps=steps, areas=areas)
        if not safe_dirs:
            # every direction is a pocket: take the roomiest and hope it opens, unless it
            # is too small to hold us and a split saves the rear (split.trapped_split)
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
        if cfg.safety_enabled and enemy_heads and status_by_dir[first_dirs[0]] != SAFE:
            # claudeswarm4: no SAFE survivable step: a 2-step sprint reach beats a tile next
            # to an enemy head (the ladder teams dive from there 73-88% of the time)
            first_dirs = self._least_exposed(first_dirs, steps, near, enemy_heads)
        if (cfg.safety_crowd and len(enemy_heads) >= cfg.safety_crowd_heads
                and 1 + len(occ.team_heads) <= len(enemy_heads)):
            # claudeswarm4: outnumbered in view: back off (75% of the trades the ladder teams
            # started had 2+ of their heads within 3 tiles of ours)
            first_dirs = self._back_off(first_dirs, steps, enemy_heads, world.w, world.h)
        if plan.role == ROLE_CHAMPION and enemy_heads and cfg.champion_guard_cap > 0:
            # claudeswarm1: the champion keeps out of every enemy head's sprint reach
            reach = sprint_threats(dragons, cfg.champion_guard_unknown, cfg.champion_guard_cap)
            if reach:
                dest_of = {d: dest for _, d, dest in steps}
                calm = [d for d in first_dirs if not threatened(dest_of[d], reach, world.w, world.h)]
                if not calm:
                    calm = [d for d in safe_dirs if not threatened(dest_of[d], reach, world.w, world.h)]
                if calm:
                    first_dirs = calm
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
        if plan.space >= 0:
            # claudeswarm2: a feeder that is not dying this turn keeps out of the champion's
            # way (help: a 240-long champion boxed in by waiting teammates split off 2
            # segments a turn for 30 turns)
            dest_of = {d: dest for _, d, dest in steps}
            clear = [d for d in first_dirs
                     if manhattan(dest_of[d], plan.space, world.w, world.h) > cfg.merge_space]
            if clear:
                first_dirs = clear
        forbid = None
        if plan.reserve >= 0:
            forbid = diamond(plan.reserve, cfg.merge_reserve_radius, world.w, world.h)
            if cfg.merge_reserve_steps:
                # claudeswarm2: a feeder never eats the champion's food (it would only drop
                # half of it again), not even in passing, while another first step is open
                dest_of = {d: dest for _, d, dest in steps}
                clean = [d for d in first_dirs
                         if not (dest_of[d] in forbid and pearl_at(world, dest_of[d], snap.round))]
                if clean:
                    first_dirs = clean
        res = bfs(world, occ, snap.head, cfg.bfs_max_nodes, allowed_first=first_dirs,
                  budget=budget, min_nodes=cfg.bfs_min_nodes)
        if budget.over_soft():
            return self._commit(Decision(Move([self._best_local([x for x in open_steps if x[1] in safe_dirs], areas, snap.facing, need)]), "budget-soft", steps=steps, areas=areas))
        spread = None
        if cfg.spread_enabled:
            spread = spread_tables(cfg, snap, team_heads(dragons, snap.my_id, cfg.spread_max_heads))
        frontier = None
        portal_scout = (cfg.portal_explore_value > 0 and cfg.blind_portal_idle_turns > 0 and world.portals
                        and self._blind_ok(snap, enemy_heads))
        if portal_scout:
            # claudeswarm3: a portal whose other end we never saw is worth exploring even
            # in a room that never spawns (stronghold, trauma: the home rooms' only exits)
            tiles = world.unlinked_portal_tiles()
            if tiles:
                frontier = dict.fromkeys(tiles, cfg.portal_explore_value)
        targets = score_targets(world, snap, res, cfg, enemy_heads, status_by_dir,
                                limit=max(1, cfg.target_checks), spread=spread, forbid=forbid,
                                frontier=frontier)
        if (farm_ok and world.hot_tiles and not farming
                and (not targets or targets[0].kind == KIND_EXPLORE or world.hot[targets[0].idx])):
            # claudeswarm3: nothing better to eat: walk to the nearest hot tile (its path
            # ends in a dead end, which the after-path check below would refuse)
            tgt = farm.approach(world, res, snap, cfg, self.gossip)
            if tgt >= 0:
                self.farm_goal_round = snap.round
                self._farm_claim(tgt, snap, False)
                return self._commit(Decision(Move([res.first[tgt]]), "farm-approach", steps=steps, areas=areas))
        if plan.goal >= 0 and not (targets and targets[0].kind == KIND_VISIBLE
                                   and targets[0].dist <= cfg.goal_pearl_detour):
            # claudeswarm1: walk towards the plan's goal (a big enemy to trade), keeping the
            # trap check at the end of the path; a pearl right next to us is eaten first
            tgt = goal_target(res, plan.goal, world.w, world.h)
            if tgt >= 0:
                path = path_to(world, res, tgt)
                if path is not None and (budget.over_soft() or after_path(
                        world, occ, self.body.segments, snap.length, path, margin, cap,
                        cfg.trap_tail_slack, budget)[0]):
                    return self._commit(Decision(Move([res.first[tgt]]), plan.reason, steps=steps, areas=areas))
        if not targets or targets[0].kind == KIND_EXPLORE:
            self.idle_turns += 1
            at_frontier = bool(frontier) and snap.head in frontier
            if cfg.blind_portal_idle_turns > 0 and (at_frontier or self._blind_idle_ok(snap, enemy_heads)):
                # claudeswarm1: a swarm dragon with nothing to eat explores through a portal
                # whose far side is unseen (Config.blind_portal_idle_turns): a linked one
                # leading out of the window, else one whose other end we have never seen
                # (claudeswarm3: at once when it came to the portal frontier for that)
                base = snap.head * 4
                unlinked = [d for d in range(4) if world.nbr[base + d] == NBR_UNLINKED] if not warned_unseen else []
                pick = blind_open[0][1] if blind_open else (unlinked[0] if unlinked else None)
                if pick is not None:
                    self.idle_turns = 0
                    return self._commit(Decision(Move([pick]), "blind-portal", steps=steps, areas=areas))
        else:
            self.idle_turns = 0
        for best in targets:
            if cfg.target_checks <= 0 or budget.over_soft():
                return self._commit(Decision(Move([best.first]), "target", target=best, steps=steps, areas=areas))
            path = path_to(world, res, best.idx)
            if path is None:
                continue
            ok = after_path(world, occ, self.body.segments, snap.length, path, margin,
                            cap, cfg.trap_tail_slack, budget)[0]
            if ok:
                return self._commit(Decision(Move([best.first]), "target", target=best, steps=steps, areas=areas))
            if farm_ok and not farming and farm.pocket_target(world, path, snap, cfg, self.gossip):
                # claudeswarm3: a pearl in a dead end worth farming (the exit split gets us out)
                self.farm_goal_round = snap.round
                return self._commit(Decision(Move([best.first]), "farm-target", target=best, steps=steps,
                                             areas=areas))
        safe_open = [x for x in open_steps if x[1] in safe_dirs]
        reason = "wander" if not targets else "targets-trap"
        return self._commit(Decision(Move([self._best_local(safe_open, areas, snap.facing, need)]), reason, steps=steps, areas=areas))

    def _farm_claim(self, tile: int, snap, inside: bool) -> None:
        """Claims hot tile `tile` for this dragon in the gossip (comms.Gossip.claim_hot;
        sent first while fresh, Gossip.own_claim). No gossip or tile < 0: nothing."""
        gossip = self.gossip
        if gossip is None or tile < 0:
            return
        gossip.note_hot(tile, snap.round)
        gossip.claim_hot(tile, snap.my_id, snap.length, snap.round, inside)
        gossip.own_claim = tile

    def _blind_idle_ok(self, snap, enemy_heads) -> bool:
        """Whether an idle dragon may step through a blind portal this turn (claudeswarm1):
        cfg.blind_portal_idle_turns > 0 and at least that many idle turns in a row, and
        _blind_ok."""
        n = self.cfg.blind_portal_idle_turns
        return 0 < n <= self.idle_turns and self._blind_ok(snap, enemy_heads)

    def _blind_ok(self, snap, enemy_heads) -> bool:
        """The blind-portal conditions but idleness: we are at most
        cfg.blind_portal_max_length long, the team has at least cfg.blind_portal_min_units
        dragons (a death costs little), no enemy head is in view, and the round is before
        the merge (merge_start, when the swarm has one)."""
        cfg = self.cfg
        return (snap.length <= cfg.blind_portal_max_length
                and snap.unit_count >= cfg.blind_portal_min_units and not enemy_heads
                and (not cfg.merge_enabled or snap.round < cfg.merge_start))

    def _least_exposed(self, dirs, steps, near, enemy_heads) -> list:
        """claudeswarm4: the directions of `dirs` whose destination is least exposed to an
        enemy head: not next to one (a 1-step head-on) beats within `near` (a 2-step sprint
        of a head not longer than us) beats both. `steps` are first_steps' (status, d, dest).
        Edge cases: empty `dirs` returns it; the order within a tier is kept."""
        if not dirs:
            return dirs
        nbr = self.world.nbr
        adjacent = set()
        for h in enemy_heads:
            adjacent.update(nbr[h * 4:h * 4 + 4])
        dest_of = {d: dest for _, d, dest in steps}
        tiers = {}
        for d in dirs:
            dest = dest_of[d]
            tiers.setdefault((dest in adjacent, dest in near), []).append(d)
        return tiers[min(tiers)]

    def _back_off(self, dirs, steps, enemy_heads, w: int, h: int) -> list:
        """claudeswarm4: the directions of `dirs` whose destination is farthest (wrapped
        Manhattan, walls ignored) from the nearest of `enemy_heads`; ties keep their order.
        Edge cases: empty `dirs` or no heads returns `dirs`."""
        if not dirs or not enemy_heads:
            return dirs
        dest_of = {d: dest for _, d, dest in steps}
        score = {d: min(manhattan(dest_of[d], e, w, h) for e in enemy_heads) for d in dirs}
        best = max(score.values())
        return [d for d in dirs if score[d] == best]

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
