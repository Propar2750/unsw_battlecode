"""Defense without re-checking: reach sets give the same answers as the per-tile checks
(spec docs/specs/2026-10-02-queen-cpu.md §1)."""
import pytest

import actions
import defense
import enemy_length
import hyperparameters as hp
import intel
import pathfinding
import policy
import safety
from conftest import FakeCt
from helper import Team
from mapping import Map
from selfbody import SelfBody

N, E, S, W = 0, 1, 2, 3
NOW = 50
QUEEN10 = [(10, 10), (10, 11), (10, 12), (10, 13), (9, 13), (8, 13), (8, 12), (8, 11), (8, 10), (8, 9)]


@pytest.fixture(autouse=True)
def fresh():
    actions.take()
    safety.clear_cache()
    pathfinding.clear_cache()
    enemy_length.enemies.table.clear()
    yield


def setup(body_xys, enemies=(), kelp=(), pearls=(), lengths=None, w=20, h=20):
    """The queen (id 0, team A); enemies: [(xys head first, id)]; lengths: {id: (sure, n)} overrides."""
    ct = FakeCt(w, h, head=body_xys[0], pearl_time=-1, dragon_id=0)
    ct.set_body(body_xys)
    for xys, did in enemies:
        ct.place(xys, did, Team.B)
    ct.kelp.update(kelp)
    ct.pearls.update(pearls)
    m = Map(w, h)
    body = SelfBody()
    m.update(ct, NOW)
    body.update(ct, m)
    enemy_length.enemies.update(ct, m)
    for did, (sure, n) in (lengths or {}).items():
        enemy_length.enemies.table[did] = (NOW, sure, n)
    return ct, m, body


BOARDS = [
    # open board, one short enemy and one long one
    dict(enemies=[([(12, 10), (13, 10)], 9), ([(11, 7), (12, 7), (13, 7), (13, 8)], 11)],
         lengths={9: (True, 2), 11: (False, 4)}),
    # kelp walls, a pearl on the way (a paid step paid for), an enemy with no record
    dict(enemies=[([(13, 9), (13, 8), (13, 7)], 9), ([(7, 7), (6, 7)], 12)],
         kelp={(11, 9, E), (11, 10, E), (12, 11, N), (9, 8, S)}, pearls={(12, 9), (11, 8), (9, 9)},
         lengths={9: (True, 3)}),
    # enemies packed round the queen, bodies as barriers
    dict(enemies=[([(11, 11), (12, 11), (12, 12)], 9), ([(9, 9), (9, 8), (10, 8)], 11),
                  ([(11, 13), (11, 14)], 13)],
         lengths={9: (True, 3), 11: (True, 12), 13: (False, 2)}),
]


def heads(m):
    return [h for h in dict.fromkeys(m.enemy_view) if m.occ[h] & 4 and m.last_seen[h] == NOW]


@pytest.mark.parametrize("board", BOARDS)
@pytest.mark.parametrize("length", [2, 3, 4, 5, 8, 12, 20])
def test_reach_set_is_can_reach_for_every_tile(board, length):
    ct, m, body = setup(QUEEN10, **board)
    blocked = {t for t in body.tiles if t >= 0}
    for h in heads(m):
        r = safety.reach_set(m, h, length, blocked, NOW)
        for idx in range(m.n):
            assert (idx in r) == safety._can_reach(m, h, idx, length, blocked, NOW), (h, idx)


@pytest.mark.parametrize("board", BOARDS)
@pytest.mark.parametrize("pol", [policy.QUEEN, policy.NORMAL])
def test_enemy_check_pre_equals_enemy_check_on_every_end_tile(board, pol):
    ct, m, body = setup(QUEEN10, **board)
    tiles = body.tiles
    ends = defense.end_tiles(m, tiles, m.idx(10, 10), NOW, len(tiles))
    depth = min(pathfinding.free_steps(len(tiles)), hp.DEFENSE_MAX_STEPS)
    reaches = safety.enemy_reaches(m, NOW, {t for t in tiles[depth:] if t >= 0}, pol=pol)
    assert ends
    for e, (_, before, _) in ends.items():
        safety.clear_cache()
        want = safety.enemy_check(m, e, NOW, before, pol=pol)
        safety.clear_cache()
        assert safety.enemy_check_pre(m, e, NOW, before, reaches, pol=pol) == want, e


