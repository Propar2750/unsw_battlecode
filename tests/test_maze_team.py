"""lab/maze: calibrated teammate rules and the long-dragon emergency split on big maps.

- build_occupancy(contested_forced_only=True): a lower-id teammate's neighbour is
  contested only when it is that teammate's single free exit.
- after_path(keep_contested=False): the contested set (tiles next to lower-id teammate
  heads *now*) is not carried to the end of a planned path.
- split.emergency_allowed: a dragon at least cfg.emergency_split_huge_length long may
  emergency-split whatever the team size (below the unit limit).
- split.emergency_split(wait=True): with no own segment next to the head, a long dragon
  splits off 2 segments instead of its rear half; Brain.decide sets `wait` when a blocked
  neighbour tile frees within cfg.emergency_wait_max turns.

Skipped for bots without these options (claudebot1-6, other labs). claudebot7 ported only
the emergency-split rules; the teammate diagnostics (team_contested_forced_only,
team_contested_after_path) are lab/maze only and their tests skip there."""
import pytest

from cb.config import Config

if not hasattr(Config, "emergency_wait_max"):
    pytest.skip("this bot has no lab/maze options", allow_module_level=True)

needs_team_diagnostics = pytest.mark.skipif(
    not hasattr(Config, "team_contested_forced_only"),
    reason="lab/maze's teammate diagnostics (not ported to claudebot7)")

from cb import geometry as g
from cb.actions import Split
from cb.budget import Budget
from cb.dragons import OwnBody, reconstruct
from cb.movement import Occupancy, after_path, build_occupancy, reachable_area
from cb.split import emergency_allowed, emergency_split
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import EDGE_KELP, WorldMap

W = H = 12


def I(x, y):
    return g.idx_of(x, y, W)


def snap_of(parts, my_id, head, unit_count=3, length=None):
    if length is None:
        length = sum(1 for p in parts if p.dragon_id == my_id)
    return Snapshot(1, my_id, "A", length, unit_count, 64, g.W, head, parts,
                    g.window_indices(head, 3, W, H), [], W, H)


def line(x0, y0, n, did, mine, facing):
    """Head at (x0, y0) facing `facing`, the body trailing straight the other way."""
    dx, dy = -g.DX[facing], -g.DY[facing]
    return [Part(I((x0 + dx * i) % W, (y0 + dy * i) % H), did, mine, i == 0, facing) for i in range(n)]


def occupancy(world, snap, forced_only):
    dragons, vac = reconstruct(snap)
    body = OwnBody(W, H)
    body.update(snap, dragons, [], 0)
    return build_occupancy(world, snap, dragons, vac, body.vacate_table(), 0, False, forced_only)


# ------------------------------------------------------------------ forced-only contested

@needs_team_diagnostics
def test_teammate_with_several_exits_contests_nothing():
    world = WorldMap(W, H)
    me = line(5, 5, 3, 5, True, g.W)
    lower = line(3, 2, 2, 2, True, g.S)              # head (3,2): exits W, E, S all free
    o = occupancy(world, snap_of(me + lower, 5, I(5, 5)), True)
    assert not o.contested
    assert I(3, 3) not in o.risky_tiles              # still not risky (it has already moved)
    full = occupancy(world, snap_of(me + lower, 5, I(5, 5)), False)
    assert {I(2, 2), I(4, 2), I(3, 3)} <= full.contested   # claudebot6's rule contests all three


@needs_team_diagnostics
def test_teammate_with_one_exit_contests_it():
    world = WorldMap(W, H)
    world.set_edge(I(5, 3), g.W, EDGE_KELP)
    world.set_edge(I(5, 3), g.E, EDGE_KELP)
    me = line(5, 6, 3, 5, True, g.W)
    lower = line(5, 3, 3, 2, True, g.S)              # head (5,3) between kelp, neck (5,2)
    o = occupancy(world, snap_of(me + lower, 5, I(5, 6)), True)
    assert o.contested == {I(5, 4)}
    # the flood from (4,4) does not count the forced tile
    with_c, _ = reachable_area(world, o, I(4, 4), 1, 10_000, 10_000)
    o.contested = set()
    without, _ = reachable_area(world, o, I(4, 4), 1, 10_000, 10_000)
    assert with_c == without - 1


@needs_team_diagnostics
def test_our_head_and_higher_ids_do_not_count_as_exits_taken_or_given():
    """Our own head is not an exit for the teammate; a higher-id teammate stays risky."""
    world = WorldMap(W, H)
    world.set_edge(I(5, 3), g.W, EDGE_KELP)
    me = line(6, 3, 3, 5, True, g.W)                 # our head (6,3) east of the teammate
    lower = line(5, 3, 3, 2, True, g.S)              # exits: W kelp, E our head, S (5,4)
    higher = line(9, 9, 2, 9, True, g.S)
    o = occupancy(world, snap_of(me + lower + higher, 5, I(6, 3)), True)
    assert o.contested == {I(5, 4)}
    assert I(9, 10) in o.risky_tiles


