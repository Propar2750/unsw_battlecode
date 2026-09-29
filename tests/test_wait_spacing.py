"""feat/c12-wait-spacing: involuntary fragmentation.

- split.WaitTracker / emergency_choice(wait_ok): a boxed-in dragon waits (splits off 2)
  at most cfg.emergency_wait_max_turns turns in a row, and only while a blocking foreign
  body's tail advanced last turn; otherwise a keep_front dragon counts as doomed and
  sacrifices its front (the child takes the bulk) when the child can step
Skipped for bots without these options.
"""
import pytest

from cb import geometry as g
from cb.config import Config

if not hasattr(Config, "emergency_wait_max_turns"):
    pytest.skip("this bot has no emergency wait gate", allow_module_level=True)

from cb.dragons import UNKNOWN_VACATE
from cb.movement import Occupancy, first_steps
from cb.split import WaitTracker, emergency_choice
from cb.vision import Part
from cb.world import EDGE_KELP, WorldMap, pack_part

W = H = 30


def I(x, y):
    return g.idx_of(x, y, W)


class Snap:
    def __init__(self, length=20, units=1, limit=64, rnd=10, parts=(), my_id=1):
        self.length, self.unit_count, self.unit_limit, self.round = length, units, limit, rnd
        self.parts, self.my_id = list(parts), my_id


# ------------------------------------------------------------------ emergency_choice(wait_ok)

def boxed(n=20, blocker_vacate=UNKNOWN_VACATE):
    """Head (5,5) with kelp W and E, our neck S, a foreign segment N (vacate given); our
    body runs straight south, so the child's head (our tail) has a SAFE step south."""
    world = WorldMap(W, H)
    world.set_edge(I(5, 5), g.W, EDGE_KELP)
    world.set_edge(I(5, 5), g.E, EDGE_KELP)
    segs = [I(5, 5 + i) for i in range(n)]
    own = {s: n - i for i, s in enumerate(segs)}
    vac = dict(own)
    vac[I(5, 4)] = blocker_vacate
    occ = Occupancy(vac, set(), set(), own)
    dests = [dest for _, _, dest in first_steps(world, occ, segs[0])]
    return world, occ, segs, dests


def test_giant_waits_only_while_allowed():
    world, occ, segs, dests = boxed()
    cfg = Config(emergency_split_huge_length=16)
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg) == 2
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg, None, True) == 2
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg, None, False) == 18    # sacrifice


def test_real_wait_is_gated_too():
    world, occ, segs, dests = boxed(blocker_vacate=3)                 # frees in 3: a real wait
    cfg = Config()
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg, None, True) == 2
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg, None, False) == 18


def test_keep_front_dragon_not_waiting_counts_as_doomed():
    world, occ, segs, dests = boxed()                                 # unknown vacate: may free
    cfg = Config()
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg, None, True) == 10     # halves
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg, None, False) == 18
    assert emergency_choice(world, occ, Snap(20), segs, dests,
                            Config(emergency_sacrifice_front=False), None, False) == 10


def test_short_dragon_unchanged_by_the_gate():
    world, occ, segs, dests = boxed(n=8)                              # below keep_front's 10
    cfg = Config()
    assert emergency_choice(world, occ, Snap(8), segs, dests, cfg, None, True) == 4
    assert emergency_choice(world, occ, Snap(8), segs, dests, cfg, None, False) == 4


def test_stuck_child_still_gets_two():
    world, occ, segs, dests = boxed()
    for d in (g.W, g.E, g.S):                                         # wall in our tail (5,24)
        world.set_edge(segs[-1], d, EDGE_KELP)
    cfg = Config(emergency_split_huge_length=16)
    assert emergency_choice(world, occ, Snap(20), segs, dests, cfg, None, False) == 2


# ------------------------------------------------------------------ WaitTracker

def blocker_world(tiles, did=7):
    """A foreign dragon `did` on `tiles` (head first) in world.occ."""
    world = WorldMap(W, H)
    for i, t in enumerate(tiles):
        world.occ[t] = pack_part(False, i == 0, g.S, did)
    return world


