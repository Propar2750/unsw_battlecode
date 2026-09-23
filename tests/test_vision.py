from pathlib import Path

import pytest

from cb import geometry as g
from cb.vision import observe
from cb.world import EDGE_KELP, EDGE_OPEN, NBR_BLOCKED, SPAWN_NEVER, SPAWN_YES, WorldMap, part_is_head, part_is_mine
from tests.conftest import ROOT
from tests.fakes import Board, FakeController, make_game, parse_map


def test_observe_arena_writes_static_and_dynamic_layers():
    m = parse_map(str(ROOT / "maps" / "arena.map"))
    board = Board(m)
    board.pearls.add((4, 5))
    ct = FakeController(board, 0)
    game = make_game(board, round_num=7)
    world = WorldMap(m.w, m.h)
    snap = observe(ct, game, world)

    assert snap.round == 7 and snap.my_id == 0 and snap.my_team == "A"
    assert snap.head == g.idx_of(3, 5, m.w) and snap.length == 3 and snap.facing == g.E
    assert len(snap.visible) == 49 and world.seen_tiles == 49
    # our own three parts plus none of the enemy (it is at x=7..9, outside 3..9? head x=7 is within 3 of x=3? no: 4 away)
    mine = [p for p in snap.parts if p.is_mine]
    assert len(mine) == 3 and sum(p.is_head for p in mine) == 1
    # pearl and countdown
    pearl_idx = g.idx_of(4, 5, m.w)
    assert world.pearl[pearl_idx] == 1 and world.probable_pearl(pearl_idx, 7)
    assert world.spawns[pearl_idx] == SPAWN_YES and world.next_spawn[pearl_idx] == 7 + 8
    # arena border tiles (x=0 or y=0) never spawn and are ringed by kelp
    border = g.idx_of(0, 5, m.w)
    assert world.spawns[border] == SPAWN_NEVER and world.next_spawn[border] == -1
    assert world.dest(g.idx_of(0, 5, m.w), g.W) == NBR_BLOCKED   # the wrap boundary is sealed with kelp
    assert world.edge[g.idx_of(1, 5, m.w) * 4 + g.E] == EDGE_OPEN
    # occupancy packed with team and head bits
    head_occ = world.occ[snap.head]
    assert part_is_mine(head_occ) and part_is_head(head_occ)


def test_observe_sees_enemy_parts_and_wraps_window():
    m = parse_map(str(ROOT / "maps" / "arena.map"))
    board = Board(m)
    board.dragons[1] = (1, [(6, 5), (7, 5), (8, 5)])   # enemy head now 3 east of ours
    ct = FakeController(board, 0)
    game = make_game(board, round_num=1)
    world = WorldMap(m.w, m.h)
    snap = observe(ct, game, world)
    enemy = [p for p in snap.parts if not p.is_mine]
    assert len(enemy) == 1 and enemy[0].is_head and enemy[0].facing == g.W
    assert enemy[0].idx == g.idx_of(6, 5, m.w)
    # window around (3,5) spans x=0..6 which includes wrap? no: 3-3=0. Move head to (1,5): x=-2..4 wraps to 9,10
    board.dragons[0] = (0, [(1, 5), (2, 5), (3, 5)])
    snap = observe(ct, game, world)
    assert g.idx_of(9, 5, m.w) in snap.visible and g.idx_of(10, 5, m.w) in snap.visible


def test_observe_repeated_turns_only_write_edges_once():
    m = parse_map(str(ROOT / "maps" / "default_small.map"))
    board = Board(m)
    ct = FakeController(board, 0)
    game = make_game(board, 1)
    world = WorldMap(m.w, m.h)
    observe(ct, game, world)
    before = list(world.nbr)
    game.round_num = 2
    observe(ct, game, world)
    assert world.nbr == before


class _TilesOnly(FakeController):
    """The same window served only as Board.window's Tile objects (no protocol lines)."""
    vision = None

    def get_tiles(self):
        x, y = self._coords()[0]
        return self.board.window(x, y)


def _world_state(world):
    return (world.edge, world.portal_id, world.nbr, world.spawns, world.last_seen, world.pearl,
            world.next_spawn, world.occ, world.occ_seen, world.portals, world.seen_tiles)


def _snap_state(snap):
    return (snap.round, snap.my_id, snap.my_team, snap.length, snap.unit_count, snap.unit_limit,
            snap.facing, snap.head, snap.visible, snap.sonar, snap.w, snap.h,
            [(p.idx, p.dragon_id, p.is_mine, p.is_head, p.facing) for p in snap.parts])


@pytest.mark.parametrize("map_name", ["arena", "default", "queen_of_spades", "trophy", "help"])
def test_line_reader_matches_the_tile_reader(map_name):
    """observe() reads the helper's raw lines; it must write exactly what the Tile-object
    reader writes, over several turns and head positions (portals and wrap included)."""
    from cb.vision import _observe_tiles
    m = parse_map(str(ROOT / "maps" / f"{map_name}.map"))
    board = Board(m)
    for x, y in [(1, 1), (m.w // 2, m.h // 2), (m.w - 2, 3)]:
        board.pearls.add((x, y))
    worlds = [WorldMap(m.w, m.h) for _ in range(3)]
    ids = sorted(board.dragons)
    for rnd, (hx, hy) in enumerate([(0, 0), (m.w // 2, m.h // 2), (m.w - 1, m.h - 1), (3, m.h - 2)], start=1):
        for did in ids:
            team, coords = board.dragons[did]
            dx, dy = coords[0][0] - hx, coords[0][1] - hy
            board.dragons[did] = (team, [((cx - dx) % m.w, (cy - dy) % m.h) for cx, cy in coords])
            hx, hy = (hx + 5) % m.w, (hy + 2) % m.h
        for did in ids:
            game = make_game(board, round_num=rnd)
            snaps = [observe(FakeController(board, did), game, worlds[0]),
                     _observe_tiles(FakeController(board, did), game, worlds[1]),
                     _observe_tiles(_TilesOnly(board, did), game, worlds[2])]
            assert _snap_state(snaps[0]) == _snap_state(snaps[1]) == _snap_state(snaps[2])
            assert _world_state(worlds[0]) == _world_state(worlds[1]) == _world_state(worlds[2])
    if map_name == "queen_of_spades":
        assert worlds[0].portals       # the portal path was exercised
