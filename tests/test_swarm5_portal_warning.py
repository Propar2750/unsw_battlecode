"""claudeswarm5: the portal warning (claudebot14's fix for friendly head-ons through
portals): a head that ends its turn on a portal tile sonars that tile through the portal
edges (comms.portal_warning, Brain._warn); a teammate that hears it treats the tile as a
teammate's head (Gossip.warned, Brain._warned_heads). Skipped unless the bot under test is
claudeswarm5 or later."""
import pytest

from cb.config import Config
if not hasattr(Config, "portal_warning"):
    pytest.skip("this bot has no portal warning", allow_module_level=True)

from cb import geometry as g
from cb.budget import Budget
from cb.comms import F_WARN, T_CHAMP, T_DEAD, Gossip, decode, encode, portal_warning
from cb.config import apply_swarm_profile
from cb.strategy import Brain
from cb.vision import observe
from cb.world import EDGE_PORTAL, WorldMap
from tests.fakes import Board, FakeController, MapData, make_game

W = H = 14


def I(x, y):
    return y * W + x


def board():
    """Our 3-long dragon, head (6,6) facing east, in open water; the north side of (6,6)
    is a portal whose other end (north side of (12,12)) is outside the window."""
    m = MapData(W, H)
    m.set_edge(6, 6, g.N, 2, 5)
    m.set_edge(12, 12, g.N, 2, 5)
    m.dragons.append((0, [(6, 6), (5, 6), (4, 6)]))
    return Board(m)


def cfg(**over):
    base = dict(blind_portal_idle_turns=3, blind_portal_min_units=1, split_voluntary=False,
                comms_enabled=True, portal_warning=True)
    base.update(over)
    return Config(**base)


def decide(c, sonar=(), idle=0, rnd=20, linked=True):
    b = board()
    world = WorldMap(W, H)
    if linked:
        world.set_edge(I(12, 12), g.N, EDGE_PORTAL, 5)
    brain = Brain(c, world)
    brain.idle_turns = idle
    snap = observe(FakeController(b, 0, sonar), make_game(b, rnd), world)
    return brain.decide(snap, Budget(10 ** 15, 10 ** 15)), brain, world


def warn_word(x, y, rnd, did=9, length=4):
    return encode(T_DEAD, did, length, x, y, rnd, g.S, F_WARN)


def test_swarm_profile_turns_it_on():
    c = Config()
    assert not c.portal_warning
    apply_swarm_profile(c, 32, 32, 64)
    assert c.portal_warning


def test_hear_collects_warnings_and_marks_nobody_dead():
    gs = Gossip(W, H, cfg())
    gs.hear([warn_word(3, 4, 20), warn_word(5, 5, 19, did=11), warn_word(7, 7, 18)], 20)
    assert gs.warned == {I(3, 4): (9, 4), I(5, 5): (11, 4)}      # round 18 is stale
    assert not gs.dead
    gs.hear([encode(T_DEAD, 9, 2, 0, 0, 20, 0)], 20)                # a plain death notice still counts
    assert gs.dead == {9: 20}


def test_the_idle_blind_step_is_refused_onto_a_warned_head():
    dec, _, world = decide(cfg(), idle=5)
    assert dec.reason == "blind-portal" and dec.action.dirs == [g.N]
    far = world.nbr[I(6, 6) * 4 + g.N]
    assert far >= 0
    dec, _, _ = decide(cfg(), sonar=[warn_word(far % W, far // W, 20)], idle=5)
    assert dec.action.dirs != [g.N]


def test_an_unlinked_portal_is_not_taken_while_a_warned_head_is_out_of_view():
    dec, _, _ = decide(cfg(), idle=5, linked=False)
    assert dec.reason == "blind-portal" and dec.action.dirs == [g.N]
    dec, _, _ = decide(cfg(), sonar=[warn_word(1, 1, 20)], idle=5, linked=False)
    assert dec.action.dirs != [g.N]


def test_warnings_are_forgotten_next_turn():
    b = board()
    world = WorldMap(W, H)
    world.set_edge(I(12, 12), g.N, EDGE_PORTAL, 5)
    brain = Brain(cfg(), world)
    far = world.nbr[I(6, 6) * 4 + g.N]
    snap = observe(FakeController(b, 0, [warn_word(far % W, far // W, 20)]), make_game(b, 20), world)
    brain.decide(snap, Budget(10 ** 15, 10 ** 15))
    assert brain.gossip.warned
    snap = observe(FakeController(b, 0, []), make_game(b, 21), world)
    brain.decide(snap, Budget(10 ** 15, 10 ** 15))
    assert not brain.gossip.warned


def test_portal_warning_words_skip_the_edge_behind_the_head():
    world = WorldMap(W, H)
    world.set_edge(I(6, 6), g.N, EDGE_PORTAL, 5)
    world.set_edge(I(6, 6), g.W, EDGE_PORTAL, 6)
    words = portal_warning(world, I(6, 6), g.E, 3, 5, 40)
    assert set(words) == {g.N}                  # W is behind a head facing E
    assert decode(words[g.N]) == (T_DEAD, 3, 5, 6, 6, 40, g.E)
    assert words[g.N] & F_WARN
    assert portal_warning(world, I(6, 6), g.S, 3, 5, 40).keys() == {g.W}
    assert portal_warning(world, I(2, 2), g.E, 3, 5, 40) == {}
    assert portal_warning(world, -1, g.E, 3, 5, 40) == {}


def test_a_head_ending_on_a_portal_tile_warns_through_it():
    """Our head at (6,6) facing E with a portal on its north side: a step east leaves the
    portal tile (no warning); a split keeps the head there (warning north, the rest gossip)."""
    c = cfg(blind_portal_idle_turns=0)
    dec, brain, _ = decide(c)
    assert dec.action.dirs != [g.N]
    head_after = I(6, 6)
    for d in dec.action.dirs:
        head_after = brain.world.nbr[head_after * 4 + d]
    if head_after == I(6, 6):
        pytest.skip("the dragon stayed on the portal tile")
    words = [w for w in dec.sonar if w is not None and (w >> 62) == T_DEAD and w & F_WARN]
    assert words == []
    # a split: the head stays on (6,6), the warning goes north, the other slots keep the claim
    from cb.actions import Split
    from cb.strategy import Decision
    dec2 = Decision(Split(2), "split")
    dec2.sonar = [encode(T_CHAMP, 0, 3, 6, 6, 20, g.E)] * 4
    snap = observe(FakeController(board(), 0), make_game(board(), 20), brain.world)
    brain._warn(dec2, snap)
    assert decode(dec2.sonar[g.N])[:6] == (T_DEAD, 0, 1, 6, 6, 20) and dec2.sonar[g.N] & F_WARN
    assert all((dec2.sonar[d] >> 62) == T_CHAMP for d in (g.E, g.S, g.W))