def parts_of(tiles, did=7):
    return [Part(t, did, False, i == 0, g.S) for i, t in enumerate(tiles)]


BODY = [I(5, 4), I(5, 3), I(5, 2), I(5, 1)]      # north of our head (5,5), tail (5,1)


def test_blocker_that_moved_allows_a_wait():
    cfg = Config(emergency_wait_requires_moving=True)
    wt = WaitTracker()
    prev = BODY + [I(5, 0)]                      # last turn its tail was (5,0)
    wt.observe(Snap(rnd=9, parts=parts_of(prev)))
    world = blocker_world(BODY)
    snap = Snap(rnd=10, parts=parts_of(BODY))
    wt.observe(snap)
    occ = Occupancy({}, set(), set())
    assert wt.moved(world, occ, snap, [I(5, 4), -1, -1, -1])
    assert wt.allowed(world, occ, snap, [I(5, 4), -1, -1, -1], cfg)


def test_blocker_that_ate_or_is_stuck_does_not():
    cfg = Config(emergency_wait_requires_moving=True)
    wt = WaitTracker()
    wt.observe(Snap(rnd=9, parts=parts_of(BODY[1:])))    # it ate: its head moved, its tail did not
    world = blocker_world(BODY)
    snap = Snap(rnd=10, parts=parts_of(BODY))
    wt.observe(snap)
    occ = Occupancy({}, set(), set())
    assert not wt.moved(world, occ, snap, [I(5, 4), -1, -1, -1])
    assert not wt.allowed(world, occ, snap, [I(5, 4), -1, -1, -1], cfg)
    assert wt.allowed(world, occ, snap, [I(5, 4), -1, -1, -1], Config(emergency_wait_requires_moving=False))


def test_no_evidence_without_last_round():
    wt = WaitTracker()
    world = blocker_world(BODY)
    snap = Snap(rnd=10, parts=parts_of(BODY))
    wt.observe(snap)                             # a new process: no previous turn
    assert not wt.moved(world, Occupancy({}, set(), set()), snap, [I(5, 4), -1, -1, -1])
    wt2 = WaitTracker()
    wt2.observe(Snap(rnd=7, parts=parts_of(BODY + [I(5, 0)])))
    wt2.observe(snap)                            # three rounds ago: stale
    assert not wt2.moved(world, Occupancy({}, set(), set()), snap, [I(5, 4), -1, -1, -1])


def test_own_body_and_other_dragons_are_not_the_blocker():
    wt = WaitTracker()
    other = [I(9, 9), I(9, 10)]
    wt.observe(Snap(rnd=9, parts=parts_of(BODY) + parts_of(other + [I(9, 11)], did=8)))
    world = blocker_world(BODY)
    for i, t in enumerate(other):
        world.occ[t] = pack_part(False, i == 0, g.S, 8)
    snap = Snap(rnd=10, parts=parts_of(BODY) + parts_of(other, did=8))
    wt.observe(snap)
    occ = Occupancy({}, set(), set())
    assert not wt.moved(world, occ, snap, [I(5, 4), -1, -1, -1])     # 8 moved, but 7 blocks us
    own = Occupancy({I(5, 4): 3}, set(), set(), {I(5, 4): 3})
    assert not wt.moved(world, own, snap, [I(5, 4), -1, -1, -1])


def test_streak_caps_consecutive_waits():
    cfg = Config(emergency_wait_max_turns=3, emergency_wait_requires_moving=False)
    wt = WaitTracker()
    occ = Occupancy({}, set(), set())
    world = WorldMap(W, H)
    for r in range(3):
        wt.observe(Snap(rnd=r))
        assert wt.allowed(world, occ, Snap(rnd=r), [-1] * 4, cfg)
        wt.record(2)
    wt.observe(Snap(rnd=3))
    assert wt.streak == 3 and not wt.allowed(world, occ, Snap(rnd=3), [-1] * 4, cfg)
    assert wt.allowed(world, occ, Snap(rnd=3), [-1] * 4, Config(emergency_wait_max_turns=0,
                                                                  emergency_wait_requires_moving=False))
    wt.record(18)                                # a sacrifice ends the streak
    wt.observe(Snap(rnd=4))
    assert wt.streak == 0
    wt.record(2)
    wt.observe(Snap(rnd=5))                      # a move (no record) ends it too
    wt.observe(Snap(rnd=6))
    assert wt.streak == 0


