"""Persistent local policy. Each choice is rechecked before committing memory."""
from time import perf_counter
from body import reconcile
from mapping import Map
from model import Action, Budget
from physics import preflight
from search import (ordinary, sprints, goal_field, local_goal_field, continuation,
                    local_space, basic_score, space_score)
from tactics import Threats
from population import proposals, observe_friends, thresholds, emergency
from comms import receive, choose as choose_sonar
from combat import immediate_attacks, approach_scores, split_attacks, head_split_attack, distances
from navigation import releases, space, score_space, closes_friend
from routes import score_routes
from pockets import evaluate as evaluate_pockets
from forage import rank as rank_forage
from economy import choose as choose_economy
from config import (TURN_SECONDS, FIRST_TURN_SECONDS, LONG_FIRST_TURN_SECONDS, LAST_ROUND, SEARCH_NODES,
                    EXPAND_UNTIL, SONAR_ENABLED, ATTACKS_ENABLED, TIME_AWARE_FORAGE, SIMPLE_ECONOMY, DEBUG, HEAD_SPLIT_ATTACKS, PORTAL_SCOUTING, ATTACK_MISSION_TURNS)


class Bot:
    def __init__(self):
        self.world = None
        self.predicted = None
        self.pending_unknown = None
        self.previous_goal = None
        self.previous_enemy = None
        self.recent_friends = {}
        self.recent_enemies = {}
        self.hints = {}
        self.history = []
        self.grower = False
        self.last_reason = "init"
        self.last_stats = {}
        self.fallback = Action((0,), intent="forced")
        self.current_body = None
        self.portal_ratings = {}
        self.scouted_portals = {}
        self.attack_mission = None
        self.mission_status = "none"

    def decide(self, snapshot, started=None):
        started = perf_counter() if started is None else started
        first_limit = LONG_FIRST_TURN_SECONDS if snapshot.length > 64 else FIRST_TURN_SECONDS
        budget = Budget(started, first_limit if self.world is None else TURN_SECONDS,
                        SEARCH_NODES)
        if self.world is None:
            self.world = Map(snapshot.w, snapshot.h)
        world = self.world
        world.update(snapshot)
        prediction = self.predicted
        if self.pending_unknown is not None:
            old_round, old_body = self.pending_unknown
            if snapshot.round == old_round + 1 and snapshot.length in (len(old_body), len(old_body) + 1):
                prediction = ((snapshot.head,) + old_body)[:snapshot.length]
            self.pending_unknown = None
        body = reconcile(snapshot, world, prediction)
        self.current_body = body
        candidates, uncertain, trades = ordinary(world, snapshot, body)
        # A valid fallback exists before optional strategy work. It is not printed
        # yet: the judge discards all unflushed turn output on a timeout.
        if candidates:
            candidates.sort(key=lambda c: len(c.result.body), reverse=True)
            self.fallback = candidates[0].action
        elif uncertain:
            self.fallback = uncertain[0].action
        elif trades:
            self.fallback = trades[0].action
        else:
            # If death is unavoidable, do not also kill a friendly head.
            direction = snapshot.facing
            for d in range(4):
                dest, _ = world.transition(snapshot.head, d)
                part = snapshot.parts.get(dest)
                if part is None or not part[2] or part[1] != snapshot.team:
                    direction = d
                    break
            self.fallback = Action((direction,), intent="forced")

        # The economy search already scores food. Do not spend its time allowance
        # building a second food field which is only used by the rescue pipeline.
        observe_friends(snapshot, self.recent_friends)
        receive(snapshot, self.hints)
        if snapshot.length >= 12 and snapshot.round > EXPAND_UNTIL:
            self.grower = True
        if snapshot.length < 8:
            self.grower = False
        grower = self.grower or (snapshot.round >= 350 and snapshot.length >= 8)
        threats = Threats(world, snapshot, budget, self.recent_enemies)
        foreign_release = releases(snapshot, threats.chains, world)
        if self.attack_mission is not None:
            mission_move = self.follow_attack(snapshot,body,threats,foreign_release,candidates,budget)
            if mission_move is not None:
                return self.commit(snapshot,body,mission_move,"attack mission")
        if ATTACKS_ENABLED:
            # Drop access can add at most three units; the alternative costs at
            # least eight. Skip body A* when even that upside cannot justify it.
            eligible = {did for did,(_,team,_) in threats.heads.items()
                        if team != snapshot.team and threats.trade_value(snapshot,did,grower) > 5}
            if eligible:
                trades.extend(immediate_attacks(world,snapshot,body,grower,budget,eligible=eligible))
        if snapshot.round == LAST_ROUND:
            # There is no next round to escape into. Keep the longest safe result;
            # future-room penalties must not split a living champion on turn 499.
            clear = [c for c in candidates if c.result.body[0] not in threats.danger]
            if clear:
                polite = [c for c in clear if not closes_friend(world,snapshot,body,c.result.body)]
                clear = polite or clear
                best = max(clear,key=lambda c:(len(c.result.body),-threats.at(c.result.body[0])))
                if ATTACKS_ENABLED:
                    attack = self.profitable_attack(snapshot,grower,threats,trades,best)
                    if attack is not None:
                        return self.commit(snapshot,body,attack,"final profitable trade")
                return self.commit(snapshot,body,best,"final length")
        staged_attack = (head_split_attack(world,snapshot,body,threats,budget)
                         if ATTACKS_ENABLED and HEAD_SPLIT_ATTACKS else None)
        if SIMPLE_ECONOMY and snapshot.round < LAST_ROUND:
            economy = choose_economy(world,snapshot,body,candidates,threats,foreign_release,
                                     self.recent_friends,grower,budget)
            if economy is not None:
                if ATTACKS_ENABLED:
                    attack = self.profitable_attack(snapshot,grower,threats,trades,economy)
                    if attack is not None:
                        return self.commit(snapshot,body,attack,"profitable sprint trade")
                if staged_attack is not None:
                    opportunity = 8+11*max(0,len(economy.result.body)-snapshot.length)
                    if staged_attack.score > opportunity:
                        return self.commit(snapshot,body,staged_attack,"stage head attacker")
                scout = self.portal_scout(snapshot,body,uncertain,economy,grower)
                if scout is not None:
                    return self.commit(snapshot,body,scout,"portal scout")
                if budget.available(.030):
                    world.update_symmetry(budget)
                return self.commit(snapshot,body,economy,"economy split" if economy.action.child else "economy")
        field, owners = local_goal_field(world, snapshot, body, self.previous_goal, budget)
        if budget.available(.030):
            world.update_symmetry(budget)
        visits = {c: self.history.count(c) for c in set(self.history)}
        # Safety gets first use of the remaining work budget, before resource BFS.
        for candidate in candidates:
            candidate.score = basic_score(candidate, world, snapshot, threats, field, grower, visits)
            candidate.goal = owners.get(candidate.result.body[0])
            if snapshot.round < LAST_ROUND and candidate.space_metrics is not None:
                # Economy may decline after caching a cramped-space warning.
                # basic_score resets its score, so carry that warning forward.
                candidate.score += score_space(candidate.space_metrics,len(candidate.result.body))
            if snapshot.round < LAST_ROUND and budget.available(.010):
                candidate.depth, candidate.exits = continuation(
                    world, snapshot, candidate.result, budget, depth=2, threats=threats)
                candidate.score += 1.5 * candidate.exits
                if candidate.depth == 0:
                    candidate.score -= 70
                elif candidate.depth == 1:
                    candidate.score -= 22
                if budget.available(.012) and candidate.space_metrics is None:
                    metrics = space(world, snapshot, candidate.result.body, candidate.result.eaten,
                                    foreign_release, threats.space_danger, budget)
                    candidate.area = metrics[0]
                    candidate.space_metrics = metrics
                    candidate.score += score_space(metrics, len(candidate.result.body))
            candidate.score -= 60 * closes_friend(world, snapshot, body, candidate.result.body)

        viable = any(c.depth >= 2 for c in candidates)
        rescue = (not candidates or all(c.depth == 0 for c in candidates)
                  or all(c.result.body[0] in threats.danger for c in candidates))
        if rescue:
            # Even a grower/last dragon may trade when no credible move was
            # found. This is rescue, independent of the voluntary attack flag.
            trades.extend(immediate_attacks(world,snapshot,body,grower,budget,forced=True))
        splits = []
        target, _ = thresholds(snapshot)
        if (snapshot.round <= EXPAND_UNTIL and snapshot.units < target) or rescue:
            splits = proposals(world, snapshot, body, threats, self.recent_friends,
                               grower, rescue, budget)
            if splits and snapshot.round <= EXPAND_UNTIL and not rescue:
                return self.commit(snapshot, body, max(splits, key=lambda c: c.score), "opening split")

        if TIME_AWARE_FORAGE:
            rank_forage(world, snapshot, body, candidates, threats, foreign_release, budget)
        if not TIME_AWARE_FORAGE and budget.available(.022):
            extended, extended_owners = goal_field(world, snapshot, body, threats,
                                                  self.previous_goal, self.hints, budget)
            for candidate in candidates:
                endpoint = candidate.result.body[0]
                improvement = max(0, extended.get(endpoint, 0) - field.get(endpoint, 0))
                change = improvement * (.15 if endpoint in candidate.result.eaten else 1)
                candidate.score += change
                candidate.resource_value += change
            for cell, value in extended.items():
                if value > field.get(cell, 0):
                    field[cell], owners[cell] = value, extended_owners[cell]
            for candidate in candidates:
                candidate.goal = owners.get(candidate.result.body[0])

        score_routes(world, snapshot, candidates, threats, foreign_release, budget)
        self.portal_ratings = evaluate_pockets(world, snapshot, candidates, budget)

        if budget.available(.015):
            extra, extra_trades = sprints(world, snapshot, body, candidates, budget)
            trades.extend(extra_trades)
            for candidate in extra:
                candidate.score = basic_score(candidate, world, snapshot, threats, field, grower, visits)
                candidate.goal = owners.get(candidate.result.body[0])
            # Sprint candidates must earn their cost or rescue a threatened endpoint.
            baseline = max((c.score for c in candidates), default=-1000)
            extra = sorted(extra, key=lambda c: c.score, reverse=True)
            for candidate in extra[:5]:
                if not budget.available(.009):
                    break
                if viable and candidate.score < baseline - 5:
                    continue
                candidate.depth, candidate.exits = continuation(
                    world, snapshot, candidate.result, budget, depth=2, threats=threats)
                candidate.score += 1.5 * candidate.exits
                if candidate.depth == 0:
                    candidate.score -= 70
                elif candidate.depth == 1:
                    candidate.score -= 22
                if budget.available(.010):
                    metrics = space(world, snapshot, candidate.result.body, candidate.result.eaten,
                                    foreign_release, threats.space_danger, budget)
                    candidate.area = metrics[0]
                    candidate.space_metrics = metrics
                    candidate.score += score_space(metrics, len(candidate.result.body))
                candidate.score -= 60 * closes_friend(world, snapshot, body, candidate.result.body)
                candidates.append(candidate)

        if not splits and budget.available(.013):
            splits = proposals(world, snapshot, body, threats, self.recent_friends,
                               grower, rescue, budget)
        if not rescue and ATTACKS_ENABLED:
            candidates.extend(split_attacks(world, snapshot, body, threats, budget))
        if staged_attack is not None:
            candidates.append(staged_attack)
        candidates.extend(splits)
        if not splits and rescue:
            last_resort_split = emergency(world, snapshot, body)
            if last_resort_split is not None:
                candidates.append(last_resort_split)
        if ATTACKS_ENABLED:
            approach_scores(world, snapshot, body, candidates, grower, budget, self.previous_enemy)
        candidates.sort(key=lambda c: c.score, reverse=True)
        # Spend spare work on longer continuations and a capped pocket warning.
        for candidate in candidates[:3]:
            if candidate.action.child or snapshot.round >= LAST_ROUND:
                continue
            if not budget.available(.008):
                break
            depth, exits = continuation(world, snapshot, candidate.result, budget,
                                         depth=4, threats=threats)
            candidate.depth = max(candidate.depth, depth)
            if depth >= 3:
                candidate.score += 3
            if not candidate.area and budget.available(.006):
                metrics = space(world, snapshot, candidate.result.body, candidate.result.eaten,
                                foreign_release, threats.space_danger, budget)
                candidate.area = metrics[0]
                candidate.space_metrics = metrics
                candidate.score += score_space(metrics, len(candidate.result.body))

        # Trades are a separate intentional class: no friendly head can enter it.
        credible_clear = any(not c.action.child and c.depth >= 2 and c.space_metrics
                             and score_space(c.space_metrics,len(c.result.body)) >= 0
                             and c.result.body[0] not in threats.danger for c in candidates)
        if credible_clear:
            for c in candidates:
                if c.action.child and c.action.intent in ("rescue","uncertain rescue"):
                    c.score -= 1000  # absolute rescued length must not beat a credible escape
                if not c.action.child and c.result.body[0] in threats.danger:
                    c.score -= 1000  # food cannot override an available credible clear route
        best = max(candidates, key=lambda c: c.score, default=None)
        # An unverified emergency split only postpones a blocked parent's turn;
        # it must not suppress a certain enemy removal when no checked escape
        # or viable descendant exists. A cutoff (depth -1) is not a death proof.
        credible = [c for c in candidates if c.depth >= 1]
        moves = [c for c in candidates if not c.action.child]
        doomed_moves = not moves or all(c.depth == 0 for c in moves)
        forced = not credible and doomed_moves
        salvage = (best.rescue_lengths if best and best.action.child and doomed_moves
                   and len(best.rescue_lengths) == 1 and snapshot.units > 1 else ())
        unique_trades = {}
        for candidate in trades:
            victim = candidate.result.victim
            previous = unique_trades.get(victim)
            if previous is None or len(candidate.action.moves) < len(previous.action.moves):
                unique_trades[victim] = candidate
        for candidate in unique_trades.values():
            if not ATTACKS_ENABLED and not forced and not salvage:
                continue
            if forced:
                # All these commands have exact per-step legality up to the
                # enemy head. Prefer removing more enemy length, with a shorter
                # route breaking ties; never include friendly heads.
                candidate.score = 100 + threats.bounds.get(candidate.result.victim,0) - .1*len(candidate.action.moves)
                if best is None or candidate.score > best.score:
                    best = candidate
                continue
            if salvage:
                # The parent is already lost in this scenario. Compare enemy
                # removal with the one small piece that splitting could save,
                # rather than pretending the whole original dragon survives.
                from config import LENGTH_VALUE
                removal = LENGTH_VALUE*threats.bounds.get(candidate.result.victim,0)
                if removal > LENGTH_VALUE*sum(salvage)+8:
                    candidate.score = 100 + removal - .1*len(candidate.action.moves)
                    if best.action.child or candidate.score > best.score:
                        best = candidate
                continue
            candidate.score = (threats.trade_value(snapshot, candidate.result.victim, grower, forced,
                                                   world, candidate.result.body)
                               - .1 * len(candidate.action.moves))
            if candidate.score > -900 and (best is None or candidate.score > best.score + 8):
                best = candidate
        if best is not None:
            self.last_stats = {"nodes": SEARCH_NODES - budget.nodes,
                               "depth": best.depth, "score": round(best.score, 2)}
            return self.commit(snapshot, body, best,
                               "split" if best.action.child else best.action.intent)
        if uncertain:
            # One step only, no assumption about unseen portal occupancy or body.
            return self.commit(snapshot, body, uncertain[0], "unknown exit gamble")
        self.predicted = None
        self.previous_goal = None
        self.last_reason = "forced loss: no surviving action found"
        return self.fallback, None

    def portal_scout(self,snapshot,body,uncertain,alternative,grower):
        """Bounded intentional fog gamble by expendable short collectors only."""
        from mapping import PORTAL
        if (not PORTAL_SCOUTING or grower or len(body)>4 or snapshot.units<3 or snapshot.round>=350
                or alternative.action.child or len(alternative.result.body)>len(body)):
            return None
        if alternative.plan is not None and alternative.plan.value >= .18:
            return None  # do not abandon a nearby credible food route for fog
        for candidate in uncertain:
            d = candidate.action.moves[0]
            slot = snapshot.head*4+d
            if self.world.edge[slot] != PORTAL:
                continue
            dest = self.world.nbr[slot]
            if dest >= 0 and all(self.world.edge[4*dest+d] for d in range(4)):
                if sum(n>=0 or n==-2 for n in self.world.nbr[4*dest:4*dest+4])<=1:
                    continue  # a remembered cul-de-sac is not fresh exploration
            pid = self.world.portal_id[slot]
            if snapshot.round-self.scouted_portals.get(pid,-1000)<32:
                continue
            # Reproducible diversity instead of making every collector take the
            # same blind portal. No assumption about hidden exit occupancy.
            if (snapshot.id*7+pid*3+snapshot.round)%4:
                continue
            self.scouted_portals[pid] = snapshot.round
            return candidate
        return None

    def follow_attack(self,snapshot,body,threats,foreign_release,candidates,budget):
        """Execute the retained target mission before any economy/goal planning.

        Remembering an assignment does not make a stale route legal. Partial
        target size is an estimate; observed splits/shrinkage revoke that estimate.
        """
        mission = self.attack_mission
        did,until,last_head,estimate = mission
        target = threats.heads.get(did)
        if not ATTACKS_ENABLED or snapshot.units <= 1 or snapshot.round > until or target is None:
            self.attack_mission = None
            self.mission_status = "expired or target unavailable"
            return None
        head,team,_ = target
        visible = threats.bounds.get(did,0)
        chain,complete = threats.chains.get(did,((),False))
        if complete or head == last_head:
            estimate = visible  # stationary parent may have split while we waited
        else:
            # No hidden true-length oracle: retain only a short-lived, discounted
            # estimate while its head moves. A hidden split+sprint can still fool it.
            estimate = max(visible,estimate-2)
        if team == snapshot.team or estimate <= len(body):
            self.attack_mission = None
            self.mission_status = "target no longer worth sacrifice"
            return None
        self.attack_mission = (did,until,head,estimate)
        attacks = immediate_attacks(self.world,snapshot,body,False,budget,
                                    forced=True,eligible={did})
        if attacks:
            self.mission_status = "verified kill route"
            return min(attacks,key=lambda c:len(c.action.moves))
        # A bounded safe pursuit is allowed; a food goal cannot replace the
        # assignment. Missing funding, blocked routes, lost heads or expiry cancel.
        if snapshot.round < until and budget.available(.015):
            field = distances(self.world,snapshot,head)
            old = field.get(body[0],999)
            choices = []
            for c in candidates:
                dest = c.result.body[0]
                if dest in threats.danger or field.get(dest,999) >= old:
                    continue
                depth,_ = continuation(self.world,snapshot,c.result,budget,depth=2,threats=threats)
                if depth < 2:
                    continue
                metrics = space(self.world,snapshot,c.result.body,c.result.eaten,
                                foreign_release,threats.space_danger,budget)
                if score_space(metrics,len(c.result.body)) < 0:
                    continue
                c.attack_target = did
                choices.append(c)
            if choices:
                self.mission_status = "pursuing retained target"
                return min(choices,key=lambda c:field[c.result.body[0]])
        self.attack_mission = None
        self.mission_status = "no safe attack continuation"
        return None

    def profitable_attack(self,snapshot,grower,threats,trades,alternative):
        """Compare proven enemy removal with the forgone economy action.

        A pearl on the attack path funds steps in physics, not a separate food
        action that can win priority and cancel an otherwise profitable attack.
        """
        from config import LENGTH_VALUE
        opportunity = 8 + LENGTH_VALUE*max(0,len(alternative.result.body)-snapshot.length)
        if alternative.plan is not None and alternative.goal not in alternative.result.eaten:
            opportunity += LENGTH_VALUE*alternative.plan.value
        if alternative.action.child:
            opportunity += 6  # forgone collector; no arbitrary enemy length gate
        best,value = None,opportunity
        for trade in trades:
            score = threats.trade_value(snapshot,trade.result.victim,grower,False,
                                        self.world,trade.result.body)
            score -= .1*len(trade.action.moves)
            if score > value:
                best,value = trade,score
                trade.score = score
        return best

    def commit(self, snapshot, body, candidate, reason):
        if DEBUG:
            self.last_stats = {"length":snapshot.length,"depth":candidate.depth,"goal":candidate.goal,
                               "space":candidate.space_metrics,"score":round(candidate.score,2)}
        checked = preflight(self.world, snapshot, body, candidate.action)
        accepted = (checked.safe or (checked.status == "trade" and candidate.action.intent == "trade")
                    or (checked.status == "unknown" and candidate.action.intent == "unknown"
                        and len(candidate.action.moves) == 1))
        if not accepted:
            candidate.action = self.fallback
            checked = preflight(self.world, snapshot, body, self.fallback)
            reason = "preflight fallback"
        if accepted and checked.safe and candidate.action.intent == "stage head attacker":
            target = candidate.attack_target
            parts = [(c,p) for c,p in snapshot.parts.items() if p[0] == target and p[1] != snapshot.team]
            head = next((c for c,p in parts if p[2]),None)
            if head is not None:
                self.attack_mission = (target,snapshot.round+ATTACK_MISSION_TURNS,head,len(parts))
                self.mission_status = "assigned parent attacker"
                self.previous_goal = None
        elif not checked.safe or not accepted:
            self.attack_mission = None
        self.predicted = checked.body if checked.safe else None
        self.pending_unknown = ((snapshot.round, body)
                                if checked.status == "unknown" and len(candidate.action.moves) == 1 else None)
        self.previous_goal = candidate.goal if checked.safe else None
        self.previous_enemy = candidate.attack_target if checked.safe else None
        if checked.safe:
            self.history.append(checked.body[0])
            self.history = self.history[-16:]
        self.last_reason = reason
        message = choose_sonar(self.world, snapshot, checked) if SONAR_ENABLED else None
        return candidate.action, message
