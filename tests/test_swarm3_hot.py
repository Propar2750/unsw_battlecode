"""claudeswarm3's hot-tile detection (world.WorldMap.note_countdowns / mark_hot): a tile
that shows a countdown <= 1 on two different rounds, and never one above 3, is hot.
Skipped unless the bot under test is claudeswarm3 (CB_BOT=claudeswarm3)."""
import pytest

from cb.config import Config
if not Config.version.startswith("claudeswarm3"):
    pytest.skip("claudeswarm3 only", allow_module_level=True)

from cb.world import WorldMap


def test_two_rounds_at_one_make_a_tile_hot():
    w = WorldMap(8, 8)
    w.note_countdowns([5, 6], [1, 7], 10)
    assert not w.hot[5]
    w.note_countdowns([5, 6], [1, 6], 11)
    assert w.hot[5] and not w.hot[6]
    assert w.hot_tiles == [5]


def test_same_round_counts_once():
    w = WorldMap(4, 4)
    w.note_countdowns([3, 3], [1, 1], 4)       # a tiny map's window wraps onto itself
    assert not w.hot[3]
    w.note_countdowns([3], [1], 4)             # a second look in the same round
    assert not w.hot[3]
    w.note_countdowns([3], [0], 5)
    assert w.hot[3]


def test_a_high_countdown_makes_a_tile_cold_for_good():
    w = WorldMap(8, 8)
    w.note_countdowns([9], [1], 1)
    w.note_countdowns([9], [1], 2)
    assert w.hot[9]
    w.note_countdowns([9], [40], 3)            # a 1-200 tile that drew 1 twice
    assert not w.hot[9] and w.cold[9] and w.hot_tiles == []
    w.note_countdowns([9], [1], 4)
    w.note_countdowns([9], [1], 5)
    assert not w.hot[9]
    assert not w.mark_hot(9)                   # gossip cannot override what we saw


def test_small_ranges_stay_hot_and_never_spawning_tiles_are_ignored():
    w = WorldMap(8, 8)
    for rnd, p in enumerate([1, 2, 1, 3, 1]):   # a 1-3 tile
        w.note_countdowns([2], [p], rnd)
    assert w.hot[2]
    for rnd in range(5):
        w.note_countdowns([4], [-1], rnd)
    assert not w.hot[4] and not w.cold[4]


def test_mark_hot_from_gossip():
    w = WorldMap(8, 8)
    assert w.mark_hot(12) and w.hot[12] and w.hot_tiles == [12]
    assert w.mark_hot(12) and w.hot_tiles == [12]   # idempotent
    assert not w.mark_hot(-1) and not w.mark_hot(64)
    w.note_countdowns([12], [1], 3)
    assert w.hot_tiles == [12]
