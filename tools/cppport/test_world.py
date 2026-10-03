"""World codec tests (Task 7a; spec §7.1, task-7-addendum.md).

Builds one turn's world with the real bot modules on the tests' FakeCt, writes the
fixtures the C++ test (bots/ourbot/cpptests/test_world.cpp) loads, and checks the
encoder: determinism, decode -> encode round trip, defaults for unimported modules,
the pearls.claimed alias, Policy identity and strict field lists.
"""
import ast
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BOT = ROOT / "bots" / "ourbot"
for p in (str(BOT), str(BOT / "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

import actions  # noqa: E402
import communication  # noqa: E402
import config  # noqa: E402
import enemy_length  # noqa: E402
import explorer  # noqa: E402
import hyperparameters  # noqa: E402
import intel  # noqa: E402
import pearls  # noqa: E402
import policy  # noqa: E402
import portalprobe  # noqa: E402
from conftest import FakeCt  # noqa: E402
from helper import Direction, SonarEchoes, Team  # noqa: E402
from mapping import Map  # noqa: E402
from selfbody import SelfBody  # noqa: E402

from tools.cppport import world  # noqa: E402
from tools.cppport.pyval import decode, encode  # noqa: E402

FIX = ROOT / "lab" / "cppport" / "fixtures"
NOW = 10


@pytest.fixture(autouse=True)
def fresh_singletons():
    """Every module global the world holds starts at its import value (conftest's fixtures don't run here)."""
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
    map1 = world.encode_value(m)
    body1 = world.encode_value(body)
    assert map1.startswith("@Map{w=12,h=14,n=168,") and "_built=[" in map1
    assert 0 in m._built and not m.complete                  # some rows unbuilt: lazy fields covered
    assert body1.startswith("@SelfBody{tiles=[")
    FIX.mkdir(parents=True, exist_ok=True)
    (FIX / "world1.txt").write_text(w1 + "\n")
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

