import time
import unittest
from support import scene
from model import Budget
from mapping import KELP, PORTAL
from pockets import chamber, evaluate
from search import ordinary


class PocketTests(unittest.TestCase):
    def make_pocket(self):
        w,s,b = scene((60,59))
        cells = {y*11+x for y in (4,5,6) for x in (4,5,6)}
        for cell in cells:
            for d in range(4):
                if w.geometric(cell,d) not in cells:
                    w.set_edge(cell,d,KELP)
            w.spawns[cell] = 1
        w.set_edge(48,0,PORTAL,0)
        w.set_edge(14,0,PORTAL,0)
        return w,s,b,cells

    def test_chamber_portal_is_a_directional_door(self):
        w,s,b,cells = self.make_pocket()
        region = chamber(w,60,Budget(time.perf_counter(),1))
        self.assertEqual(region[0],cells)
        self.assertEqual(region[1],[(48,0,3)])
        self.assertIsNone(chamber(w,3,Budget(time.perf_counter(),1)))

    def test_farming_requires_room_and_verified_escape_route(self):
        w,s,b,cells = self.make_pocket()
        candidates = ordinary(w,s,b)[0]
        for c in candidates:
            c.depth,c.score = 2,0
        evaluate(w,s,candidates,Budget(time.perf_counter(),1,1000))
        self.assertTrue(any(c.score > 0 for c in candidates))
        # Seal the only doorway: fertile terrain alone earns no farming bonus.
        w.set_edge(48,0,KELP)
        for c in candidates:
            c.score = 0
        evaluate(w,s,candidates,Budget(time.perf_counter(),1,1000))
        self.assertTrue(all(c.score == 0 for c in candidates))


if __name__ == "__main__":
    unittest.main()
