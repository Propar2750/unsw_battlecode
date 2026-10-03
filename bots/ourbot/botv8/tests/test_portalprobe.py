"""portalprobe: probe send (after the move), read (turn start), own-body trace (spec §4)."""
import pytest

import communication
import hyperparameters
import intel
import movement
import portalprobe
from conftest import FakeCt
from helper import SonarEchoes
from policy import NORMAL, QUEEN
from trapboard import blank, see_all, stamp_self

NOW = 7
N, E, S, W = 0, 1, 2, 3


def board(kelp=True):
    m = see_all(blank(16, 16, now=NOW)); m.my_team = 0
    h = m.idx(5, 5)
    m.set_edge(h, N, 3, 9); m.set_edge(m.idx(10, 10), S, 3, 9)
    assert m.nbr[h * 4 + N] >= 0
    if kelp:
        # the column past the exit is a ring that comes back through the portal onto our own
        # head (the trace would count that as our body); kelp right past the exit ends the ray
        m.set_edge(m.nbr[h * 4 + N], N, 2, -1)
    return m, h, m.nbr[h * 4 + N]


class Body:
    def __init__(self, tiles): self.predicted = tiles


# --- send
def test_send_without_portal_is_false_and_silent():
    m = see_all(blank(16, 16, now=NOW)); h = m.idx(5, 5)
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    assert portalprobe.probe.send(ct, m, Body([m.idx(5, 7), m.idx(5, 6), h]), NOW, NORMAL) is False
    assert ct.sent == []


def test_send_probes_portal_edge_only():
    m, h, ex = board()
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    assert portalprobe.probe.send(ct, m, Body([m.idx(5, 7), m.idx(5, 6), h]), NOW, NORMAL) is True
    assert len(ct.sent) == 1 and ct.sent[0].startswith("SONAR N ")
    word = int(ct.sent[0].split()[2])
    assert communication.decode(word) == (communication.TYPE_PORTAL_PROBE, 5, 5, 3, 0, 0)


def test_send_skips_the_edge_behind_the_head():
    m, h, ex = board()
    ct = FakeCt(16, 16, head=(5, 5), length=2, dragon_id=5)
    assert portalprobe.probe.send(ct, m, Body([ex, h]), NOW, NORMAL) is False   # neck across the portal


def test_send_sets_intent_on_next_dir_only():
    m, h, ex = board()
    m.set_edge(h, E, 3, 11); m.set_edge(m.idx(12, 2), W, 3, 11)
    portalprobe.probe.next_dir = N
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    portalprobe.probe.send(ct, m, Body([m.idx(5, 7), m.idx(5, 6), h]), NOW, NORMAL)
    got = {s.split()[1]: communication.decode(int(s.split()[2])) for s in ct.sent}
    assert got["N"][5] == 1 and got["E"][5] == 0


def test_send_stuck_bit():
    m, h, ex = board()
    for d in (E, W):
        m.set_edge(h, d, 2, -1)                       # kelp; S is the neck
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    portalprobe.probe.send(ct, m, Body([m.idx(5, 7), m.idx(5, 6), h]), NOW, NORMAL)
    assert communication.decode(int(ct.sent[0].split()[2]))[4] == 1


def test_send_queen_and_switch_off(monkeypatch):
    m, h, ex = board()
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=0)
    assert portalprobe.probe.send(ct, m, Body([m.idx(5, 7), m.idx(5, 6), h]), NOW, QUEEN) is False
    monkeypatch.setattr(hyperparameters, "PORTAL_PROBE", False)
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    assert portalprobe.probe.send(ct, m, Body([m.idx(5, 7), m.idx(5, 6), h]), NOW, NORMAL) is False
    assert ct.sent == []


# --- read
def _probed(m, h, length=5):
    ct = FakeCt(16, 16, head=(5, 5), length=length, dragon_id=5)
    portalprobe.probe.send(ct, m, Body([m.idx(5, 7), m.idx(5, 6), h]), NOW, NORMAL)
    return ct


