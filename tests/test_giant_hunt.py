"""Giant hunting (claudebot10): the enemy length memory (cb/enemies.py), sprint targets
valued by it, and the relaxed gates for giant targets (hunt.sprint_trade).
Skipped for bots without cb/enemies.py."""
import pytest

enemies = pytest.importorskip("cb.enemies")

from cb import geometry as g
from cb import hunt
from cb.budget import Budget
from cb.config import Config
from cb.dragons import reconstruct
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import WorldMap

W = H = 12
N, E, S, Wd = g.N, g.E, g.S, g.W


def I(x, y):
    return g.idx_of(x % W, y % H, W)


def seen_world():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    return world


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


def views(parts, head=I(5, 5), rnd=1):
    return reconstruct(snap_of(parts, 5, head, rnd=rnd))[0]


ME = dragon(5, True, [(5, 5), (6, 5)])


# ------------------------------------------------------------------ EnemyLengths

def test_counts_in_view_are_kept_and_teammates_ignored():
    mem = enemies.EnemyLengths()
    enemy = dragon(7, False, [(3, 4), (2, 4), (2, 3), (3, 3), (4, 3), (5, 3)])
    mate = dragon(9, True, [(7, 7), (7, 8)])
    mem.update(1, views(ME + enemy + mate))
    assert mem.table[7] == [1, 6, True]              # tail to head in view: exact
    assert 9 not in mem.table and 5 not in mem.table


def test_the_best_bound_is_kept_until_it_ages_out():
    mem = enemies.EnemyLengths()
    long_run = dragon(7, False, [(2, 4), (2, 3)] + [(x, 2) for x in range(2, 8)])   # tail on the window edge
    mem.update(1, views(ME + long_run), trail=False)
    assert mem.table[7][1] == 8 and not mem.table[7][2]
    short = dragon(7, False, [(3, 4), (2, 4), (1, 4)])[:2]                  # 2 in view, tail unknown
    dv = views(ME + short, rnd=10)[7]
    mem.update(10, {7: dv}, trail=False)
    assert mem.table[7][1] == 8                      # smaller sighting keeps the bound
    assert mem.estimate(dv, 10, 40) == 8
    assert mem.estimate(dv, 41, 40) == 8
    assert mem.estimate(dv, 42, 40) == 2             # 41 rounds since it was raised: forgotten


def test_an_exact_sighting_replaces_a_higher_bound():
    mem = enemies.EnemyLengths()
    mem.table[7] = [1, 30, False]
    enemy = dragon(7, False, [(3, 4), (2, 4), (2, 3), (3, 3), (4, 3), (5, 3)])
    dv = views(ME + enemy, rnd=5)[7]
    mem.update(5, {7: dv})
    assert mem.table[7] == [5, 6, True]
    assert mem.estimate(dv, 5, 40) == 6


def test_the_trail_bound_sees_a_body_still_on_a_tile_its_head_left():
    mem = enemies.EnemyLengths()
    mem.update(10, views(ME + dragon(7, False, [(3, 4), (2, 4)])))            # head at (3,4) in round 10
    assert mem.trail[I(3, 4)] == (7, 10)
    later = dragon(7, False, [(4, 7), (4, 6), (3, 6), (3, 5), (3, 4), (2, 4)])
    dv = views(ME + later, rnd=70)[7]
    mem.update(70, {7: dv})
    assert mem.table[7][1] == 60                     # 60 turns since, the body still reaches (3,4)
    assert mem.estimate(dv, 70, 40) == 60
    mem2 = enemies.EnemyLengths()
    mem2.update(10, views(ME + dragon(7, False, [(3, 4), (2, 4)])), trail=False)
    mem2.update(70, {7: dv}, trail=False)
    assert mem2.table[7][1] == 6 and not mem2.trail


