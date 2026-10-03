"""lab/grow's growth rules: the hungry dragon's long-range exploration (cb/explore.py:
pick_goal, GoalField, goal_step_target, and Brain's hunger wiring) and the survival
flood's pearl_room weight (movement.flood). Skipped for bots without cb/explore.py."""
import pytest

try:
    from cb import explore
except ImportError:
    pytest.skip("this bot has no long-range exploration (cb/explore.py)", allow_module_level=True)

from cb import geometry as g
from cb.budget import Budget
from cb.config import Config
from cb.movement import Occupancy, flood, pearl_weighted_room, trap_rank
from cb.pathing import bfs
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import EDGE_KELP, SPAWN_NEVER, WorldMap

W = H = 24


def I(x, y, w=W):
    return g.idx_of(x, y, w)


def empty_occ(now=0, pearl_room=0.0):
    return Occupancy({}, set(), set(), {}, now, None, None, False, None, None, None, pearl_room)


def wall_x(world, x, y0, y1):
    """Kelp on the west side of column x, rows y0..y1 inclusive."""
    for y in range(y0, y1 + 1):
        world.set_edge(I(x, y, world.w), g.W, EDGE_KELP)


def wall_y(world, y, x0, x1):
    """Kelp on the north side of row y, columns x0..x1 inclusive."""
    for x in range(x0, x1 + 1):
        world.set_edge(I(x, y, world.w), g.N, EDGE_KELP)


# ------------------------------------------------------------------ flood's pearl_room

def boxed_pearls():
    """A 3x3 room (x 1..3, y 1..3) sealed by kelp, every tile but the centre holding a pearl."""
    world = WorldMap(W, H)
    wall_x(world, 1, 1, 3)
    wall_x(world, 4, 1, 3)
    wall_y(world, 1, 1, 3)
    wall_y(world, 4, 1, 3)
    for y in range(1, 4):
        for x in range(1, 4):
            world.last_seen[I(x, y)] = 0
            if (x, y) != (2, 2):
                world.pearl[I(x, y)] = 1
    return world


def test_pearl_tiles_are_no_room_by_default():
    count, room, _ = flood(boxed_pearls(), empty_occ(), I(2, 2), 0, 100, 100)
    assert count == 9 and room == 1


def test_pearl_room_one_counts_pearls_like_free_tiles():
    occ = empty_occ(pearl_room=1.0)
    count, room, _ = flood(boxed_pearls(), occ, I(2, 2), 0, 100, 100)
    assert count == 9 and room == 1                     # the reported room stays pearl-free
    assert pearl_weighted_room(occ, count, room) == 9


def test_pearl_room_half_counts_half():
    occ = empty_occ(pearl_room=0.5)
    count, room, _ = flood(boxed_pearls(), occ, I(2, 2), 0, 100, 100)
    assert pearl_weighted_room(occ, count, room) == pytest.approx(1 + 8 * 0.5)


def test_pearl_room_zero_is_the_old_rule():
    occ = empty_occ()
    assert pearl_weighted_room(occ, 9, 1) == 1


def test_pearl_room_stops_the_fill_early():
    # the weighted room reaches need = 4 after 4 tiles, the pearl-free room never does
    world = boxed_pearls()
    assert flood(world, empty_occ(pearl_room=1.0), I(2, 2), 0, 4, 100)[0] == 4
    assert flood(world, empty_occ(), I(2, 2), 0, 4, 100)[0] == 9


def test_trap_rank_uses_the_weighted_room():
    # length 1 + margin 8 = 9 needed: the sealed 3x3 room is safe only with pearl_room 1
    world = boxed_pearls()
    assert trap_rank(world, empty_occ(pearl_room=1.0), I(2, 2), 1, 8, 100, None)[0]
    assert not trap_rank(world, empty_occ(), I(2, 2), 1, 8, 100, None)[0]


# ------------------------------------------------------------------ pick_goal