# ------------------------------------------------------------------ after_path

@needs_team_diagnostics
def test_contested_is_not_carried_to_the_end_of_a_path():
    """A path of 3 steps ends next to a tile that was contested now; the teammate has
    moved three times since, so only keep_contested=True still blocks it."""
    world = WorldMap(W, H)
    for x in range(W):                               # a 1-wide corridor along row 5
        world.set_edge(I(x, 5), g.N, EDGE_KELP)
        world.set_edge(I(x, 5), g.S, EDGE_KELP)
    body = [I(2, 5), I(1, 5)]
    occ = Occupancy({I(1, 5): 1}, set(), set(), {I(2, 5): 2, I(1, 5): 1}, 0,
                    contested={I(6, 5)})
    path = [I(3, 5), I(4, 5), I(5, 5)]
    keep = after_path(world, occ, body, 2, path, 8, 140, 1, None, True)
    drop = after_path(world, occ, body, 2, path, 8, 140, 1, None, False)
    assert drop[2] > keep[2]                         # more room without the stale tile
    assert drop[0]


# ------------------------------------------------------------------ emergency split

def snap(length, unit_count=1, unit_limit=64):
    return Snapshot(1, 0, "A", length, unit_count, unit_limit, g.N, I(5, 5), [], [], [], W, H)


def test_huge_dragon_may_split_in_a_full_team():
    caps = dict(emergency_split_max_units=8, emergency_split_long_max_units=32)  # claudebot7's caps
    c = Config(emergency_split_huge_length=30, **caps)
    assert emergency_allowed(snap(30, 40), c)
    assert not emergency_allowed(snap(29, 40), c)    # the long rule's team cap (32) applies
    assert emergency_allowed(snap(29, 20), c)
    assert not emergency_allowed(snap(80, 64, 64), c)    # never at the unit limit
    assert not emergency_allowed(snap(80, 40), Config(emergency_split_huge_length=0, **caps))


def test_wait_splits_off_two_instead_of_half():
    straight = [I(5, 5 + i) for i in range(12)]
    blocked = [-1, -1, -1, -1]
    assert emergency_split(snap(40), straight, blocked, keep_front=True) == 20
    assert emergency_split(snap(40), straight, blocked, keep_front=True, wait=True) == 2
    assert emergency_split(snap(40), straight, blocked, keep_front=False, wait=True) == 20
    # a candidate own segment still wins over waiting
    coil = [I(5, 5), I(5, 6), I(6, 6), I(6, 5), I(6, 4), I(5, 4)] + [I(4, 4 + i) for i in range(6)]
    k = emergency_split(snap(12), coil, [I(5, 4), I(6, 5), I(5, 6), I(4, 5)], keep_front=True, wait=True)
    assert k == 12 - 7                               # j = 7, (4,5), is the furthest candidate


def test_brain_waits_when_the_blocker_moves_on_soon():
    """Our head (5,5) is boxed: kelp W and E, our own neck S, and N a foreign body whose
    tile frees in 2 turns. A 40-long dragon splits off 2 (waits) with emergency_wait_max 8,
    and its rear half with 0."""
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    world.set_edge(I(5, 5), g.W, EDGE_KELP)
    world.set_edge(I(5, 5), g.E, EDGE_KELP)
    me = [Part(I(5, 5 + i), 5, True, i == 0, g.N) for i in range(6)]      # head (5,5), body south
    other = [Part(I(3, 4), 7, False, True, g.W), Part(I(4, 4), 7, False, False, g.W),
             Part(I(5, 4), 7, False, False, g.W)]                         # its tail on (5,4)
    s = snap_of(me + other, 5, I(5, 5), unit_count=40, length=40)
    for wait_max, want in ((8, 2), (0, 20)):
        no_huge_wait = {"emergency_wait_huge": False} if hasattr(Config, "emergency_wait_huge") else {}
        if hasattr(Config, "emergency_wait_requires_moving"):
            # a fresh Brain has no previous turn to see the blocker move (tests/test_wait_spacing.py)
            no_huge_wait["emergency_wait_requires_moving"] = False
        cfg = Config(split_voluntary=False, emergency_split_huge_length=30, emergency_wait_max=wait_max,
                     **no_huge_wait)
        brain = Brain(cfg, world)
        dec = brain.decide(s, Budget(10**15, 10**15))
        assert dec.reason == "emergency-split"
        assert isinstance(dec.action, Split) and dec.action.count == want
