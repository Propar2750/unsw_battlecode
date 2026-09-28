"""EnemyLengths: per-turn enemy length estimates from the 7x7 window.

Unless noted, the board is 12x12 and our dragon is head (5, 5) facing north with
its body straight south, so the window covers x 2..8, y 2..8.
"""
from conftest import FakeCt
from helper import Direction, Team
from enemy_length import EnemyLengths
from mapping import Map, pack_occ

ENEMY = Team.B


def board(w=12, h=12, head=(5, 5)):
    ct = FakeCt(w, h, head=head, dragon_id=1, team=Team.A)
    hx, hy = head
    ct.set_body([(hx, hy), (hx, (hy + 1) % h), (hx, (hy + 2) % h)])
    return ct


def run(ct, now=1, m=None, el=None):
    m = m or Map(ct.w, ct.h)
    el = el or EnemyLengths()
    m.update(ct, now)
    el.update(ct, m)
    return m, el


# --- fully visible -----------------------------------------------------------

def test_fully_visible_two_segments_is_sure():
    ct = board()
    ct.place([(3, 3), (3, 4)], 20, ENEMY)
    _, el = run(ct, now=4)
    assert el.table == {20: (4, True, 2)}


def test_fully_visible_three_segments_is_sure():
    ct = board()
    ct.place([(7, 3), (7, 4), (7, 5)], 20, ENEMY)
    _, el = run(ct, now=4)
    assert el.table == {20: (4, True, 3)}


# --- vision edge ---------------------------------------------------------------

def test_tail_at_vision_edge_is_unsure():
    ct = board()
    ct.place([(6, 3), (7, 3), (8, 3)], 20, ENEMY)     # tail on x=8, (9, 3) out of view
    _, el = run(ct)
    assert el.table == {20: (1, False, 3)}


def test_tail_at_vision_edge_behind_kelp_is_sure():
    ct = board()
    ct.place([(6, 3), (7, 3), (8, 3)], 20, ENEMY)
    ct.kelp.add((8, 3, 1))                             # the tail's only unseen side is kelp
    _, el = run(ct)
    assert el.table == {20: (1, True, 3)}


def test_head_out_of_view_is_unsure():
    ct = board()
    ct.place([(9, 4), (8, 4), (7, 4)], 20, ENEMY)     # head on x=9, out of view
    _, el = run(ct)
    assert el.table == {20: (1, False, 2)}


def test_head_only_sighting_at_edge_is_unsure():
    ct = board()
    ct.place([(8, 4), (9, 4), (10, 4)], 20, ENEMY)    # only the head in view
    _, el = run(ct)
    assert el.table == {20: (1, False, 1)}


def test_disconnected_pieces_are_unsure_with_all_counted():
    ct = board()
    # leaves view through (9, 3) and comes back through (9, 4)
    ct.place([(7, 3), (8, 3), (9, 3), (9, 4), (8, 4), (7, 4)], 20, ENEMY)
    _, el = run(ct)
    assert el.table == {20: (1, False, 4)}


# --- portals ---------------------------------------------------------------------

def test_tail_next_to_unknown_portal_exit_is_unsure():
    ct = board()
    ct.portals[(4, 4, 3)] = 1                          # tail's west edge ...
    ct.portals[(10, 10, 3)] = 1                        # ... exits out of view (unknown)
    ct.place([(4, 2), (4, 3), (4, 4)], 20, ENEMY)
    m, el = run(ct)
    assert m.nbr[m.idx(4, 4) * 4 + 3] == -2
    assert el.table == {20: (1, False, 3)}


def test_tail_next_to_linked_portal_with_visible_exit_is_sure():
    ct = board()
    ct.portals[(4, 4, 3)] = 1                          # west of (4, 4) -> (6, 6)
    ct.portals[(7, 6, 3)] = 1
    ct.place([(4, 2), (4, 3), (4, 4)], 20, ENEMY)
    m, el = run(ct)
    assert m.nbr[m.idx(4, 4) * 4 + 3] == m.idx(6, 6)
    assert el.table == {20: (1, True, 3)}


def test_chain_through_linked_portal_is_walked():
    ct = board()
    ct.portals[(4, 4, 3)] = 1                          # (4, 4) W <-> (6, 6) E
    ct.portals[(7, 6, 3)] = 1
    ct.place([(4, 3), (4, 4), (6, 6)], 20, ENEMY, facings={(6, 6): Direction.EAST})
    _, el = run(ct)
    assert el.table == {20: (1, True, 3)}


# --- shapes ----------------------------------------------------------------------

def test_coiled_head_facing_into_own_body_is_sure():
    ct = board()
    # 2x2 loop: head (7, 3) heading south, into its own tail (7, 4)
    ct.place([(7, 3), (8, 3), (8, 4), (7, 4)], 20, ENEMY, heading=Direction.SOUTH)
    _, el = run(ct)
    assert el.table == {20: (1, True, 4)}


def test_u_shape_is_sure():
    ct = board()
    ct.place([(3, 3), (3, 4), (3, 5), (4, 5), (4, 4)], 20, ENEMY, heading=Direction.EAST)
    _, el = run(ct)
    assert el.table == {20: (1, True, 5)}


def test_two_adjacent_enemies_counted_separately():
    ct = board()
    ct.place([(3, 3), (3, 4)], 20, ENEMY)
    ct.place([(4, 3), (4, 4), (4, 5)], 30, ENEMY)
    _, el = run(ct)
    assert el.table == {20: (1, True, 2), 30: (1, True, 3)}


def test_teammates_and_own_id_ignored():
    ct = board()
    ct.place([(3, 3), (3, 4)], 7, Team.A)              # teammate
    m, el = run(ct)
    assert el.table == {}
    # our own id in occ (an unlinked own segment), even with the other team bit
    m.occ[m.idx(7, 7)] = pack_occ(1, 0, 0, m.my_id)
    el.update(ct, m)
    assert el.table == {}


def test_wrap_across_board_edge():
    ct = board(head=(0, 0))                            # window x 9..3, y 9..3
    ct.place([(2, 1), (2, 0), (2, 11), (2, 10)], 20, ENEMY)
    _, el = run(ct)
    assert el.table == {20: (1, True, 4)}


def test_board_narrower_than_window_counts_each_segment_once():
    ct = board(w=5, h=5, head=(0, 0))                  # the window repeats tiles
    ct.place([(2, 1), (2, 2), (2, 3)], 20, ENEMY)
    _, el = run(ct)
    assert el.table == {20: (1, True, 3)}


# --- over turns ------------------------------------------------------------------

def test_resighting_overwrites_and_unseen_keeps_record():
    ct = board(w=16, h=16)
    ct.place([(7, 3), (7, 4), (7, 5)], 20, ENEMY)
    ct.place([(3, 7), (3, 6)], 30, ENEMY)
    m, el = run(ct, now=1)
    assert el.table == {20: (1, True, 3), 30: (1, True, 2)}

    # turn 2: we move east (x 5..11 in view, 30 out of view); 20 now half out of view
    ct.parts = {k: v for k, v in ct.parts.items() if v[0] != 20}
    ct.set_body([(8, 5), (8, 6), (8, 7)])
    ct.place([(9, 2), (8, 2)], 20, ENEMY)              # tail on y=2, (8, 1) out of view
    run(ct, now=2, m=m, el=el)
    assert el.table == {20: (2, False, 2), 30: (1, True, 2)}
