import unittest
import random
from support import scene
from physics import move, split
from mapping import PORTAL, KELP


class PhysicsTests(unittest.TestCase):
    def test_tail_blocked_before_advance(self):
        w, s, b = scene((60, 61, 72, 71))
        self.assertEqual(move(w, s, b, (2,)).status, "self")

    def test_tail_can_be_entered_after_earlier_step(self):
        w, s, b = scene((60, 61, 72, 71))
        result = move(w, s, b, (3, 2, 1))
        self.assertTrue(result.safe)
        self.assertEqual(result.body, (71, 70))

    def test_pearl_prevents_tail_advance(self):
        w, s, b = scene((60, 61, 72, 71), pearls=(59,))
        result = move(w, s, b, (3,))
        self.assertEqual(result.body, (59, 60, 61, 72, 71))

    def test_dynamic_sprint_affordability(self):
        w, s, b = scene((60, 59))
        self.assertEqual(move(w, s, b, (1, 1)).status, "sprint_budget")
        w, s, b = scene((60, 59), pearls=(61, 62, 63))
        result = move(w, s, b, (1, 1, 1))
        self.assertTrue(result.safe)
        self.assertEqual(len(result.body), 3)

    def test_cannot_pay_extra_step_using_destination_pearl(self):
        w, s, b = scene((60, 59), pearls=(62,))
        self.assertEqual(move(w, s, b, (1, 1)).status, "sprint_budget")

    def test_every_step_checks_wall(self):
        w, s, b = scene((60, 59, 58, 57))
        w.set_edge(61, 1, KELP)
        result = move(w, s, b, (1, 1))
        self.assertEqual(result.status, "wall")
        self.assertEqual(result.body, (61, 60, 59, 58))

    def test_portal_lands_beyond_paired_edge(self):
        w, s, b = scene((60, 59, 58))
        w.set_edge(60, 1, PORTAL, 7)
        w.set_edge(25, 3, PORTAL, 7)
        self.assertEqual(move(w, s, b, (1,)).body[0], 25)

    def test_unknown_portal_is_not_geometric_move(self):
        w, s, b = scene((60, 59, 58))
        w.set_edge(60, 1, PORTAL, 7)
        self.assertEqual(move(w, s, b, (1,)).status, "unknown")

    def test_portal_exit_outside_vision_is_unknown(self):
        w, s, b = scene((60, 59, 58), visible=(60, 59, 58, 61))
        w.set_edge(60, 1, PORTAL, 7)
        w.set_edge(25, 3, PORTAL, 7)
        self.assertEqual(move(w, s, b, (1,)).status, "unknown")

    def test_friendly_head_never_authorized_trade(self):
        w, s, b = scene((60, 59), others={61: (2, "A", True, 3)})
        self.assertEqual(move(w, s, b, (1,), allow_trade=True).status, "head")

    def test_enemy_head_trade_and_body_collision(self):
        w, s, b = scene((60, 59), others={61: (1, "B", True, 3)})
        result = move(w, s, b, (1,), allow_trade=True)
        self.assertEqual((result.status, result.victim, result.body), ("trade", 1, b))
        s.parts[61] = (1, "B", False, 3)
        self.assertEqual(move(w, s, b, (1,), allow_trade=True).status, "body")

    def test_pearl_then_trade(self):
        w, s, b = scene((60, 59), pearls=(61,), others={62: (1, "B", True, 3)})
        result = move(w, s, b, (1, 1), allow_trade=True)
        self.assertEqual(result.status, "trade")
        self.assertEqual(result.body, (61, 60, 59))

    def test_split_reversal_and_limits(self):
        w, s, b = scene((60, 59, 58, 57, 56, 55))
        result = split(s, b, 3)
        self.assertEqual(result.body, (60, 59, 58))
        self.assertEqual(result.child, (55, 56, 57))
        for bad in (0, 1, 5, 6, -1, True):
            self.assertFalse(split(s, b, bad).safe)
        s.units = 64
        self.assertFalse(split(s, b, 2).safe)

    def test_partial_body_visible_clear_move(self):
        w, s, b = scene((60, 59, -1, -1))
        self.assertTrue(move(w, s, b, (1,)).safe)
        self.assertTrue(split(s, b, 2).safe)  # legal action, uncertain child survival
        self.assertEqual(split(s, b, 2).uncertainty, 1)

    def test_future_can_use_previously_vacated_own_tile(self):
        w, s, b = scene((60, 59, 58))
        state = move(w, s, b, (0,))
        for d in (3, 2):
            state = move(w, s, state.body, (d,), state.eaten, future=1)
        self.assertTrue(state.safe)
        self.assertEqual(state.body[0], 59)

    def test_randomized_independent_plain_grid_oracle(self):
        rng = random.Random(725)
        for _ in range(300):
            start = (60, 59, 58, 57)
            pearls = set(rng.sample([c for c in range(121) if c not in start], 12))
            w, s, b = scene(start, pearls)
            directions = tuple(rng.randrange(4) for _ in range(rng.randint(1, 6)))
            oracle, eaten, status = list(start), set(), "safe"
            for i, d in enumerate(directions):
                if i and len(oracle) <= 2:
                    status = "sprint_budget"
                    break
                x, y = oracle[0] % 11, oracle[0] // 11
                dx, dy = ((0, -1), (1, 0), (0, 1), (-1, 0))[d]
                dest = ((y + dy) % 11) * 11 + (x + dx) % 11
                if dest in oracle:
                    status = "self"
                    break
                oracle.insert(0, dest)
                if dest in pearls and dest not in eaten:
                    eaten.add(dest)
                else:
                    oracle.pop()
                if i:
                    oracle.pop()
            actual = move(w, s, b, directions)
            self.assertEqual((actual.status, actual.body, actual.eaten),
                             (status, tuple(oracle), frozenset(eaten)))


if __name__ == "__main__":
    unittest.main()
