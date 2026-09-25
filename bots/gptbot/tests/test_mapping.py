import unittest
import time
from support import scene
from mapping import Map, OPEN, KELP, PORTAL
from model import Budget


class MappingTests(unittest.TestCase):
    def test_second_observation_immediately_links_old_portal_endpoint(self):
        from model import Snapshot
        w=Map(11,11)
        def observe(rnd,cell,edges):
            w.update(Snapshot(rnd,0,'A',11,11,64,2,1,cell,0,
                              {cell:(False,-1)}, {},edges))
        observe(1,30,[(30,0,PORTAL,12)])
        self.assertEqual(w.transition(30,0),(-2,0))
        # The reverse side of the same physical edge is not its partner.
        observe(2,19,[(19,2,PORTAL,12)])
        self.assertEqual(len(w.portals[12]),1)
        observe(3,85,[(85,0,PORTAL,12)])
        self.assertEqual(w.transition(30,0),(74,2))
        self.assertEqual(w.transition(74,2),(30,2))

    def test_metered_symmetry_retains_unprocessed_evidence(self):
        w,s,b = scene()
        pending = set(w.changed)
        w.update_symmetry(Budget(time.perf_counter()-1,.1))
        self.assertEqual(w.changed,pending)
        w.update_symmetry(Budget(time.perf_counter(),1,1000))
        self.assertEqual(len(pending)-len(w.changed),64)
        w.update_symmetry()
        self.assertFalse(w.changed)

    def test_wrap_and_two_physical_slots(self):
        w = Map(10, 12)
        self.assertEqual([w.geometric(0, d) for d in range(4)], [110, 1, 10, 9])
        w.set_edge(0, 3, KELP)
        self.assertEqual(w.transition(9, 1), (-1, 2))

    def test_portal_both_orientations_and_all_sides(self):
        for direction in (0, 3):
            w = Map(11, 11)
            a, b = 30, 85
            w.set_edge(a, direction, PORTAL, 12)
            self.assertEqual(w.transition(a, direction), (-2, 0))
            w.set_edge(b, direction, PORTAL, 12)
            ao, bo = w.geometric(a, direction), w.geometric(b, direction)
            self.assertEqual(w.transition(a, direction), (bo, 2))
            self.assertEqual(w.transition(ao, (direction+2)%4), (b, 2))
            self.assertEqual(w.transition(b, direction), (ao, 2))
            self.assertEqual(w.transition(bo, (direction+2)%4), (a, 2))
            w.set_edge(a, direction, PORTAL, 12)
            self.assertEqual(len(w.portals[12]), 2)

    def test_mirror_is_involution_for_slots_and_wrap(self):
        w = Map(10, 12)
        for symmetry in ("x", "y", "xy"):
            for slot in range(w.n * 4):
                m = w.mirror_slot(slot, symmetry)
                self.assertEqual(w.mirror_slot(m, symmetry), slot)
                self.assertEqual(w.mirror_slot(w.opposite_slot(slot), symmetry), w.opposite_slot(m))

    def test_unique_symmetry_reads_without_overwriting(self):
        w = Map(11, 11)
        w.symmetries = {"x"}
        w.set_edge(24, 1, KELP)
        mirror_slot = w.mirror_slot(24*4+1, "x")
        self.assertEqual(w.edge[mirror_slot], 0)
        self.assertEqual(w.transition(mirror_slot//4, mirror_slot%4, infer=True), (-1, 1))
        self.assertEqual(w.edge[mirror_slot], 0)
        w.set_edge(mirror_slot//4, mirror_slot%4, OPEN)
        w.update_symmetry()
        self.assertFalse(w.symmetries)
        self.assertEqual(w.transition(mirror_slot//4, mirror_slot%4)[1], 2)

    def test_no_consensus_no_fill(self):
        w = Map(11, 11)
        w.set_edge(24, 1, KELP)
        target = w.mirror_slot(24*4+1, "x")
        self.assertEqual(w.transition(target//4, target%4, infer=True), (-2, 0))

    def test_portal_mirror_can_have_different_pair_ids(self):
        w = Map(11, 11)
        w.symmetries = {"x"}
        for cell in (13, 35):
            w.set_edge(cell, 0, PORTAL, 5)
            mirrored = w.mirror(cell, "x")
            w.set_edge(mirrored, 0, PORTAL, 42)
        w.update_symmetry()
        self.assertEqual(w.symmetries, {"x"})
        self.assertEqual(w.portal_mirrors["x"], {5: 42, 42: 5})

    def test_infer_portal_geometry_not_pid(self):
        w = Map(11, 11)
        w.symmetries = {"x"}
        w.set_edge(13, 0, PORTAL, 5)
        w.set_edge(35, 0, PORTAL, 5)
        mirrored = w.mirror(13, "x")
        dest, confidence = w.transition(mirrored, 0, infer=True)
        self.assertEqual((dest, confidence), (w.mirror(w.geometric(35, 0), "x"), 1))
        self.assertEqual(w.portal_id[mirrored*4], -1)
        self.assertEqual(len(w.portals[5]), 2)

    def test_clocks_do_not_eliminate_terrain_symmetry(self):
        w = Map(11, 11)
        w.symmetries = {"x"}
        a, b = 13, w.mirror(13, "x")
        w.visible = {a, b}
        w.now = 10
        w.next_spawn[a], w.next_spawn[b] = 15, 18
        w.update_symmetry()
        self.assertEqual(w.symmetries, {"x"})
        self.assertNotIn("x", w.clock_symmetries)

    def test_expired_countdowns_not_symmetry_contradiction(self):
        w = Map(11, 11)
        a, b = 13, w.mirror(13, "x")
        w.visible, w.now = {a}, 10
        w.next_spawn[a], w.next_spawn[b] = 15, 8
        w.update_symmetry()
        self.assertIn("x", w.clock_symmetries)

    def test_dynamic_sightings_override_beliefs_without_mirroring(self):
        w, s, b = scene(pearls=(60,))
        self.assertEqual(w.pearl_probability(60, s.round), 1)
        self.assertLess(w.pearl_probability(60, s.round + 20), 0.3)
        s.tiles[60] = (False, 3)
        s.round += 1
        w.update(s)
        self.assertEqual(w.next_spawn[60], s.round + 3)
        self.assertEqual(w.pearl_probability(60, s.round), 0)
        self.assertLess(w.pearl_probability(60, s.round + 3), 1)


if __name__ == "__main__":
    unittest.main()
