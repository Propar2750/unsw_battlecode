import json
import time
import unittest
from io import StringIO
from support import ROOT
from protocol import read_init,read_turn
from mapping import Map
from body import reconcile
from physics import move,split
from navigation import score_space
from policy import Bot


class SchoolTrapTests(unittest.TestCase):
    def test_narrow_frontier_is_not_room_for_long_dragon(self):
        self.assertLess(score_space((33,32,-1,4),56),0)
        self.assertGreaterEqual(score_space((65,64,-1,0),56),0)

    def test_recorded_dragon64_avoids_pocket_entry_at_round324(self):
        fixture=json.loads((ROOT/'tests/fixtures/school-dragon64-inputs.json').read_text())
        info=read_init(StringIO(fixture['initial']).readline)
        world=Map(info[2],info[3]);predicted=None;pending=None
        for block in fixture['turns']:
            snapshot=read_turn(info,StringIO(block).readline)
            world.update(snapshot)
            if pending is not None:
                predicted=((snapshot.head,)+pending)[:snapshot.length]
                pending=None
            body=reconcile(snapshot,world,predicted)
            if snapshot.round==324:
                self.assertEqual(len(body),56)
                self.assertNotIn(-1,body)
                bot=Bot();bot.world=world;bot.predicted=body;bot.grower=True
                action,_=bot.decide(snapshot)
                self.assertEqual(action.moves,(0,))  # historical E enters the pocket
                self.assertTrue(move(world,snapshot,body,action.moves).safe)
                return
            action=fixture['commands'][str(snapshot.round)]
            result=(split(snapshot,body,action['childSegmentCount']) if action['kind']=='split'
                    else move(world,snapshot,body,tuple('NESW'.index(d) for d in action['steps']),allow_trade=True))
            predicted=result.body if result.safe else None
            if result.status=='unknown':pending=body
        self.fail('Historical round 324 missing')


if __name__=='__main__': unittest.main()