def test_read_level0_kelp_echo():
    m, h, ex = board(); ct = _probed(m, h)
    ct.echoes = SonarEchoes(kelp=1)
    portalprobe.probe.read(ct, m, NOW + 1, NORMAL)
    assert portalprobe.probe.wall_dirs == set() and portalprobe.probe.avoid_dirs == set()


@pytest.mark.parametrize("kind", ["ally", "ally_head", "enemy", "enemy_head"])
def test_read_level1_dragon_echo_long_avoids(kind):
    m, h, ex = board(); ct = _probed(m, h, length=5)
    ct.echoes = SonarEchoes(**{kind: 1})
    portalprobe.probe.read(ct, m, NOW + 1, NORMAL)
    assert portalprobe.probe.avoid_dirs == {N} and portalprobe.probe.wall_dirs == set()


def test_read_level1_short_crosses():
    m, h, ex = board(); ct = _probed(m, h, length=3)
    ct.echoes = SonarEchoes(ally_head=1)
    portalprobe.probe.read(ct, m, NOW + 1, NORMAL)
    assert portalprobe.probe.avoid_dirs == set()


def test_read_ignores_echoes_after_a_moved_head():
    m, h, ex = board(); ct = _probed(m, h, length=5)
    ct.head_xy = (6, 5); ct.echoes = SonarEchoes(ally_head=1)
    portalprobe.probe.read(ct, m, NOW + 1, NORMAL)
    assert portalprobe.probe.avoid_dirs == set()


def test_read_level2_peer_is_wall_and_reserved():
    m, h, ex = board()
    ct = FakeCt(16, 16, head=(5, 5), length=5, dragon_id=5)
    intel.board.probes = [(*m.xy(ex), 3, 0, 1)]
    portalprobe.probe.read(ct, m, NOW, NORMAL)
    assert portalprobe.probe.wall_dirs == {N}
    assert portalprobe.probe.peers == [(N, 3, 0, 1)]
    assert ex in m.reserved


def test_read_drops_packet_not_from_an_exit():
    m, h, ex = board()
    ct = FakeCt(16, 16, head=(5, 5), length=5, dragon_id=5)
    intel.board.probes = [(1, 1, 3, 0, 1)]
    portalprobe.probe.read(ct, m, NOW, NORMAL)
    assert portalprobe.probe.wall_dirs == set() and portalprobe.probe.peers == []


def test_read_unknown_exit_match_is_wall_only():
    m = see_all(blank(16, 16, now=NOW)); m.my_team = 0; h = m.idx(5, 5)
    m.set_edge(h, N, 3, 9)                            # exit unknown
    ct = FakeCt(16, 16, head=(5, 5), length=5, dragon_id=5)
    intel.board.probes = [(1, 1, 3, 0, 1)]
    portalprobe.probe.read(ct, m, NOW, NORMAL)
    assert portalprobe.probe.wall_dirs == {N} and portalprobe.probe.peers == []


def test_read_ignores_our_own_probe_heard_on_our_head():
    m = see_all(blank(16, 16, now=NOW)); m.my_team = 0; h = m.idx(5, 5)
    m.set_edge(h, N, 3, 9)                            # one unknown exit next to us
    ct = FakeCt(16, 16, head=(5, 5), length=5, dragon_id=5)
    intel.board.probes = [(5, 5, 5, 0, 0)]            # our own packet, delivered to our own head
    portalprobe.probe.read(ct, m, NOW, NORMAL)
    assert portalprobe.probe.wall_dirs == set() and portalprobe.probe.peers == []


def test_read_queen_on_exit_is_wall():
    m, h, ex = board()
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    intel.board.probes = []
    intel.board.queen = (*m.xy(ex), NOW)                # stored (x, y, round) as intel keeps it
    portalprobe.probe.sent = (N,); portalprobe.probe.sent_from = h
    portalprobe.probe.read(ct, m, NOW, NORMAL)
    assert portalprobe.probe.wall_dirs == {N}


