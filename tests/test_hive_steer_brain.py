"""claudehive1 hive/steer.py and hive/brain.py: step choice and priorities (CB_BOT=claudehive1)."""
import subprocess
import sys

import pytest

from hive.brain import decide
from hive.danger import threats
from hive.merge import MERGE_ROUND
from hive.roam import Roam
from hive.steer import choose_step, room_needed
from tests.conftest import BOT_DIR
from tests.hive_board import E, N, S, W, add, board, idx, kelp, turn_for, view_for


def step_of(b, did, **kw):
    v, wm = view_for(b, did, **kw)
    return choose_step(v, wm, threats(v, wm)), v


def pocket(b, x, y_top, y_bottom):
    """A 1-wide dead end in column x from y_top (closed) down to y_bottom (open below)."""
    for y in range(y_top, y_bottom + 1):
        kelp(b, x, y, E)
        kelp(b, x, y, W)
    kelp(b, x, y_top, N)


def test_room_needed():
    assert room_needed(2) == room_needed(3) == 10
    assert room_needed(4) == 6 and room_needed(40) == 24


def test_goes_for_the_nearest_pearl():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5)])
    b.pearls.add((5, 7))
    c, _ = step_of(b, 0)
    assert c.d == S and c.target == idx(b, 5, 7) and not c.trapped


def test_leaves_a_pearl_a_closer_teammate_claims():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5)])
    add(b, 1, 0, [(5, 8), (4, 8)])                       # 1 step from the pearl; we are 2
    b.pearls.add((5, 7))
    c, _ = step_of(b, 0)
    assert c.target != idx(b, 5, 7)


def test_short_dragon_never_enters_a_small_pocket_for_a_pearl():
    b = board()
    pocket(b, 5, 2, 4)                                   # (5,2)..(5,4), open to (5,5)
    add(b, 0, 0, [(5, 5), (5, 6), (5, 7)])
    b.pearls.add((5, 3))
    c, _ = step_of(b, 0)
    assert c.d in (E, W) and not c.trapped


def test_keeps_out_of_a_diving_enemy_reach():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5)])
    add(b, 1, 1, [(7, 4), (8, 4)])                       # length 2 (inside view): dives
    b.pearls.add((6, 5))                                 # the pearl is next to its head's reach
    c, _ = step_of(b, 0)
    assert c.d != E


def test_every_step_fatal_gives_none():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5)])
    kelp(b, 5, 5, N)
    kelp(b, 5, 5, E)
    kelp(b, 5, 5, S)
    c, _ = step_of(b, 0)
    assert c.d is None and c.trapped


# -------------------------------------------------------------------- brain

def test_trade_comes_first():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5)])
    add(b, 1, 1, [(6, 5), (7, 5)])
    v, wm = view_for(b, 0, round_num=MERGE_ROUND + 1)    # odd id + round: equal trades on
    assert decide(v, wm, Roam()) == "MOVE E"


@pytest.mark.skipif(BOT_DIR.name != "claudehive1", reason="claudehive2 merges only next to the head")
def test_merge_sends_no_action():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5)])
    add(b, 1, 0, [(6, 6), (6, 7), (6, 8)])
    v, wm = view_for(b, 0, round_num=MERGE_ROUND)
    assert decide(v, wm, Roam()) == ""


def test_length_four_splits_two_two():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5), (2, 5)])
    v, wm = view_for(b, 0, round_num=20, units=3)
    assert decide(v, wm, Roam()) == "SPLIT 2"
    v, wm = view_for(b, 0, round_num=20, units=64)
    assert decide(v, wm, Roam()).startswith("MOVE")


def test_no_split_with_a_diving_enemy_close():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5), (2, 5)])
    add(b, 1, 1, [(6, 6), (7, 6), (7, 7)])               # shorter: no trade; 2 steps away
    v, wm = view_for(b, 0, round_num=20, units=3)
    assert decide(v, wm, Roam()).startswith("MOVE")


def test_trapped_long_dragon_splits_keeping_two():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5), (2, 5), (1, 5)])
    kelp(b, 5, 5, N)
    kelp(b, 5, 5, E)
    kelp(b, 5, 5, S)
    v, wm = view_for(b, 0, round_num=20, units=3)
    assert decide(v, wm, Roam()) == "SPLIT 3"


