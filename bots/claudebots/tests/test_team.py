"""claudebot6's teammate rules: movement.closes_teammate (never shut a teammate into a
pocket it cannot fit when another survivable step exists), the `contested` tiles next to
lower-id teammates' heads that the survival flood does not count on, and their wiring in
Brain.decide. Skipped for older bots."""
import pytest

from cb import movement

if not hasattr(movement, "closes_teammate"):
    pytest.skip("this bot has no teammate look-ahead", allow_module_level=True)

from cb import geometry as g
from cb import strategy as strategy_mod
from cb.budget import Budget
from cb.config import Config
from cb.dragons import OwnBody, reconstruct
from cb.movement import (SAFE, Occupancy, build_occupancy, classify_step, closes_teammate,
                         reachable_area)
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import EDGE_KELP, WorldMap

W = H = 12


def I(x, y):
    return g.idx_of(x, y, W)


def occ(vacate=None, own=None, team=None, team_len=None, heads=None):
    """A hand-built Occupancy: `team` are teammate head tiles (also heads and segments)."""
    vacate = dict(vacate or {})
    team = set(team or ())
    for h in team:
        vacate.setdefault(h, 1 << 20)
    head_tiles = set(heads or ()) | team
    return Occupancy(vacate, head_tiles, set(), own or {}, 0, None, None, False, team, None,
                     team_len or {h: 2 for h in team})


def boxed_world():
    """Teammate head T at (5,3) with kelp on its west and east sides; its neck is (5,2),
    so its only exit is (5,4), south."""
    world = WorldMap(W, H)
    world.set_edge(I(5, 3), g.W, EDGE_KELP)
    world.set_edge(I(5, 3), g.E, EDGE_KELP)
    return world


T_HEAD, T_NECK = I(5, 3), I(5, 2)


# ------------------------------------------------------------------ closes_teammate

def test_taking_the_only_exit_closes():
    world = boxed_world()
    o = occ({T_NECK: 1}, team=[T_HEAD])
    assert closes_teammate(world, o, I(5, 4))


def test_other_steps_do_not_close():
    world = boxed_world()
    o = occ({T_NECK: 1}, team=[T_HEAD])
    assert not closes_teammate(world, o, I(4, 5))    # not near the teammate
    assert not closes_teammate(world, o, I(6, 4))    # next to its exit: the exit still leads on


def test_no_teammate_or_no_destination_is_false():
    world = boxed_world()
    assert not closes_teammate(world, occ({T_NECK: 1}), I(5, 4))
    assert not closes_teammate(world, occ({T_NECK: 1}, team=[T_HEAD]), -1)


def test_teammate_with_a_second_open_exit_is_not_closed():
    world = WorldMap(W, H)
    world.set_edge(T_HEAD, g.W, EDGE_KELP)            # east stays open
    o = occ({T_NECK: 1}, team=[T_HEAD])
    assert not closes_teammate(world, o, I(5, 4))


def test_closing_the_pocket_behind_the_exit_counts():
    """(arena, claudebot5 vs swarm, round 45: the step did not touch the teammate, but its
    only exit became a one-tile dead end.) T's exit (5,4) leads to (5,5) only: (4,4) and
    (6,4) are other bodies. Stepping onto (5,5) leaves T a pocket of one tile."""
    world = boxed_world()
    body = {T_NECK: 1, I(4, 4): 9, I(6, 4): 9}
    o = occ(body, team=[T_HEAD])
    assert closes_teammate(world, o, I(5, 5))


def test_already_shut_in_is_not_our_doing():
    """T's exit (5,4) is a dead end whatever we do ((5,5) is a body too): taking it is
    not what shuts T in, so it is not flagged."""
    world = boxed_world()
    o = occ({T_NECK: 1, I(4, 4): 9, I(6, 4): 9, I(5, 5): 9}, team=[T_HEAD])
    assert not closes_teammate(world, o, I(5, 4))


