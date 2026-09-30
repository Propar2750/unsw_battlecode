import pytest

import communication
import enemy_length
import explorer
import hyperparameters
import main
import pathfinding
from conftest import OFF, FakeCt
from helper import Direction, Game, Team
from mapping import Map
from selfbody import SelfBody


def run_turn(ct, rnd):
    main.ct, main.game = ct, Game(ct.w, ct.h, 10)
    main.game.round_num = rnd
    main.m.update(ct, rnd)
    main.body.update(ct, main.m)
    main.enemies.update(ct, main.m)
    main.execute_turn()
    main.body.predict(ct, main.m)


def setup(ct):
    pathfinding.clear_cache()
    main.m = Map(ct.w, ct.h)
    main.body = SelfBody()
    enemy_length.enemies.table.clear()
    main.enemies = enemy_length.enemies
    communication.merge_target = communication.MergeTarget()
    main.first_turn = False                       # a process that has already played a turn
    main.pocket_left = 0


def fake_explore(monkeypatch, d):
    """Stands in for explorer.explore_dir: records calls, answers a fixed direction. Returns the calls."""
    calls = []

    def fake(m, body_tiles, head, now, heading):
        calls.append((head, now, heading))
        return d

    monkeypatch.setattr(explorer, "explore_dir", fake)
    return calls


def test_turns_towards_visible_pearl():
    ct = FakeCt(10, 10, head=(5, 5), pearl_time=50)
    ct.set_body([(5, 5), (5, 6), (5, 7)])        # facing north
    ct.pearls.add((7, 5))                         # two east
    setup(ct)
    run_turn(ct, 1)
    assert ct.sent == ["MOVE E"]


def _long_with_pearl(length):
    """Head at (5, 5) facing north, body straight south, a pearl two east."""
    ct = FakeCt(12, 12, head=(5, 5), pearl_time=50)
    ct.set_body([(5, 5 + i) for i in range(length)])
    ct.pearls.add((7, 5))
    setup(ct)
    return ct


def test_idle_split_comes_before_a_visible_pearl(monkeypatch):
    import config
    monkeypatch.setattr(config, "DEBUG", True)
    monkeypatch.setattr(hyperparameters, "IDLE_SPLIT", True)
    ct = _long_with_pearl(hyperparameters.SPLIT_MIN_LENGTH)
    run_turn(ct, 1)
    assert ct.sent == [f"SPLIT {hyperparameters.SPLIT_MIN_LENGTH // 2}"]
    assert f"IDLE split 1 {hyperparameters.SPLIT_MIN_LENGTH // 2}" in ct.logs


def test_no_idle_split_after_the_window_goes_for_the_pearl(monkeypatch):
    monkeypatch.setattr(hyperparameters, "IDLE_SPLIT", True)
    ct = _long_with_pearl(hyperparameters.SPLIT_MIN_LENGTH)
    run_turn(ct, hyperparameters.SPLIT_BEFORE_ROUND)
    assert ct.sent == ["MOVE E"]


def test_too_short_to_idle_split_goes_for_the_pearl(monkeypatch):
    monkeypatch.setattr(hyperparameters, "IDLE_SPLIT", True)
    ct = _long_with_pearl(hyperparameters.SPLIT_MIN_LENGTH - 1)
    run_turn(ct, 1)
    assert ct.sent == ["MOVE E"]


def test_keeps_heading_with_no_pearl(monkeypatch):
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)     # tests fallback_dir
    ct = FakeCt(10, 10, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    setup(ct)
    run_turn(ct, 1)
    assert ct.sent == ["MOVE N"]


def test_pearl_behind_goes_around_not_through_neck():
    ct = FakeCt(10, 10, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5), (5, 4), (5, 3)], heading=Direction.SOUTH)
    ct.pearls.add((5, 2))                         # straight behind, past our tail
    setup(ct)
    run_turn(ct, 1)
    assert ct.sent[0] in ("MOVE E", "MOVE W")


