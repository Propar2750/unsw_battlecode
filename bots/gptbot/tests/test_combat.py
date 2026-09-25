import time
import unittest
from unittest.mock import patch
from support import scene
from combat import immediate_attacks, approach_scores, split_attacks
from tactics import Threats
from model import Budget
from physics import move, preflight
from search import ordinary


def enemy_parts(cells, did=1):
    return {cell: (did, "B", i == 0, 1) for i, cell in enumerate(cells)}


class CombatTests(unittest.TestCase):
    def test_removing_enemy_has_priority_over_equal_net_food_gain(self):
        from policy import Bot
        # Sacrifice three to remove four (net one), versus growing by one.
        w,s,b=scene((60,59,58),pearls=(49,),others=enemy_parts((62,73,84,95)),
                    units=8,round_num=100)
        bot=Bot();bot.world=w
        action,_=bot.decide(s)
        self.assertEqual(action.intent,'trade')
        self.assertEqual(action.moves,(1,1))
        s.units=1
        action,_=bot.decide(s)
        self.assertNotEqual(action.intent,'trade')

    def test_preserve_rear_and_recheck_parent_attack_next_turn(self):
        from policy import Bot
        own=(60,59,58,57,46,35,24,25,26,27,38,39)
        enemy=(62,73,84,95,96,85,74,63,52,51)
        w,s,b=scene(own,others=enemy_parts(enemy),units=2,round_num=100)
        bot=Bot();bot.world=w
        action,_=bot.decide(s)
        self.assertEqual(action.intent,'stage head attacker')
        self.assertEqual(action.child,9)
        self.assertEqual(bot.attack_mission[0],1)
        parent=b[:3]
        child=(40,39,38,27,26,25,24,35,46)
        # Enemy moved: attack the fresh head, not the now-occupied old head.
        new_enemy=(61,)+enemy[:-1]
        others=enemy_parts(new_enemy)
        others.update({c:(2,'A',i==0,1) for i,c in enumerate(child)})
        _,next_snapshot,_=scene(parent,others=others,units=3,round_num=101)
        action,_=bot.decide(next_snapshot)
        self.assertEqual(action.intent,'trade')
        self.assertEqual(action.moves,(1,))

    def test_head_split_rejects_capacity_and_hidden_rear(self):
        from combat import head_split_attack
        own=(60,59,58,57,46,35,24,25,26,27,38,39)
        enemy=(62,73,84,95,96,85,74,63,52,51)
        w,s,b=scene(own,others=enemy_parts(enemy),units=64,round_num=100)
        budget=Budget(time.perf_counter(),1,1000)
        threats=Threats(w,s,budget)
        self.assertIsNone(head_split_attack(w,s,b,threats,budget))
        s.units=2
        self.assertIsNone(head_split_attack(w,s,b[:-1]+(-1,),threats,budget))

    def test_first_pearl_is_not_counted_twice_against_attack(self):
        from policy import Bot
        w,s,b = scene((60,59,58),pearls=(61,),
                       others=enemy_parts((63,74,85,96,97,98)),units=3,round_num=100)
        bot = Bot()
        bot.world = w
        with patch('policy.ATTACKS_ENABLED',True):
            action,_ = bot.decide(s)
        self.assertEqual(action.moves,(1,1,1))
        self.assertEqual(action.intent,'trade')
        self.assertEqual(preflight(w,s,b,action).eaten,frozenset((61,)))

    def test_profitable_attack_through_pearl_beats_grabbing_it_alone(self):
        from policy import Bot
        own = (60,59,58,57,56,55)
        enemy = (63,74,85,96,97,98,109,108,107,106)
        w,s,b = scene(own,pearls=(61,62),others=enemy_parts(enemy),units=3,round_num=100)
        bot = Bot()
        bot.world = w
        with patch('policy.ATTACKS_ENABLED',True):
            action,_ = bot.decide(s)
        self.assertEqual(action.moves,(1,1,1))
        self.assertEqual(action.intent,'trade')
        checked = preflight(w,s,b,action)
        self.assertEqual(checked.eaten,frozenset((61,62)))
        self.assertEqual(checked.victim,1)
        # Re-evaluation of a now-short target must revoke that sacrifice.
        s.parts = {c:p for c,p in s.parts.items() if p[0] == s.id or c in (63,74)}
        with patch('policy.ATTACKS_ENABLED',True):
            action,_ = bot.decide(s)
        self.assertNotEqual(action.intent,'trade')

    def test_split_attacker_starts_at_old_tail_and_requires_acted_target(self):
        own = (60,59,58,57,56,55)
        enemy = (44,43,42,53,64,75,86,87,88,89,78,67,66,77,76)
        w,s,b = scene(own, others=enemy_parts(enemy), dragon_id=10, units=1)
        budget = Budget(time.perf_counter(), 1, 1000)
        threats = Threats(w,s,budget)
        proposals = split_attacks(w,s,b,threats,budget)
        self.assertTrue(proposals)
        self.assertEqual(proposals[0].action.child, 2)
        self.assertEqual(proposals[0].result.child[0], own[-1])
        self.assertEqual(proposals[0].attack_target, 1)
        s.id = 0
        self.assertEqual(split_attacks(w,s,b,threats,Budget(time.perf_counter(),1)), [])

    def test_six_step_targeted_attack(self):
        own = (60, 59, 58, 57, 46, 47, 48)
        enemy = (96, 95, 94, 93, 92, 91, 90, 79, 80, 81, 82)
        visible = {y*11+x for y in range(2,9) for x in range(2,9)}
        w, s, body = scene(own, others=enemy_parts(enemy), units=2, visible=visible)
        attacks = immediate_attacks(w, s, body, False, Budget(time.perf_counter(), 1))
        self.assertTrue(attacks)
        attack = min(attacks, key=lambda c: len(c.action.moves))
        self.assertEqual(len(attack.action.moves), 6)
        checked = preflight(w, s, body, attack.action)
        self.assertEqual((checked.status, checked.victim), ("trade", 1))

    def test_pearl_chain_extends_attack_budget(self):
        w, s, body = scene((60,59), pearls=(61,62),
                           others=enemy_parts((63,74,85,96,95,94,93)), units=2)
        attacks = immediate_attacks(w, s, body, False, Budget(time.perf_counter(), 1))
        self.assertTrue(attacks)
        checked = preflight(w, s, body, attacks[0].action)
        self.assertEqual(checked.status, "trade")
        self.assertEqual(checked.eaten, frozenset((61,62)))
        s.tiles[62] = (False, -1)
        self.assertEqual(immediate_attacks(w, s, body, False, Budget(time.perf_counter(), 1)), [])

    def test_grower_and_last_survivor_do_not_launch_routine_attack(self):
        w, s, b = scene((60,59), others=enemy_parts((61,72,83,94,95,96)), units=1)
        self.assertEqual(immediate_attacks(w, s, b, False, Budget(time.perf_counter(), 1)), [])
        s.units = 2
        self.assertEqual(immediate_attacks(w, s, b, True, Budget(time.perf_counter(), 1)), [])

    def test_target_shrinks_or_disappears_replans_immediately(self):
        w, s, b = scene((60,59), others=enemy_parts((61,72,83,94,95,96)), units=2)
        self.assertTrue(immediate_attacks(w, s, b, False, Budget(time.perf_counter(), 1)))
        s.parts = {c: p for c,p in s.parts.items() if p[0] == 0 or c in (61,72)}
        self.assertEqual(immediate_attacks(w, s, b, False, Budget(time.perf_counter(), 1)), [])

    def test_incremental_sprint_matches_whole_action(self):
        w, s, b = scene((60,59,58,57), pearls=(49,38))
        sequence = (0,0,1,2)
        whole = move(w, s, b, sequence)
        state = None
        for offset, d in enumerate(sequence):
            state = move(w, s, b if state is None else state.body, (d,),
                         frozenset() if state is None else state.eaten, step_offset=offset)
        self.assertEqual((whole.status, whole.body, whole.eaten), (state.status, state.body, state.eaten))

    def test_approach_is_only_a_bonus_to_legal_moves(self):
        w, s, b = scene((60,59,58,57,46),
                         others=enemy_parts((96,95,94,93,92,91,90,79,80)), units=2)
        candidates, _, _ = ordinary(w, s, b)
        for c in candidates:
            c.depth, c.score = 2, 0
        approach_scores(w, s, b, candidates, False, Budget(time.perf_counter(), 1))
        self.assertTrue(any(c.attack_target == 1 for c in candidates))
        self.assertTrue(all(preflight(w, s, b, c.action).safe for c in candidates))


if __name__ == "__main__":
    unittest.main()