# ------------------------------------------------------------------ teammate spacing (targets)

needs_spacing = pytest.mark.skipif(not hasattr(Config, "team_repulsion"), reason="no teammate spacing")

TW = 12
T_NOW = 20


def T(x, y):
    return g.idx_of(x, y, TW)


def spacing_world(team_parts, head=None):
    """A fully explored, empty 12x12 world seen this round, our head (id 1) at (5,5)
    facing W; `team_parts` are (tile, is_head) of teammate id 2."""
    from cb.pathing import bfs
    from cb.vision import Snapshot
    head = T(5, 5) if head is None else head
    world = WorldMap(TW, TW)
    for idx in range(world.n):
        world.observe_tile(idx, T_NOW, False, 100, 0)
    parts = [Part(t, 2, True, h, g.N) for t, h in team_parts]
    snap = Snapshot(T_NOW, 1, "A", 3, 2, 64, g.W, head, parts, g.window_indices(head, 3, TW, TW), [], TW, TW)
    res = bfs(world, Occupancy({}, set(), set()), head, 10_000)
    return world, snap, res


def ranked(world, snap, res, **kw):
    from cb.targets import score_targets
    return [t.idx for t in score_targets(world, snap, res, Config(**kw), [], {})]


@needs_spacing
def test_pearl_next_to_a_teammate_loses_to_a_farther_free_one():
    world, snap, res = spacing_world([(T(8, 2), True), (T(8, 1), False)])
    near_mate, free = T(7, 3), T(5, 9)                   # distance 4 and 4; (7,3) is 2 from (8,2)
    world.pearl[near_mate] = world.pearl[free] = 1
    assert ranked(world, snap, res, team_repulsion=1.0) == [near_mate, free]     # BFS order tie
    assert ranked(world, snap, res, team_repulsion=0.3) == [free, near_mate]
    assert ranked(world, snap, res, team_repulsion=0.3, team_repulsion_radius=1) == [near_mate, free]


@needs_spacing
def test_our_own_parts_and_enemies_do_not_repel():
    world, snap, res = spacing_world([])
    snap.parts = [Part(T(8, 2), 1, True, False, g.N), Part(T(8, 1), 9, False, True, g.N)]
    near, free = T(7, 3), T(5, 9)
    world.pearl[near] = world.pearl[free] = 1
    assert ranked(world, snap, res, team_repulsion=0.3) == [near, free]


@needs_spacing
def test_first_step_towards_a_teammate_is_discounted():
    world, snap, res = spacing_world([(T(5, 2), True)])  # 2 north of the step N (5,4)
    north, south = T(5, 1), T(5, 9)
    world.pearl[north] = world.pearl[south] = 1          # distance 4 both ways
    assert ranked(world, snap, res, team_repulsion=1.0, team_step_repulsion=1.0)[0] == north
    assert ranked(world, snap, res, team_repulsion=1.0, team_step_repulsion=0.5)[0] == south


@needs_spacing
def test_pearl_a_teammate_head_is_closer_to():
    world, snap, res = spacing_world([(T(9, 6), True)])
    theirs, ours = T(7, 6), T(3, 3)                      # 3 and 4 from us; (7,6) is 2 from the mate
    world.pearl[theirs] = world.pearl[ours] = 1
    assert ranked(world, snap, res, team_repulsion=1.0, team_contested_penalty=1.0) == [theirs, ours]
    assert ranked(world, snap, res, team_repulsion=1.0, team_contested_penalty=0.5) == [ours, theirs]


