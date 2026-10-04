"""World codec tests (Task 7a; spec §7.1, task-7-addendum.md).

Builds one turn's world with the real bot modules on the tests' FakeCt, writes the
fixtures the C++ test (bots/ourbot/tests/test_world.cp) loads, and checks the
encoder: determinism, decode -> encode round trip, defaults for unimported modules,
the pearls.claimed alias, Policy identity, strict field lists, and that FakeCt and a
real helper.Controller encode the same board the same way.
"""
import ast
import sys
import types
from collections import deque
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
from tools.cppport import pyref  # noqa: E402

if not pyref.present():          # lab data: the v22 Python bot (bots/ourbot is C++ since the cutover)
    pytest.skip(pyref.MISSING, allow_module_level=True)
BOT = pyref.PYREF
for p in (str(BOT), str(BOT / "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

import actions  # noqa: E402
import communication  # noqa: E402
import config  # noqa: E402
import enemy_length  # noqa: E402
import explorer  # noqa: E402
import helper  # noqa: E402
import hyperparameters  # noqa: E402
import intel  # noqa: E402
import normal_turn  # noqa: E402
import pathfinding  # noqa: E402
import pearls  # noqa: E402
import policy  # noqa: E402
import portalprobe  # noqa: E402
import queen_turn  # noqa: E402
import routes  # noqa: E402
import safety  # noqa: E402
from conftest import FakeCt  # noqa: E402
from helper import Direction, SonarEchoes, Team  # noqa: E402
from mapping import Map  # noqa: E402
from selfbody import SelfBody  # noqa: E402

from tools.cppport import world  # noqa: E402
from tools.cppport.pyval import decode, encode  # noqa: E402

FIX = ROOT / "bots" / "ourbot" / "tests" / "fixtures" / "world"
NOW = 10


@pytest.fixture(autouse=True)
def fresh_singletons(monkeypatch):
    """Every module global the world holds starts at its import value (conftest's fixtures don't run here).

    config.DEBUG is set False for the test (a local debug.flag makes it True at import) and restored after."""
    monkeypatch.setattr(config, "DEBUG", False)

    def reset():
        actions._sent = None
        communication.merge_target.best = None
        enemy_length.enemies.table.clear()
        intel.board.reset()
        intel.claimed.clear()
        pearls.veto.clear()
        pearls.claimed = intel.claimed
        portalprobe.probe.reset()
        explorer.ally_log.clear()
        pathfinding.clear_cache()
        routes.checks = routes.escape_fails = 0
        routes.no_pearl = False
        safety.clear_cache()
        safety.friendly_log.clear()
        normal_turn._first, normal_turn._rest, normal_turn.pocket_left, normal_turn.unit_limit = True, False, 0, 0
        queen_turn._first, queen_turn._rest = True, False
    reset()
    yield
    reset()


def build_turn(monkeypatch):
    """One turn in main.py's order on a 12x14 board: a pearl, an enemy, an ally head, a linked portal
    next to our head, a kelp edge; sonar inbox with QUEEN_POS, PEARL_CLAIM, STATUS and a PORTAL_PROBE."""
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(12, 14, (4, 4), dragon_id=5, team=Team.A)
    ct.set_body([(4, 4), (4, 5), (4, 6), (3, 6)])
    ct.pearls.add((5, 2))
    ct.place([(7, 3), (7, 4), (8, 4)], 7, Team.B)
    ct.place([(2, 2), (2, 3)], 3, Team.A)
    ct.portals[(4, 4, 3)] = 9                 # west edge of our head
    ct.portals[(6, 1, 0)] = 9                 # its partner, in view: linked
    ct.kelp.add((5, 4, 1))
    ct.unit_count = 4
    ct.echoes = SonarEchoes(1, 0, 2, 0, 1)
    m = Map(12, 14, lazy=True)
    body = SelfBody()
    m.build_rows(4, 1)
    m.update(ct, NOW)
    body.update(ct, m)
    enemy_length.enemies.update(ct, m)
    exit_t = m.nbr[m.idx(4, 4) * 4 + 3]
    assert exit_t >= 0, "portal not linked"
    ex, ey = m.xy(exit_t)
    ct.sonar_in = [communication.encode_queen(1, 7, NOW),
                   communication.encode_claim(5, 2),
                   communication.encode_status(2, 2, 6),
                   communication.encode_probe(ex, ey, 5, 1, 0)]
    intel.board.update(ct, m, NOW, policy.NORMAL)
    portalprobe.probe.read(ct, m, NOW, policy.NORMAL)
    communication.merge_target.hear(intel.board.merge_msgs, NOW, ct.get_length())
    actions.moves(ct, [Direction.NORTH, Direction.EAST])
    body.predict(ct, m)
    actions.split(ct, 2)
    pearls.veto[3] = 30
    explorer.ally_log.append(("EXPLORE ally", NOW, "1,2", "->", "3,4"))
    return ct, m, body


def test_world1_fixture(monkeypatch):
    ct, m, body = build_turn(monkeypatch)
    w1 = world.encode_world()
    assert world.encode_world() == w1                       # deterministic
    assert encode(decode(w1)) == w1                         # decode -> encode round trip
    assert w1.startswith('@World{hp={"PEARL_RADIUS":5,')
    # the turn really reached every singleton (not all defaults)
    assert intel.board.queen == (1, 7, NOW) and intel.claimed and portalprobe.probe.wall_dirs
    assert portalprobe.probe.peers and portalprobe.probe.log and enemy_length.enemies.table
    assert communication.merge_target.best is not None and len(m.reserved) == 5 and m._portals
    assert body.predicted is not None and body.last_action[0] == "move"
    assert actions._sent == ("split", 2)
    assert "pearls=@pearls{veto={3:30},claimed=&intel.claimed}" in w1
    ct1 = world.encode_controller(ct)
    assert encode(decode(ct1)) == ct1
    map1 = world.encode_value(m)
    body1 = world.encode_value(body)
    assert map1.startswith("@Map{w=12,h=14,n=168,") and "_built=[" in map1
    assert 0 in m._built and not m.complete                  # some rows unbuilt: lazy fields covered
    assert body1.startswith("@SelfBody{tiles=[")
    FIX.mkdir(parents=True, exist_ok=True)
    (FIX / "world1.txt").write_text(w1 + "\n")
    (FIX / "ct1.txt").write_text(ct1 + "\n")
    (FIX / "map1.txt").write_text(map1 + "\n")
    (FIX / "body1.txt").write_text(body1 + "\n")
    (FIX / "world_default.txt").write_text(world.encode_world(modules={}) + "\n")
    # NORMAL's and QUEEN's values, inline (a _replace copy is not the singleton)
    (FIX / "policy1.txt").write_text(world.encode_value(policy.NORMAL._replace()) + "\n"
                                     + world.encode_value(policy.QUEEN._replace()) + "\n")


def _hp_source_defaults():
    """(name, value) of every assignment in hyperparameters.py, in definition order."""
    tree = ast.parse((BOT / "hyperparameters.py").read_text())
    out = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            assert len(node.targets) == 1
            out.append((node.targets[0].id, ast.literal_eval(node.value)))
    return out


def test_hp_list_is_hyperparameters_py_in_order():
    assert list(world.HP) == _hp_source_defaults()
    for name, v in world.HP:
        assert type(v) in (int, bool), name


def test_unknown_hp_name_raises(monkeypatch):
    monkeypatch.setattr(hyperparameters, "NEW_KNOB", 1, raising=False)
    with pytest.raises(ValueError, match="NEW_KNOB"):
        world.encode_world()


def test_unimported_modules_encode_fresh_defaults():
    d = world.encode_world(modules={})
    # each default equals a freshly constructed object of the real class
    assert "merge_target=" + encode(communication.MergeTarget()) in d
    assert "enemies=" + encode(enemy_length.EnemyLengths()) in d
    assert "board=" + encode(intel.Intel()) in d
    assert "probe=" + encode(portalprobe.Probe()) in d
    assert ",pathfinding=@pathfinding{_cache={},_cache_m=N,_cache_now=N}," in d
    assert ",routes=@routes{checks=0,escape_fails=0,no_pearl=F}," in d
    assert (",safety=@safety{_safety_cache={},_safety_m=N,_safety_now=N,_enemy_cache={},_enemy_m=N,_enemy_now=N,"
            "_friendly_cache={},_friendly_heads=[],_friendly_m=N,_friendly_now=N,friendly_log=[]},") in d
    assert d.endswith(",normal_turn=@normal_turn{_first=T,_rest=F,pocket_left=0,unit_limit=0},"
                      "queen_turn=@queen_turn{_first=T,_rest=F}}")
    assert d == world.encode_world()                     # fixture reset = import values
    assert "config=@config{DEBUG=F}" in d


def test_hp_values_are_read_live(monkeypatch):
    monkeypatch.setattr(hyperparameters, "PEARL_RADIUS", 6)
    assert world.encode_world().startswith('@World{hp={"PEARL_RADIUS":6,')


def test_pearls_claimed_alias_and_rebinding(monkeypatch):
    assert "claimed=&intel.claimed" in world.encode_world()
    monkeypatch.setattr(pearls, "claimed", {4: 11})
    assert "pearls=@pearls{veto={},claimed={4:11}}" in world.encode_world()


def test_policy_identity():
    assert world.encode_value(policy.QUEEN) == "&QUEEN"
    assert world.encode_value(policy.NORMAL) == "&NORMAL"
    copy = policy.QUEEN._replace(room_tiles=80)
    text = world.encode_value(copy)
    assert text.startswith('@Policy{name="QUEEN",may_split=T,may_trade=F,room_tiles=80,')
    assert text.count("=") == 16
    assert world.encode_value(policy.NORMAL._replace()) .startswith('@Policy{name="NORMAL"')


def test_extra_singleton_attribute_raises(monkeypatch):
    monkeypatch.setattr(intel.board, "extra", 1, raising=False)
    with pytest.raises(ValueError, match="Intel"):
        world.encode_world()


def _real_controller(fake):
    """A helper.Controller fed the protocol lines of fake's board (what the engine would send)."""
    w, h = fake.w, fake.h
    hx, hy = fake.head_xy
    xys = [((hx + dx) % w, (hy + dy) % h) for dy in range(-3, 4) for dx in range(-3, 4)]
    tile_lines = [f"{x} {y} {1 if (x, y) in fake.pearls else 0} {fake.pearl_time}\n" for x, y in xys]
    body_lines = []
    for x, y in xys:
        if (x, y) in fake.parts:
            did, team, facing, is_head = fake.parts[(x, y)]
            body_lines.append(f"{team.value} {did} {x} {y} {facing.value} {1 if is_head else 0}\n")

    def text(e):
        if e.get_edge_type() == helper.EdgeType.EMPTY:
            return "."
        if e.get_edge_type() == helper.EdgeType.KELP:
            return "w"
        return str(e.get_portal_id())
    hor = [" ".join(text(fake._edge((hx - 3 + c) % w, (hy - 3 + r) % h, 0)) if r < 7
                    else text(fake._edge((hx - 3 + c) % w, (hy + 3) % h, 2)) for c in range(7)) + "\n"
           for r in range(8)]
    ver = [" ".join(text(fake._edge((hx - 3 + c) % w, (hy - 3 + r) % h, 3)) if c < 7
                    else text(fake._edge((hx + 3) % w, (hy - 3 + r) % h, 1)) for c in range(8)) + "\n"
           for r in range(7)]
    game = helper.Game(w, h, fake.unit_limit)
    real = helper.Controller(fake.dragon_id, fake.team, fake.heading, None, fake.unit_limit, fake.sonar_in)
    real.length, real.unit_count, real.sonar_echoes = fake.length, fake.unit_count, fake.echoes
    real.head.position = helper.Position(hx, hy)
    real.vision = helper.Vision(tile_lines, body_lines, hor + ver, real.head, game)
    return real


def test_fakect_and_real_controller_encode_the_same(monkeypatch):
    ct, _, _ = build_turn(monkeypatch)
    assert world.encode_controller(_real_controller(ct)) == world.encode_controller(ct)


def test_controller_form():
    ct = FakeCt(10, 10, (0, 0), dragon_id=2, team=Team.B, heading=Direction.WEST)
    ct.set_body([(0, 0), (1, 0)])
    ct.portals[(0, 0, 0)] = 4
    ct.sonar_in = [2**64 - 1]
    text = world.encode_controller(ct)
    assert text.startswith('@Controller{id=2,team=@Team{value="B"},length=2,unit_count=1,position=(0,0),'
                           'dir=@Direction{value="W"},tiles=[(7,7,F,5,N,((@EdgeType{value=0},-1),')
    assert ',sonar=[18446744073709551615],echoes=(0,0,0,0,0),unit_limit=10}' in text
    # the head tile (index 24) holds our own part and the portal on its north edge
    tiles = decode(text).fields["tiles"]
    assert tiles[24][:5] == (0, 0, False, 5, (2, decode('@Team{value="B"}'), decode('@Direction{value="W"}'), True))
    assert tiles[24][5][0] == (decode("@EdgeType{value=2}"), 4)


def test_hp_name_missing_from_module_raises(monkeypatch):
    monkeypatch.delattr(hyperparameters, "PEARL_RADIUS")
    with pytest.raises(ValueError, match="PEARL_RADIUS"):
        world.encode_world()


def test_policy_import_values_are_the_singletons():
    assert policy.NORMAL._values() == world.POLICY_AT_IMPORT["NORMAL"]
    assert policy.QUEEN._values() == world.POLICY_AT_IMPORT["QUEEN"]


def test_mutated_policy_singleton_raises(monkeypatch):
    monkeypatch.setattr(policy.QUEEN, "room_tiles", 80)
    with pytest.raises(ValueError, match="QUEEN"):
        world.encode_value(policy.QUEEN)
    monkeypatch.setattr(policy.NORMAL, "may_trade", 1)          # == True, but not the bool C++ holds
    with pytest.raises(ValueError, match="NORMAL"):
        world.encode_value(policy.NORMAL)


def test_module_from_outside_the_bot_raises():
    fake = types.ModuleType("actions")
    fake.__file__ = "/elsewhere/actions.py"
    fake._sent = None
    with pytest.raises(ValueError, match="actions"):
        world.encode_world(modules={"actions": fake})
    nofile = types.ModuleType("intel")
    with pytest.raises(ValueError, match="intel"):
        world.encode_world(modules={"intel": nofile})


def build_world2(monkeypatch):
    """world1's turn, then the planning caches filled as one turn's planners would."""
    ct, m, body = build_turn(monkeypatch)
    head = m.idx(4, 4)
    pathfinding.bfs(m, head, NOW)                                   # complete: queue empty
    pathfinding.bfs(m, head, NOW, max_dist=2, max_age=1)            # stopped at depth 2: queue left
    step = m.idx(4, 3)                                              # north of our head
    safety.safe_check(m, body.tiles, [step], NOW, pol=policy.NORMAL)                 # (body, room, portals)
    safety.escape_check(m, safety.final_body(body.tiles, [step], eat=False), NOW, pol=policy.NORMAL)  # "escape"
    safety.trap_class(m, body.tiles, NOW, pol=policy.QUEEN)                          # (body, room, portals)
    safety.enemy_check(m, step, NOW, body.tiles, pol=policy.NORMAL)
    safety.enemy_check(m, step, NOW, body.tiles, pol=policy.NORMAL, ignore_heads=[m.idx(7, 3)])
    safety.friendly_check(m, step, NOW, body.tiles, pol=policy.NORMAL)
    safety.friendly_log.append(("FRIENDLY", NOW, step, "2,2"))     # as a flagged move would add it
    route = routes.plan(m, head, NOW, body.tiles, True, True, pol=policy.NORMAL)
    normal_turn._first, normal_turn.pocket_left, normal_turn.unit_limit = False, 3, 10   # a played turn, main.py
    queen_turn._first = False
    return ct, m, body, route


def test_world2_fixture(monkeypatch):
    ct, m, body, route = build_world2(monkeypatch)
    # the calls really reached every planning global
    assert len(pathfinding._cache) >= 2 and pathfinding._cache_m is m and pathfinding._cache_now == NOW
    assert any(s.queue for s in pathfinding._cache.values()) and any(not s.queue for s in pathfinding._cache.values())
    assert route is not None and routes.checks > 0 and routes.no_pearl is False
    tags = ["escape" if k[0] == "escape" else "room" for k in safety._safety_cache]
    assert tags[:3] == ["room", "escape", "room"]                   # both key shapes, interleaved
    assert safety._safety_m is m and safety._enemy_m is m and safety._friendly_m is m
    assert any(k[3] for k in safety._enemy_cache) and any(not k[3] for k in safety._enemy_cache)
    assert safety._friendly_cache and safety._friendly_heads and safety.friendly_log
    w2 = world.encode_world(args=[m])
    assert world.encode_world(args=[m]) == w2 and encode(decode(w2)) == w2
    # every Map reference in the world is m, the call's argument 0
    for ref in ("_cache_m=&arg0,", "_safety_m=&arg0,", "_enemy_m=&arg0,", "_friendly_m=&arg0,", "@Search{m=&arg0,"):
        assert ref in w2, ref
    assert world.encode_world() == w2.replace("&arg0", "N")         # no args: no Map is an argument
    assert world.encode_world(args=[ct, m]) == w2.replace("&arg0", "&arg1")   # the position counts
    assert world.encode_world(args=[Map(12, 14, lazy=True)]) == w2.replace("&arg0", "N")   # identity, not value
    assert ",pathfinding=@pathfinding{_cache={(" in w2 and ",_cache_now=10}" in w2
    assert ",routes=@routes{checks=" in w2 and "no_pearl=F}," in w2
    assert ",safety=@safety{_safety_cache={(([" not in w2 and ",safety=@safety{_safety_cache={((" in w2
    assert ',("escape",(' in w2 and ",_safety_m=&arg0,_safety_now=10," in w2
    assert ',_enemy_cache={((' not in w2 and ',_enemy_cache={(' in w2 and ',"NORMAL",()):' in w2
    assert ",_friendly_cache={(" in w2 and ",_friendly_heads=[(" in w2 and ',friendly_log=[("FRIENDLY",10,' in w2
    assert w2.endswith(",normal_turn=@normal_turn{_first=F,_rest=F,pocket_left=3,unit_limit=10},"
                       "queen_turn=@queen_turn{_first=F,_rest=F}}")
    assert "@Search{m=&arg0,start=" in w2 and ",queue=[]," in w2 and ",queue=[" in w2.replace(",queue=[],", "")
    route1 = world.encode_value(route)
    assert route1.startswith("@Route{first_dir=") and ",score=f" in route1 and ",targets=(" in route1
    vb = pathfinding.VirtualBody([-1, 30, 31, 30, 42])              # unknown tail tile, a repeated tile
    vb1 = world.encode_value(vb)
    assert vb1 == "@VirtualBody{tiles=[-1,30,31,30,42],length=5,seg={30:1,31:2,42:0},known_prefix=4}"
    search1 = world.encode_value(pathfinding.Search(m, m.idx(4, 3), NOW, 0, vb, True).run(max_dist=1))
    assert search1.startswith("@Search{m=N,start=") and ",body=" + vb1 + "," in search1
    floats = [k / st for k in range(1, 7) for st in range(1, 41)] + [(k - 2) / (st + 1) for k in range(0, 7)
                                                                     for st in range(1, 41)]
    floats += [0.0, -0.0, 1e16, 1e17, 2e16 + 8, 1e-5, 1e-4, 0.0001234, 123456.789, 1.5e300, 5e-324,
               float("inf"), -float("inf"), float("nan"), 0.1 + 0.2, 1 / 3, 2 / 3, 100.0]
    FIX.mkdir(parents=True, exist_ok=True)
    (FIX / "world2.txt").write_text(w2 + "\n")
    (FIX / "map2.txt").write_text(world.encode_value(m) + "\n")
    (FIX / "route1.txt").write_text(route1 + "\n")
    (FIX / "vb1.txt").write_text(vb1 + "\n")
    (FIX / "search1.txt").write_text(search1 + "\n")
    (FIX / "floats.txt").write_text(encode(floats) + "\n")


def test_planning_field_lists_are_the_slots():
    assert world.FIELDS["VirtualBody"] == pathfinding.VirtualBody.__slots__
    assert world.FIELDS["Search"] == pathfinding.Search.__slots__
    assert world.FIELDS["Route"] == routes.Route.__slots__


def test_deque_is_written_as_a_list():
    assert world.encode_value(deque([3, 1, 2])) == "[3,1,2]"
    assert world.encode_value(deque()) == "[]"


def test_a_map_inside_a_value_is_a_reference():
    m = Map(12, 14)
    s = pathfinding.Search(m, 0, NOW)
    assert world.encode_value(s).startswith("@Search{m=N,start=0,now=10,")
    assert world.encode_value(s, args=[m]).startswith("@Search{m=&arg0,start=0,")
    assert world.encode_value(s, args=[None, 5, m, m]).startswith("@Search{m=&arg2,start=0,")   # the first match
    assert world.encode_value(s, args=[Map(12, 14)]).startswith("@Search{m=N,")
    assert world.encode_value(m, args=[m]).startswith("@Map{w=12,")       # the value itself stays inline
    assert world.encode_value(m).startswith("@Map{w=12,")              # the value itself stays inline


def test_encode_controller_without_helper_raises_clearly(monkeypatch):
    ct = FakeCt(10, 10, (0, 0))
    monkeypatch.delitem(sys.modules, "helper")
    with pytest.raises(ValueError, match="helper not imported"):
        world.encode_controller(ct)


def test_module_root_check_is_cached(monkeypatch):
    """Tracing encodes the world twice per call: each module file is resolved against BOT_ROOTS once."""
    world.encode_world()

    class NoPath:
        def __init__(self, *a):
            raise AssertionError("Path resolved again")
    monkeypatch.setattr(world, "Path", NoPath)
    world.encode_world()
    fake = types.ModuleType("actions")
    fake.__file__ = "/elsewhere/actions.py"
    monkeypatch.setattr(world, "Path", Path)
    with pytest.raises(ValueError, match="actions"):          # a new file is still checked
        world.encode_world(modules={"actions": fake})
    monkeypatch.setattr(world, "BOT_ROOTS", ())              # and new roots re-check
    with pytest.raises(ValueError, match="not under"):
        world.encode_world()


def test_range_is_written_as_a_list():
    assert world.encode_value(range(3)) == "[0,1,2]"
    assert world.encode_value((range(0),)) == "([],)"
