"""lab/tight's trade gates (cb/hunt.py): no head-on trade while our team is small
(Config.trade_min_units) or while a crowd of enemy heads is in view
(Config.trade_max_enemy_heads). Skipped for bots without trade_max_enemy_heads."""
import pytest

try:
    from cb import hunt
except ImportError:
    pytest.skip("this bot has no offence module", allow_module_level=True)

from cb import geometry as g
from cb.config import Config
from cb.dragons import reconstruct
from cb.vision import Part, Snapshot
from cb.world import WorldMap

if not hasattr(Config, "trade_max_enemy_heads"):
    pytest.skip("this bot has no crowd gate on trades", allow_module_level=True)

W = H = 12


def I(x, y):
    return g.idx_of(x, y, W)


def line(x0, y0, n, did, mine, facing):
    """Head at (x0, y0) facing `facing`, the body trailing straight the other way."""
    dx, dy = -g.DX[facing], -g.DY[facing]
    return [Part(I((x0 + dx * i) % W, (y0 + dy * i) % H), did, mine, i == 0, facing) for i in range(n)]


def trade(parts, my_id, head, units=5, **cfg):
    length = sum(1 for p in parts if p.dragon_id == my_id)
    facing = next(p.facing for p in parts if p.dragon_id == my_id and p.is_head)
    snap = Snapshot(1, my_id, "A", length, units, 64, facing, head, parts,
                    g.window_indices(head, 3, W, H), [], W, H)
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    dragons, _ = reconstruct(snap)
    return hunt.trade_direction(world, snap, dragons, Config(**cfg))


def me_and_target():
    me = line(5, 5, 2, 5, True, g.W)                  # head (5,5), length 2
    enemy = [Part(I(5, 4), 7, False, True, g.W)] + [Part(I(x, 4), 7, False, False, g.W) for x in (6, 7, 8, 9)]
    return me + enemy


def extra_heads(n):
    """n short enemy dragons (head + 1) in view, none adjacent to our head (5,5)."""
    spots = [(2, 7), (8, 7), (2, 2), (8, 2)]
    return [p for i, (x, y) in enumerate(spots[:n]) for p in line(x, y, 2, 20 + i, False, g.N)]


def test_small_team_does_not_trade():
    assert trade(me_and_target(), 5, I(5, 5), units=2, trade_min_units=3) is None
    assert trade(me_and_target(), 5, I(5, 5), units=3, trade_min_units=3) == g.N


def test_crowd_of_enemy_heads_blocks_the_trade():
    parts = me_and_target() + extra_heads(2)         # 3 enemy heads in view
    assert trade(parts, 5, I(5, 5), trade_max_enemy_heads=2) is None
    assert trade(parts, 5, I(5, 5), trade_max_enemy_heads=3) == g.N


def test_gate_off_keeps_the_old_rule():
    parts = me_and_target() + extra_heads(4)
    assert trade(parts, 5, I(5, 5), units=1, trade_min_units=0, trade_max_enemy_heads=0) == g.N


def test_teammate_heads_do_not_count_as_crowd():
    mates = [p for p in line(2, 7, 2, 30, True, g.N)] + [p for p in line(8, 7, 2, 31, True, g.N)]
    assert trade(me_and_target() + mates, 5, I(5, 5), trade_max_enemy_heads=1) == g.N
