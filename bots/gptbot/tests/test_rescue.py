import time
import unittest
from support import scene
from mapping import KELP
from model import Budget
from population import emergency, proposals
from policy import Bot
from tactics import Threats
from physics import preflight
from combat import immediate_attacks


class RescueTests(unittest.TestCase):
    def test_credible_escape_beats_high_absolute_rescue_split_score(self):
        from unittest.mock import patch
        from policy import Bot
        from search import Candidate
        from model import Action
        from physics import split
        w,s,b=scene(tuple(range(215,203,-1)),w=20,h=20,units=4,round_num=100)
        rescue=Candidate(Action(child=6,intent='rescue'),split(s,b,6),score=500)
        rescue.depth=2
        bot=Bot();bot.world=w
        with patch('policy.choose_economy',return_value=None), \
             patch('policy.proposals',return_value=[rescue]), \
             patch('policy.ATTACKS_ENABLED',False):
            action,_=bot.decide(s)
        self.assertFalse(action.child)


    def test_no_proven_release_defaults_to_half_not_two(self):
        body = (60,59,58,57,56,55,44,45,46,47,48,49)
        w,s,b = scene(body,round_num=450)
        for d in (0,1,2):
            w.set_edge(60,d,KELP)
        choice = emergency(w,s,b)
        self.assertEqual(choice.action.child,len(b)//2)
        self.assertTrue(preflight(w,s,b,choice.action).safe)

    def test_sealed_parent_transfers_length_to_viable_rear(self):
        body = (60,59,58,57,56,55,44,45,46,47,48,49)
        w,s,b = scene(body,round_num=450)
        for d in (0,1,2):
            w.set_edge(60,d,KELP)
        budget = Budget(time.perf_counter(),1,3000)
        choices = proposals(w,s,b,Threats(w,s,budget),{},True,True,budget)
        self.assertTrue(choices)
        best = max(choices,key=lambda c:c.score)
        self.assertEqual(len(best.result.body),3)
        self.assertEqual(len(best.result.child),9)
        self.assertEqual(best.result.child[0],b[-1])
        self.assertGreaterEqual(best.depth,2)  # one viable descendant, not both

    def test_trapped_descendants_prefer_enemy_head_even_as_last_unit(self):
        w,s,b = scene((60,59,58,57),round_num=450,
                       others={61:(1,'B',True,0),72:(1,'B',False,0)})
        for d in (0,2):
            w.set_edge(60,d,KELP)
        for d in (0,2,3):
            w.set_edge(57,d,KELP)
        bot = Bot()
        bot.world = w
        action,_ = bot.decide(s)
        self.assertEqual(action.moves,(1,))
        self.assertEqual(action.intent,'trade')
        self.assertEqual(preflight(w,s,b,action).victim,1)

    def test_forced_pearl_funded_trade_can_target_short_enemy(self):
        w,s,b = scene((60,59),pearls=(61,62),
                       others={63:(1,'B',True,0),74:(1,'B',False,0)})
        found = immediate_attacks(w,s,b,True,Budget(time.perf_counter(),1,500),forced=True)
        self.assertTrue(found)
        self.assertEqual(found[0].action.moves,(1,1,1))
        self.assertEqual(preflight(w,s,b,found[0].action).status,'trade')

    def test_trade_compares_only_piece_that_rescue_could_save(self):
        others = {61:(1,'B',True,0),72:(1,'B',False,0),83:(1,'B',False,0),
                  94:(1,'B',False,0),95:(1,'B',False,3),96:(1,'B',False,3)}
        w,s,b = scene((60,59,58,57),round_num=450,units=2,others=others)
        for d in (0,2):
            w.set_edge(60,d,KELP)
        bot = Bot()
        bot.world = w
        action,_ = bot.decide(s)
        self.assertEqual(action.intent,'trade')
        self.assertEqual(action.moves,(1,))
        # The final friendly should preserve its viable child instead of
        # eliminating the team merely to remove a visible enemy.
        s.units = 1
        bot = Bot()
        bot.world = w
        action,_ = bot.decide(s)
        self.assertEqual(action.child,2)


if __name__ == '__main__':
    unittest.main()
