"""Map.pearl_tiles: the tiles that can ever hold a pearl, kept by Map.update."""
from conftest import FakeCt
from mapping import Map


def test_seen_pearl_is_in_the_set():
    ct = FakeCt(20, 20, head=(5, 5), pearl_time=-1)
    ct.pearls = {(6, 4)}
    m = Map(20, 20)
    m.update(ct, 1)
    assert m.pearl_tiles == {m.idx(6, 4)}          # no spawn tiles in view, one pearl


def test_spawn_tile_stays_while_out_of_view():
    ct = FakeCt(20, 20, head=(5, 5), pearl_time=5)
    m = Map(20, 20)
    m.update(ct, 1)
    assert m.idx(2, 2) in m.pearl_tiles            # every visible tile spawns
    assert len(m.pearl_tiles) == 49
    ct.head_xy = (15, 15)                          # (2, 2) now well out of view
    ct.pearl_time = -1
    m.update(ct, 2)
    assert m.idx(2, 2) in m.pearl_tiles
    assert m.idx(15, 15) not in m.pearl_tiles      # seen, never spawns, no pearl


def test_dropped_pearl_leaves_once_seen_gone():
    ct = FakeCt(20, 20, head=(5, 5), pearl_time=-1)
    ct.pearls = {(7, 5)}                           # e.g. a dragon died here
    m = Map(20, 20)
    m.update(ct, 1)
    assert m.idx(7, 5) in m.pearl_tiles
    ct.pearls = set()
    m.update(ct, 2)
    assert m.idx(7, 5) not in m.pearl_tiles
    assert m.pearl_tiles == set()
