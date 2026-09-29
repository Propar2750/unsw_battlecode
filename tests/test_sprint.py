"""Sprint head-on trades: exact MOVE simulation (cb/sprint.py), the search for a
certain sprint head-on (hunt.sprint_trade) and its wiring in Brain.decide.
Skipped for bots without cb/sprint.py."""
import pytest

sprint = pytest.importorskip("cb.sprint")

from cb import geometry as g
from cb import hunt
from cb.budget import Budget
from cb.config import Config
from cb.dragons import reconstruct
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import EDGE_KELP, EDGE_PORTAL, WorldMap

W = H = 12
N, E, S, Wd = g.N, g.E, g.S, g.W
ALL = set(range(W * H))


def I(x, y):
    return g.idx_of(x % W, y % H, W)


def T(*xys):
    return tuple(I(x, y) for x, y in xys)


def seen_world():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    return world


def sim(body, dirs, blocked=(), heads=None, pearls=(), visible=ALL, world=None, length=None):
    world = world or seen_world()
    return sprint.simulate(world.nbr, body, set(blocked), heads or {}, set(pearls), visible, dirs, length)


# ------------------------------------------------------------------ simulate: per-step rules

def test_the_tail_tile_is_blocked_on_the_first_step_and_free_later():
    body = T((5, 5), (5, 6), (4, 6), (4, 5))            # coiled: the tail is west of the head
    assert sim(body, [Wd])[:2] == (sprint.DEAD_SELF, 1)
    status, steps, _, nb, ln, _ = sim(body, [N, Wd, S])  # (5,4), (4,4), then the old tail tile (4,5)
    assert (status, steps) == (sprint.OK, 3)
    assert nb == T((4, 5), (4, 4)) and ln == 2


def test_a_later_step_is_checked_against_the_body_the_previous_step_left():
    body = T((5, 5), (6, 5), (6, 6), (5, 6), (4, 6))
    # N then S: straight back into the neck (5,5)
    assert sim(body, [N, S])[:2] == (sprint.DEAD_SELF, 2)


def test_length_two_cannot_pay_for_a_second_step():
    body = T((5, 5), (6, 5))
    assert sim(body, [N])[0] == sprint.OK
    assert sim(body, [N, N])[:2] == (sprint.DEAD_UNPAID, 2)
    # the pay check comes before the destination: no head-on with an enemy two steps away
    assert sim(body, [N, N], blocked=T((5, 3)), heads={I(5, 3): 7})[:2] == (sprint.DEAD_UNPAID, 2)


def test_a_dragon_of_length_l_takes_l_minus_one_steps():
    body = T((5, 5), (6, 5), (7, 5), (8, 5))
    status, steps, _, nb, ln, _ = sim(body, [N, N, N])
    assert (status, steps, ln) == (sprint.OK, 3, 2) and nb == T((5, 2), (5, 3))
    assert sim(body, [N, N, N, N])[:2] == (sprint.DEAD_UNPAID, 4)


def test_a_pearl_on_the_first_step_grows_us():
    body = T((5, 5), (6, 5))
    status, _, _, nb, ln, eaten = sim(body, [N], pearls=T((5, 4)))
    assert status == sprint.OK and ln == 3 and nb == T((5, 4), (5, 5), (6, 5)) and eaten == T((5, 4))
    # ... and so pays for a second step
    status, _, _, nb, ln, _ = sim(body, [N, N], pearls=T((5, 4)))
    assert status == sprint.OK and ln == 2 and nb == T((5, 3), (5, 4))


def test_a_pearl_on_a_later_step_pays_for_it():
    body = T((5, 5), (6, 5), (7, 5))
    status, _, _, nb, ln, _ = sim(body, [N, N], pearls=T((5, 3)))
    assert status == sprint.OK and ln == 3 and nb == T((5, 3), (5, 4), (5, 5))
    assert sim(body, [N, N, N])[:2] == (sprint.DEAD_UNPAID, 3)
    assert sim(body, [N, N, N], pearls=T((5, 3)))[0] == sprint.OK


def test_other_dragons_bodies_and_heads():
    body = T((5, 5), (6, 5), (7, 5))
    status, steps, victim = sim(body, [N, N], blocked=T((5, 3), (5, 2)), heads={I(5, 3): 9})[:3]
    assert (status, steps, victim) == (sprint.HEAD_ON, 2, 9)
    assert sim(body, [N, N], blocked=T((5, 3), (5, 2)), heads={I(5, 2): 9})[:2] == (sprint.DEAD_BODY, 2)


def test_kelp_kills():
    world = seen_world()
    world.set_edge(I(5, 4), N, EDGE_KELP)
    assert sim(T((5, 5), (6, 5), (7, 5)), [N, N], world=world)[:2] == (sprint.DEAD_KELP, 2)