def test_our_tail_frees_unless_we_eat():
    """T's only exit (5,4) holds our tail (vacate 1): we move first, so it is free for T's
    first step, unless the pearl on our destination keeps our tail there for a turn.
    Our body: tail (5,4), (5,5), head (6,5); dest (6,4) is next to T's exit."""
    world = boxed_world()
    own = {I(5, 4): 1, I(5, 5): 2, I(6, 5): 3}
    body = dict(own)
    body.update({T_NECK: 1, I(4, 4): 9})
    o = occ(body, own=own, team=[T_HEAD])
    assert not closes_teammate(world, o, I(6, 4))
    assert closes_teammate(world, o, I(6, 4), eats=True)
    # someone else's tail next to T's head blocks T's first step (it may move after T)
    o2 = occ({T_NECK: 1, I(5, 4): 1, I(4, 4): 9}, team=[T_HEAD])
    assert not closes_teammate(world, o2, I(6, 4))       # shut in already: not our doing


def test_a_longer_teammate_needs_more_room():
    """With dest (4,4) taken, T's pocket is (5,4), (6,4), (6,3): three tiles. Enough for a
    teammate seen at length 2 (needs 3), not for one seen at length 5 (needs 6); `cap`
    bounds the need."""
    world = boxed_world()
    walls = {T_NECK: 1, I(5, 5): 9, I(6, 5): 9, I(7, 4): 9, I(7, 3): 9, I(6, 2): 9}
    dest = I(4, 4)
    assert not closes_teammate(world, occ(walls, team=[T_HEAD], team_len={T_HEAD: 2}), dest)
    long_ = occ(walls, team=[T_HEAD], team_len={T_HEAD: 5})
    assert closes_teammate(world, long_, dest)
    assert not closes_teammate(world, long_, dest, cap=3)


def test_a_teammate_three_steps_away_is_not_checked():
    """Only heads within two steps of dest are considered (the cost stays bounded)."""
    world = boxed_world()
    o = occ({T_NECK: 1, I(4, 4): 9, I(6, 4): 9, I(4, 5): 9, I(6, 5): 9}, team=[T_HEAD])
    assert closes_teammate(world, o, I(5, 5))            # two steps: (5,5) -> (5,4) -> T
    o2 = occ({T_NECK: 1, I(4, 4): 9, I(6, 4): 9, I(4, 5): 9, I(6, 5): 9, I(4, 6): 9, I(6, 6): 9},
             team=[T_HEAD])
    assert not closes_teammate(world, o2, I(5, 6))       # three steps away


# ------------------------------------------------------------------ contested tiles

def snap_of(parts, my_id, head):
    length = sum(1 for p in parts if p.dragon_id == my_id)
    return Snapshot(1, my_id, "A", length, 3, 64, g.W, head, parts,
                    g.window_indices(head, 3, W, H), [], W, H)


def line(x0, y0, n, did, mine, facing):
    """Head at (x0, y0) with facing `facing`, the body trailing straight the other way
    (every body segment faces the head, so it faces `facing` too)."""
    dx, dy = -g.DX[facing], -g.DY[facing]
    return [Part(I((x0 + dx * i) % W, (y0 + dy * i) % H), did, mine, i == 0, facing) for i in range(n)]


def occupancy(world, snap):
    dragons, vac = reconstruct(snap)
    body = OwnBody(W, H)
    body.update(snap, dragons, [], 0)
    return build_occupancy(world, snap, dragons, vac, body.vacate_table(), 0)


def test_lower_id_teammate_neighbours_are_contested_not_risky():
    world = WorldMap(W, H)
    me = line(5, 5, 3, 5, True, g.W)                 # head (5,5), body east
    lower = line(3, 2, 2, 2, True, g.S)              # teammate id 2, head (3,2)
    higher = line(8, 8, 2, 9, True, g.S)             # teammate id 9, head (8,8)
    enemy = line(2, 8, 2, 4, False, g.S)             # enemy id 4, head (2,8)
    o = occupancy(world, snap_of(me + lower + higher + enemy, 5, I(5, 5)))
    assert I(3, 3) in o.contested and I(3, 3) not in o.risky_tiles
    assert I(8, 9) in o.risky_tiles and I(8, 9) not in o.contested
    assert I(2, 9) in o.risky_tiles and I(2, 9) not in o.contested
    assert o.team_len == {I(3, 2): 2, I(8, 8): 2}
    assert I(5, 5) not in o.contested                # our own head never is


