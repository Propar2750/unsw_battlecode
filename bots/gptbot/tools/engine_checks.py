"""Hand-checked rule cases executed by the REAL installed game engine.

No shadow implementation of movement is used to determine expected results.
Run with the workspace .venv Python, which contains unswbc and wasmtime.
"""
import unittest
from engine_support import make_map, parse
from unswbc.engine import EngineModule


class EngineRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = EngineModule()

    def play(self, bodies, commands, tiles=(), edges=()):
        initial, observed, deaths, order = {}, {}, [], []
        def spawn(did, init):
            initial[did] = init
        def reply(did, block):
            snapshot = parse(initial[did], block)
            observed[did, snapshot.round] = snapshot
            order.append((did, snapshot.round))
            command = commands.get((did, snapshot.round), "")
            return (command + "\nENDTURN\n").encode()
        result = self.engine.run(make_map(bodies, tiles, edges), reply,
                                 lambda did, rnd, why: deaths.append((did, rnd, why)),
                                 spawn, lambda warning: self.fail(warning))
        return observed, deaths, order, result

    def standard(self, body, command, **kwargs):
        return self.play([(0, body), (1, [(8, 9), (9, 9), (10, 9)])],
                         {(0, 0): command, (1, 0): "MOVE W"}, **kwargs)

    def test_zero_indexed_rounds_and_arbitrary_initial_length(self):
        obs, deaths, order, result = self.standard([(4, 5), (3, 5), (2, 5), (1, 5)], "MOVE N")
        self.assertEqual(obs[0, 0].length, 4)
        self.assertEqual(obs[0, 1].length, 4)
        self.assertEqual(obs[0, 1].head, 4*11+4)

    def test_tail_collision_before_tail_advances(self):
        _, deaths, _, _ = self.standard([(5, 5), (6, 5), (6, 6), (5, 6)], "MOVE S")
        self.assertIn((0, 0, "S"), deaths)

    def test_sprint_can_use_previously_vacated_tail(self):
        obs, _, _, _ = self.standard([(5, 5), (6, 5), (6, 6), (5, 6)], "MOVE WSE")
        self.assertEqual((obs[0, 1].head, obs[0, 1].length), (6*11+5, 2))

    def test_first_pearl_enables_length_two_sprint(self):
        obs, _, _, _ = self.standard([(4, 5), (3, 5)], "MOVE EE",
                                      tiles=[(5, 5, 1, 1)])
        self.assertEqual((obs[0, 1].head, obs[0, 1].length), (5*11+6, 2))

    def test_extra_step_cannot_borrow_its_destination_pearl(self):
        _, deaths, _, _ = self.standard([(4, 5), (3, 5)], "MOVE EE", tiles=[(6, 5, 1, 1)])
        self.assertIn((0, 0, "A"), deaths)

    def test_two_pearls_fund_terminal_sprint_head_collision(self):
        bodies = [(0,[(3,3),(2,3)]),(1,[(6,3),(6,4),(6,5)])]
        _,deaths,_,result = self.play(bodies,{(0,0):'MOVE EEE'},
                                     tiles=[(4,3,1,1),(5,3,1,1)])
        self.assertEqual(deaths[:2],[(1,0,'H'),(0,0,'H')])
        self.assertIsNone(result.winner)

    def test_missing_funding_pearl_prevents_terminal_attack(self):
        bodies = [(0,[(3,3),(2,3)]),(1,[(6,3),(6,4),(6,5)])]
        _,deaths,_,result = self.play(bodies,{(0,0):'MOVE EEE',(1,0):'MOVE E'},
                                     tiles=[(4,3,1,1)])
        self.assertIn((0,0,'A'),deaths)
        self.assertNotIn((1,0,'H'),deaths)
        self.assertEqual(result.winner,'B')

    def test_both_portal_orientations_and_sides(self):
        cases = [
            ([(4,5),(3,5),(2,5)], "E", [(5,5,"W",2,0),(7,5,"W",2,0)], (7,5)),
            ([(5,5),(6,5),(7,5)], "W", [(5,5,"W",2,0),(3,5,"W",2,0)], (2,5)),
            ([(5,5),(5,6),(5,7)], "N", [(5,5,"N",2,0),(5,3,"N",2,0)], (5,2)),
            ([(5,4),(5,3),(5,2)], "S", [(5,5,"N",2,0),(5,7,"N",2,0)], (5,7)),
        ]
        for body, command, edges, destination in cases:
            with self.subTest(command=command):
                obs, _, _, _ = self.standard(body, "MOVE " + command, edges=edges)
                self.assertEqual(obs[0, 1].head, destination[1]*11+destination[0])

    def test_split_child_reversed_and_acts_same_round(self):
        obs, _, order, _ = self.standard([(6,5),(5,5),(4,5),(3,5),(2,5),(1,5)], "SPLIT 3")
        child = obs[2, 0]
        self.assertEqual((child.head, child.length, child.facing), (56, 3, 3))
        self.assertEqual(order[:3], [(0, 0), (1, 0), (2, 0)])
        self.assertEqual((obs[0, 1].head, obs[0, 1].length), (61, 3))

    def test_head_collision_drops_from_pre_collision_bodies(self):
        bodies = [(0, [(4,5),(3,5),(2,5)]), (1, [(5,5),(6,5),(7,5)]),
                  (0, [(5,7),(6,7)])]
        obs, deaths, _, _ = self.play(bodies, {(0,0): "MOVE E"})
        self.assertEqual(deaths[:2], [(1,0,"H"), (0,0,"H")])
        witness = obs[2,0]
        for cell in (59, 57, 60, 62):
            self.assertTrue(witness.tiles[cell][0], cell)

    def test_occupied_spawn_attempt_resets_without_pearl(self):
        obs, _, _, _ = self.standard([(4,5),(3,5),(2,5)], "MOVE N", tiles=[(4,5,1,1)])
        self.assertFalse(obs[0,0].tiles[59][0])
        self.assertEqual(obs[0,0].tiles[59][1], 1)
        self.assertFalse(obs[0,1].tiles[59][0])  # now body blocks it again

    def test_last_of_move_split_but_sonar_is_independent(self):
        bodies = [(0, [(3,5),(2,5),(1,5)]), (1, [(7,5),(8,5),(9,5)])]
        obs, _, _, _ = self.play(bodies, {(0,0): "MOVE N\nMOVE E\nSONAR 1234", (1,0): "MOVE N"})
        self.assertEqual(obs[1,0].messages, [1234])
        self.assertEqual(obs[0,1].head, 59)

    def test_turns_end_at_round_499(self):
        initial = {}
        rounds = []
        bodies = [(0, [(3,3),(2,3)]), (1, [(3,7),(2,7)])]
        def reply(did, block):
            rounds.append(parse(initial[did], block).round)
            return b"MOVE E\nENDTURN\n"
        result = self.engine.run(make_map(bodies), reply,
                                 bot_spawn=lambda did, init: initial.__setitem__(did, init))
        self.assertEqual(max(rounds), 499)
        self.assertEqual(result.rounds, 499)

    def test_longest_precedes_total_and_total_breaks_longest_tie(self):
        cases = [([6, 2], [5, 5], "A"), ([6], [6, 2], "B"), ([6], [6], None)]
        for a_lengths, b_lengths, winner in cases:
            bodies = []
            row = 1
            for team, lengths in enumerate((a_lengths, b_lengths)):
                for length in lengths:
                    bodies.append((team, [(8-i, row) for i in range(length)]))
                    row += 2
            result = self.engine.run(make_map(bodies), lambda did, block: b"MOVE E\nENDTURN\n")
            self.assertEqual(result.winner, winner)

    def test_mutual_last_head_trade_is_draw(self):
        _, _, _, result = self.play([(0,[(4,5),(3,5)]), (1,[(5,5),(6,5)])],
                                     {(0,0): "MOVE E"})
        self.assertIsNone(result.winner)


if __name__ == "__main__":
    unittest.main(verbosity=2)
