"""cb.protocol reads the engine's text exactly as the official helper does, and main's
emergency move works from the raw lines alone."""
import io

import pytest

import helper
from cb import geometry as g
from cb import protocol
from cb.vision import observe, observe_turn
from cb.world import WorldMap
from tests.conftest import ROOT
from tests.fakes import Board, FakeController, make_game, parse_map


def turn_text(board: Board, dragon_id: int, round_num: int, sonar=(), init=True) -> str:
    """The init block (optional) and one round block for `dragon_id`, as the engine sends them."""
    team, coords = board.dragons[dragon_id]
    hx, hy = coords[0]
    tiles, bodies, edges = board.protocol_lines(hx, hy)
    facing = Board.facing_of(coords, 0, board.w, board.h)
    out = []
    if init:
        out += [f"ID {dragon_id}\n", f"TEAM {'AB'[team]}\n", f"MAP {board.w} {board.h}\n", "UNIT_LIMIT 64\n"]
    out += ["\n", f"ROUND {round_num}\n", f"DIR {facing}\n", f"LENGTH {len(coords)}\n", "UNIT_COUNT 2\n",
            f"NUM_MSGS {len(sonar)}\n"] + [f"{m}\n" for m in sonar]
    out += tiles + [f"DRAGON_BODIES {len(bodies)}\n"] + bodies + edges
    return "".join(out)


def _state(snap, world):
    return ((snap.round, snap.my_id, snap.my_team, snap.length, snap.unit_count, snap.unit_limit,
             snap.facing, snap.head, snap.visible, snap.sonar,
             [(p.idx, p.dragon_id, p.is_mine, p.is_head, p.facing) for p in snap.parts]),
            (world.edge, world.nbr, world.portal_id, world.last_seen, world.pearl, world.next_spawn,
             world.occ, world.occ_seen, world.spawns, world.seen_tiles))


@pytest.mark.parametrize("map_name", ["arena", "queen_of_spades", "help"])
def test_protocol_turn_matches_the_official_helper(map_name):
    m = parse_map(str(ROOT / "maps" / f"{map_name}.map"))
    board = Board(m)
    board.pearls.add(board.dragons[0][1][0])
    text = turn_text(board, 0, 5, sonar=(7, 90210)) + turn_text(board, 0, 6, init=False) + "\nENDGAME\n"

    read = io.StringIO(text).readline
    turn = protocol.init(read)
    assert (turn.dragon_id, turn.team, turn.width, turn.height, turn.unit_limit) == (0, "A", m.w, m.h, 64)
    world_a = WorldMap(m.w, m.h)
    snaps_a = []
    while protocol.update(turn, read):
        snaps_a.append(_state(observe_turn(turn, world_a), world_a))

    # the official helper on the same text
    stdin = io.StringIO(text)
    old = helper.sys.stdin
    helper.sys.stdin = stdin
    try:
        ct, game = helper.init()
        world_b = WorldMap(m.w, m.h)
        snaps_b = []
        while helper.update(ct, game):
            snaps_b.append(_state(observe(ct, game, world_b), world_b))
    finally:
        helper.sys.stdin = old
    assert len(snaps_a) == 2 and snaps_a == snaps_b
    assert snaps_a[0][0][9] == [7, 90210]


def test_protocol_update_raises_at_end_of_input():
    read = io.StringIO("ID 1\nTEAM B\nMAP 10 12\nUNIT_LIMIT 3\n").readline
    turn = protocol.init(read)
    assert (turn.dragon_id, turn.team, turn.width, turn.height, turn.unit_limit) == (1, "B", 10, 12, 3)
    with pytest.raises(EOFError):
        protocol.update(turn, read)


def _emergency(board, dragon_id, capsys):
    import main
    read = io.StringIO(turn_text(board, dragon_id, 1)).readline
    turn = protocol.init(read)
    assert protocol.update(turn, read)
    main.emergency_move(turn)
    return capsys.readouterr().out.strip()


def test_emergency_move_avoids_kelp_and_bodies(capsys):
    m = parse_map(str(ROOT / "maps" / "arena.map"))
    board = Board(m)
    # head at (0, 0): the arena's border kelp is north and west of it, our body east
    board.dragons[0] = (0, [(0, 0), (1, 0), (2, 0)])
    assert m.edge_at(0, 0, g.N)[0] == 1 and m.edge_at(0, 0, g.W)[0] == 1
    assert _emergency(board, 0, capsys) == "MOVE S"
    board.dragons[1] = (1, [(0, 1), (0, 2), (0, 3)])      # an enemy fills the south as well
    assert _emergency(board, 0, capsys) == "MOVE W"        # nothing left: keep facing (west)
