"""Sprint head-on trades: exact MOVE simulation (cb/sprint.py), the search for a
certain sprint head-on (hunt.sprint_trade) and its wiring in Brain.decide.
Skipped for bots without cb/sprint.py."""
import pytest

sprint = pytest.importorskip("cb.sprint")

from cb import geometry as g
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
