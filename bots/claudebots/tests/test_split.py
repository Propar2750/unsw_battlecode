"""split.py: the split policy (voluntary splits from claudebot3 on) and the emergency split."""
import pytest

from cb import geometry as g
from cb import split as split_mod
from cb.split import choose_split, emergency_split
from cb.vision import Snapshot

VOLUNTARY = hasattr(split_mod, "child_length")     # claudebot3 on

W = H = 12


def I(x, y):
    return g.idx_of(x, y, W)


def snap(length, unit_count=1, unit_limit=64):
    return Snapshot(1, 0, "A", length, unit_count, unit_limit, g.N, I(5, 5), [], [], [], W, H)


# help.map: a length-9 dragon spawned coiled round its head, every neighbour its own body
COIL = [I(5, 5), I(5, 6), I(6, 6), I(6, 5), I(6, 4), I(5, 4), I(4, 4), I(4, 5), I(4, 6)]
COIL_NEIGHBOURS = [I(5, 4), I(6, 5), I(5, 6), I(4, 5)]     # N, E, S, W of the head


@pytest.mark.skipif(VOLUNTARY, reason="this bot has a voluntary split policy (tests/test_split_policy.py)")
def test_voluntary_split_is_still_never():
    assert choose_split(snap(20), None) == 0


def test_emergency_split_frees_an_own_segment_next_to_the_head_most_evenly():
    # neighbours: (5,4) = segments[5], (6,5) = [3], (5,6) = [1] (the neck, j < 2), (4,5) = [7]
    k = emergency_split(snap(9), COIL, COIL_NEIGHBOURS)
    assert k == 9 - 5            # j = 5: parent keeps 5, child takes 4 (min 4 beats min 3 and 2)
    assert COIL[9 - k] == I(5, 4)    # the child's tail, freed when the child moves


def test_emergency_split_ties_prefer_the_smaller_j():
    # length 8: j = 3 and j = 5 both give min 3; j = 3 keeps the parent shorter
    body = [I(5, 5), I(5, 6), I(6, 6), I(6, 5), I(6, 4), I(5, 4), I(4, 4), I(4, 5)]
    assert emergency_split(snap(8), body, [I(5, 4), I(6, 5), I(5, 6), I(4, 5)]) == 8 - 3


def test_emergency_split_without_an_adjacent_own_segment_splits_the_rear_half():
    straight = [I(5, 5 + i) for i in range(7)]
    assert emergency_split(snap(7), straight, [-1, I(6, 5), I(5, 6), -1]) == 3
    assert emergency_split(snap(7), straight, [-1, -1, -1, -1]) == 3


def test_emergency_split_is_zero_when_illegal():
    assert emergency_split(snap(3), COIL[:3], COIL_NEIGHBOURS) == 0             # too short
    assert emergency_split(snap(9, unit_count=64), COIL, COIL_NEIGHBOURS) == 0  # unit limit
    assert emergency_split(snap(4), COIL[:4], COIL_NEIGHBOURS) == 2              # 2 + 2 is the minimum


def test_emergency_split_with_a_partial_body_uses_only_known_segments():
    # true length 9 but only 4 segments known: j = 3 ((6,5)) is the only candidate in range
    assert emergency_split(snap(9), COIL[:4], COIL_NEIGHBOURS) == 9 - 3
    # nothing known next to the head: rear half
    assert emergency_split(snap(9), COIL[:2], COIL_NEIGHBOURS) == 4