@pytest.mark.parametrize("board", BOARDS)
@pytest.mark.parametrize("pol", [policy.QUEEN, policy.NORMAL])
def test_enemy_check_pre_equals_enemy_check_with_sonar_reports(board, pol):
    # a reported enemy head (sonar spec §6) whose 7x7 window covers some of her end tiles
    ct, m, body = setup(QUEEN10, **board)
    intel.board.reported = [m.idx(14, 7)]
    tiles = body.tiles
    ends = defense.end_tiles(m, tiles, m.idx(10, 10), NOW, len(tiles))
    depth = min(pathfinding.free_steps(len(tiles)), hp.DEFENSE_MAX_STEPS)
    reaches = safety.enemy_reaches(m, NOW, {t for t in tiles[depth:] if t >= 0}, pol=pol)
    assert any(safety.reported_danger(m, e) for e in ends)
    for e, (_, before, _) in ends.items():
        safety.clear_cache()
        want = safety.enemy_check(m, e, NOW, before, pol=pol)
        safety.clear_cache()
        assert safety.enemy_check_pre(m, e, NOW, before, reaches, pol=pol) == want, e


def test_some_board_flags_some_end_tiles_and_not_others():
    # guard against the equality test passing trivially (all True or all False)
    ct, m, body = setup(QUEEN10, **BOARDS[0])
    tiles = body.tiles
    ends = defense.end_tiles(m, tiles, m.idx(10, 10), NOW, len(tiles))
    got = {safety.enemy_check(m, e, NOW, before, pol=policy.QUEEN) for e, (_, before, _) in ends.items()}
    assert got == {True, False}


def _threats_old(m, ends):
    out = []
    for h in heads(m):
        length = safety.reach_length(m, h, policy.QUEEN)
        if length is None:
            continue
        for e, (_, _, after) in ends.items():
            if e != h and safety._can_reach(m, h, e, length, {t for t in after if t >= 0}, NOW):
                out.append(h)
                break
    return out


def _distances_full(m, threats, ends, tiles):
    cap = hp.DEFENSE_DIST_CAP
    dist = {e: cap + 1 for e in ends}
    ours = {t for t in tiles if t >= 0}
    for h in threats:
        seen, layer = {h}, [h]
        for d in range(1, cap + 1):
            nxt = []
            for t in layer:
                for e in range(4):
                    n = m.nbr[t * 4 + e]
                    if n < 0 or n in seen:
                        continue
                    seen.add(n)
                    if n in dist:
                        dist[n] = min(dist[n], d)
                    elif n in ours or (m.occ[n] and m.last_seen[n] == NOW):
                        continue
                    nxt.append(n)
            if not nxt:
                break
            layer = nxt
    return dist


@pytest.mark.parametrize("board", BOARDS)
def test_threats_and_distances_match_the_full_searches(board):
    ct, m, body = setup(QUEEN10, **board)
    tiles = body.tiles
    ends = defense.end_tiles(m, tiles, m.idx(10, 10), NOW, len(tiles))
    depth = min(pathfinding.free_steps(len(tiles)), hp.DEFENSE_MAX_STEPS)
    reaches = safety.enemy_reaches(m, NOW, {t for t in tiles[depth:] if t >= 0}, pol=policy.QUEEN)
    threats = defense.threat_heads(m, ends, NOW, reaches)
    assert threats == _threats_old(m, ends)
    assert defense.distances(m, threats, ends, tiles, NOW) == _distances_full(m, threats, ends, tiles)


def test_enemy_check_pre_fills_the_enemy_check_cache():
    ct, m, body = setup(QUEEN10, **BOARDS[0])
    tiles = body.tiles
    e = m.idx(11, 10)
    reaches = safety.enemy_reaches(m, NOW, set(), pol=policy.QUEEN)
    got = safety.enemy_check_pre(m, e, NOW, tiles, reaches, pol=policy.QUEEN)
    assert safety._enemy_cache[(e, tuple(tiles), "QUEEN", ())] is got


def test_no_enemy_in_view_is_never_flagged():
    ct, m, body = setup(QUEEN10)
    reaches = safety.enemy_reaches(m, NOW, set(), pol=policy.QUEEN)
    assert reaches == []
    assert safety.enemy_check_pre(m, m.idx(11, 10), NOW, body.tiles, reaches, pol=policy.QUEEN) is False
