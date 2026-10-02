"""patrol.target: the queen's pearl patrol (spec docs/specs/2026-10-02-queen-patrol.md)."""
import pytest

import pathfinding
import patrol
import safety
from mapping import Map
from trapboard import see_all, stamp_self, tiles

NOW = 50


@pytest.fixture(autouse=True)
def fresh():
    safety.clear_cache()
    pathfinding.clear_cache()
    yield


def board():
    m = see_all(Map(20, 20))
    m.last_seen = [NOW] * m.n
    m.next_spawn = [-1] * m.n
    body = tiles(m, [(10, 12), (10, 11), (10, 10)])       # head (10, 10) facing north
    stamp_self(m, body)
    return m, body


def spawn(m, x, y, rnd):
    i = m.idx(x, y)
    m.next_spawn[i] = rnd
    m.pearl_tiles.add(i)
    return i


def test_earliest_eat_round_wins_over_a_nearer_later_spawn():
    m, body = board()
    near = spawn(m, 10, 8, NOW + 30)                       # 2 steps, spawns in 30 rounds
    far = spawn(m, 10, 2, NOW + 3)                         # 8 steps (8 turns at length 3), spawns in 3
    t, path = patrol.target(m, body, m.idx(10, 10), NOW, 3)
    assert t == far and len(path) == 8


def test_pearl_on_the_board_beats_a_spawn_due_later():
    m, body = board()
    spawn(m, 10, 8, NOW + 10)
    i = m.idx(14, 10)                                      # 4 steps, a pearl there now
    m.pearl[i] = 1
    m.pearl_tiles.add(i)
    t, _ = patrol.target(m, body, m.idx(10, 10), NOW, 3)
    assert t == i


def test_no_pearl_tile_is_none():
    # the oldest-seen target is gone (spec 2026-10-02-queen-cpu.md §2a): she idles instead
    m, body = board()
    m.last_seen[m.idx(13, 10)] = NOW - 40
    assert patrol.target(m, body, m.idx(10, 10), NOW, 3) is None


def test_pearl_tile_beyond_the_radius_is_ignored(monkeypatch):
    import hyperparameters
    monkeypatch.setattr(hyperparameters, "PATROL_RADIUS", 5)
    m, body = board()
    spawn(m, 10, 3, NOW + 1)                               # 7 steps
    assert patrol.target(m, body, m.idx(10, 10), NOW, 3) is None
    near = spawn(m, 13, 10, NOW + 9)                       # 3 steps
    assert patrol.target(m, body, m.idx(10, 10), NOW, 3)[0] == near


def test_tile_that_never_spawns_is_skipped():
    m, body = board()
    spawn(m, 10, 8, -1)
    assert patrol.target(m, body, m.idx(10, 10), NOW, 3) is None


def test_unknown_head_is_none():
    m, body = board()
    assert patrol.target(m, body, -1, NOW, 3) is None