def test_read_own_body_echo_subtracted():
    m, h, ex = board(kelp=False)
    t = m.nbr[ex * 4 + N]                               # next tile on the ray past the exit
    assert t >= 0
    ct = FakeCt(16, 16, head=(5, 5), length=5, dragon_id=5)
    assert portalprobe.probe.send(ct, m, Body([t, m.idx(5, 6), h]), NOW, NORMAL) is True
    assert portalprobe.probe.self_expected == 1
    ct.echoes = SonarEchoes(ally=1)                     # that is our own body
    portalprobe.probe.read(ct, m, NOW + 1, NORMAL)
    assert portalprobe.probe.avoid_dirs == set()


def test_read_resets_next_dir_and_returns_early():
    m, h, ex = board()
    portalprobe.probe.next_dir = 2
    ct = FakeCt(16, 16, head=(5, 5), length=5, dragon_id=5)
    portalprobe.probe.read(ct, m, NOW, NORMAL)
    assert portalprobe.probe.next_dir == -1 and portalprobe.probe.wall_dirs == set()


def test_read_switch_off(monkeypatch):
    monkeypatch.setattr(hyperparameters, "PORTAL_PROBE", False)
    m, h, ex = board()
    ct = FakeCt(16, 16, head=(5, 5), length=5, dragon_id=5)
    intel.board.probes = [(*m.xy(ex), 3, 0, 1)]
    portalprobe.probe.read(ct, m, NOW, NORMAL)
    assert portalprobe.probe.wall_dirs == set() and ex not in m.reserved


# --- movement hooks
def test_why_not_wall_dir():
    m, h, ex = board()
    assert movement.can_move(m, h, N, NOW, pol=NORMAL)
    portalprobe.probe.wall_dirs = {N}
    assert movement.why_not(m, h, N, NOW, pol=NORMAL) == "portal"
    assert not movement.can_move(m, h, N, NOW, pol=NORMAL)
    assert movement.can_move(m, h, E, NOW, pol=NORMAL)
    portalprobe.probe.wall_dirs = set()


def test_sprint_sets_next_dir_to_first_unsent_step():
    m = see_all(blank(16, 16, now=NOW)); m.my_team = 0
    h = m.idx(5, 5); stamp_self(m, [m.idx(5, 7), m.idx(5, 6), h])
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    tiles = [m.idx(5, 7), m.idx(5, 6), h]
    sent = movement.sprint(ct, m, tiles, h, [N, N, N, E], NOW, pol=NORMAL)
    assert portalprobe.probe.next_dir == ([N, N, N, E][len(sent)] if len(sent) < 4 else -1)
    assert len(sent) < 4 and portalprobe.probe.next_dir != -1


def test_sprint_whole_path_sent_next_dir_none():
    m = see_all(blank(16, 16, now=NOW)); m.my_team = 0
    h = m.idx(5, 5); stamp_self(m, [m.idx(5, 7), m.idx(5, 6), h])
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    portalprobe.probe.next_dir = 2
    movement.sprint(ct, m, [m.idx(5, 7), m.idx(5, 6), h], h, [N], NOW, pol=NORMAL)
    assert portalprobe.probe.next_dir == -1


# --- safety.portal_check at the first-step filters (spec §5.2)
import fallback
import explorer
import normal_turn
import pathfinding
import safety
import pearls
from trapboard import put_pearl


def _fresh():
    pathfinding.clear_cache(); safety.clear_cache()


def test_portal_check_empty_is_false():
    assert safety.portal_check(N) is False
    portalprobe.probe.avoid_dirs = {N}
    assert safety.portal_check(N) is True and safety.portal_check(E) is False


def test_pearl_search_skips_avoided_portal_first_step():
    m, h, ex = board()
    tiles = [m.idx(5, 7), m.idx(5, 6), h]
    stamp_self(m, tiles)
    put_pearl(m, *m.xy(ex))                           # the pearl is right through the portal
    t = pearls.find_nearest_pearl(m, h, NOW, tiles, pol=NORMAL)
    assert t is not None and t[2][0] == N             # today: through the portal
    _fresh()
    portalprobe.probe.avoid_dirs = {N}
    t = pearls.find_nearest_pearl(m, h, NOW, tiles, pol=NORMAL)
    assert t is None or t[2][0] != N