def test_a_linked_portal_leads_out_of_its_partner():
    world = seen_world()
    world.set_edge(I(5, 5), N, EDGE_PORTAL, 1)
    world.set_edge(I(8, 8), N, EDGE_PORTAL, 1)
    status, _, _, nb, _, _ = sim(T((5, 5), (5, 6), (5, 7)), [N, N], world=world)
    assert status == sprint.OK and nb == T((8, 6), (8, 7))


def test_an_unlinked_portal_or_a_tile_outside_the_window_is_unknown():
    world = seen_world()
    world.set_edge(I(5, 4), N, EDGE_PORTAL, 1)          # the far end is not seen yet
    body = T((5, 5), (6, 5), (7, 5), (8, 5))
    assert sim(body, [N, N], world=world)[:2] == (sprint.UNKNOWN, 2)
    window = set(g.window_indices(I(5, 5), 3, W, H))
    assert sim(body, [Wd, Wd, Wd], visible=window)[0] == sprint.OK       # (2,5) is the window's edge
    assert sim(body, [Wd, Wd, Wd, Wd], visible=window, length=6)[:2] == (sprint.UNKNOWN, 4)


def test_wrap_around():
    status, _, _, nb, _, _ = sim(T((0, 5), (1, 5), (2, 5)), [Wd, N])
    assert status == sprint.OK and nb == T((11, 4), (11, 5))


def test_a_known_prefix_of_a_longer_body_is_only_cut_at_the_true_length():
    status, _, _, nb, ln, _ = sim(T((5, 5), (6, 5)), [N, N], length=5)
    assert status == sprint.OK and ln == 4 and nb == T((5, 3), (5, 4), (5, 5), (6, 5))


# ------------------------------------------------------------------ sprint_trade

def dragon(did, mine, tiles):
    """Parts of a dragon from its tiles, head first, with the engine's facings."""
    xy = [(x % W, y % H) for x, y in tiles]
    parts = []
    for i, (x, y) in enumerate(xy):
        a, b = (xy[1], xy[0]) if i == 0 else (xy[i], xy[i - 1])
        f = g.direction_towards(I(*a), I(*b), W, H) if len(xy) > 1 else N
        parts.append(Part(I(x, y), did, mine, i == 0, f))
    return parts


def snap_of(parts, my_id, head, units=3, rnd=1):
    length = sum(1 for p in parts if p.dragon_id == my_id)
    facing = next(p.facing for p in parts if p.dragon_id == my_id and p.is_head)
    return Snapshot(rnd, my_id, "A", length, units, 64, facing, head, parts,
                    g.window_indices(head, 3, W, H), [], W, H)


def trade(parts, units=3, pearls=(), budget=None, **cfg):
    """sprint_trade for dragon 5, whose head is at (5, 5)."""
    snap = snap_of(parts, 5, I(5, 5), units)
    world = seen_world()
    for t in pearls:
        world.pearl[t] = 1
    dragons, _ = reconstruct(snap)
    own = [p.idx for p in parts if p.dragon_id == 5]
    return hunt.sprint_trade(world, snap, dragons, own, Config(**cfg), budget)


ME4 = dragon(5, True, [(5, 5), (6, 5), (7, 5), (8, 5)])
ME3 = dragon(5, True, [(5, 5), (6, 5), (7, 5)])
ENEMY6 = dragon(7, False, [(3, 4), (2, 4), (2, 3), (3, 3), (4, 3), (5, 3)])     # head 3 steps away


def test_sprints_onto_a_longer_enemy_three_steps_away():
    assert trade(ME4 + ENEMY6) == [N, Wd, Wd]


def test_one_step_is_the_adjacent_trade():
    me = dragon(5, True, [(5, 5), (6, 5)])
    enemy = dragon(7, False, [(5, 4), (4, 4), (3, 4), (2, 4), (2, 3)])
    assert trade(me + enemy) == [N]


def test_six_steps_away():
    me = dragon(5, True, [(5, 5), (5, 4), (5, 3), (5, 2), (6, 2), (7, 2), (8, 2)])      # length 7
    enemy = dragon(7, False, [(2, 8), (3, 8), (4, 8), (5, 8), (6, 8), (7, 8), (8, 8), (8, 7), (8, 6)])
    path = trade(me + enemy)
    assert path is not None and len(path) == 6
    assert sprint.simulate(seen_world().nbr, [p.idx for p in me], {p.idx for p in enemy}, {I(2, 8): 7},
                           set(), ALL, path)[:3] == (sprint.HEAD_ON, 6, 7)


def test_refuses_what_it_cannot_pay_for_unless_a_pearl_pays():
    assert trade(ME3 + ENEMY6) is None                           # length 3: two steps at most
    assert trade(ME3 + ENEMY6, pearls=T((5, 4))) == [N, Wd, Wd]    # the pearl on step 1 pays for step 3