def test_trapped_short_dragon_sends_no_action():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5), (3, 5)])
    kelp(b, 5, 5, N)
    kelp(b, 5, 5, E)
    kelp(b, 5, 5, S)
    v, wm = view_for(b, 0, round_num=20, units=3)
    assert decide(v, wm, Roam()) == ""


# ------------------------------------------------------------ main, end to end

def test_main_plays_two_turns_over_stdin():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5)])
    b.pearls.add((5, 7))
    t = turn_for(b, 0)
    block = (["ROUND 1\n", f"DIR {t.facing}\n", "LENGTH 2\n", "UNIT_COUNT 1\n", "NUM_MSGS 0\n"]
             + t.tile_lines + [f"DRAGON_BODIES {len(t.body_lines)}\n"] + t.body_lines + t.edge_lines)
    text = "".join(["ID 0\n", "TEAM A\n", f"MAP {b.w} {b.h}\n", "UNIT_LIMIT 64\n"] + block
                   + [line.replace("ROUND 1", "ROUND 2") for line in block] + ["ENDGAME\n"])
    out = subprocess.run([sys.executable, str(BOT_DIR / "main.py")], input=text, capture_output=True,
                         text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert out.stdout.split("\n")[:4] == ["MOVE S", "ENDTURN", "MOVE S", "ENDTURN"]


def test_long_dragon_farms_a_pocket_shorter_than_itself():
    b = board()
    pocket(b, 5, 2, 4)                                   # 3 tiles, open to (5,5)
    add(b, 0, 0, [(5, 5), (5, 6), (5, 7), (5, 8), (6, 8)])   # length 5 > 3
    b.pearls.add((5, 3))
    b.pearls.add((5, 2))
    c, _ = step_of(b, 0)
    assert c.d == N and not c.trapped
    b.pearls.discard((5, 2))                             # one pearl does not pay for the stub
    c, _ = step_of(b, 0)
    assert c.d != N
    b.pearls.add((5, 2))
    c, _ = step_of(b, 0)
    assert c.d == N and not c.trapped


@pytest.mark.skipif(BOT_DIR.name != "claudehive1", reason="claudehive2 farms any pocket with 2+ food")
def test_pocket_as_long_as_the_dragon_is_a_trap():
    b = board()
    pocket(b, 5, 2, 4)                                   # 3 tiles
    add(b, 0, 0, [(5, 5), (5, 6), (6, 6)])               # length 3: never
    b.pearls.add((5, 3))
    b.pearls.add((5, 2))
    c, _ = step_of(b, 0)
    assert c.d != N
    b.dragons[0] = (0, [(5, 5), (5, 6), (5, 7), (6, 7)])  # length 4 > 3 tiles: may enter
    c, _ = step_of(b, 0)
    assert c.d == N


def test_dead_end_reached_splits_the_tail_out():
    b = board()
    pocket(b, 5, 2, 4)
    add(b, 0, 0, [(5, 2), (5, 3), (5, 4), (5, 5), (5, 6)])   # head at the closed end
    v, wm = view_for(b, 0, round_num=20, units=3)
    assert decide(v, wm, Roam()) == "SPLIT 3"


def test_long_dragon_does_not_farm_pockets():
    b = board(20, 20)
    pocket(b, 5, 2, 4)
    add(b, 0, 0, [(5, 5)] + [(5, y) for y in range(6, 13)] + [(6, 12)])   # length 9
    b.pearls.update({(5, 3), (5, 2)})
    c, _ = step_of(b, 0)
    assert c.d != N


def test_a_teammate_only_claims_its_own_nearest_pearl():
    b = board()
    add(b, 0, 0, [(5, 5), (4, 5)])
    add(b, 1, 0, [(7, 8), (7, 9)])                       # 2 from (5,7)... but 1 from (7,7)
    b.pearls.update({(5, 7), (7, 7)})
    c, _ = step_of(b, 0)
    assert c.target == idx(b, 5, 7)                      # it goes for (7,7); (5,7) is ours
