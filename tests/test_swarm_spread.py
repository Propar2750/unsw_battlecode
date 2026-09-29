"""claudeswarm1's exploration spread (cb/swarm.py spread_tables, sector_dir, team_heads and
the `spread` argument of targets.score_targets). Skipped for bots without cb/swarm.py."""
import pytest

swarm = pytest.importorskip("cb.swarm")

from cb import geometry as g
from cb.config import Config
from cb.movement import Occupancy
from cb.pathing import bfs
from cb.targets import KIND_EXPLORE, KIND_VISIBLE, score_targets
from cb.vision import Snapshot
from cb.world import WorldMap

W = H = 12
NOW = 20
HEAD = g.idx_of(5, 5, W)


def I(x, y):
    return g.idx_of(x % W, y % H, W)


def snap_at(my_id=0, rnd=NOW, head=HEAD):
    return Snapshot(rnd, my_id, "A", 3, 1, 64, g.W, head, [], g.window_indices(head, 3, W, H), [], W, H)


def fresh():
    world = WorldMap(W, H)
    for idx in range(world.n):
        world.observe_tile(idx, NOW, False, 100, 0)
    res = bfs(world, Occupancy({}, set(), set()), HEAD, 10_000)
    return world, res


def cfg(**over):
    base = dict(spread_enabled=True)
    base.update(over)
    return Config(**base)


def test_sector_dir_by_id_and_rotation():
    assert [swarm.sector_dir(i, 0, 60) for i in range(5)] == [0, 1, 2, 3, 0]
    assert swarm.sector_dir(1, 59, 60) == 1 and swarm.sector_dir(1, 60, 60) == 2
    assert swarm.sector_dir(3, 1000, 0) == 3


def test_off_gives_none():
    assert swarm.spread_tables(Config(), snap_at(), [I(1, 1)]) is None


def test_near_is_a_wrapped_diamond_with_the_smallest_distance():
    near, _, _ = swarm.spread_tables(cfg(spread_sector_bonus=0), snap_at(), [I(0, 0), I(2, 0)])
    assert near[I(0, 0)] == 0 and near[I(1, 0)] == 1 and near[I(11, 11)] == 2 and near[I(0, 9)] == 3
    assert I(0, 8) not in near
    assert near[I(2, 0)] == 0
    assert len(swarm.spread_tables(cfg(), snap_at(), [])[0]) == 0


def test_sector_marks_our_side():
    _, sector, on_x = swarm.spread_tables(cfg(spread_sector_bonus=0.5), snap_at(my_id=1), [])  # E
    assert on_x and sector[6] == 1.5 and sector[5] == 1.0 and sector[4] == 1.0
    _, sector, on_x = swarm.spread_tables(cfg(spread_sector_bonus=0.5), snap_at(my_id=0), [])  # N
    assert not on_x and sector[4] == 1.5 and sector[6] == 1.0
    assert swarm.spread_tables(cfg(spread_sector_bonus=0), snap_at(), [])[1] is None


def test_team_heads_skips_us_enemies_and_headless():
    class DV:
        def __init__(self, i, mine, head):
            self.dragon_id, self.is_mine, self.head = i, mine, head
    dragons = {0: DV(0, True, 1), 1: DV(1, True, 2), 2: DV(2, False, 3), 3: DV(3, True, None), 4: DV(4, True, 5)}
    assert swarm.team_heads(dragons, 0, 6) == [2, 5]
    assert swarm.team_heads(dragons, 0, 1) == [2]
    assert swarm.team_heads(dragons, 0, 0) == []


def test_a_pearl_a_teammate_is_closer_to_is_discounted():
    world, res = fresh()
    world.pearl[I(5, 8)] = 1                       # 3 from us, 1 from the teammate at (5, 9)
    world.pearl[I(8, 6)] = 1                       # 4 from us, far from the teammate
    c = cfg(spread_sector_bonus=0)
    spread = swarm.spread_tables(c, snap_at(), [I(5, 9)])
    plain = score_targets(world, snap_at(), res, c, [], {})
    assert plain[0].idx == I(5, 8)
    ranked = score_targets(world, snap_at(), res, c, [], {}, spread=spread)
    assert ranked[0].idx == I(8, 6) and ranked[0].kind == KIND_VISIBLE
    far = [t for t in ranked if t.idx == I(5, 8)][0]
    assert abs(far.score - plain[0].score * c.spread_team_contested) < 1e-9


def test_explore_targets_near_a_teammate_repelled_and_our_sector_preferred():
    world = WorldMap(W, H)                          # nothing seen: every tile is an explore target
    res = bfs(world, Occupancy({}, set(), set()), HEAD, 10_000)
    c = cfg(spread_sector_bonus=1.0)
    s = snap_at(my_id=1)                            # prefers east
    ranked = score_targets(world, s, res, c, [], {}, spread=swarm.spread_tables(c, s, []))
    assert ranked[0].kind == KIND_EXPLORE and ranked[0].idx in (I(6, 5),)
    spread = swarm.spread_tables(c, s, [I(7, 5)])  # a teammate east: its tiles are repelled
    repelled = {t.idx: t.score for t in score_targets(world, s, res, c, [], {}, spread=spread)}
    base = {t.idx: t.score for t in score_targets(world, s, res, c, [], {}, spread=swarm.spread_tables(c, s, []))}
    assert abs(repelled[I(6, 5)] - base[I(6, 5)] * c.spread_team_repel) < 1e-9
    assert repelled[I(5, 1)] == base[I(5, 1)]