def test_no_pearl_blocked_heading_turns_without_logging(monkeypatch):
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)     # tests fallback_dir
    import config
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(10, 10, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.kelp.add((5, 5, 0))                        # kelp straight ahead
    setup(ct)
    run_turn(ct, 1)
    assert ct.sent == ["MOVE E"]
    assert not any(line.startswith("MOVE") for line in ct.logs)


def test_no_pearl_turns_away_from_pocket_mouth(monkeypatch):
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)     # tests fallback_dir
    import config
    monkeypatch.setattr(config, "DEBUG", True)
    ct = FakeCt(12, 12, head=(6, 4), pearl_time=-1)
    ct.set_body([(6, 4), (6, 5), (6, 6)])        # facing north, into the pocket
    for y in (1, 2, 3):
        ct.kelp.add((6, y, 1))
        ct.kelp.add((6, y, 3))
    ct.kelp.add((6, 1, 0))
    setup(ct)
    run_turn(ct, 1)
    assert ct.sent[0] in ("MOVE E", "MOVE W")
    assert not any(line.startswith("MOVE") for line in ct.logs)


def test_skips_pearl_in_pocket(monkeypatch):
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)     # tests fallback_dir
    ct = FakeCt(12, 12, head=(6, 4), pearl_time=-1)
    ct.set_body([(6, 4), (6, 5), (6, 6)])
    for y in (1, 2, 3):
        ct.kelp.add((6, y, 1))
        ct.kelp.add((6, y, 3))
    ct.kelp.add((6, 1, 0))
    ct.pearls.add((6, 2))
    setup(ct)
    run_turn(ct, 1)
    assert ct.sent[0] in ("MOVE E", "MOVE W")


def _boxed(length):
    """Head at (5, 5) facing north, body straight south, kelp on the N/E/W sides of the head."""
    ct = FakeCt(12, 12, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5 + i) for i in range(length)])
    for d in (0, 1, 3):
        ct.kelp.add((5, 5, d))
    setup(ct)
    return ct


def test_trapped_splits_down_to_two(monkeypatch):
    import config
    import hyperparameters
    monkeypatch.setattr(config, "DEBUG", True)
    monkeypatch.setattr(hyperparameters, "IDLE_SPLIT", False)   # else the idle split (half) comes first
    ct = _boxed(6)
    run_turn(ct, 1)
    assert ct.sent == ["SPLIT 4"]
    assert "TRAPPED split 1 4" in ct.logs
    assert main.body.predicted == [main.m.idx(5, 6), main.m.idx(5, 5)]   # tail first: parent kept neck + head


def test_trapped_too_short_to_split_sends_no_action():
    ct = _boxed(3)
    run_turn(ct, 1)
    assert ct.sent == []                         # die alone


def test_trapped_at_unit_limit_sends_no_action():
    ct = _boxed(6)
    ct.unit_count = ct.unit_limit
    run_turn(ct, 1)
    assert ct.sent == []


def _boxed_by_head(team, dragon_id):
    """Like _boxed(3), but the N side is a dragon's head at (5, 4) instead of kelp."""
    ct = FakeCt(12, 12, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    for d in (1, 3):
        ct.kelp.add((5, 5, d))
    ct.place([(5, 4), (5, 3), (5, 2)], dragon_id, team, heading=Direction.SOUTH)
    setup(ct)
    return ct


def test_trapped_trades_into_an_adjacent_enemy_head():
    from helper import Team
    ct = _boxed_by_head(Team.B, 7)
    run_turn(ct, 1)
    assert ct.sent == ["MOVE N"]


def test_trapped_never_moves_into_a_teammate_head():
    from helper import Team
    ct = _boxed_by_head(Team.A, 7)
    run_turn(ct, 1)
    assert ct.sent == []


def test_split_child_first_turn_takes_legal_step_not_pearl():
    ct = FakeCt(10, 10, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5), (5, 6), (5, 7)])        # facing north
    ct.pearls.add((7, 5))                         # would turn east on a normal turn
    setup(ct)
    main.first_turn = True
    run_turn(ct, 30)
    assert ct.sent == ["MOVE N"]
    assert main.first_turn is False


