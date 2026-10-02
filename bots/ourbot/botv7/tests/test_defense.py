"""defense.defend: trigger, absolute safety, room, distance (spec docs/specs/2026-10-02-defense.md)."""
import pytest

import actions
import config
import defense
import enemy_length
import intel
import pathfinding
import safety
from conftest import FakeCt
from helper import Team
from mapping import Map
from selfbody import SelfBody

N, E, S, W = 0, 1, 2, 3
NOW = 50
QUEEN3 = [(10, 10), (10, 11), (10, 12)]           # head (10, 10) facing north


@pytest.fixture(autouse=True)
def fresh():
    actions.take()
    safety.clear_cache()
    pathfinding.clear_cache()
    enemy_length.enemies.table.clear()
    yield


def setup(body_xys, enemies=(), kelp=(), lengths=None, w=20, h=20):
    """The queen (id 0, team A); enemies: [(xys head first, id)]; lengths: {id: (sure, n)} overrides."""
    ct = FakeCt(w, h, head=body_xys[0], pearl_time=-1, dragon_id=0)
    ct.set_body(body_xys)
    for xys, did in enemies:
        ct.place(xys, did, Team.B)
    ct.kelp.update(kelp)
    m = Map(w, h)
    body = SelfBody()
    m.update(ct, NOW)
    body.update(ct, m)
    enemy_length.enemies.update(ct, m)
    for did, (sure, n) in (lengths or {}).items():
        enemy_length.enemies.table[did] = (NOW, sure, n)
    return ct, m, body


def see_rest(m):
    """Every edge not seen yet becomes a seen open edge (kelp stays): a board known beyond the 7x7 view,
    so a room search can find room in the open instead of stopping at fog (MAYBE)."""
    for idx in range(m.n):
        for d in range(4):
            if m.edge[idx * 4 + d] == 0:
                m.set_edge(idx, d, 1, -1)


def test_no_enemy_no_defense():
    ct, m, body = setup(QUEEN3)
    assert defense.defend(ct, m, body, NOW) is False
    assert ct.sent == []


def test_enemy_that_cannot_reach_is_no_trigger():
    ct, m, body = setup(QUEEN3, enemies=[([(13, 7), (14, 7)], 9)], lengths={9: (True, 2)})
    assert defense.defend(ct, m, body, NOW) is False


def test_hides_on_a_safe_tile_far_from_the_threat():
    # a length-2 enemy head at (12, 10) reaches only (11, 10); N and W are safe, W is 5 steps away
    # for it (round the queen's body), N only 3. Both have room on a known board.
    # (Updated for spec 2026-10-02-queen-survival.md §4: the board is seen beyond her view, see below.)
    ct, m, body = setup(QUEEN3, enemies=[([(12, 10), (13, 10)], 9)], lengths={9: (True, 2)})
    see_rest(m)
    assert defense.defend(ct, m, body, NOW) is True
    assert ct.sent == ["MOVE W"]


def test_room_beats_fog_that_is_only_maybe_room():
    # as above with only the 7x7 view seen: from W the room search stops at fog before 75 tiles
    # (MAYBE; her old safe_check counted 25+ tiles of fog as room), from N it finds her trail (ROOM)
    ct, m, body = setup(QUEEN3, enemies=[([(12, 10), (13, 10)], 9)], lengths={9: (True, 2)})
    assert safety.trap_class(m, defense.end_tiles(m, body.tiles, m.idx(10, 10), NOW, 3)[m.idx(9, 10)][2],
                             NOW, pol=defense.POL)[0] == safety.UNKNOWN_NO_PATH
    assert defense.defend(ct, m, body, NOW) is True
    assert ct.sent == ["MOVE N"]


def test_room_beats_distance_among_safe_tiles():
    # W is a one-tile pocket (kelp all round): unreachable for the enemy but a dead end. N has room.
    pocket = {(9, 10, N), (9, 10, W), (9, 10, S)}
    ct, m, body = setup(QUEEN3, enemies=[([(12, 10), (13, 10)], 9)], lengths={9: (True, 2)}, kelp=pocket)
    assert defense.defend(ct, m, body, NOW) is True
    assert ct.sent == ["MOVE N"]


def test_no_safe_tile_takes_the_furthest():
    # an unmeasured enemy (full reach) two tiles off: every end is flagged; W is furthest round our body
    ct, m, body = setup(QUEEN3, enemies=[([(12, 9), (13, 9)], 9)])
    see_rest(m)                                          # every end has room (updated for §4, as above)
    enemy_length.enemies.table.clear()                   # no record: the queen assumes full reach
    assert defense.defend(ct, m, body, NOW) is True
    assert ct.sent == ["MOVE W"]


def test_longer_queen_considers_sprint_ends():
    long5 = [(10, 10), (10, 11), (10, 12), (10, 13), (10, 14)]     # 2 free steps
    ct, m, body = setup(long5)
    ends = defense.end_tiles(m, body.tiles, m.idx(10, 10), NOW, 5)
    assert m.idx(10, 8) in ends and ends[m.idx(10, 8)][0] == [N, N]
    assert m.idx(11, 9) in ends                                    # 2 steps, round a corner


def test_no_legal_step_returns_false():
    box = {(10, 10, N), (10, 10, E), (10, 10, W)}
    ct, m, body = setup(QUEEN3, enemies=[([(12, 10), (13, 10)], 9)], lengths={9: (True, 2)}, kelp=box)
    assert defense.defend(ct, m, body, NOW) is False


def test_debug_line(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    ct, m, body = setup(QUEEN3, enemies=[([(12, 10), (13, 10)], 9)], lengths={9: (True, 2)})
    see_rest(m)
    defense.defend(ct, m, body, NOW)
    assert ct.logs[-1] == f"DEFENSE {NOW} {m.idx(9, 10)} safe=1 trap=ROOM reached=75 dist=5 steps=1 checked=1"


# --- sonar reports (spec docs/specs/2026-10-02-sonar.md §6) ---

def test_a_reported_enemy_alone_does_not_trigger_defense():
    ct, m, body = setup(QUEEN3)
    intel.board.reported = [m.idx(10, 6)]                # could see every tile she can end on
    assert defense.defend(ct, m, body, NOW) is False
    assert ct.sent == []


def test_defense_avoids_a_tile_a_reported_enemy_could_see():
    # as test_hides_on_a_safe_tile_far_from_the_threat (W chosen over N), but a reported enemy
    # head at (6, 10) could see W (9, 10) and not N (10, 9): N now
    ct, m, body = setup(QUEEN3, enemies=[([(12, 10), (13, 10)], 9)], lengths={9: (True, 2)})
    intel.board.reported = [m.idx(6, 10)]
    assert defense.defend(ct, m, body, NOW) is True
    assert ct.sent == ["MOVE N"]
