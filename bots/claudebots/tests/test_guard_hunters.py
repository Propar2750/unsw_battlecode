"""lab/guard's defence (cb/guard.py): a long dragon keeps its head off the tiles next to a
short enemy head (hunted_tiles) and its wiring in Brain.decide. Skipped for bots without
cb/guard.py."""
import pytest

try:
    from cb import guard
except ImportError:
    pytest.skip("this bot has no guard module", allow_module_level=True)

from cb import geometry as g
from cb.budget import Budget
from cb.config import Config
from cb.dragons import reconstruct
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import EDGE_KELP, WorldMap

W = H = 12


def I(x, y):
    return g.idx_of(x, y, W)


def line(x0, y0, n, did, mine, facing):
    """Head at (x0, y0) facing `facing`, the body trailing straight the other way."""
    dx, dy = -g.DX[facing], -g.DY[facing]
    return [Part(I((x0 + dx * i) % W, (y0 + dy * i) % H), did, mine, i == 0, facing) for i in range(n)]


def snap_of(parts, my_id, head, rnd=1):
    length = sum(1 for p in parts if p.dragon_id == my_id)
    facing = next(p.facing for p in parts if p.dragon_id == my_id and p.is_head)
    return Snapshot(rnd, my_id, "A", length, 3, 64, facing, head, parts,
                    g.window_indices(head, 3, W, H), [], W, H)


def seen_world():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    return world


def hunted(parts, my_id, head, world=None, **cfg):
    snap = snap_of(parts, my_id, head)
    dragons, _ = reconstruct(snap)
    return guard.hunted_tiles(world or seen_world(), snap, dragons, Config(**cfg))


# ------------------------------------------------------------------ hunted_tiles

def test_tiles_next_to_a_short_enemy_head_are_hunted():
    me = line(5, 5, 8, 5, True, g.W)                  # length 8, head (5,5)
    enemy = line(5, 3, 2, 7, False, g.S)              # head (5,3), 2 long
    assert hunted(me + enemy, 5, I(5, 5)) == {I(5, 4), I(4, 3), I(6, 3), I(5, 2)}


def test_nothing_is_hunted_for_a_short_dragon_or_when_disabled():
    me = line(5, 5, 4, 5, True, g.W)                  # length 4 <= guard_min_length - 1
    enemy = line(5, 3, 2, 7, False, g.S)
    assert hunted(me + enemy, 5, I(5, 5)) == set()
    me8 = line(5, 5, 8, 5, True, g.W)
    assert hunted(me8 + enemy, 5, I(5, 5), guard_enabled=False) == set()


def test_long_enemies_and_teammates_are_not_hunters():
    me = line(5, 5, 8, 5, True, g.W)
    long_enemy = line(5, 3, 5, 7, False, g.N)         # 5 segments > guard_enemy_max_len
    assert hunted(me + long_enemy, 5, I(5, 5)) == set()
    assert hunted(me + long_enemy, 5, I(5, 5), guard_enemy_max_len=5) != set()
    mate = line(5, 3, 2, 3, True, g.S)
    assert hunted(me + mate, 5, I(5, 5)) == set()


def test_an_enemy_as_long_as_us_is_no_hunter():
    me = line(5, 5, 5, 5, True, g.W)                  # length 5
    enemy = line(5, 3, 5, 7, False, g.N)              # 5 in view: no gain for it
    assert hunted(me + enemy, 5, I(5, 5), guard_enemy_max_len=6) == set()


# ------------------------------------------------------------------ Brain wiring

def pocket_world():
    """(4,5) is a dead end (kelp N, W, S); (5,6)-(5,8) a 3-tile corridor south."""
    world = seen_world()
    for d in (g.N, g.W, g.S):
        world.set_edge(I(4, 5), d, EDGE_KELP)
    for y in (6, 7, 8):
        world.set_edge(I(5, y), g.W, EDGE_KELP)
        world.set_edge(I(5, y), g.E, EDGE_KELP)
    world.set_edge(I(5, 8), g.S, EDGE_KELP)
    return world


def decide(parts, my_id, head, world, **cfg):
    snap = snap_of(parts, my_id, head)
    return Brain(Config(split_voluntary=False, **cfg), world).decide(snap, Budget(10 ** 15, 10 ** 15))


def test_brain_takes_a_pocket_over_a_hunted_step():
    me = line(5, 5, 6, 5, True, g.W)                  # head (5,5), body (6..10, 5)
    enemy = line(5, 3, 2, 7, False, g.S)              # hunts (5,4), our only open-space step
    dec = decide(me + enemy, 5, I(5, 5), pocket_world(), guard_enabled=False)
    assert dec.action.dirs == [g.N]
    dec = decide(me + enemy, 5, I(5, 5), pocket_world())
    assert dec.reason == "guard" and dec.action.dirs == [g.S]


def test_brain_takes_the_hunted_step_when_every_pocket_is_too_small():
    me = line(5, 5, 6, 5, True, g.W)
    enemy = line(5, 3, 2, 7, False, g.S)
    dec = decide(me + enemy, 5, I(5, 5), pocket_world(), guard_min_count=4)
    assert dec.action.dirs == [g.N]


def test_short_dragons_still_trade():
    me = line(5, 5, 2, 5, True, g.W)
    enemy = [Part(I(5, 4), 7, False, True, g.W)] + [Part(I(x, 4), 7, False, False, g.W) for x in (6, 7, 8, 9)]
    dec = decide(me + enemy, 5, I(5, 5), seen_world())
    assert dec.reason == "trade" and dec.action.dirs == [g.N]
