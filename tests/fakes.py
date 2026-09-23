"""Test doubles: a .map parser, a board model, and a fake helper Controller/Game that
serve real helper.Tile objects for a 7x7 window, exactly as the engine would.

Only the window *contents* are simulated (tiles, edges, pearls, dragon parts);
there is no physics. Tests move dragons by editing `Board.dragons` directly.
"""
from __future__ import annotations

import helper
from helper import Direction, DragonPart, Edge, EdgeType, Position, Team, Tile

VISION = 3
DIR_BY_LETTER = {"N": Direction.NORTH, "E": Direction.EAST, "S": Direction.SOUTH, "W": Direction.WEST}
LETTERS = "NESW"


class MapData:
    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.name = ""
        self.symmetry = None
        self.gaps: dict[tuple[int, int], tuple[int, int]] = {}          # (x, y) -> (min, max)
        self.edges: dict[tuple[int, int, int], tuple[int, int]] = {}    # (x, y, d) -> (kind, pid)
        self.dragons: list[tuple[int, list[tuple[int, int]]]] = []      # (team, [(x, y) head first])

    def edge_at(self, x: int, y: int, d: int) -> tuple[int, int]:
        """(kind, pid) of the edge on side d of tile (x, y); kind 0 open, 1 kelp, 2 portal."""
        return self.edges.get((x % self.w, y % self.h, d), (0, -1))

    def set_edge(self, x: int, y: int, d: int, kind: int, pid: int = -1) -> None:
        """Sets one physical edge on both tiles that share it."""
        x, y = x % self.w, y % self.h
        dx, dy = [(0, -1), (1, 0), (0, 1), (-1, 0)][d]
        self.edges[(x, y, d)] = (kind, pid)
        self.edges[((x + dx) % self.w, (y + dy) % self.h, (d + 2) & 3)] = (kind, pid)


def parse_map(path: str) -> MapData:
    """Parses the official .map format (see documentation/official/map-files.md)."""
    m = None
    raw_edges: dict[int, tuple[int, int]] = {}
    with open(path) as f:
        for line in f:
            parts = line.split()
            if not parts:
                continue
            key = parts[0]
            if key == "MAP":
                m = MapData(int(parts[1]), int(parts[2]))
            elif key == "MAP_NAME":
                m.name = " ".join(parts[1:])
            elif key == "SYMMETRY":
                m.symmetry = parts[1]
            elif key == "TILE":
                m.gaps[(int(parts[1]), int(parts[2]))] = (int(parts[3]), int(parts[4]))
            elif key == "EDGE":
                raw_edges[int(parts[1])] = (int(parts[2]), int(parts[3]))
            elif key == "DRAGON":
                team = int(parts[1])
                count = int(parts[2])
                coords = [(int(parts[3 + 2 * i]), int(parts[4 + 2 * i])) for i in range(count)]
                m.dragons.append((team, coords))
    if m is None:
        raise ValueError(f"{path}: no MAP line")
    stride = m.w + 1
    for index, (kind, pid) in raw_edges.items():
        if kind == 0:
            continue
        r, c = divmod(index, stride)
        if r % 2 == 0:           # horizontal row r//2: north side of tile row r//2 (row h = south of last)
            row = r // 2
            if c >= m.w:
                continue
            if row < m.h:
                m.set_edge(c, row, 0, kind, pid)
            else:
                m.set_edge(c, m.h - 1, 2, kind, pid)
        else:                    # vertical row: west side of tile column c (c == w: east of last column)
            row = (r - 1) // 2
            if c < m.w:
                m.set_edge(c, row, 3, kind, pid)
            else:
                m.set_edge(m.w - 1, row, 1, kind, pid)
    return m


