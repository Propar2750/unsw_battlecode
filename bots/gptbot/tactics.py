"""Conservative local threats and deliberately restrictive mutual-death trades."""
from collections import deque
from time import perf_counter
from config import THREAT_STEPS, LAST_ROUND, CALM_SPACE, LENGTH_VALUE, ENEMY_REMOVAL_VALUE
from navigation import visible_chains


class Threats:
    def __init__(self, world, snapshot, budget, remembered=None):
        self.risk, self.bounds, self.heads = {}, {}, {}
        self.danger = set()
        self.space_danger = set()
        self.chains = visible_chains(world, snapshot)
        self.friends = {}
        for cell, part in snapshot.parts.items():
            dragon_id, team, is_head, direction = part
            self.bounds[dragon_id] = self.bounds.get(dragon_id, 0) + 1
            if is_head:
                self.heads[dragon_id] = (cell, team, direction)
            if team == snapshot.team and dragon_id != snapshot.id:
                self.friends[dragon_id] = self.bounds[dragon_id]
        # Always cover every visible enemy's immediate reach before spending
        # optional work on longer attacks; a budget cutoff must not omit a head.
        for dragon_id, (head, team, _) in self.heads.items():
            if team == snapshot.team or (snapshot.round >= LAST_ROUND and dragon_id < snapshot.id):
                continue
            for d in range(4):
                destination = world.nbr[head*4+d]
                part = snapshot.parts.get(destination)
                if destination >= 0 and (part is None or part[0] == snapshot.id or part[2]):
                    self.danger.add(destination)
                    self.risk[destination] = 24
        # A future flood should not assume every enemy chooses every adjacent
        # tile. On crowded small boards, only constrained heads block that
        # forecast. Immediate move risk above remains conservative for ALL IDs.
        for did,(head,team,_) in self.heads.items():
            if did == snapshot.id:
                continue
            options = [world.nbr[4*head+d] for d in range(4)
                       if world.nbr[4*head+d] == -2 or
                       (world.nbr[4*head+d] >= 0 and world.nbr[4*head+d] not in snapshot.parts)]
            if not CALM_SPACE or snapshot.w*snapshot.h > 400 or len(options) <= 1:
                self.space_danger.update(c for c in options if c >= 0)
        queue, visited = deque(), {}
        deadline = min(budget.deadline-.025,perf_counter()+.006)
        for dragon_id, (head, team, _) in sorted(self.heads.items()):
            if team == snapshot.team:
                continue
            if remembered is not None:
                remembered[dragon_id] = (snapshot.round, head)
            # Both ID orders act before our NEXT turn; lower IDs act next round.
            if snapshot.round >= LAST_ROUND and dragon_id < snapshot.id:
                continue
            visited[dragon_id] = {head}
            chain, complete = self.chains.get(dragon_id, ((), False))
            max_steps = THREAT_STEPS
            if complete and len(chain) == 2:
                adjacent_pearl = any(world.nbr[head*4+d] in snapshot.tiles
                                     and snapshot.tiles[world.nbr[head*4+d]][0]
                                     for d in range(4))
                if not adjacent_pearl:
                    max_steps = 1
            queue.append((dragon_id,head,0,max_steps))
        expanded = 0
        while queue and expanded < 160 and perf_counter() < deadline and budget.available(.025):
            dragon_id,cell,dist,max_steps = queue.popleft()
            expanded += 1
            if dist == max_steps:
                continue
            seen = visited[dragon_id]
            for d in range(4):
                dest = world.nbr[4*cell+d]
                if dest < 0 or dest in seen:
                    continue
                part = snapshot.parts.get(dest)
                if dist == 0 and part and part[0] == dragon_id:
                    continue
                if part and part[0] not in (snapshot.id, dragon_id) and not part[2]:
                    continue
                seen.add(dest)
                distance = dist+1
                penalty = (0,24,8,3,1.5,.8,.4)[distance]
                self.risk[dest] = max(self.risk.get(dest,0),penalty)
                if not part or part[0] in (snapshot.id,dragon_id):
                    queue.append((dragon_id,dest,distance,max_steps))
        if remembered is not None:
            for dragon_id, (when, head) in tuple(remembered.items()):
                age = snapshot.round - when
                if age > 3:
                    del remembered[dragon_id]
                elif age > 0 and not (snapshot.round >= LAST_ROUND and dragon_id < snapshot.id):
                    # An old head position is a cloud of possibilities, not a
                    # stationary obstacle. Low bounded penalty, vanishing in 3 turns.
                    for cell in snapshot.tiles:
                        if perf_counter() >= deadline+.002 or not budget.available(.025):
                            break
                        if world.distance(head, cell) <= THREAT_STEPS + age:
                            self.risk[cell] = max(self.risk.get(cell, 0), 1.5 * (4 - age))

    def at(self, cell):
        return self.risk.get(cell, 0.0)

    def trade_value(self, snapshot, victim, grower=False, forced=False, world=None, death_body=()):
        if snapshot.units <= 1:
            return -1000 if not forced else -100
        lower_bound = self.bounds.get(victim, 0)
        if grower or lower_bound <= snapshot.length:
            return -1000 if not forced else -20
        # Compare observed surviving leaders, without treating local visibility
        # as a census or declaring the victim its team's last dragon.
        friend = max((self.bounds.get(did,0) for did,(_,team,_) in self.heads.items()
                      if team == snapshot.team and did != snapshot.id),default=0)
        enemy = max((self.bounds.get(did,0) for did,(_,team,_) in self.heads.items()
                     if team != snapshot.team and did != victim),default=0)
        finish = max(0,min(1,(snapshot.round-350)/149))
        own_value = snapshot.length * (1 + finish * (friend < snapshot.length))
        # Losing our whole original dragon already includes sprint expenditure;
        # do not charge its burned tail a second time. More surviving collectors
        # reduce the replacement cost. Values use the same segment unit as food.
        enemy_heads = sum(team != snapshot.team for _,team,_ in self.heads.values())
        replacement = (8 + .35*LENGTH_VALUE*snapshot.length)/(snapshot.units-1)
        crowd_cost = .25*LENGTH_VALUE*snapshot.length*max(0,enemy_heads-1)
        value = ENEMY_REMOVAL_VALUE*lower_bound - LENGTH_VALUE*own_value - replacement - crowd_cost
        if friend and friend >= enemy and lower_bound > enemy:
            value += 2
        if snapshot.round >= 350 and friend < snapshot.length:
            value -= 2
        if world is not None:
            # Use the actual pre-collision body after sprint expenditure. A
            # partial enemy chain proves only its head drop, not segment parity.
            drops = [c for c in death_body[::2] if c >= 0]
            chain,complete = self.chains.get(victim,((),False))
            if chain:
                drops += list(chain[::2] if complete else chain[:1])
            recovery = 0
            survivors = [(head,team,did) for did,(head,team,_) in self.heads.items()
                         if did not in (victim,snapshot.id)]
            for cell in drops[:16]:
                if survivors:
                    _,team,_ = min(survivors,key=lambda item:(world.distance(item[0],cell),item[2]))
                    recovery += 1 if team == snapshot.team else -1
            value += max(-3,min(3,recovery*.25))
        return value

    def competition(self, world, snapshot, cell, our_eta):
        """Soft race discount. Geometry is not a verified ETA through portals."""
        penalty = 0.0
        for dragon_id, (head, team, _) in self.heads.items():
            if dragon_id == snapshot.id:
                continue
            distance = world.distance(head, cell)
            if distance < our_eta or (distance == our_eta and dragon_id < snapshot.id):
                penalty = max(penalty, 0.45 if team == snapshot.team else 0.30)
        return penalty
