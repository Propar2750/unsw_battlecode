import io
import random
import unittest
from unittest.mock import patch
from support import scene,wire
import helper
from model import observe
from mapping import Map,KELP,PORTAL
from protocol import read_init,read_turn


class ProtocolTests(unittest.TestCase):
    def test_direct_parser_matches_official_helper_and_map_writes(self):
        rng = random.Random(710)
        for head in (0,10,55,60,120):
            w,s,b = scene((head,(head-11)%121),pearls=(20,50),others={35:(8,"B",True,2)})
            for _ in range(20):
                w.set_edge(rng.randrange(121),rng.choice((0,3)),KELP)
            w.set_edge(0,0,PORTAL,7)
            w.set_edge(23,0,PORTAL,7)
            text = wire(s,w)
            direct = io.StringIO(text)
            actual = read_turn(read_init(direct.readline),direct.readline)
            with patch("sys.stdin",io.StringIO(text)):
                ct,game = helper.init()
                self.assertTrue(helper.update(ct,game))
                reference = observe(ct,game)
            for field in ("round","id","team","w","h","length","units","head","facing","tiles","parts"):
                self.assertEqual(getattr(actual,field),getattr(reference,field),field)
            a,r = Map(11,11),Map(11,11)
            a.update(actual)
            r.update(reference)
            self.assertEqual(a.edge,r.edge)
            self.assertEqual(a.nbr,r.nbr)
            self.assertEqual(a.portal_id,r.portal_id)
            self.assertEqual(len(actual.edges),112)

    def test_eof_and_endgame(self):
        self.assertIsNone(read_init(io.StringIO("").readline))
        self.assertIsNone(read_turn((0,"A",11,11,64),io.StringIO("ENDGAME\n").readline))


if __name__ == "__main__":
    unittest.main()