def test_contested_is_safe_to_step_on_but_not_counted_by_the_flood():
    world = WorldMap(W, H)
    me = line(5, 5, 3, 5, True, g.W)
    lower = line(5, 3, 2, 2, True, g.S)              # head (5,3), body (5,2): (5,4) is next to it
    o = occupancy(world, snap_of(me + lower, 5, I(5, 5)))
    assert I(5, 4) in o.contested
    assert classify_step(world, o, I(5, 5), g.N, 1)[0] == SAFE
    # from (4,5), the contested tiles around (5,3) are not room
    with_c, _ = reachable_area(world, o, I(4, 5), 1, 10_000, 10_000)
    o.contested = set()
    without, _ = reachable_area(world, o, I(4, 5), 1, 10_000, 10_000)
    assert with_c == without - 3                    # (4,3), (6,3), (5,4); the fourth, (5,2), is its body


# ------------------------------------------------------------------ Brain wiring

def test_brain_leaves_a_teammate_its_last_exit(monkeypatch):
    """Our head (5,5) heads west, a pearl on (5,4) north. Teammate 2 (a lower id, so (5,4)
    is SAFE for us) has its head on (5,3) between kelp, neck north: (5,4) is its only exit.
    Without the look-ahead we take the pearl; with it we leave the tile to the teammate."""
    world = boxed_world()
    world.last_seen = [0] * (W * H)                  # every tile seen, nothing unknown
    world.pearl[I(5, 4)] = 1
    me = line(5, 5, 3, 5, True, g.W)
    mate = [Part(I(5, 3), 2, True, True, g.S), Part(I(5, 2), 2, True, False, g.S),
            Part(I(5, 1), 2, True, False, g.S)]
    snap = snap_of(me + mate, 5, I(5, 5))
    cfg = Config(split_voluntary=False)
    dec = Brain(cfg, world).decide(snap, Budget(10**15, 10**15))
    assert dec.action.dirs[0] != g.N
    monkeypatch.setattr(strategy_mod, "closes_teammate", lambda *a, **k: False)
    dec = Brain(cfg, world).decide(snap, Budget(10**15, 10**15))
    assert dec.action.dirs[0] == g.N


# ------------------------------------------------------------------ recorded deaths
# claudebot6's diagnosis runs (claudebot6/VERSION.md, "Diagnosis"). Each test replays one
# dragon's recorded input (tests/fixtures, tests/fakes.replay_fixture) up to the round
# where a teammate was shut in; the games were played by claudebot5's code.

def _replayed(name):
    from tests.conftest import ROOT
    from tests.fakes import replay_fixture
    brain, world, snap, decision = replay_fixture(ROOT / "bots" / "claudebots" / "tests" / "fixtures" / name)
    dragons, vac = reconstruct(snap)
    o = build_occupancy(world, snap, dragons, vac, brain.body.vacate_table(),
                        brain.cfg.occupancy_stale_turns, brain.cfg.flood_seen_only)
    return brain, world, snap, decision, o


def test_arena_swarm_r45_forced_step_is_recognised_as_closing():
    """arena.map, claudebot5 (A) vs swarm, dragon 28, round 45. Stepping S onto (5,10)
    left teammate 54 (head (3,10), length 2, kelp to its south) a one-tile pocket, (4,10);
    54 died there next round. S was 28's only open step, so it still takes it (the
    look-ahead never trades our own life), but the step is flagged."""
    brain, world, snap, decision, o = _replayed("arena_swarm_A_r45_d28.json.gz")
    assert snap.round == 45 and snap.head == I11(5, 9)
    assert I11(3, 10) in o.team_heads
    dest = world.nbr[snap.head * 4 + g.S]
    assert dest == I11(5, 10)
    assert closes_teammate(world, o, dest, False)
    assert decision.action.dirs == [g.S]


def test_arena_swarm_r104_leaves_the_teammate_room():
    """arena.map, claudebot5 (A) vs swarm, dragon 133, round 104. claudebot5 stepped E
    ("targets-trap") and shut teammate 136 in; 136 died all-blocked the same round.
    claudebot6 counts the tiles next to lower-id teammates as contested and no longer
    takes E."""
    brain, world, snap, decision, o = _replayed("arena_swarm_A_r104_d133.json.gz")
    assert snap.round == 104
    assert decision.action.dirs[0] != g.E


def I11(x, y):
    return g.idx_of(x, y, 11)
