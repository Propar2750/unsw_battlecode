"""lab/hunt's offence (cb/hunt.py): head-on trades with an adjacent, longer enemy dragon
(trade_direction) and its wiring in Brain.decide. Skipped for bots without cb/hunt.py."""
import pytest

try:
    from cb import hunt
except ImportError:
    pytest.skip("this bot has no offence module", allow_module_level=True)

from cb import geometry as g
from cb.budget import Budget
from cb.config import Config
from cb.dragons import reconstruct
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import WorldMap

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


def trade(parts, my_id, head, **cfg):
    snap = snap_of(parts, my_id, head)
    dragons, _ = reconstruct(snap)
    return hunt.trade_direction(seen_world(), snap, dragons, Config(**cfg))


# ------------------------------------------------------------------ trade_direction

def test_trades_with_an_adjacent_longer_enemy():
    me = line(5, 5, 2, 5, True, g.W)                  # head (5,5), body (6,5)
    enemy = [Part(I(5, 4), 7, False, True, g.W)] + [Part(I(x, 4), 7, False, False, g.W) for x in (6, 7, 8, 9)]
    assert trade(me + enemy, 5, I(5, 5)) == g.N


def test_no_trade_with_a_short_enemy_or_below_the_gain():
    me = line(5, 5, 3, 5, True, g.W)                  # length 3
    enemy = [Part(I(5, 4), 7, False, True, g.W)] + [Part(I(x, 4), 7, False, False, g.W) for x in (6, 7, 8)]
    assert trade(me + enemy, 5, I(5, 5)) == g.N                                     # 4 >= 3 + 1
    assert trade(me + enemy, 5, I(5, 5), trade_min_gain=2) is None                  # 4 < 3 + 2
    assert trade(me + enemy, 5, I(5, 5), trade_min_enemy=5) is None


def test_never_trades_a_long_dragon_or_when_disabled():
    me = line(5, 5, 5, 5, True, g.W)                  # length 5
    enemy = [Part(I(5, 4), 7, False, True, g.W)] + [Part(I(x, 4), 7, False, False, g.W) for x in range(6, 12)]
    assert trade(me + enemy, 5, I(5, 5), trade_max_length=5) == g.N
    assert trade(me + enemy, 5, I(5, 5), trade_max_length=4) is None
    assert trade(me + enemy, 5, I(5, 5), trade_max_length=5, trade_enabled=False) is None


def test_never_trades_with_a_teammate():
    me = line(5, 5, 2, 5, True, g.W)
    mate = [Part(I(5, 4), 3, True, True, g.W)] + [Part(I(x, 4), 3, True, False, g.W) for x in (6, 7, 8, 9)]
    assert trade(me + mate, 5, I(5, 5)) is None


def test_a_head_two_steps_away_is_no_trade():
    me = line(5, 5, 2, 5, True, g.W)
    enemy = [Part(I(5, 3), 7, False, True, g.W)] + [Part(I(x, 3), 7, False, False, g.W) for x in (6, 7, 8, 9)]
    assert trade(me + enemy, 5, I(5, 5)) is None


def test_the_longest_adjacent_enemy_wins():
    me = line(5, 5, 2, 5, True, g.E)                  # head (5,5), body (4,5)
    north = [Part(I(5, 4), 7, False, True, g.E)] + [Part(I(x, 4), 7, False, False, g.E) for x in (4, 3, 2)]
    south = [Part(I(5, 6), 8, False, True, g.E)] + [Part(I(x, 6), 8, False, False, g.E) for x in (4, 3, 2, 1, 0)]
    assert trade(me + north + south, 5, I(5, 5)) == g.S


def test_brain_takes_the_trade():
    world = seen_world()
    me = line(5, 5, 2, 5, True, g.W)
    enemy = [Part(I(5, 4), 7, False, True, g.W)] + [Part(I(x, 4), 7, False, False, g.W) for x in (6, 7, 8, 9)]
    snap = snap_of(me + enemy, 5, I(5, 5))
    dec = Brain(Config(split_voluntary=False), world).decide(snap, Budget(10**15, 10**15))
    assert dec.reason == "trade" and dec.action.dirs == [g.N]
    dec = Brain(Config(split_voluntary=False, trade_enabled=False), seen_world()).decide(snap, Budget(10**15, 10**15))
    assert dec.action.dirs != [g.N]


def test_no_trade_below_the_team_size_floor():
    """snap_of reports a team of 3 dragons: a floor of 4 forbids the trade, 3 allows it."""
    me = line(5, 5, 2, 5, True, g.W)
    enemy = [Part(I(5, 4), 7, False, True, g.W)] + [Part(I(x, 4), 7, False, False, g.W) for x in (6, 7, 8, 9)]
    assert trade(me + enemy, 5, I(5, 5), trade_min_units=3) == g.N
    assert trade(me + enemy, 5, I(5, 5), trade_min_units=4) is None
