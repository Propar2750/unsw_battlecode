from cb import geometry as g
from cb.world import (EDGE_KELP, EDGE_OPEN, EDGE_PORTAL, NBR_BLOCKED, NBR_UNLINKED,
                      SPAWN_NEVER, SPAWN_UNKNOWN, SPAWN_YES, WorldMap, pack_part,
                      part_facing, part_id, part_is_head, part_is_mine)


def test_fresh_world_is_optimistic_and_unknown():
    w = WorldMap(4, 3)
    assert w.n == 12 and len(w.nbr) == 48
    for idx in range(w.n):
        for d in g.DIRS:
            assert w.dest(idx, d) == g.step(idx, d, 4, 3)
            assert w.passable(idx, d)
    assert w.spawns == [SPAWN_UNKNOWN] * 12
    assert w.known_fraction() == 0


def test_kelp_blocks_both_sides_and_is_idempotent():
    w = WorldMap(5, 5)
    a = g.idx_of(2, 2, 5)
    b = g.step(a, g.E, 5, 5)
    w.set_edge(a, g.E, EDGE_KELP)
    assert w.dest(a, g.E) == NBR_BLOCKED and w.dest(b, g.W) == NBR_BLOCKED
    assert w.edge[a * 4 + g.E] == EDGE_KELP and w.edge[b * 4 + g.W] == EDGE_KELP
    w.set_edge(b, g.W, EDGE_OPEN)      # contradiction: first value wins
    assert w.dest(a, g.E) == NBR_BLOCKED
    w.set_edge(-1, g.E, EDGE_KELP)     # off-map: ignored
    w.set_edge(a, g.N, 0)              # unknown kind: ignored
    assert w.edge[a * 4 + g.N] == 0


def test_kelp_on_the_map_border_wraps():
    w = WorldMap(4, 4)
    top = g.idx_of(1, 0, 4)
    bottom = g.idx_of(1, 3, 4)
    w.set_edge(top, g.N, EDGE_KELP)
    assert w.dest(bottom, g.S) == NBR_BLOCKED


def test_portal_links_all_four_slots_vertical():
    # A|B at x=1..2 y=1, C|D at x=5..6 y=3, id 7
    w = WorldMap(8, 6)
    A, B = g.idx_of(1, 1, 8), g.idx_of(2, 1, 8)
    C, D = g.idx_of(5, 3, 8), g.idx_of(6, 3, 8)
    w.set_edge(A, g.E, EDGE_PORTAL, 7)
    assert w.dest(A, g.E) == NBR_UNLINKED and w.dest(B, g.W) == NBR_UNLINKED
    assert not w.passable(A, g.E)
    w.set_edge(D, g.W, EDGE_PORTAL, 7)   # seen from the other side this time
    assert w.dest(A, g.E) == D
    assert w.dest(D, g.W) == A
    assert w.dest(C, g.E) == B
    assert w.dest(B, g.W) == C
    assert w.portal_id[A * 4 + g.E] == 7 and w.portal_id[C * 4 + g.E] == 7


def test_portal_links_horizontal_pair():
    w = WorldMap(6, 8)
    A, B = g.idx_of(2, 1, 6), g.idx_of(2, 2, 6)   # A above B
    C, D = g.idx_of(4, 5, 6), g.idx_of(4, 6, 6)   # C above D
    w.set_edge(B, g.N, EDGE_PORTAL, 3)
    w.set_edge(C, g.S, EDGE_PORTAL, 3)
    assert w.dest(A, g.S) == D and w.dest(D, g.N) == A
    assert w.dest(C, g.S) == B and w.dest(B, g.N) == C


def test_portal_third_end_ignored_and_mismatched_orientation_refused():
    w = WorldMap(8, 8)
    w.set_edge(g.idx_of(1, 1, 8), g.E, EDGE_PORTAL, 1)
    w.set_edge(g.idx_of(5, 5, 8), g.E, EDGE_PORTAL, 1)
    linked = w.dest(g.idx_of(1, 1, 8), g.E)
    w.set_edge(g.idx_of(3, 3, 8), g.E, EDGE_PORTAL, 1)   # third end: ignored
    assert w.dest(g.idx_of(1, 1, 8), g.E) == linked
    w2 = WorldMap(8, 8)
    w2.set_edge(g.idx_of(1, 1, 8), g.E, EDGE_PORTAL, 2)
    w2.set_edge(g.idx_of(5, 5, 8), g.S, EDGE_PORTAL, 2)   # different orientation: never link
    assert w2.dest(g.idx_of(1, 1, 8), g.E) == NBR_UNLINKED
    assert w2.dest(g.idx_of(5, 5, 8), g.S) == NBR_UNLINKED


def test_observe_tile_dynamic_layer_and_probable_pearl():
    w = WorldMap(5, 5)
    w.observe_tile(7, now=10, has_pearl=False, pearl_in=3, packed_part=0)
    assert w.last_seen[7] == 10 and w.next_spawn[7] == 13 and w.spawns[7] == SPAWN_YES
    assert not w.probable_pearl(7, 10)
    assert not w.probable_pearl(7, 12)
    assert w.probable_pearl(7, 13)          # a spawn attempt has happened since we looked
    w.observe_tile(7, now=13, has_pearl=False, pearl_in=9, packed_part=0)
    assert not w.probable_pearl(7, 13)      # we looked again and it was empty
    w.observe_tile(8, now=13, has_pearl=True, pearl_in=4, packed_part=0)
    assert w.probable_pearl(8, 15)
    w.clear_pearl(8)
    assert not w.probable_pearl(8, 15)
    assert w.probable_pearl(8, 20)          # but a spawn attempt at 17 makes it probable again
    w.observe_tile(9, now=1, has_pearl=False, pearl_in=-1, packed_part=0)
    assert w.spawns[9] == SPAWN_NEVER and w.next_spawn[9] == -1
    assert not w.probable_pearl(9, 500)
    assert not w.probable_pearl(3, 500)     # never seen
    assert w.seen_tiles == 3
    w.observe_tile(99, 1, False, 1, 0)       # off-map: ignored
    assert w.seen_tiles == 3


def test_pack_part_roundtrip():
    p = pack_part(True, False, g.W, 37)
    assert p & 1 and part_is_mine(p) and not part_is_head(p)
    assert part_facing(p) == g.W and part_id(p) == 37
    q = pack_part(False, True, g.N, 0)
    assert not part_is_mine(q) and part_is_head(q) and part_id(q) == 0 and q != 0