def test_split_child_first_turn_blocked_heading_turns():
    ct = FakeCt(10, 10, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.kelp.add((5, 5, 0))                        # kelp straight ahead
    setup(ct)
    main.first_turn = True
    run_turn(ct, 30)
    assert ct.sent == ["MOVE E"]


def test_split_child_first_turn_trapped_splits():
    ct = _boxed(6)
    main.first_turn = True
    run_turn(ct, 30)
    assert ct.sent == ["SPLIT 4"]


def test_round_zero_first_turn_still_plans():
    ct = FakeCt(10, 10, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.pearls.add((7, 5))
    setup(ct)
    main.first_turn = True
    run_turn(ct, 0)
    assert ct.sent == ["MOVE E"]


# --- exploring ---

def _open_no_pearl():
    ct = FakeCt(21, 21, head=(8, 10), pearl_time=-1)
    ct.set_body([(8, 10), (8, 11), (8, 12)])     # facing north; fallback_dir keeps heading
    setup(ct)
    return ct


def test_no_pearl_sends_explorer_direction(monkeypatch):
    ct = _open_no_pearl()
    calls = fake_explore(monkeypatch, 1)
    run_turn(ct, 1)
    assert ct.sent == ["MOVE E"]
    assert calls == [(main.m.idx(8, 10), 1, 0)]


def test_explorer_minus_one_falls_back(monkeypatch):
    ct = _open_no_pearl()
    calls = fake_explore(monkeypatch, -1)
    run_turn(ct, 1)
    assert ct.sent == ["MOVE N"] and len(calls) == 1


def test_explore_off_uses_fallback_without_calling_explorer(monkeypatch):
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)
    ct = _open_no_pearl()
    calls = fake_explore(monkeypatch, 1)
    run_turn(ct, 1)
    assert ct.sent == ["MOVE N"] and calls == []


def test_pearl_target_does_not_call_explorer(monkeypatch):
    ct = _open_no_pearl()
    ct.pearls.add((10, 10))
    ct.pearl_time = 50
    calls = fake_explore(monkeypatch, 3)
    run_turn(ct, 1)
    assert ct.sent[0] in ("MOVE N", "MOVE E") and calls == []


def test_split_child_first_turn_does_not_call_explorer(monkeypatch):
    ct = _open_no_pearl()
    calls = fake_explore(monkeypatch, 1)
    main.first_turn = True
    run_turn(ct, 30)
    assert ct.sent == ["MOVE N"] and calls == []


def test_real_explorer_heads_for_nearest_unseen_tile():
    from trapboard import see_all
    ct = _open_no_pearl()
    see_all(main.m)                               # every edge known, so the step has room
    main.m.last_seen = [0] * main.m.n
    main.m.last_seen[main.m.idx(12, 10)] = -1     # the only tile never seen, 4 steps east
    run_turn(ct, 1)
    assert ct.sent == ["MOVE E"]                  # fallback_dir would keep heading north


# --- fallback asks for a split (enemy heads) ---

def _heads_all_round():
    """7 long, head (5, 5) facing north, body south. Enemy heads on (4, 4) and (6, 4): the
    north, east and west steps all land next to one. No pearls."""
    from helper import Team
    ct = FakeCt(12, 12, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5 + i) for i in range(7)])
    ct.place([(4, 4), (4, 3)], 7, Team.B)
    ct.place([(6, 4), (6, 3)], 8, Team.B)
    setup(ct)
    return ct


def record_fallback(monkeypatch):
    """Wraps fallback.fallback_dir: records (avoid_heads, answer) per call. Returns the calls."""
    import fallback
    real = fallback.fallback_dir
    calls = []

    def rec(*a, **k):
        d = real(*a, **k)
        calls.append((k.get("avoid_heads", True), d))
        return d

    monkeypatch.setattr(fallback, "fallback_dir", rec)
    return calls


def test_fallback_split_sends_split_down_to_two(monkeypatch):
    import config
    import fallback
    monkeypatch.setattr(config, "DEBUG", True)
    monkeypatch.setattr(hyperparameters, "IDLE_SPLIT", False)   # else the idle split (half) comes first
    fake_explore(monkeypatch, -1)
    calls = record_fallback(monkeypatch)
    ct = _heads_all_round()
    run_turn(ct, 1)
    assert calls == [(True, fallback.SPLIT)]
    assert ct.sent == ["SPLIT 5"]
    assert "HEAD split 1 5" in ct.logs


def test_fallback_split_not_legal_moves_the_plain_fallback(monkeypatch):
    import fallback
    from conftest import DIRS
    fake_explore(monkeypatch, -1)
    calls = record_fallback(monkeypatch)
    ct = _heads_all_round()
    ct.unit_count = ct.unit_limit
    run_turn(ct, 1)
    assert [c[0] for c in calls] == [True, False] and calls[0][1] == fallback.SPLIT
    assert calls[1][1] >= 0
    assert ct.sent == ["MOVE " + DIRS[calls[1][1]].value]


