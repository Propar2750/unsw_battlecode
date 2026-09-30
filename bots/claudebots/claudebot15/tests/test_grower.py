"""Grower mode: a long dragon late in the game keeps further from enemy heads."""
import enemy_length
import fallback
import hyperparameters
import safety
from test_safety import head_board, put_part


def known_length(est_min, sure=False, did=9, now=5):
    enemy_length.enemies.table[did] = (now, sure, est_min)


def test_strict_counts_a_two_step_head_without_a_length_record():
    m, idx = head_board()
    put_part(m, 5, 3)
    assert not safety.enemy_check(m, idx, 5)
    assert safety.enemy_check(m, idx, 5, strict=True)
    known_length(2)                                          # seen 2, maybe longer
    assert safety.enemy_check(m, idx, 5, strict=True)
    known_length(2, sure=True)                               # surely 2: can't sprint
    assert not safety.enemy_check(m, idx, 5, strict=True)


def test_strict_counts_a_head_three_steps_away():
    for x, y in [(5, 2), (7, 4), (4, 7), (8, 5)]:
        m, idx = head_board()
        put_part(m, x, y)
        known_length(3)
        assert not safety.enemy_check(m, idx, 5)
        assert safety.enemy_check(m, idx, 5, strict=True), (x, y)


def test_strict_three_steps_needs_passable_middles():
    m, idx = head_board()
    put_part(m, 5, 2)
    known_length(5)
    put_part(m, 5, 3, is_head=0)                             # the enemy's own neck blocks the straight way
    put_part(m, 4, 4, team=0, is_head=0)
    put_part(m, 6, 4, team=0, is_head=0)
    put_part(m, 5, 4, team=0, is_head=0)
    assert not safety.enemy_check(m, idx, 5, strict=True)


def test_strict_default_follows_the_module_flag():
    m, idx = head_board()
    put_part(m, 5, 2)
    known_length(3)
    assert not safety.enemy_check(m, idx, 5)
    safety.STRICT = True
    assert safety.enemy_check(m, idx, 5)


def test_fallback_relaxes_strict_before_splitting():
    from conftest import FakeCt
    from helper import Direction, Team
    from mapping import Map
    from selfbody import SelfBody
    ct = FakeCt(15, 15, head=(7, 7), pearl_time=-1)
    ct.set_body([(7, 7 + i) for i in range(10)][:7] + [(8, 13), (9, 13), (10, 13)])
    ct.place([(7, 3), (8, 3), (9, 3)], 5, Team.B, heading=Direction.WEST)   # 4 north: strict-flags N only
    ct.place([(11, 7), (12, 7), (13, 7)], 6, Team.B, heading=Direction.WEST)  # flags E strictly
    ct.place([(3, 7), (2, 7), (1, 7)], 7, Team.B, heading=Direction.EAST)     # flags W strictly
    m = Map(15, 15)
    m.update(ct, 200)
    body = SelfBody()
    body.update(ct, m)
    enemy_length.enemies.update(ct, m)
    head = m.idx(7, 7)
    safety.STRICT = True
    d = fallback.fallback_dir(m, body.tiles, head, 200, 0)
    assert d in (0, 1, 3)                                    # not SPLIT: nothing is in plain reach