def test_the_trail_needs_the_same_id():
    mem = enemies.EnemyLengths()
    mem.update(10, views(ME + dragon(8, False, [(3, 4), (2, 4)])))
    dv = views(ME + dragon(7, False, [(4, 7), (4, 6), (3, 6), (3, 5), (3, 4), (2, 4)]), rnd=70)[7]
    mem.update(70, {7: dv})
    assert mem.table[7][1] == 6


# ------------------------------------------------------------------ valuation in sprint_trade

ME4 = dragon(5, True, [(5, 5), (6, 5), (7, 5), (8, 5)])
ENEMY6 = dragon(7, False, [(3, 4), (2, 4), (2, 3), (3, 3), (4, 3), (5, 3)])     # head 3 steps away


def trade(parts, units=3, memory=None, rnd=1, **cfg):
    snap = snap_of(parts, 5, I(5, 5), units, rnd)
    dragons, _ = reconstruct(snap)
    own = [p.idx for p in parts if p.dragon_id == 5]
    return hunt.sprint_trade(seen_world(), snap, dragons, own, Config(**cfg), None, memory)


def test_a_remembered_bound_makes_a_short_looking_enemy_a_target():
    looks_short = ENEMY6[:3]                          # 3 in view: below max(5, 4 + 2)
    assert trade(ME4 + looks_short) is None
    mem = enemies.EnemyLengths()
    mem.table[7] = [1, 20, False]
    assert trade(ME4 + looks_short, memory=mem) == [N, Wd, Wd]
    assert trade(ME4 + looks_short, memory=mem, rnd=100) is None                 # aged out
    assert trade(ME4 + looks_short, memory=mem, rnd=100, enemy_memory_rounds=200) == [N, Wd, Wd]


def test_the_remembered_bound_ranks_targets():
    near = dragon(8, False, [(5, 6), (4, 6), (3, 6), (3, 7), (4, 7), (5, 7)])    # adjacent, 6 long
    assert trade(ME4 + ENEMY6 + near) == [S]
    mem = enemies.EnemyLengths()
    mem.table[7] = [1, 12, False]
    assert trade(ME4 + ENEMY6 + near, memory=mem) == [N, Wd, Wd]


def test_brain_feeds_the_memory_each_turn():
    brain = Brain(Config(split_voluntary=False), seen_world())
    brain.decide(snap_of(ME4 + dragon(7, False, [(2, 8), (1, 8)]), 5, I(5, 5)), Budget(10**15, 10**15))
    assert brain.enemies.table[7][1] == 2 and brain.enemies.trail[I(2, 8)] == (7, 1)
    brain = Brain(Config(split_voluntary=False, enemy_memory=False), seen_world())
    brain.decide(snap_of(ME4 + dragon(7, False, [(2, 8), (1, 8)]), 5, I(5, 5)), Budget(10**15, 10**15))
    assert not brain.enemies.table


# ------------------------------------------------------------------ giant gates

def giant(bound, rnd=1):
    mem = enemies.EnemyLengths()
    mem.table[7] = [rnd, bound, False]
    return mem


CROWD = dragon(20, False, [(8, 8), (8, 7)]) + dragon(21, False, [(2, 8), (2, 7)]) \
    + dragon(22, False, [(8, 2), (8, 1)])


def test_a_giant_ignores_the_crowd_limit():
    assert trade(ME4 + ENEMY6 + CROWD) is None                                   # 4 enemy heads
    assert trade(ME4 + ENEMY6 + CROWD, memory=giant(17)) is None                 # 17 < 2 * 4 + 10
    assert trade(ME4 + ENEMY6 + CROWD, memory=giant(18)) == [N, Wd, Wd]
    assert trade(ME4 + ENEMY6 + CROWD, memory=giant(18), sprint_giant=False) is None
    assert trade(ME4 + ENEMY6 + CROWD, memory=giant(18), sprint_giant_length=19) == [N, Wd, Wd]


