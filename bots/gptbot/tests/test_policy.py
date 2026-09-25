import subprocess
import sys
import time
import unittest
from support import ROOT, scene, wire
from body import reconcile
from mapping import KELP, PORTAL
from model import Budget
from physics import preflight, move
from policy import Bot
from tactics import Threats
from population import thresholds, observe_friends, proposals
from comms import encode, receive


class PolicyTests(unittest.TestCase):
    def test_short_collector_can_scout_portal_before_being_trapped(self):
        from search import ordinary
        w,s,b=scene((60,59,58),units=3,round_num=21)
        # id 0 + portal 1 * 3 + round 21 is divisible by four.
        w.set_edge(60,0,PORTAL,1)
        bot=Bot();bot.world=w
        candidates,unknown,_=ordinary(w,s,b)
        self.assertTrue(candidates)
        scout=bot.portal_scout(s,b,unknown,candidates[0],False)
        self.assertIsNotNone(scout)
        self.assertEqual(scout.action.moves,(0,))
        self.assertEqual(scout.action.intent,'unknown')
        self.assertIsNone(bot.portal_scout(s,b,unknown,candidates[0],False))
        s.units=1
        self.assertIsNone(bot.portal_scout(s,b,unknown,candidates[0],False))

    def test_body_reconstruct_and_reject_wrong_prediction(self):
        w, s, b = scene((60, 59, 58, 57))
        self.assertEqual(reconcile(s, w), b)
        self.assertEqual(reconcile(s, w, (60, 59, 48, 47)), b)

    def test_long_partial_body_keeps_unknown_slots(self):
        w, s, b = scene((60, 59, 58, 57, 56, 55), visible=(60, 59, 58))
        self.assertEqual(reconcile(s, w), (60, 59, 58, -1, -1, -1))

    def test_body_reconstructs_portal_segment(self):
        w, s, _ = scene((60, 59, 58))
        w.set_edge(25, 1, PORTAL, 2)
        w.set_edge(60, 3, PORTAL, 2)
        s.parts = {60: (0, "A", True, 1), 25: (0, "A", False, 1), 24: (0, "A", False, 1)}
        self.assertEqual(reconcile(s, w), (60, 25, 24))

    def test_budget_exhaustion_still_emits_valid_action(self):
        w, s, b = scene((60, 59, 58))
        bot = Bot()
        bot.world = w
        action, _ = bot.decide(s, time.perf_counter() - 1)
        self.assertTrue(preflight(w, s, b, action).safe)

    def test_no_routine_splits_at_round_500(self):
        w, s, b = scene((60, 59, 58, 57), round_num=500)
        bot = Bot()
        bot.world = w
        action, _ = bot.decide(s)
        self.assertFalse(action.child)
        self.assertTrue(preflight(w, s, b, action).safe)

    def test_earliest_safe_opening_split(self):
        w, s, b = scene((60, 59, 58, 57), round_num=2)
        bot = Bot()
        bot.world = w
        action, _ = bot.decide(s)
        self.assertEqual(action.child, 2)

    def test_spawn_count_uses_global_count(self):
        w, s, b = scene((60, 59, 58, 57), round_num=2, units=64)
        bot = Bot()
        bot.world = w
        action, _ = bot.decide(s)
        self.assertFalse(action.child)

    def test_last_dragon_does_not_voluntarily_trade(self):
        w, s, b = scene((60, 59), others={61: (1, "B", True, 3)})
        bot = Bot()
        bot.world = w
        action, _ = bot.decide(s)
        self.assertNotEqual(action.intent, "trade")

    def test_lower_id_enemy_threatens_before_our_next_turn(self):
        w, s, b = scene((60, 59), dragon_id=5, others={62: (1, "B", True, 3)})
        threats = Threats(w, s, Budget(time.perf_counter(), 1))
        self.assertGreater(threats.at(61), 0)
        s.round = 500
        threats = Threats(w, s, Budget(time.perf_counter(), 1))
        self.assertEqual(threats.at(61), 0)

    def test_recent_friends_deduplicated_and_expired(self):
        w, s, b = scene(others={20: (2, "A", True, 1), 19: (2, "A", False, 1)})
        recent = {}
        observe_friends(s, recent)
        self.assertEqual(len(recent), 1)
        s.round += 10
        s.parts = {c:p for c,p in s.parts.items() if p[0] != 2}
        observe_friends(s, recent)
        self.assertEqual(recent, {})

    def test_sonar_bounds_age_and_fresh_observation(self):
        w, s, b = scene(visible=(60, 59, 58))
        memory = {}
        s.messages = [encode(10, 11, s.round), encode(20, 11, s.round - 4),
                      encode(60, 11, s.round), -1, 2**40]
        receive(s, memory)
        self.assertEqual(memory, {10: s.round})

    def test_wire_lifecycle_eof_and_valid_reply(self):
        w, s, b = scene((60, 59, 58))
        result = subprocess.run([sys.executable, str(ROOT / "main.py")], input=wire(s, w),
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.stdout.count("ENDTURN"), 1)
        self.assertNotIn("GPTBOT_ERROR", result.stdout)
        self.assertRegex(result.stdout, r"^(MOVE [NESW]+|SPLIT \d+)\n")

    def test_pearl_in_dead_end_is_rejected(self):
        w, s, b = scene((60, 59, 58), pearls=(61,), round_num=100)
        for d in (0, 1, 2):
            w.set_edge(61, d, KELP)
        bot = Bot()
        bot.world = w
        action, _ = bot.decide(s)
        self.assertNotEqual(action.moves[0], 1)
        self.assertTrue(preflight(w, s, b, action).safe)

    def test_unknown_portal_preserves_old_body_after_observation(self):
        w, s, b = scene((60, 59, 58))
        bot = Bot()
        bot.world = w
        bot.pending_unknown = (s.round, b)
        s.round += 1
        s.head = 25
        s.tiles = {25: (False, -1), 26: (False, -1), 14: (False, -1), 36: (False, -1), 24: (False, -1)}
        s.parts = {25: (0, "A", True, 1)}
        bot.decide(s, time.perf_counter() - 1)
        self.assertEqual(bot.current_body, (25, 60, 59))

    def test_final_protocol_round_499_excludes_lower_id_threat(self):
        w, s, b = scene((60, 59), dragon_id=5, round_num=499,
                         others={62: (1, "B", True, 3), 49: (9, "B", True, 2)})
        threats = Threats(w, s, Budget(time.perf_counter(), 1))
        self.assertGreater(threats.at(60), 0)  # higher ID still acts
        s.parts.pop(49)
        threats = Threats(w, s, Budget(time.perf_counter(), 1))
        self.assertEqual(threats.at(60), 0)

    def test_body_only_observation_is_not_an_invented_head(self):
        w, s, b = scene(others={62: (1, "B", False, 3)})
        threats = Threats(w, s, Budget(time.perf_counter(), 1))
        self.assertEqual(threats.at(61), 0)

    def test_enemy_head_memory_decays_without_becoming_fact(self):
        w, s, b = scene(others={62: (1, "B", True, 3)})
        remembered = {}
        Threats(w, s, Budget(time.perf_counter(), 1), remembered)
        s.parts.pop(62)
        s.round += 1
        threats = Threats(w, s, Budget(time.perf_counter(), 1), remembered)
        self.assertGreater(threats.at(61), 0)
        self.assertNotIn(1, threats.heads)
        s.round += 3
        threats = Threats(w, s, Budget(time.perf_counter(), 1), remembered)
        self.assertEqual(threats.at(61), 0)

    def test_split_child_trapped_by_parent_is_rejected(self):
        w, s, b = scene((60, 59, 58, 57), round_num=2)
        for d in (0, 2, 3):
            w.set_edge(57, d, KELP)
        threats = Threats(w, s, Budget(time.perf_counter(), 1))
        choices = proposals(w, s, b, threats, {}, False, False, Budget(time.perf_counter(), 1))
        self.assertEqual(choices, [])

    def test_forced_death_does_not_kill_friendly_head(self):
        w, s, b = scene((60, 59), others={61: (2, "A", True, 3)}, units=2)
        w.set_edge(60, 0, KELP)
        w.set_edge(60, 2, KELP)
        bot = Bot()
        bot.world = w
        action, _ = bot.decide(s)
        self.assertNotEqual(action.moves[0], 1)

    def test_trapped_partial_body_uses_legal_emergency_split(self):
        w, s, b = scene((60,59,-1,-1), round_num=450)
        for d in (0,1,2):
            w.set_edge(60, d, KELP)
        bot = Bot()
        bot.world = w
        action, _ = bot.decide(s)
        self.assertEqual(action.child, 2)
        self.assertTrue(preflight(w, s, b, action).safe)


if __name__ == "__main__":
    unittest.main()