def test_merge_suicide_next_to_longer_ally():
    import communication
    ct = FakeCt(10, 10, head=(5, 5), pearl_time=50)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.pearls.add((7, 5))
    ct.sonar_in = [communication.encode(7, 7, 10)]
    setup(ct)
    run_turn(ct, 500 - hyperparameters.MERGE_ROUNDS)
    assert ct.sent == []                          # no action: the engine kills us


def test_no_merge_suicide_before_merge_rounds():
    import communication
    ct = FakeCt(10, 10, head=(5, 5), pearl_time=50)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.pearls.add((7, 5))
    ct.sonar_in = [communication.encode(7, 7, 10)]
    setup(ct)
    run_turn(ct, 499 - hyperparameters.MERGE_ROUNDS)
    assert ct.sent == ["MOVE E"]


def test_no_merge_suicide_next_to_shorter_ally():
    import communication
    ct = FakeCt(10, 10, head=(5, 5), pearl_time=50)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.pearls.add((7, 5))
    ct.sonar_in = [communication.encode(7, 7, 3)]
    setup(ct)
    run_turn(ct, 500 - hyperparameters.MERGE_ROUNDS)
    assert ct.sent == ["MOVE E"]


def test_send_status_after_the_move_while_merging():
    import communication
    ct = FakeCt(10, 10, head=(5, 5), pearl_time=50)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.pearls.add((7, 5))
    setup(ct)
    rnd = 500 - hyperparameters.MERGE_ROUNDS
    run_turn(ct, rnd)
    main.send_status(rnd)
    w = communication.encode(6, 5, 3)             # head after MOVE E, length 3
    assert ct.sent == ["MOVE E"] + [f"SONAR {d} {w}" for d in "NESW"]


def test_send_status_quiet_before_merge_rounds():
    ct = FakeCt(10, 10, head=(5, 5), pearl_time=50)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    setup(ct)
    rnd = 499 - hyperparameters.MERGE_ROUNDS
    run_turn(ct, rnd)
    main.send_status(rnd)
    assert not any(c.startswith("SONAR") for c in ct.sent)


def test_remembered_pearl_is_the_target_before_exploring(monkeypatch):
    import pearls
    calls = fake_explore(monkeypatch, 0)
    monkeypatch.setattr(pearls, "find_nearest_pearl", lambda *a: None)
    monkeypatch.setattr(pearls, "find_remembered_pearl", lambda *a: (0, 8, 1))
    ct = FakeCt(10, 10, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    setup(ct)
    run_turn(ct, 1)
    assert ct.sent == ["MOVE E"] and calls == []


def _child_first_turn(enemies):
    """A split child's first turn: 8 long, head (5, 5) facing north, body south.
    enemies: list of enemy bodies (head first), each placed as its own dragon."""
    from helper import Team
    ct = FakeCt(16, 16, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5 + i) for i in range(8)])
    for k, xys in enumerate(enemies):
        ct.place(xys, 20 + k, Team.B)
    setup(ct)
    main.first_turn = True
    return ct


def test_split_child_first_turn_avoids_enemy_head():
    # replay botv3-vs-claudeswarm3 devil round 98: a 34-long child stepped 2 below a 3-long head
    ct = _child_first_turn([[(5, 3), (5, 2), (5, 1)]])     # N step (5, 4) is next to it
    run_turn(ct, 30)
    assert ct.sent == ["MOVE E"]


def test_split_child_first_turn_all_in_reach_splits():
    ct = _child_first_turn([[(4, 4), (4, 3)], [(6, 4), (6, 3)]])   # N, E, W all next to a head
    run_turn(ct, 30)
    assert ct.sent == ["SPLIT 6"]


def test_split_child_first_turn_all_in_reach_no_split_takes_legal_step():
    ct = _child_first_turn([[(4, 4), (4, 3)], [(6, 4), (6, 3)]])
    ct.unit_count = ct.unit_limit
    run_turn(ct, 30)
    assert ct.sent == ["MOVE N"]


def _enemy_north(length):
    """Us: 3 long, head (5, 5) facing north. An enemy `length` long lies east from (5, 3), head at (5, 3)."""
    from helper import Team
    ct = FakeCt(12, 12, head=(5, 5), pearl_time=50)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.place([(5 + i, 3) for i in range(length)], 7, Team.B, heading=Direction.WEST)
    ct.pearls.add((3, 5))
    setup(ct)
    return ct


