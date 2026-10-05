"""Unit tests for tools/matchdebug (python3.13 -m pytest tools/matchdebug/tests). The end-to-end check against a
real engine is `python3.13 -m tools.matchdebug selftest` (needs clang and the engine, ~45 s)."""

from tools.matchdebug.pearls import PearlClock, exact_clock, inferred_clock, symmetry_groups
from tools.matchdebug.sim import is_library, parse_reply, qualified_name, same_action
from tools.matchdebug.world import World, turns
from tools.replayview.model import (Action, DragonState, Edge, Event, GameResult, MapInfo, Match, Portal, Round,
                                    Snapshot, TeamStanding)


def make_match(rounds, dragons=None, kelp=(), portals=(), w=9, h=9, init_events=(), text="", symmetry=None):
    dragons = dragons or [DragonState(0, "A", "E", ((4, 4), (3, 4), (2, 4)))]
    info = MapInfo(w, h, "T", symmetry, None, (), tuple(kelp), tuple(portals), tuple(dragons), text)
    snap = Snapshot(tuple(dragons), ())
    rs = tuple(Round(i, tuple(evs), snap) for i, evs in enumerate(rounds))
    res = GameResult(True, "round_limit", None, TeamStanding(0, 0, 0), TeamStanding(0, 0, 0))
    return Match(2, None, "A", "B", res, info, tuple(init_events), snap, rs)


def lines(text):
    return text.strip().splitlines()


def test_turn_text_layout():
    m = make_match([[]], kelp=[Edge(5, 4, "W")], portals=[Portal(7, 0, (Edge(4, 2, "N"), Edge(0, 0, "N")))])
    w = World(m)
    w.pearls.add((4, 5))
    out = lines(w.turn_text(w.dragons[0], 3, [11, 12], (1, 0, 0, 2, 0), lambda t, r: 9 if t == (4, 5) else -1))
    assert out[:8] == ["ROUND 3", "DIR E", "LENGTH 3", "UNIT_COUNT 1", "NUM_MSGS 2", "11", "12", "ECHOES 1 0 0 2 0"]
    tiles = out[8:57]
    assert tiles[0] == "1 1 0 -1"                       # row 0 = 3 north, column 0 = 3 west of the head
    assert "4 5 1 9" in tiles                           # pearl + its timer
    assert out[57] == "DRAGON_BODIES 3"
    assert out[58:61] == ["A 0 4 4 E 1", "A 0 3 4 E 0", "A 0 2 4 E 0"]   # body segments face the head
    h_rows, v_rows = out[61:69], out[69:76]
    assert all(len(r.split()) == 7 for r in h_rows) and all(len(r.split()) == 8 for r in v_rows)
    assert h_rows[1].split()[3] == "7"                  # N edge of (4, 2): window row 1, column 3 -> portal 7
    assert v_rows[3].split()[4] == "w"                  # W edge of (5, 4): window row 3, slot 4 -> kelp


def test_split_child_faces_its_head():
    # body head first (4,4) (3,4) (2,4) (2,5) (2,6): segments face E E N N towards the head
    d = DragonState(0, "A", "E", ((4, 4), (3, 4), (2, 4), (2, 5), (2, 6)))
    m = make_match([[]], dragons=[d])
    w = World(m)
    assert w.dragons[0].facing == ["E", "E", "E", "N", "N"]
    w.apply(Event("dragon_split", parent_id=0, child_id=1, team="A", child_facing="S",
                  parent_body=((4, 4), (3, 4), (2, 4)), child_body=((2, 6), (2, 5))))
    assert w.dragons[0].facing == ["E", "E", "E"]
    assert w.dragons[1].facing == ["S", "S"]            # child (2,6)->(2,5): segment (2,5) faces S, to (2,6)


def test_step_keeps_facing_per_segment():
    m = make_match([[]])
    w = World(m)
    w.apply(Event("dragon_update", id=0, facing="N", head=(4, 3), tail=(3, 4)))
    assert w.dragons[0].body == [(4, 3), (4, 4), (3, 4)]
    assert w.dragons[0].facing == ["N", "N", "E"]       # (4,4) is left heading N; (3,4) still points E