def test_fresh_memory_picks_a_far_cell():
    world = WorldMap(W, H)
    cfg = Config(goal_jitter=0.0)
    goal = explore.pick_goal(world, I(2, 2), 10, 0, cfg)
    assert goal >= 0
    assert g.manhattan(goal, I(2, 2), W, H) >= cfg.goal_min_dist


def test_nothing_unseen_and_no_pearls_gives_no_goal():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    world.spawns = [SPAWN_NEVER] * (W * H)
    assert explore.pick_goal(world, I(2, 2), 10, 0, Config()) == -1


def test_goal_cell_zero_disables_goals():
    assert explore.pick_goal(WorldMap(W, H), I(2, 2), 10, 0, Config(goal_cell=0)) == -1


def test_the_unseen_cell_wins_over_seen_ones():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    for y in range(16, 24):
        for x in range(16, 24):
            world.last_seen[I(x, y)] = -1
    goal = explore.pick_goal(world, I(2, 2), 10, 0, Config(goal_jitter=0.0))
    assert 16 <= goal % W < 24 and 16 <= goal // W < 24


def test_remembered_pearls_attract():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    for x in range(0, 24, 2):
        world.pearl[I(x, 12)] = 1           # one row of pearls, sampled by goal_sample 2
    goal = explore.pick_goal(world, I(0, 0), 10, 0, Config(goal_jitter=0.0))
    assert 8 <= goal // W < 16


def test_excluded_goals_are_not_picked_again():
    world = WorldMap(W, H)
    cfg = Config(goal_jitter=0.0)
    first = explore.pick_goal(world, I(2, 2), 10, 0, cfg)
    second = explore.pick_goal(world, I(2, 2), 10, 0, cfg, {first})
    assert second >= 0 and second != first


def test_jitter_spreads_teammates():
    world = WorldMap(64, 64)
    goals = {explore.pick_goal(world, I(32, 32, 64), 10, i, Config()) for i in range(12)}
    assert len(goals) >= 3


# ------------------------------------------------------------------ GoalField / goal_step_target

def maze():
    """A wall at x = 8 (kelp on its west side) for y 0..19 on a 24x24 map, open below
    y 20; the east/west wrap is closed by a second wall at x = 0."""
    world = WorldMap(W, H)
    wall_x(world, 8, 0, 19)
    wall_x(world, 0, 0, 23)
    return world


def test_field_distances_go_round_the_wall():
    world = maze()
    field = explore.GoalField(world.n, I(12, 5), 0)
    field.grow(world.nbr, None, 0)
    assert field.done
    # from (5,5) straight east is 7 steps, but the wall forces a detour through the gap at
    # y 20..23: north over the wrap (6 steps to y 23), 7 east, 6 back
    assert field.dist[I(5, 5)] == 6 + 7 + 6
    assert field.dist[I(12, 5)] == 0


class _Tick:
    """A budget whose clock advances 1 per call, so grow stops after a few checks."""
    def __init__(self):
        self.t = 0

    def elapsed_ns(self):
        self.t += 1
        return self.t


def test_field_grows_over_several_turns():
    world = maze()
    field = explore.GoalField(world.n, I(12, 5), 0)
    field.grow(world.nbr, _Tick(), 3)
    assert not field.done and 0 < field.qi < world.n
    for _ in range(200):
        if field.done:
            break
        field.grow(world.nbr, _Tick(), 3)
    assert field.done
    full = explore.GoalField(world.n, I(12, 5), 0)
    full.grow(world.nbr, None, 0)
    assert field.dist == full.dist


def test_step_target_follows_the_field_not_manhattan():
    world = maze()
    occ = empty_occ()
    res = bfs(world, occ, I(5, 5), 60)
    goal = I(12, 5)
    manhattan_pick = explore.goal_step_target(world, res, goal)
    assert manhattan_pick % W == 7                     # against the wall: a dead end
    field = explore.GoalField(world.n, goal, 0)
    field.grow(world.nbr, None, 0)
    pick = explore.goal_step_target(world, res, goal, field)
    assert pick >= 0 and field.dist[pick] < field.dist[I(5, 5)]
    assert pick // W < 5 or pick // W >= 20            # it heads north (over the wrap), round the wall