def test_attacks_a_definitely_longer_enemy():
    ct = _enemy_north(4)                     # 4 segments seen: at least 4 > 3
    run_turn(ct, 1)
    assert ct.sent == ["MOVE NN"]


def test_no_attack_on_an_enemy_not_longer():
    ct = _enemy_north(3)
    run_turn(ct, 1)
    assert ct.sent and ct.sent[0] != "MOVE NN"


# --- endgame merge walk ---

MERGE_START = 500 - hyperparameters.MERGE_ROUNDS


def _walk_board():
    """Us: 3 long, head (5, 5) facing north on a 20 x 20 board, a pearl two north.
    An ally at (13, 5) is 8 east (12 west): out of vision, reached quicker going east."""
    ct = FakeCt(20, 20, head=(5, 5), pearl_time=50)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.pearls.add((5, 3))
    setup(ct)
    return ct


def test_merge_walk_towards_heard_longer_ally_before_pearl(monkeypatch):
    import config
    monkeypatch.setattr(config, "DEBUG", True)
    ct = _walk_board()
    ct.sonar_in = [communication.encode(13, 5, 10)]
    run_turn(ct, MERGE_START)
    assert ct.sent == ["MOVE E"]
    assert f"MERGE walk {MERGE_START} 13 5 1" in ct.logs


def test_merge_walk_remembers_ally_for_max_age_rounds():
    ct = _walk_board()
    now = MERGE_START + 10
    communication.merge_target.hear([(13, 5, 10)], now - hyperparameters.MERGE_TARGET_MAX_AGE, 3)
    run_turn(ct, now)                             # nothing heard this turn
    assert ct.sent == ["MOVE E"]


def test_no_merge_walk_once_ally_too_old():
    ct = _walk_board()
    now = MERGE_START + 10
    communication.merge_target.hear([(13, 5, 10)], now - hyperparameters.MERGE_TARGET_MAX_AGE - 1, 3)
    run_turn(ct, now)
    assert ct.sent == ["MOVE N"]                  # the pearl


def test_no_merge_walk_to_ally_not_longer():
    ct = _walk_board()
    ct.sonar_in = [communication.encode(13, 5, 3)]
    run_turn(ct, MERGE_START)
    assert ct.sent == ["MOVE N"]


def test_no_merge_walk_before_merge_rounds():
    ct = _walk_board()
    ct.sonar_in = [communication.encode(13, 5, 10)]
    run_turn(ct, MERGE_START - 1)
    assert ct.sent == ["MOVE N"]
    assert communication.merge_target.best is None   # not even heard


def test_merge_walk_dir_in_vision_walks_to_last_heard_tile():
    ct = _walk_board()
    run_turn(ct, 1)
    head = main.m.idx(5, 5)
    assert main.merge_walk_dir(main.m, main.body.tiles, head, 1, 8, 5) == 1   # dx = 3: in range, walk east
    assert main.merge_walk_dir(main.m, main.body.tiles, head, 1, 6, 4) == -1  # within 1: done
    assert main.merge_walk_dir(main.m, main.body.tiles, -1, 1, 13, 5) == -1   # head unknown
    assert main.merge_walk_dir(main.m, [], head, 1, 13, 5) == -1              # no body


def test_merge_walk_dir_wraps_round_the_map():
    ct = _walk_board()
    run_turn(ct, 1)
    head = main.m.idx(5, 5)
    assert main.merge_walk_dir(main.m, main.body.tiles, head, 1, 17, 5) == 3  # 8 west across the edge


# --- multi-pearl routes and pockets (spec 2026-09-30) ---

def _apply(ct, xys):
    """The engine's side of our last command: one step (growing onto a pearl), or a split."""
    cmd = ct.sent[-1]
    if cmd.startswith("SPLIT "):
        xys = xys[:len(xys) - int(cmd[6:])]
    else:
        dx, dy = OFF["NESW".index(cmd[5])]
        head = ((xys[0][0] + dx) % ct.w, (xys[0][1] + dy) % ct.h)
        xys = [head] + (xys if head in ct.pearls else xys[:-1])
        ct.pearls.discard(head)
    ct.set_body(xys)
    ct.sent.clear()
    return xys