@needs_spacing
def test_team_zone_radius_and_kelp():
    from cb.targets import team_zone
    world = WorldMap(TW, TW)
    assert team_zone(world.nbr, [T(5, 5)], 0) == {T(5, 5)}
    assert len(team_zone(world.nbr, [T(5, 5)], 1)) == 5
    assert len(team_zone(world.nbr, [T(5, 5)], 2)) == 13
    world.set_edge(T(5, 5), g.E, EDGE_KELP)
    zone = team_zone(world.nbr, [T(5, 5)], 1)
    assert T(6, 5) not in zone and len(zone) == 4


# ------------------------------------------------------------------ density cap for forced splits

needs_density = pytest.mark.skipif(not hasattr(Config, "involuntary_split_cells_per_dragon"),
                                   reason="no density cap")


def sized_snap(length, units, w=48, h=24):
    from cb.vision import Snapshot
    return Snapshot(100, 0, "A", length, units, 64, g.N, 0, [], [], [], w, h)


@needs_density
def test_short_dragons_stop_forced_splits_when_the_team_is_dense():
    from cb.split import emergency_allowed, too_dense
    cfg = Config(involuntary_split_cells_per_dragon=40, involuntary_split_min_length=10,
                 emergency_reserve_units=0)
    # 48 x 24 = 1152 tiles: 28 dragons need 1120, 29 need 1160
    assert not too_dense(sized_snap(9, 28), cfg) and emergency_allowed(sized_snap(9, 28), cfg)
    assert too_dense(sized_snap(9, 29), cfg) and not emergency_allowed(sized_snap(9, 29), cfg)
    assert not too_dense(sized_snap(10, 40), cfg) and emergency_allowed(sized_snap(10, 40), cfg)
    assert not too_dense(sized_snap(9, 60), Config(involuntary_split_cells_per_dragon=0))


@needs_density
def test_density_cap_needs_a_map_size_and_is_off_on_small_maps():
    from cb.config import apply_map_profile
    from cb.split import too_dense
    cfg = Config(involuntary_split_cells_per_dragon=40)
    assert not too_dense(Snap(length=5, units=60), cfg)          # no w/h: never dense
    small = Config()
    apply_map_profile(small, 16, 16)
    assert small.involuntary_split_cells_per_dragon == small.small_involuntary_split_cells_per_dragon == 0
    assert not too_dense(sized_snap(5, 60, 16, 16), small)
    assert too_dense(sized_snap(5, 60, 16, 16), Config(involuntary_split_cells_per_dragon=40))


@needs_density
def test_trapped_split_obeys_the_density_cap():
    from cb.split import trapped_split
    from cb.movement import trap_rank
    world = WorldMap(W, H)                                      # 30 x 30 = 900 tiles
    for y in range(0, 12):                                     # a closed 1-wide column at x = 5
        world.set_edge(I(5, y), g.W, EDGE_KELP)
        world.set_edge(I(5, y), g.E, EDGE_KELP)
    world.set_edge(I(5, 0), g.N, EDGE_KELP)
    world.set_edge(I(5, 11), g.S, EDGE_KELP)
    segs = [I(5, 2 + i) for i in range(8)]
    own = {s: 8 - i for i, s in enumerate(segs)}
    occ = Occupancy(dict(own), set(), set(), own)
    dest = I(5, 1)
    _, slack, room, count = trap_rank(world, occ, dest, 8, 8, 140, segs[-1], 1)
    pocket = (1 if slack >= 0 else 0, room, count)
    from cb.vision import Snapshot
    loose = Snapshot(10, 0, "A", 8, 20, 64, g.N, segs[0], [], [], [], W, H)       # 20 * 40 < 900
    dense = Snapshot(10, 0, "A", 8, 30, 64, g.N, segs[0], [], [], [], W, H)       # 30 * 40 > 900
    cfg = Config(emergency_reserve_units=0)
    assert trapped_split(world, occ, loose, segs, cfg, pocket, dest) == 6
    assert trapped_split(world, occ, dense, segs, cfg, pocket, dest) == 0
    assert trapped_split(world, occ, dense, segs, Config(emergency_reserve_units=0,
                                                         involuntary_split_cells_per_dragon=0), pocket, dest) == 6