def test_refuses_a_short_enemy_or_below_the_gain():
    assert trade(ME4 + ENEMY6[:5]) is None                       # 5 < 4 + 2
    assert trade(ME4 + ENEMY6[:5], sprint_min_gain=1) == [N, Wd, Wd]
    assert trade(ME4 + ENEMY6, sprint_min_enemy=7) is None


def test_refuses_with_too_few_units_or_when_too_long_or_off():
    assert trade(ME4 + ENEMY6, units=2) is None
    assert trade(ME4 + ENEMY6, sprint_attack_max_length=3) is None
    assert trade(ME4 + ENEMY6, sprint_attack=False) is None
    assert trade(ME4 + ENEMY6, trade_enabled=False) is None


def test_never_through_a_teammate_head_and_never_onto_one():
    enemy = dragon(7, False, [(3, 5), (3, 6), (3, 7), (2, 7), (2, 6), (2, 5)])       # 2 steps west
    mate = dragon(9, True, [(4, 5), (4, 4), (4, 3)])                                # head in between
    assert trade(ME3 + enemy) == [Wd, Wd]
    assert trade(ME3 + enemy + mate) is None
    long_mate = dragon(9, True, [(5, 4), (4, 4), (4, 3), (3, 3), (2, 3), (2, 2)])
    assert trade(ME3 + long_mate) is None


def test_never_through_a_body():
    enemy = dragon(7, False, [(3, 5), (3, 6), (3, 7), (2, 7), (2, 6), (2, 5)])
    wall = dragon(8, False, [(4, 8), (4, 7), (4, 6), (4, 5), (4, 4), (4, 3)])
    # (4,5) is a body: the only 2-step route is closed, and 3 steps is more than length 3 pays
    assert trade(ME3 + enemy + wall, sprint_max_enemy_heads=0) is None


def test_refuses_a_target_outside_the_window():
    me = dragon(5, True, [(5, 5), (6, 5), (7, 5), (8, 5), (8, 6), (7, 6)])           # length 6: 5 steps
    enemy = dragon(7, False, [(1, 5), (1, 6), (1, 7), (1, 8), (0, 8), (0, 7), (0, 6), (0, 5)])
    assert trade(me + enemy) is None


def test_crowd_limit():
    others = dragon(20, False, [(8, 8), (8, 7)]) + dragon(21, False, [(2, 8), (2, 7)]) \
        + dragon(22, False, [(8, 2), (8, 1)])
    assert trade(ME4 + ENEMY6 + others[:4]) == [N, Wd, Wd]           # 3 enemy heads
    assert trade(ME4 + ENEMY6 + others) is None                     # 4
    assert trade(ME4 + ENEMY6 + others, sprint_max_enemy_heads=0) == [N, Wd, Wd]


def test_prefers_the_longest_enemy_then_the_fewest_steps():
    near = dragon(8, False, [(5, 6), (4, 6), (3, 6), (3, 7), (4, 7), (5, 7)])        # adjacent, 6 long
    assert trade(ME4 + ENEMY6 + near) == [S]
    far = dragon(7, False, [(3, 4), (2, 4), (2, 3), (3, 3), (4, 3), (5, 3), (6, 3)])
    assert trade(ME4 + far + near) == [N, Wd, Wd]


def test_budget_and_node_caps_stop_the_search():
    assert trade(ME4 + ENEMY6, budget=Budget(0, 0)) is None
    assert trade(ME4 + ENEMY6, sprint_max_nodes=2) is None
    assert trade(ME4 + ENEMY6, budget=Budget(10**15, 10**15)) == [N, Wd, Wd]


def test_brain_takes_the_sprint_trade():
    snap = snap_of(ME4 + ENEMY6, 5, I(5, 5))
    dec = Brain(Config(split_voluntary=False), seen_world()).decide(snap, Budget(10**15, 10**15))
    assert dec.reason == "sprint-trade" and dec.action.dirs == [N, Wd, Wd]
    assert dec.action.to_line() == "MOVE NWW"
    dec = Brain(Config(split_voluntary=False, sprint_attack=False), seen_world()).decide(
        snap, Budget(10**15, 10**15))
    assert dec.reason != "sprint-trade" and len(dec.action.dirs) == 1


def test_brain_records_every_step_of_the_sprint():
    brain = Brain(Config(split_voluntary=False), seen_world())
    brain.decide(snap_of(ME4 + ENEMY6, 5, I(5, 5)), Budget(10**15, 10**15))
    assert brain.last_moves == [N, Wd, Wd]
    # should the engine let us live, the body follows the sprint (length 4 -> 2)
    after = dragon(5, True, [(3, 4), (4, 4)])
    snap = Snapshot(2, 5, "A", 2, 3, 64, Wd, I(3, 4), after, g.window_indices(I(3, 4), 3, W, H), [], W, H)
    brain.decide(snap, Budget(10**15, 10**15))
    assert brain.body.segments == [I(3, 4), I(4, 4)]