def test_in_a_crowd_only_giants_are_targets():
    near = dragon(8, False, [(5, 6), (4, 6), (3, 6), (3, 7), (4, 7), (5, 7)])    # adjacent, 6 long
    assert trade(ME4 + near + CROWD[:4]) == [S]                                  # 3 heads: no crowd
    assert trade(ME4 + near + CROWD) is None
    assert trade(ME4 + ENEMY6 + near + CROWD, memory=giant(18)) == [N, Wd, Wd]


def test_a_giant_needs_only_two_units():
    assert trade(ME4 + ENEMY6, units=2) is None
    assert trade(ME4 + ENEMY6, units=2, memory=giant(18)) == [N, Wd, Wd]
    assert trade(ME4 + ENEMY6, units=1, memory=giant(18)) is None
    assert trade(ME4 + ENEMY6, units=2, memory=giant(18), sprint_giant_min_units=3) is None


def long_trade(length, bound, **cfg):
    """Dragon 5 is `length` long with only its first 4 segments in view."""
    parts = ME4 + ENEMY6
    snap = Snapshot(1, 5, "A", length, 3, 64, Wd, I(5, 5), parts, g.window_indices(I(5, 5), 3, W, H), [], W, H)
    dragons, _ = reconstruct(snap)
    return hunt.sprint_trade(seen_world(), snap, dragons, [p.idx for p in ME4], Config(**cfg), None, giant(bound))


def test_a_longer_dragon_of_ours_only_trades_for_three_times_its_length():
    assert long_trade(16, 40) == [N, Wd, Wd]                   # short: the giant line (40) is enough
    assert long_trade(17, 50) is None                          # 50 < 3 * 17
    assert long_trade(17, 51) == [N, Wd, Wd]
    assert long_trade(30, 90) == [N, Wd, Wd]
    assert long_trade(31, 93) is None                          # longer than sprint_giant_max_length
    assert long_trade(17, 51, sprint_giant=False) is None


# ------------------------------------------------------------------ approach

def test_a_short_dragon_walks_up_to_a_giant_head_out_of_sprint_reach():
    from cb.targets import KIND_APPROACH
    me = dragon(5, True, [(5, 5), (5, 6)])                     # length 2: pays for one step only
    big = dragon(7, False, [(2, 5), (2, 4), (2, 3), (2, 2)])   # tail on the window edge
    snap = snap_of(me + big, 5, I(5, 5))
    for approach, kind in ((True, KIND_APPROACH), (False, None)):
        brain = Brain(Config(split_voluntary=False, giant_approach=approach), seen_world())
        brain.enemies.table[7] = [1, 50, False]
        dec = brain.decide(snap, Budget(10**15, 10**15))
        if kind is None:
            assert dec.target is None or dec.target.kind != KIND_APPROACH
        else:
            assert dec.reason == "target" and dec.target.kind == kind
            assert dec.target.idx == I(3, 5) and dec.target.dist == 2 and dec.action.dirs == [Wd]


def test_no_approach_to_a_small_enemy_or_for_a_long_dragon():
    from cb.pathing import bfs
    from cb.movement import build_occupancy
    me = dragon(5, True, [(5, 5), (5, 6)])
    big = dragon(7, False, [(2, 5), (2, 4), (2, 3), (2, 2)])
    snap = snap_of(me + big, 5, I(5, 5))
    world = seen_world()
    dragons, vacate = reconstruct(snap)
    occ = build_occupancy(world, snap, dragons, vacate, {}, 3, True)
    res = bfs(world, occ, snap.head, 200)
    cfg = Config(giant_approach=True)
    assert hunt.approach_target(world, snap, dragons, res, cfg, giant(50)).idx == I(3, 5)
    assert hunt.approach_target(world, snap, dragons, res, cfg, giant(13)) is None      # < 2 * 2 + 10
    assert hunt.approach_target(world, snap, dragons, res, cfg, None) is None
    assert hunt.approach_target(world, snap, dragons, res, Config(), giant(50)) is None  # off
    snap.length = 17
    assert hunt.approach_target(world, snap, dragons, res, cfg, giant(99)) is None      # too long