def test_inbox_and_echoes_across_turns():
    d0 = DragonState(0, "A", "E", ((1, 1), (0, 1)))
    d1 = DragonState(1, "A", "W", ((6, 1), (7, 1)))
    r0 = [Event("turn_start", id=0), Event("dragon_action", id=0, action=Action("move", ("E",)), tle=False),
          Event("dragon_update", id=0, facing="E", head=(2, 1), tail=(1, 1)),
          Event("sonar_ping", sender_id=0, direction="E", value=99, origin=(2, 1), end=(6, 1), hit_id=1, hit_kind="allyHead"),
          Event("turn_start", id=1), Event("dragon_action", id=1, action=Action("split", child_segment_count=2), tle=True)]
    r1 = [Event("turn_start", id=0), Event("turn_start", id=1)]
    m = make_match([r0, r1], dragons=[d0, d1])
    got = [ti for ti, _ in turns(m, "A", lambda t, r: -1)]
    assert [(t.round, t.dragon, t.new_process) for t in got] == [(0, 0, True), (0, 1, True), (1, 0, False), (1, 1, True)]
    assert got[0].echoes is None and got[0].pings == [("E", 99)]
    assert got[1].msgs == [99] and "NUM_MSGS 1\n99\n" in got[1].text
    assert got[1].action == {"kind": "split", "count": 2} and got[1].tle
    assert got[2].echoes == (0, 0, 1, 0, 0)            # its E ray stopped on an ally head
    assert got[3].text.startswith("ID 1\n")             # restarted after the TLE: fresh init block
    assert "ECHOES 0 0 0 0 0" in got[3].text            # but the engine still sends ECHOES to that dragon


def test_exact_clock_semantics():
    init = [Event("pearl_countdown", tile=(2, 2), countdown=3)]
    rounds = [[], [], [Event("pearl_countdown", tile=(2, 2), countdown=5)]] + [[] for _ in range(6)]
    c = exact_clock(make_match(rounds, init_events=init))
    assert [c.value((2, 2), r) for r in range(8)] == [2, 1, 5, 4, 3, 2, 1, 1_000_000]
    assert c.value((0, 0), 0) == -1 and c.quality((2, 2), 3) == "exact"


def test_inferred_clock_fills_hidden_attempts():
    def spawn(t):
        return [Event("tile_change", tile=t, has_pearl=True), Event("turn_start", id=0)]
    rounds = [[Event("turn_start", id=0)] for _ in range(20)]
    rounds[3] = spawn((2, 2))
    rounds[11] = spawn((2, 2))
    rounds[13] = [Event("turn_start", id=0), Event("tile_change", tile=(2, 2), has_pearl=True)]   # a death pearl
    c = inferred_clock(make_match(rounds), {(2, 2): (4, 4)})
    assert c.value((2, 2), 0) == 3 and c.quality((2, 2), 0) == "likely"
    assert c.value((2, 2), 3) == 4 and c.quality((2, 2), 3) == "exact"     # hidden attempt at 7 (occupied)
    assert c.value((2, 2), 8) == 3
    assert c.value((2, 2), 11) == 4 and c.quality((2, 2), 11) == "guess"   # after the last seen spawn


def test_symmetry_groups():
    win = {(0, 0): (5, 9), (8, 8): (5, 9), (1, 0): (5, 9), (7, 8): (1, 1), (4, 4): (2, 3), (3, 3): (0, 0)}
    g = symmetry_groups(win, 9, 9, "xy")
    assert [(0, 0), (8, 8)] in g and [(1, 0)] in g and [(7, 8)] in g and [(4, 4)] in g
    assert not any((3, 3) in x for x in g)              # never spawns


def test_parse_reply_last_wins():
    r = parse_reply(["LOG a b", "MOVE N", "SONAR E 5", "SONAR E 6", "SPLIT 3", "INDICATOR x", "DOT 1 2 3 4 5", "PROTOCOL 3"])
    assert r["action"] == {"kind": "split", "count": 3}
    assert r["sonar"] == {"E": 6} and r["logs"] == ["a b"] and r["indicator"] == "x" and r["draws"] == [["DOT", 1, 2, 3, 4, 5]]
    assert parse_reply([])["action"] == {"kind": "suicide"}
    assert same_action(None, {"kind": "suicide"})


def test_library_names():
    assert qualified_name("void std::__1::vector<int, std::__1::allocator<int>>::push_back(int const&)") == "std::__1::vector::push_back"
    assert is_library("decltype(auto) std::__1::__variant_detail::__visitation::__base::__dispatcher<0ul>::__dispatch(int)")
    assert not is_library("pearls::(anonymous namespace)::get_or_m1(PyDict<int, int, std::__1::hash<int>> const&, int)")
    assert not is_library("routes::plan(mapping::Map const&, int)")


def test_pack_roundtrip():
    from tools.matchdebug.augment import _pack
    from tools.replayview.decode import _unpack
    buf = bytes(8) * 3 + b"\x01\x00\x00\x00\x00\x00\x00\x02" + b"\xff" * 8 + bytes(8)
    assert _unpack(_pack(buf)) == buf