def _pocket_ct():
    """A 1-wide dead end north of (5,5) holding pearls (5,4) (5,3) (5,2); head (5,5) facing N, length 2."""
    ct = FakeCt(12, 12, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5), (5, 6)])
    for y in (2, 3, 4):
        ct.kelp.add((5, y, 1))
        ct.kelp.add((5, y, 3))
        ct.pearls.add((5, y))
    ct.kelp.add((5, 2, 0))
    setup(ct)
    return ct


def test_pocket_eats_every_pearl_then_splits_the_tail_half_out(monkeypatch):
    import config
    monkeypatch.setattr(config, "DEBUG", True)
    monkeypatch.setattr(hyperparameters, "IDLE_SPLIT", True)
    ct = _pocket_ct()
    xys = [(5, 5), (5, 6)]
    run_turn(ct, 1)                               # 3 pearls, 3 steps: the tag covers them plus the split turn
    assert ct.sent == ["MOVE N"] and main.pocket_left == 4
    assert any(line.startswith("ROUTE 1 pocket 3 3 0.250") for line in ct.logs)
    xys = _apply(ct, xys)
    run_turn(ct, 2)                               # re-plan in the pocket: 2 left
    assert ct.sent == ["MOVE N"] and main.pocket_left == 3
    xys = _apply(ct, xys)
    run_turn(ct, 3)                               # length 4 before round 350: no idle split in a pocket
    assert ct.sent == ["MOVE N"] and main.pocket_left == 2
    xys = _apply(ct, xys)
    run_turn(ct, 4)                               # nothing left to eat: the planned split
    assert ct.sent == ["SPLIT 3"] and main.pocket_left == 0
    assert "POCKET split 4 eaten=3 3" in ct.logs


def test_room_route_in_a_pocket_clears_the_tag():
    ct = FakeCt(10, 10, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.pearls.add((7, 5))
    setup(ct)
    main.pocket_left = 3
    run_turn(ct, 1)
    assert ct.sent == ["MOVE E"] and main.pocket_left == 0


def test_pocket_split_blocked_falls_through_to_the_usual_flow(monkeypatch):
    import config
    monkeypatch.setattr(config, "DEBUG", True)
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)
    ct = _pocket_ct()
    ct.pearls.clear()
    ct.set_body([(5, 3), (5, 4), (5, 5), (5, 6)])   # inside the dead end, nothing left to eat
    ct.unit_count = ct.unit_limit                 # the team is full: no split is legal
    main.pocket_left = 2
    run_turn(ct, 1)                               # length 4 in round 1, but in a pocket: no idle split either
    assert ct.sent == ["MOVE N"]
    assert "POCKET split blocked 1 2" in ct.logs


def test_no_planned_split_while_not_trapped(monkeypatch):
    # final review #2: the pocket's pearls went (eaten by another dragon) before we got in
    import config
    monkeypatch.setattr(config, "DEBUG", True)
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)
    ct = FakeCt(12, 12, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5 + i) for i in range(5)])
    setup(ct)
    main.pocket_left = 3
    run_turn(ct, 400)                             # open water, no pearls: keep moving, don't split
    assert ct.sent == ["MOVE N"] and main.pocket_left == 0
    assert not any(line.startswith("POCKET split") for line in ct.logs)


@pytest.mark.parametrize("on, move", [(True, "MOVE E"), (False, "MOVE N")])
def test_routes_take_the_pair_over_the_nearest_single_pearl(monkeypatch, on, move):
    monkeypatch.setattr(hyperparameters, "ROUTES", on)
    ct = FakeCt(12, 12, head=(5, 5), pearl_time=-1)
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.pearls |= {(5, 3), (7, 5), (8, 5)}         # N: 1 pearl in 2 steps; E: 2 pearls in 3
    setup(ct)
    run_turn(ct, 1)
    assert ct.sent == [move]


def test_escape_fail_plan_log_says_what_the_turn_took(monkeypatch):
    # final review #6: a rejected pocket is only a failure when nothing else was taken
    import config
    monkeypatch.setattr(config, "DEBUG", True)
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)
    ct = _pocket_ct()
    for xy in [(5, 7), (4, 6), (6, 6)]:           # teammates round our tail: the child would have no first step
        ct.parts[xy] = (9, Team.A, Direction.NORTH, False)
    run_turn(ct, 1)
    assert "ESCAPE fail plan 1 1 taken=none" in ct.logs
