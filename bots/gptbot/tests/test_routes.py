import time
import unittest
from support import scene
from model import Budget
from mapping import KELP
from search import ordinary
from routes import to_goal, score_routes
from tactics import Threats
from navigation import releases, closes_friend


class GoalDependencyTests(unittest.TestCase):
    def test_arrival_space_uses_arrival_round_for_growth(self):
        from navigation import space
        w,s,b = scene((60,59,58))
        for c in (49,61,71):
            w.next_spawn[c] = s.round+3
        early = space(w,s,b,frozenset(),{},set(),Budget(time.perf_counter(),1),cap=5)
        later = space(w,s,b,frozenset(),{},set(),Budget(time.perf_counter(),1),cap=5,time_offset=3)
        self.assertLess(later[1],early[1])  # less pearl-free room at the later arrival

    def test_foreign_tail_release_does_not_require_visible_head(self):
        w,s,b = scene((60,59),others={40:(8,"B",False,1),41:(8,"B",False,1),
                                     42:(8,"B",False,1)})
        times = releases(s,{},w)
        self.assertEqual([times[c] for c in (40,41,42)],[2,3,4])
        # Fog next to the putative tail destroys that tail proof.
        s.tiles.pop(29)
        self.assertEqual(releases(s,{},w)[40],10000)

    def test_another_arrival_body_can_escape_same_goal(self):
        w,s,b = scene((59,48,49,50,51), pearls=(61,))
        w.set_edge(61,1,KELP)
        w.set_edge(61,2,KELP)
        candidate = next(c for c in ordinary(w,s,b)[0] if c.action.moves == (1,))
        # The shortest arrival has its neck west and its old tail north: trapped.
        from physics import move
        from search import continuation
        short = move(w,s,candidate.result.body,(1,),candidate.result.eaten,future=1)
        self.assertTrue(short.safe)
        self.assertEqual(continuation(w,s,short,Budget(time.perf_counter(),1,2000),depth=2)[0],0)
        plan = to_goal(w,s,candidate,61,Budget(time.perf_counter(),1,3000),max_nodes=160)
        self.assertIsNotNone(plan)
        self.assertEqual(plan.escape,2)
        self.assertGreater(plan.eta,2)
        self.assertNotEqual(plan.arrival.body,short.body)

    def test_arrival_body_includes_each_pearl_and_intermediate_state(self):
        w,s,b = scene((60,59,58), pearls=(61,62,63))
        candidate = next(c for c in ordinary(w,s,b)[0] if c.action.moves == (1,))
        plan = to_goal(w,s,candidate,63,Budget(time.perf_counter(),1,1000))
        self.assertIsNotNone(plan)
        self.assertEqual(plan.eta, 3)
        self.assertEqual([len(st.body) for st in plan.states], [4,5,6])
        self.assertEqual(plan.arrival.body, (63,62,61,60,59,58))
        self.assertEqual(plan.arrival.eaten, frozenset((61,62,63)))
        self.assertEqual(plan.escape, 2)
        self.assertEqual(b, (60,59,58))

    def test_target_penalty_depends_on_arrival_escape(self):
        w,s,b = scene((60,59,58), pearls=(63,))
        for d in (0,1,2):
            w.set_edge(63,d,KELP)
        candidate = next(c for c in ordinary(w,s,b)[0] if c.action.moves == (1,))
        candidate.goal, candidate.depth, candidate.score = 63, 2, 0
        budget = Budget(time.perf_counter(),1,1000)
        threats = Threats(w,s,budget)
        plans = score_routes(w,s,[candidate],threats,releases(s,threats.chains),budget)
        self.assertTrue(plans)
        self.assertEqual(plans[0].arrival.body[0],63)
        self.assertEqual(plans[0].escape,0)
        self.assertLess(candidate.score,0)

    def test_budget_cutoff_does_not_claim_a_failed_goal(self):
        w,s,b = scene(pearls=(63,))
        candidate = ordinary(w,s,b)[0][0]
        self.assertIsNone(to_goal(w,s,candidate,63,Budget(time.perf_counter()-1,.1)))

    def test_do_not_take_friends_only_exit(self):
        w,s,b = scene((60,59,58), others={50:(2,"A",True,0),39:(2,"A",False,2)})
        for d in (0,1):
            w.set_edge(50,d,KELP)
        # Friend can exit through 49 or 61. Close the southern route with kelp.
        w.set_edge(50,2,KELP)
        self.assertEqual(closes_friend(w,s,b,(49,60,59)),1)
        self.assertEqual(closes_friend(w,s,b,(61,60,59)),0)


if __name__ == "__main__":
    unittest.main()
