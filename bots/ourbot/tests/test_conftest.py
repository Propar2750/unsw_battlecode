from conftest import FakeCt, dir_between
from helper import Direction, Team
from mapping import Map


def test_dir_between_wraps():
    assert dir_between((0, 0), (0, 9), 10, 10) == 0      # north wraps to bottom row
    assert dir_between((9, 3), (0, 3), 10, 10) == 1      # east wraps
    assert dir_between((5, 5), (7, 5), 10, 10) is None


def test_window_is_49_tiles_centred_on_head():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    tiles = ct.get_tiles()
    assert len(tiles) == 49
    centre = tiles[24].get_position()
    assert (centre.x, centre.y) == (5, 5)
    assert tiles[24].get_dragon().is_head()
    assert ct.heading == Direction.NORTH                      # derived: segment 1 is south of head


def test_map_update_reads_edges_from_either_side():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.kelp.add((5, 4, 2))          # south side of (5,4) == north side of (5,5)
    m = Map(10, 10)
    m.update(ct, 1)
    assert m.nbr[m.idx(5, 5) * 4 + 0] == -1
    assert m.nbr[m.idx(5, 4) * 4 + 2] == -1


def test_place_other_dragon_facings():
    ct = FakeCt(10, 10, head=(5, 5))
    ct.set_body([(5, 5), (5, 6), (5, 7)])
    ct.place([(2, 2), (3, 2), (3, 3)], dragon_id=4, team=Team.B)
    assert ct.parts[(3, 2)][2] == Direction.WEST     # body faces the head at (2,2)
    assert ct.parts[(3, 3)][2] == Direction.NORTH
    assert ct.parts[(2, 2)][3] is True
