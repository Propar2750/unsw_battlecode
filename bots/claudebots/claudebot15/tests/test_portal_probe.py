"""Portal probe: last turn's portal warning echoes -> m.portal_hit, and the planners avoid those steps."""
import fallback
import main
import pathfinding
import pearls
import safety
from helper import SonarEchoes
from selfbody import SelfBody
from test_portal_warning import board, run_turn

N, E, S, W = 0, 1, 2, 3


def probed(echoes, probe_head=(5, 5), dirs=(N,)):
    """Board from test_portal_warning (head (5, 5) on a portal tile facing N), with last
    turn's probe sent from probe_head through dirs, and these echoes."""
    ct, m = board()
    ct.echoes = echoes
    main.ct = ct
    main.m = m
    main.probe = (m.idx(*probe_head), list(dirs))
    m.update(ct, 10)
    main.read_probe()
    return ct, m


def test_a_hit_marks_the_probed_portal_edges():
    for e in (SonarEchoes(ally=1), SonarEchoes(enemy_head=1), SonarEchoes(kelp=1, enemy=1)):
        ct, m = probed(e)
        assert m.portal_hit == {m.idx(5, 5) * 4 + N}
        assert main.probe is None                         # used up


def test_kelp_or_nothing_marks_nothing():
    for e in (SonarEchoes(), SonarEchoes(kelp=1)):
        ct, m = probed(e)
        assert m.portal_hit == set()


def test_a_probe_from_another_tile_is_ignored():
    ct, m = probed(SonarEchoes(ally=1), probe_head=(5, 6))
    assert m.portal_hit == set()
    main.probe = None
    main.read_probe()                                     # no probe at all
    assert m.portal_hit == set()


def test_send_status_records_the_probe():
    ct, m = board()
    ct.set_body([(5, 6), (5, 7), (5, 8)])                 # one step south of the portal tile
    ct.pearls.add((5, 5))
    run_turn(ct, m, 10)
    main.probe = None
    main.send_status(10)
    assert main.probe == (m.idx(5, 5), [N])


def test_pearl_through_a_hit_portal_is_not_chased():
    ct, m = board()
    far = m.idx(15, 13)
    m.pearl[far] = 1
    m.pearl_tiles.add(far)
    m.update(ct, 10)
    body = SelfBody()
    body.update(ct, m)
    head = m.idx(5, 5)
    pathfinding.clear_cache()
    safety.clear_cache()
    assert pearls.find_nearest_pearl(m, head, 10, body.tiles)[2] == N
    m.portal_hit = {head * 4 + N}
    pathfinding.clear_cache()
    safety.clear_cache()
    got = pearls.find_nearest_pearl(m, head, 10, body.tiles)
    assert got is None or got[2] != N


def test_fallback_takes_a_hit_portal_last():
    ct, m = board()
    m.update(ct, 10)
    body = SelfBody()
    body.update(ct, m)
    head = m.idx(5, 5)
    assert fallback.fallback_dir(m, body.tiles, head, 10, N) == N
    m.portal_hit = {head * 4 + N}
    safety.clear_cache()
    assert fallback.fallback_dir(m, body.tiles, head, 10, N) in (E, W)