class Board:
    """Mutable state used to render windows: pearls, countdowns and dragon bodies."""

    def __init__(self, m: MapData):
        self.m = m
        self.w, self.h = m.w, m.h
        self.pearls: set[tuple[int, int]] = set()
        self.countdown: dict[tuple[int, int], int] = {}    # default from gaps (min) or -1
        self.dragons: dict[int, tuple[int, list[tuple[int, int]]]] = {}   # id -> (team, coords head first)
        for i, (team, coords) in enumerate(m.dragons):
            self.dragons[i] = (team, list(coords))

    def pearl_time(self, x: int, y: int) -> int:
        if (x, y) in self.countdown:
            return self.countdown[(x, y)]
        gap = self.m.gaps.get((x, y))
        if gap is None or gap[1] == 0:
            return -1
        return gap[0]

    @staticmethod
    def facing_of(coords: list[tuple[int, int]], i: int, w: int, h: int) -> str:
        """Head: direction from first body segment to head. Body: direction to the next segment towards the head."""
        if len(coords) == 1:
            return "N"
        a, b = (coords[1], coords[0]) if i == 0 else (coords[i], coords[i - 1])
        dx, dy = (b[0] - a[0]) % w, (b[1] - a[1]) % h
        if dx == 1:
            return "E"
        if dx == w - 1:
            return "W"
        if dy == 1:
            return "S"
        return "N"

    def parts(self) -> dict[tuple[int, int], DragonPart]:
        out = {}
        for did, (team, coords) in self.dragons.items():
            for i, (x, y) in enumerate(coords):
                out[(x, y)] = DragonPart(Position(x, y), did, Team.A if team == 0 else Team.B,
                                         DIR_BY_LETTER[self.facing_of(coords, i, self.w, self.h)], i == 0)
        return out

    def window(self, hx: int, hy: int) -> list[Tile]:
        parts = self.parts()
        tiles = []
        for dy in range(-VISION, VISION + 1):
            for dx in range(-VISION, VISION + 1):
                x, y = (hx + dx) % self.w, (hy + dy) % self.h
                edges = []
                for d in range(4):
                    kind, pid = self.m.edge_at(x, y, d)
                    edges.append(Edge(d in (0, 2), EdgeType(kind), pid))
                tiles.append(Tile(Position(x, y), parts.get((x, y)), self.pearl_time(x, y),
                                  (x, y) in self.pearls, tuple(edges)))
        return tiles


class FakeGame:
    def __init__(self, w: int, h: int, round_num: int = 1, unit_limit: int = 64):
        self.width, self.height = w, h
        self.round_num = round_num
        self.unit_limit = unit_limit

    def get_round_num(self):
        return self.round_num

    def get_map_size(self):
        return self.width, self.height

    def get_unit_limit(self):
        return self.unit_limit


class FakeController:
    """Serves the window of dragon `dragon_id` from the board."""

    def __init__(self, board: Board, dragon_id: int, sonar: list[int] | None = None):
        self.board = board
        self.dragon_id = dragon_id
        self.sonar = list(sonar or [])
        team, coords = board.dragons[dragon_id]
        self.team = Team.A if team == 0 else Team.B
        self.unit_count = sum(1 for t, _ in board.dragons.values() if t == team)

    def _coords(self):
        return self.board.dragons[self.dragon_id][1]

    def get_id(self):
        return self.dragon_id

    def get_team(self):
        return self.team

    def get_length(self):
        return len(self._coords())

    def get_unit_count(self):
        return self.unit_count

    def get_dir(self):
        c = self._coords()
        return DIR_BY_LETTER[Board.facing_of(c, 0, self.board.w, self.board.h)]

    def get_position(self):
        x, y = self._coords()[0]
        return Position(x, y)

    def get_tiles(self):
        x, y = self._coords()[0]
        return self.board.window(x, y)

    def get_sonar_messages(self):
        return list(self.sonar)


def make_game(board: Board, round_num: int = 1) -> FakeGame:
    game = FakeGame(board.w, board.h, round_num)
    helper.game = game    # Position.add_dir needs it, if anything calls it
    return game
