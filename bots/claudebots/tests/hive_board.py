"""Test boards for claudehive1 (CB_BOT=claudehive1): builds the protocol.Turn the engine
would send one dragon from a tests/fakes.py Board, and the View hive.view makes of it."""
from tests.fakes import Board, MapData
from hive import protocol
from hive.view import observe
from hive.world import WorldMap

KELP, PORTAL = 1, 2
N, E, S, W = 0, 1, 2, 3


def board(w: int = 16, h: int = 16) -> Board:
    """An open w x h board with no dragons."""
    return Board(MapData(w, h))


def kelp(b: Board, x: int, y: int, d: int) -> None:
    """Kelp on side d of tile (x, y)."""
    b.m.set_edge(x, y, d, KELP)


def portal(b: Board, x: int, y: int, d: int, pid: int) -> None:
    """A portal edge with id pid on side d of tile (x, y)."""
    b.m.set_edge(x, y, d, PORTAL, pid)


def add(b: Board, did: int, team: int, coords) -> None:
    """A dragon (team 0 = A, 1 = B) with its body head first."""
    b.dragons[did] = (team, list(coords))


def turn_for(b: Board, did: int, round_num: int = 1, units: int | None = None,
             limit: int = 64) -> protocol.Turn:
    """The round block dragon `did` receives, as a protocol.Turn."""
    team, coords = b.dragons[did]
    t = protocol.Turn(did, "A" if team == 0 else "B", b.w, b.h, limit)
    t.round = round_num
    t.facing = Board.facing_of(coords, 0, b.w, b.h)
    t.length = len(coords)
    t.unit_count = units if units is not None else sum(1 for tm, _ in b.dragons.values() if tm == team)
    t.tile_lines, t.body_lines, t.edge_lines = b.protocol_lines(*coords[0])
    t.head_x, t.head_y = coords[0]
    return t


def view_for(b: Board, did: int, world: WorldMap | None = None, **kw):
    """(view, world) for dragon `did`; a fresh WorldMap unless one is given."""
    world = world or WorldMap(b.w, b.h)
    return observe(turn_for(b, did, **kw), world), world


def idx(b: Board, x: int, y: int) -> int:
    return (y % b.h) * b.w + x % b.w