def test_step_target_unreachable_goal():
    world = maze()
    wall_x(world, 8, 20, 23)                          # close the gap: the west strip is sealed
    res = bfs(world, empty_occ(), I(5, 5), 60)
    field = explore.GoalField(world.n, I(12, 5), 0)
    field.grow(world.nbr, None, 0)
    assert explore.goal_step_target(world, res, I(12, 5), field) == -1


def test_step_target_nothing_nearer():
    world = WorldMap(W, H)
    res = bfs(world, empty_occ(), I(5, 5), 0)          # reached nothing
    assert explore.goal_step_target(world, res, I(15, 15)) == -1


# ------------------------------------------------------------------ Brain wiring

def snap_at(rnd, head, length=3, my_id=0):
    parts = [Part(I(head % W + i, head // W), my_id, True, i == 0, g.W) for i in range(length)]
    return Snapshot(rnd, my_id, "A", length, 1, 64, g.W, head, parts,
                    g.window_indices(head, 3, W, H), [], W, H)


def _play(cfg, rounds):
    """A dragon standing still in a fully seen, pearl-free east half; the west half is unseen.
    Each round we feed the same body (the dragon never moves in this fake), so it never eats."""
    world = WorldMap(W, H)
    for y in range(H):
        for x in range(12, 24):
            world.last_seen[I(x, y)] = 0
            world.spawns[I(x, y)] = SPAWN_NEVER
    brain = Brain(cfg, world)
    reasons = []
    for r in range(rounds):
        brain.last_moves = []
        dec = brain.decide(snap_at(r, I(18, 12)), Budget(10**15, 10**15))
        reasons.append(dec.reason)
    return reasons, brain


def test_a_hungry_dragon_heads_for_a_goal():
    cfg = Config(split_voluntary=False, hunger_rounds=5)
    reasons, brain = _play(cfg, 8)
    assert "goal" not in reasons[:5]
    assert reasons[5] == "goal" and brain.goal >= 0


def test_hunger_off_never_uses_goals():
    reasons, _ = _play(Config(split_voluntary=False, hunger_rounds=0), 8)
    assert "goal" not in reasons


def test_eating_resets_hunger():
    cfg = Config(split_voluntary=False, hunger_rounds=5)
    _, brain = _play(cfg, 8)
    assert brain.goal >= 0
    brain.last_moves = []
    brain.decide(snap_at(8, I(18, 12), length=4), Budget(10**15, 10**15))
    assert brain.last_eat == 8


def _pearl_room_used(monkeypatch, cfg, rnd, unit_count):
    from cb import strategy as strategy_mod
    seen = []
    real = strategy_mod.build_occupancy

    def spy(*a, **k):
        occ = real(*a, **k)
        seen.append(occ.pearl_room)
        return occ
    monkeypatch.setattr(strategy_mod, "build_occupancy", spy)
    snap = snap_at(rnd, I(18, 12), length=5)
    snap.unit_count = unit_count
    Brain(cfg, WorldMap(W, H)).decide(snap, Budget(10**15, 10**15))
    return seen[0]


def test_pearls_are_room_only_while_the_team_may_split(monkeypatch):
    cfg = Config(pearl_room=1.0, pearl_room_needs_split=True)
    assert _pearl_room_used(monkeypatch, cfg, 10, 3) == 1.0
    assert _pearl_room_used(monkeypatch, cfg, 10, cfg.split_max_units) == 0.0
    assert _pearl_room_used(monkeypatch, cfg, cfg.split_stop_round, 3) == 0.0
    cfg = Config(pearl_room=1.0, pearl_room_needs_split=False)
    assert _pearl_room_used(monkeypatch, cfg, cfg.split_stop_round, 40) == 1.0
