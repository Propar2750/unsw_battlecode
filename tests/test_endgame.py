"""claudebot5's length endgame: split.emergency_allowed (the long-dragon exemption from
the team cap), emergency_split's keep_front choice, and their wiring in Brain.decide.
Skipped for older bots."""
import pytest

from cb import geometry as g
from cb import split as split_mod

if not hasattr(split_mod, "emergency_allowed"):
    pytest.skip("this bot has no long-dragon emergency split", allow_module_level=True)

from cb.actions import Move, Split
from cb.budget import Budget
from cb.config import Config

# feat/c10-champion moved the reserve exemption to 48 by default; these tests pin claudebot8's
# rule (exempt from emergency_split_long_length on)
OLD_RESERVE = {"emergency_reserve_min_length": 0} if hasattr(Config, "emergency_reserve_min_length") else {}
# feat/c12-wait-spacing: no density cap for short dragons (split.too_dense) in these tests
if hasattr(Config, "involuntary_split_cells_per_dragon"):
    OLD_RESERVE["involuntary_split_cells_per_dragon"] = 0
from cb.movement import split_legal
from cb.split import emergency_allowed, emergency_split
from cb.strategy import Brain
from cb.vision import Snapshot, observe
from cb.world import WorldMap
from tests.conftest import ROOT
from tests.fakes import Board, FakeController, make_game, parse_map

W = H = 12


def I(x, y):
    return g.idx_of(x, y, W)


def snap(length, unit_count=1, unit_limit=64):
    return Snapshot(1, 0, "A", length, unit_count, unit_limit, g.N, I(5, 5), [], [], [], W, H)


def cfg(**kw):
    base = dict(emergency_split=True, emergency_split_max_units=8, emergency_split_long_length=10,
                emergency_split_long_max_units=32, emergency_keep_front=True, **OLD_RESERVE)
    base.update(kw)
    return Config(**base)


# help.map: a length-9 dragon coiled round its head, every neighbour its own body
COIL = [I(5, 5), I(5, 6), I(6, 6), I(6, 5), I(6, 4), I(5, 4), I(4, 4), I(4, 5), I(4, 6)]
COIL_NEIGHBOURS = [I(5, 4), I(6, 5), I(5, 6), I(4, 5)]     # N, E, S, W: segments 5, 3, 1, 7


# ------------------------------------------------------------------ emergency_allowed

@pytest.mark.parametrize("length,units,kw,allowed", [
    (5, 1, {}, True),                                         # small team: any length
    (5, 7, {}, True),                                         # ... up to the cap - 1
    (9, 8, {}, False),                                        # at the team cap, too short
    (10, 8, {}, True),                                        # long: exempt from the team cap
    (40, 31, {}, True),                                       # ... up to the long cap - 1
    (40, 32, {}, False),                                      # ... not at it
    (40, 63, {"emergency_split_long_max_units": 64}, True),  # unit_limit - 1 is still legal
    (40, 64, {"emergency_split_long_max_units": 99}, False),  # at unit_limit a split kills us
    (3, 1, {}, 1),                                            # True, but emergency_split returns 0
    (10, 8, {"emergency_split_long_length": 0}, False),       # 0 disables the exemption
    (10, 1, {"emergency_split": False}, False),               # the switch
    (10, 1, {"emergency_split": False, "emergency_split_max_units": 99}, False),
])
def test_emergency_allowed(length, units, kw, allowed):
    assert emergency_allowed(snap(length, units), cfg(**kw)) == bool(allowed)


def test_emergency_allowed_never_at_the_unit_limit():
    for limit in (2, 8, 64):
        for units in range(limit, limit + 3):
            for length in (2, 10, 200):
                assert not emergency_allowed(snap(length, units, limit),
                                             cfg(emergency_split_max_units=999,
                                                 emergency_split_long_max_units=999))


# ------------------------------------------------------------------ emergency_split keep_front

def test_keep_front_keeps_the_largest_candidate_as_the_parent():
    # candidates j = 3, 5, 7 (j = 1 is the neck); even picks 5, keep_front picks 7
    assert emergency_split(snap(9), COIL, COIL_NEIGHBOURS) == 9 - 5
    k = emergency_split(snap(9), COIL, COIL_NEIGHBOURS, keep_front=True)
    assert k == 9 - 7
    assert COIL[9 - k] in COIL_NEIGHBOURS           # the child's tail is next to our head


def test_keep_front_without_a_candidate_still_splits_the_rear_half():
    straight = [I(5, 5 + i) for i in range(12)]
    assert emergency_split(snap(12), straight, [-1, -1, -1, -1], keep_front=True) == 6


def test_keep_front_with_a_partial_body_uses_only_known_segments():
    # only 6 segments known: j = 3 and 5 are candidates, keep_front takes 5
    assert emergency_split(snap(9), COIL[:6], COIL_NEIGHBOURS, keep_front=True) == 9 - 5


def test_keep_front_is_always_legal():
    for length in range(2, 40):
        segs = [I(i % W, (i // W) % H) for i in range(length)]
        for units in (1, 63, 64):
            s = Snapshot(1, 0, "A", length, units, 64, g.N, segs[0], [], [], [], W, H)
            for known in (length, 3, 1):
                k = emergency_split(s, segs[:known], segs[1:5] + segs[-3:], keep_front=True)
                assert k == 0 or split_legal(length, k, units, 64)
                if length < 4 or units >= 64:
                    assert k == 0


# ------------------------------------------------------------------ Brain wiring

COIL_XY = [(5, 5), (5, 6), (6, 6), (6, 5), (6, 4), (5, 4), (4, 4), (4, 5), (4, 6)]


def decide_coiled(units, **kw):
    """Our length-9 dragon coiled on arena.map (every step blocked), the team `units` strong."""
    board = Board(parse_map(str(ROOT / "maps" / "arena.map")))
    board.dragons = {0: (0, list(COIL_XY))}
    world = WorldMap(board.w, board.h)
    brain = Brain(cfg(**kw), world)
    ctl = FakeController(board, 0)
    ctl.unit_count = units
    s = observe(ctl, make_game(board, 300), world)
    return brain, brain.decide(s, Budget(10**12, 10**12))


def test_brain_long_dragon_splits_whatever_the_team_size_and_keeps_the_front():
    brain, dec = decide_coiled(10, emergency_split_long_length=9)
    assert dec.reason == "emergency-split" and isinstance(dec.action, Split)
    assert dec.action.count == 2 and brain.last_split == 2 and brain.split_round == 300


def test_brain_short_dragon_in_a_big_team_dies_as_before():
    _, dec = decide_coiled(10, emergency_split_long_length=10)
    assert dec.reason == "all-blocked" and isinstance(dec.action, Move)
    _, dec = decide_coiled(10, emergency_split_long_length=0)
    assert dec.reason == "all-blocked"


def test_brain_small_team_splits_evenly_unless_long():
    _, dec = decide_coiled(3, emergency_split_long_length=10)
    assert dec.reason == "emergency-split" and dec.action.count == 4        # j = 5, as claudebot3
    _, dec = decide_coiled(3, emergency_split_long_length=9)
    assert dec.action.count == 2                                            # keep_front
    _, dec = decide_coiled(3, emergency_split_long_length=9, emergency_keep_front=False)
    assert dec.action.count == 4
