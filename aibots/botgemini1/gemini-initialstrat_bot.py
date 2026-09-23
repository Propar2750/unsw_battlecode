import helper as unswbc
from helper import Direction, EdgeType
import collections

class SabalBot:
    def get_safe_directions(self, ct: unswbc.Controller) -> list[Direction]:
        """Returns valid directions avoiding kelp and known dragon segments."""
        safe = []
        here = ct.get_position()
        here_tile = ct.get_tile(here)
        if not here_tile:
            return safe
            
        for d in Direction.get_direction_list():
            edge = here_tile.get_edge(d)
            # Passable edge check (includes open tiles and portals)[cite: 7, 8]
            if edge and edge.is_passable():
                nxt_pos = here.add_dir(d)
                nxt_tile = ct.get_tile(nxt_pos)
                
                if nxt_tile:
                    dragon = nxt_tile.get_dragon()
                    if dragon is None:
                        safe.append(d)
                else:
                    # Assume safe if outside 7x7 vision
                    safe.append(d)
        return safe

    def manhattan_distance(self, p1, p2, w: int, h: int) -> int:
        """Calculates wrapped Manhattan distance."""
        dx = min(abs(p1.x - p2.x), w - abs(p1.x - p2.x))
        dy = min(abs(p1.y - p2.y), h - abs(p1.y - p2.y))
        return dx + dy

    def get_best_dir_towards(self, ct: unswbc.Controller, start_pos, target_pos, safe_dirs: list[Direction], w: int, h: int):
        """Greedy step towards target using safe directions."""
        if not safe_dirs:
            return None
        return min(safe_dirs, key=lambda d: self.manhattan_distance(start_pos.add_dir(d), target_pos, w, h))

    def bfs_sprint_path(self, ct: unswbc.Controller, start_pos, target_pos, initial_stamina: int, w: int, h: int):
        """
        Pathfinding for sprint attacks.
        Incorporates Pearl-Assisted Sprinting (eating pearls mid-sprint to extend range)[cite: 5].
        """
        queue = collections.deque([(start_pos, [], initial_stamina)])
        visited = set([(start_pos.x, start_pos.y)])

        while queue:
            curr_pos, path, stamina = queue.popleft()

            if curr_pos.x == target_pos.x and curr_pos.y == target_pos.y:
                return path

            if stamina <= 0:
                continue

            tile = ct.get_tile(curr_pos)
            if not tile:
                continue

            for d in Direction.get_direction_list():
                edge = tile.get_edge(d)
                if not edge or not edge.is_passable():
                    continue

                nxt_pos = curr_pos.add_dir(d)
                if (nxt_pos.x, nxt_pos.y) in visited:
                    continue

                nxt_tile = ct.get_tile(nxt_pos)
                next_stamina = stamina - 1

                if nxt_tile:
                    dragon = nxt_tile.get_dragon()
                    # Blocked by dragon segments unless it's the target enemy head
                    if dragon and not (nxt_pos.x == target_pos.x and nxt_pos.y == target_pos.y):
                        continue
                    
                    # Pearl-assisted sprint extension (+1 stamina upon eating mid-sprint)[cite: 5]
                    if nxt_tile.has_pearl():
                        next_stamina += 1

                visited.add((nxt_pos.x, nxt_pos.y))
                queue.append((nxt_pos, path + [d], next_stamina))

        return None

    def execute_turn(self, ct: unswbc.Controller, game: unswbc.Game) -> None:
        my_head = ct.get_position()
        my_len = ct.get_length()
        w, h = game.get_map_size()
        turn = game.get_round_num()

        # 1. Parse 7x7 Vision
        pearls = []
        enemies = []
        
        for tile in ct.get_tiles():
            if tile.has_pearl() or (0 < tile.get_pearl_time() <= my_len):
                pearls.append(tile)
                
            dragon = tile.get_dragon()
            if dragon and dragon.get_team() != ct.get_team() and dragon.is_head():
                e_id = dragon.get_id()
                e_len = sum(1 for t in ct.get_tiles() if t.get_dragon() and t.get_dragon().get_id() == e_id)
                enemies.append((dragon, tile.get_position(), e_len))

        # 2. Trap Defense (Kelp Prison / Portal Escape)
        safe_dirs = self.get_safe_directions(ct)
        if not safe_dirs:
            if my_len >= 4 and ct.get_unit_count() < game.get_unit_limit():
                ct.set_indicator_string("TRAPPED: SAVING TAIL")
                ct.do_split(my_len - 2)
            return

        # 3. Dynamic Goal Deciding (Re-evaluates every turn)
        best_goal = None
        best_weight = -1.0

        # 3a. Pearl Weightage
        for p_tile in pearls:
            dist = self.manhattan_distance(my_head, p_tile.get_position(), w, h)
            turns_to_reach = max(dist, p_tile.get_pearl_time())
            if turns_to_reach == 0:
                turns_to_reach = 1
            
            w_pearl = 1.0 / turns_to_reach
            if w_pearl > best_weight:
                best_weight = w_pearl
                best_goal = ('pearl', p_tile.get_position())

        # 3b. Enemy Sprint Attack Weightage (Prioritized over pearls)
        if turn < 475:
            for e_dragon, e_pos, e_len in enemies:
                dist = self.manhattan_distance(my_head, e_pos, w, h)
                turns_to_reach = dist if dist > 0 else 1
                
                # Higher weight multiplier for elimination
                w_enemy = (1.5 * e_len) / turns_to_reach
                
                if w_enemy > best_weight:
                    worst_case_dist = dist + 1
                    sprint_path = self.bfs_sprint_path(ct, my_head, e_pos, my_len - 1, w, h)
                    
                    best_weight = w_enemy
                    best_goal = ('enemy', e_pos, worst_case_dist, sprint_path)

        # 4. Goal Execution
        if best_goal:
            if best_goal[0] == 'enemy':
                target_pos = best_goal[1]
                worst_dist = best_goal[2]
                sprint_path = best_goal[3]

                if sprint_path and len(sprint_path) <= my_len - 1:
                    # Worst-case kamikaze split
                    required_len = worst_dist + 2
                    excess = my_len - required_len
                    
                    if excess >= 2 and ct.get_unit_count() < game.get_unit_limit():
                        ct.set_indicator_string(f"KAMIKAZE PREP: {excess}")
                        ct.do_split(excess)
                        return
                    else:
                        ct.set_indicator_string("SPRINT KILL")
                        ct.make_moves(sprint_path)
                        return
                else:
                    next_dir = self.get_best_dir_towards(ct, my_head, target_pos, safe_dirs, w, h)
                    if next_dir:
                        ct.make_move(next_dir)
                        return

            elif best_goal[0] == 'pearl':
                target_pos = best_goal[1]
                next_dir = self.get_best_dir_towards(ct, my_head, target_pos, safe_dirs, w, h)
                if next_dir:
                    ct.make_move(next_dir)
                    return

        # 5. Default Exploration
        if safe_dirs:
            ct.make_move(safe_dirs[0])


def main() -> None:
    bot = SabalBot()
    ct, game = unswbc.init()

    while unswbc.update(ct, game):
        bot.execute_turn(ct, game)
        unswbc.end_turn()

if __name__ == "__main__":
    main()