def test_fallback_prefers_non_portal_but_takes_it_if_only_one():
    m, h, ex = board()
    tiles = [m.idx(5, 7), m.idx(5, 6), h]
    stamp_self(m, tiles)
    assert fallback.fallback_dir(m, tiles, h, NOW, N, pol=NORMAL) == N     # heading, open ground
    _fresh()
    portalprobe.probe.avoid_dirs = {N}
    assert fallback.fallback_dir(m, tiles, h, NOW, N, pol=NORMAL) != N
    for dd in (E, W):
        m.set_edge(h, dd, 2, -1)
    _fresh()
    assert fallback.fallback_dir(m, tiles, h, NOW, N, pol=NORMAL) == N     # the only way: still taken


def test_explorer_rejects_avoided_portal_direction():
    m, h, ex = board()
    tiles = [m.idx(5, 7), m.idx(5, 6), h]
    stamp_self(m, tiles)
    for x in range(16):
        for y in range(16):
            if x >= 8 and y >= 8:
                m.last_seen[m.idx(x, y)] = -1        # only the far corner (behind the portal) is unseen
    path = explorer.explore_dir(m, tiles, h, NOW, N, pol=NORMAL)
    assert path and path[0] == N                     # today: through the portal to the unseen corner
    _fresh()
    portalprobe.probe.avoid_dirs = {N}
    path = explorer.explore_dir(m, tiles, h, NOW, N, pol=NORMAL)
    assert path is None or path[0] != N


def test_first_turn_prefers_non_portal_step_but_takes_it_if_only_one():
    m, h, ex = board()
    tiles = [m.idx(5, 7), m.idx(5, 6), h]
    stamp_self(m, tiles)
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    assert normal_turn.first_turn(ct, m, tiles, h, NOW, N) == "first"
    assert ct.sent[-1].startswith("MOVE N")
    _fresh()
    portalprobe.probe.avoid_dirs = {N}
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    normal_turn.first_turn(ct, m, tiles, h, NOW, N)
    assert not ct.sent[-1].startswith("MOVE N")
    for dd in (E, W):
        m.set_edge(h, dd, 2, -1)
    _fresh()
    ct = FakeCt(16, 16, head=(5, 5), length=3, dragon_id=5)
    normal_turn.first_turn(ct, m, tiles, h, NOW, N)
    assert ct.sent[-1].startswith("MOVE N")


# --- step P (normal_turn._portal_yield)
class TilesBody:
    def __init__(self, tiles): self.tiles = tiles; self.predicted = tiles


def _step_p(our_len, peers, kelp_dirs=()):
    """A non-first normal turn on board(): head (5, 5) facing N, neck S, portal N; peers as read sets them."""
    import actions, normal_turn, pathfinding, safety
    actions.take(); safety.clear_cache(); pathfinding.clear_cache()
    normal_turn._first = False
    normal_turn._load_rest()
    m, h, ex = board()
    for d in kelp_dirs:
        m.set_edge(h, d, 2, -1)
    tiles = [m.idx(5, 5 + i) for i in range(our_len - 1, -1, -1)]      # tail first, head last
    stamp_self(m, tiles)
    ct = FakeCt(16, 16, head=(5, 5), length=our_len, dragon_id=5)
    portalprobe.probe.peers = list(peers)
    portalprobe.probe.wall_dirs = {p[0] for p in peers}
    return normal_turn.execute_turn(ct, m, TilesBody(tiles), NOW), ct


@pytest.mark.parametrize("our_len,peer,expect", [
    (5, (N, 3, 0, 1), "portal-aside"),      # B short + intent: will cross; we are longer -> aside
    (3, (N, 5, 1, 0), "portal-suicide"),    # B stuck: will cross; we are shorter -> suicide
    (3, (N, 3, 0, 1), "portal-aside"),      # equal length -> aside
    (5, (N, 3, 0, 0), "portal-aside"),      # B short, no intent: won't cross -> still aside (never split)
    (5, (N, 5, 0, 1), "portal-aside"),      # B long, not stuck: won't cross -> aside
])
def test_step_p(our_len, peer, expect):
    got, ct = _step_p(our_len, [peer])
    assert got == expect
    if expect == "portal-suicide":
        assert ct.sent == []
    else:
        assert len(ct.sent) == 1 and ct.sent[0].startswith("MOVE ") and ct.sent[0] != "MOVE N"
        assert "SPLIT" not in ct.sent[0]


