import unittest
from unittest.mock import patch
from support import scene
from policy import Bot
from physics import preflight
from test_combat import enemy_parts


class AttackMissionTests(unittest.TestCase):
    def test_assignment_overrides_grower_and_food_economy(self):
        w,s,b = scene((60,59,58),pearls=(49,),
                      others=enemy_parts((62,73,84,95)),units=2,round_num=101)
        bot=Bot();bot.world=w;bot.grower=True
        bot.attack_mission=(1,103,63,10)
        with patch('policy.choose_economy',side_effect=AssertionError('mission diverted to food')):
            action,_=bot.decide(s)
        self.assertEqual(action.intent,'trade')
        self.assertEqual(preflight(w,s,b,action).victim,1)
        self.assertIsNone(bot.attack_mission)

    def test_mission_sprint_can_be_funded_by_first_pearl(self):
        w,s,b=scene((60,59),pearls=(61,62),
                    others=enemy_parts((63,74,85,96,97)),units=3,round_num=101)
        bot=Bot();bot.world=w;bot.attack_mission=(1,103,64,10)
        action,_=bot.decide(s)
        self.assertEqual(action.moves,(1,1,1))
        self.assertEqual(preflight(w,s,b,action).status,'trade')

    def test_stationary_shrunken_target_cancels_assignment(self):
        w,s,b=scene((60,59,58),others=enemy_parts((62,73)),units=3,round_num=101)
        bot=Bot();bot.world=w;bot.attack_mission=(1,103,62,30)
        action,_=bot.decide(s)
        self.assertIsNone(bot.attack_mission)
        self.assertNotEqual(action.intent,'trade')

    def test_visible_moving_target_shrink_invalidates_remembered_size(self):
        others={61:(1,'B',True,0),72:(1,'B',False,0)}
        w,s,b=scene((60,59,58),others=others,units=3,round_num=101)
        bot=Bot();bot.world=w;bot.attack_mission=(1,103,62,30)
        action,_=bot.decide(s)
        self.assertIsNone(bot.attack_mission)
        self.assertNotEqual(action.intent,'trade')

    def test_late_head_setup_remains_available_before_last_turn(self):
        from combat import head_split_attack
        from tactics import Threats
        from model import Budget
        import time
        own=(60,59,58,57,46,35,24,25,26,27,38,39)
        enemy=(62,73,84,95,96,85,74,63,52,51)
        w,s,b=scene(own,others=enemy_parts(enemy),units=2,round_num=450)
        budget=Budget(time.perf_counter(),1,1000)
        candidate=head_split_attack(w,s,b,Threats(w,s,budget),budget)
        self.assertIsNotNone(candidate)
        self.assertGreater(sum(p[0]==1 for p in s.parts.values()),len(candidate.result.body))
        s.round=499
        self.assertIsNone(head_split_attack(w,s,b,Threats(w,s,budget),budget))

    def test_missing_or_expired_target_has_fallback(self):
        for until in (100,103):
            w,s,b=scene((60,59,58),units=3,round_num=101)
            bot=Bot();bot.world=w;bot.attack_mission=(1,until,62,30)
            action,_=bot.decide(s)
            self.assertIsNone(bot.attack_mission)
            self.assertTrue(preflight(w,s,b,action).safe)

    def test_pursuit_keeps_assignment_without_food_goal(self):
        w,s,b=scene((60,59),others=enemy_parts((63,74,85,96,97)),
                    pearls=(49,),units=3,round_num=101)
        bot=Bot();bot.world=w;bot.attack_mission=(1,103,64,10)
        with patch('policy.choose_economy',side_effect=AssertionError('mission diverted to food')):
            action,_=bot.decide(s)
        self.assertEqual(action.moves,(1,))
        self.assertIsNotNone(bot.attack_mission)
        self.assertIsNone(bot.previous_goal)
        self.assertTrue(preflight(w,s,b,action).safe)

    def test_final_turn_preserves_long_snake_without_future_exit_requirement(self):
        b=tuple(range(60,3,-1))
        w,s,b=scene(b,w=64,h=64,units=54,round_num=499)
        bot=Bot();bot.world=w;bot.predicted=b
        action,_=bot.decide(s)
        self.assertEqual(action.child,0)
        self.assertEqual(len(preflight(w,s,b,action).body),57)
        self.assertEqual(bot.last_reason,'final length')

    def test_checked_rescue_also_respects_small_snake_reserve(self):
        import time
        from model import Budget
        from tactics import Threats
        from population import proposals
        w,s,b=scene((60,59,58,57,56,55,44,45),units=56,round_num=200)
        budget=Budget(time.perf_counter(),1)
        self.assertEqual(proposals(w,s,b,Threats(w,s,budget),{},False,True,budget),[])

    def test_final_turn_still_takes_profitable_sprint_kill(self):
        w,s,b=scene((60,59,58),pearls=(49,),
                    others=enemy_parts((62,73,84,95,96,97,98,109,108,107)),
                    units=8,round_num=499)
        bot=Bot();bot.world=w
        action,_=bot.decide(s)
        self.assertEqual(action.intent,'trade')
        self.assertEqual(preflight(w,s,b,action).victim,1)

    def test_final_turn_does_not_close_friend_when_another_move_exists(self):
        w,s,b=scene((60,59,58),units=3,round_num=499)
        bot=Bot();bot.world=w
        with patch('policy.closes_friend',side_effect=lambda w,s,b,a:a[0]==49):
            action,_=bot.decide(s)
        self.assertNotEqual(action.moves,(0,))
        self.assertTrue(preflight(w,s,b,action).safe)

    def test_rescue_reserve_does_not_disable_low_limit_opening(self):
        import time
        from model import Budget
        from tactics import Threats
        from population import proposals
        w,s,b=scene((60,59,58,57),units=1,round_num=10)
        s.limit=4
        budget=Budget(time.perf_counter(),1,1000)
        self.assertTrue(proposals(w,s,b,Threats(w,s,budget),{},False,False,budget))
