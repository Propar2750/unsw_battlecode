import time
import unittest
from support import scene
from model import Budget
from search import ordinary
from economy import targets, choose, information_gain
from tactics import Threats
from model import Snapshot


class EconomyTests(unittest.TestCase):
    def test_portal_only_prison_requires_link_and_arrival_escape(self):
        from mapping import KELP,PORTAL
        w,s,b=scene((60,59,58),pearls=(25,))
        for d in range(4): w.set_edge(25,d,KELP)
        w.set_edge(36,0,PORTAL,9)  # inner side; outside partner not observed yet
        choices=ordinary(w,s,b)[0]
        goals,nodes=targets(w,s,b,choices,{},Budget(time.perf_counter(),1,1000))
        self.assertFalse(any(nodes[g[1]][0]==25 for g in goals))
        w.set_edge(61,0,PORTAL,9)
        goals,nodes=targets(w,s,b,choices,{},Budget(time.perf_counter(),1,1000))
        self.assertTrue(any(nodes[g[1]][0]==25 for g in goals))
        budget=Budget(time.perf_counter(),1,1000)
        selected=choose(w,s,b,choices,Threats(w,s,budget),{}, {},False,budget)
        self.assertNotEqual(selected.goal,25)  # arrival body blocks the only exit

    def test_present_pearl_does_not_wait_for_next_spawn_timer(self):
        w,s,b = scene((60,59,58),pearls=(61,))
        w.next_spawn[61] = s.round+100
        choices = ordinary(w,s,b)[0]
        goals,nodes = targets(w,s,b,choices,{},Budget(time.perf_counter(),1,1000))
        self.assertTrue(goals)
        best = goals[0]
        self.assertEqual(nodes[best[1]][0],61)
        self.assertEqual(nodes[best[1]][1],1)
        self.assertGreaterEqual(best[0],.5)

    def test_frontier_targets_end_on_observed_tiles(self):
        visible = [y*64+x for y in range(27,34) for x in range(27,34)]
        w,s,b = scene((1950,1949,1948),w=64,h=64,visible=visible)
        goals,nodes = targets(w,s,b,ordinary(w,s,b)[0],{},Budget(time.perf_counter(),1,1000))
        self.assertTrue(any(g[3] for g in goals))
        self.assertTrue(all(w.last_seen[nodes[g[1]][0]] >= 0 for g in goals if g[3]))

    def test_information_crosses_wrap_and_ignores_spawn_status(self):
        visible = [(y%64)*64+x%64 for y in range(-3,4) for x in range(-3,4)]
        w,s,b = scene((0,63,62),w=64,h=64,visible=visible)
        w.spawns[:] = [2]*w.n
        self.assertEqual(information_gain(w,s,1),7)
        self.assertEqual(information_gain(w,s,64),7)
        for y in range(-3,4):
            w.last_seen[(y%64)*64+4] = s.round
        self.assertEqual(information_gain(w,s,1),0)

    def test_visible_pearl_beats_empty_exploration(self):
        visible = [y*64+x for y in range(27,34) for x in range(27,34)]
        w,s,b = scene((1950,1949,1948),w=64,h=64,visible=visible,pearls=(1886,))
        budget = Budget(time.perf_counter(),1,1000)
        c = choose(w,s,b,ordinary(w,s,b)[0],Threats(w,s,budget),{}, {},False,budget)
        self.assertEqual(c.result.body[0],1886)

    def test_empty_torus_leaves_completed_vertical_lane(self):
        # No food or splits: isolate the movement policy over repeated views.
        bodies = ((1950,1949,1948),
                  tuple(range(1950,1919,-1))+tuple(range(1984,2033)))
        for starting_body in bodies:
            with self.subTest(length=len(starting_body)):
                w,s,b = scene(starting_body,w=64,h=64,visible=())
                # A retained complete long body implies earlier head views.
                if len(b)>49:
                    for cell in b:
                        x,y=w.xy(cell)
                        for dy in range(-3,4):
                            for dx in range(-3,4): w.last_seen[w.idx(x+dx,y+dy)]=0
                observed,heads = set(),set()
                facing = 0
                for rnd in range(160):
                    hx,hy = w.xy(b[0])
                    tiles = {w.idx(hx+dx,hy+dy):(False,-1)
                             for dy in range(-3,4) for dx in range(-3,4)}
                    parts = {cell:(0,"A",i==0,facing) for i,cell in enumerate(b) if cell in tiles}
                    s = Snapshot(rnd,0,"A",64,64,64,len(b),1,b[0],facing,tiles,parts,[])
                    w.update(s)
                    observed.update(tiles)
                    heads.add(b[0])
                    budget = Budget(time.perf_counter(),1,1000)
                    c = choose(w,s,b,ordinary(w,s,b)[0],Threats(w,s,budget),{}, {},False,budget)
                    self.assertIsNotNone(c)
                    self.assertTrue(c.result.safe)
                    b,facing = c.result.body,c.action.moves[0]
                self.assertGreater(len(observed),900)
                self.assertGreater(len(heads),120)


if __name__ == "__main__":
    unittest.main()