def test_step_p_no_legal_step_and_crossing_peer_suicides():
    got, ct = _step_p(5, [(N, 3, 0, 1)], kelp_dirs=(E, W))      # S is the neck
    assert got == "portal-suicide" and ct.sent == []


def test_step_p_no_legal_step_no_crossing_peer_goes_on():
    got, ct = _step_p(5, [(N, 5, 0, 1)], kelp_dirs=(E, W))
    assert got not in ("portal-suicide", "portal-aside")


def test_step_p_never_splits():
    import splitting
    m, h, ex = board()
    tiles = [m.idx(5, 5 + i) for i in range(7, -1, -1)]
    stamp_self(m, tiles)
    ct = FakeCt(16, 16, head=(5, 5), length=8, dragon_id=5)
    portalprobe.probe.peers = []
    assert splitting.decide(ct, m, TilesBody(tiles), NOW, pol=NORMAL) > 0       # splits without peers
    got, ct = _step_p(8, [(N, 3, 0, 1)])
    assert got == "portal-aside"
    assert len(ct.sent) == 1 and ct.sent[0].startswith("MOVE ") and "SPLIT" not in ct.sent[0]


def test_step_p_longest_crossing_peer_decides():
    got, ct = _step_p(5, [(N, 3, 0, 1), (E, 6, 1, 0)])
    assert got == "portal-suicide" and ct.sent == []


def test_no_peers_no_effect():
    got, ct = _step_p(5, [])
    assert got not in ("portal-suicide", "portal-aside")


def test_step_p_aside_prefers_a_step_that_is_not_an_avoided_portal():
    import actions, normal_turn, pathfinding, safety
    actions.take(); safety.clear_cache(); pathfinding.clear_cache()
    normal_turn._first = False
    normal_turn._load_rest()
    m, h, ex = board()
    m.set_edge(h, E, 3, 11); m.set_edge(m.idx(12, 2), W, 3, 11)     # a second portal, E; W stays plain
    tiles = [m.idx(5, 5 + i) for i in range(4, -1, -1)]
    stamp_self(m, tiles)
    ct = FakeCt(16, 16, head=(5, 5), length=5, dragon_id=5)
    portalprobe.probe.peers = [(N, 3, 0, 1)]
    portalprobe.probe.wall_dirs = {N}
    portalprobe.probe.avoid_dirs = {E}                               # E is first in heading order after N
    assert normal_turn.execute_turn(ct, m, TilesBody(tiles), NOW) == "portal-aside"
    assert ct.sent == ["MOVE W"]


def test_step_p_debug_logs_run(monkeypatch):
    import config
    monkeypatch.setattr(config, "DEBUG", True)
    for our_len, peer, expect in ((5, (N, 3, 0, 1), "portal-aside"), (3, (N, 5, 1, 0), "portal-suicide")):
        got, ct = _step_p(our_len, [peer])
        assert got == expect
        assert any(l.startswith(f"PORTAL {expect[7:]} {NOW} {our_len} ") for l in ct.logs), ct.logs


def test_sprint_steps_unknown_exit_first_step_respects_wall():
    m = see_all(blank(16, 16, now=NOW)); m.my_team = 0
    h = m.idx(5, 5); tiles = [m.idx(5, 7), m.idx(5, 6), h]; stamp_self(m, tiles)
    m.set_edge(h, N, 3, 9)                                  # unknown exit
    assert movement.sprint_steps(m, tiles, h, [N], NOW, pol=NORMAL) == [N]
    portalprobe.probe.wall_dirs = {N}
    assert movement.sprint_steps(m, tiles, h, [N], NOW, pol=NORMAL) == []
