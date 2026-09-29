"""The engine's wire protocol, read directly: a light stand-in for the official helper.

main.py uses this module instead of helper.py because importing the helper costs ~12M
points in the judge (its three Enum classes and their lookup tables), an eighth of the
first turn's 100M. The protocol page says the helper "only parses and prints this
format and may be replaced". This module reads exactly the lines helper.init and
helper.update read (documentation/official/protocol.md) and keeps the 7x7 window as
the raw lines, which vision.observe_turn parses. Nothing is parsed that no one reads.

The official helper stays the reference: tests feed the same text to both and check
that vision produces the same Snapshot and the same world writes.
"""
import sys

VISION_SIZE = 7                          # the window is 7x7 around the head
_TILE_LINES = VISION_SIZE * VISION_SIZE
_EDGE_LINES = 2 * VISION_SIZE + 1        # 8 rows of horizontal edges, then 7 rows of vertical ones


class Turn:
    """What the engine sent: the init block (fixed for the process) and the latest round
    block. Plain values; the window stays as the protocol's text lines."""
    __slots__ = ("dragon_id", "team", "width", "height", "unit_limit",
                 "round", "facing", "length", "unit_count", "sonar", "echoes",
                 "tile_lines", "body_lines", "edge_lines", "head_x", "head_y")

    def __init__(self, dragon_id: int, team: str, width: int, height: int, unit_limit: int):
        self.dragon_id = dragon_id
        self.team = team                 # "A" or "B"
        self.width = width
        self.height = height
        self.unit_limit = unit_limit
        self.round = 0
        self.facing = "N"                # the head's heading, a letter of NESW
        self.length = 3
        self.unit_count = 1
        self.sonar: list[int] = []
        self.echoes = None               # (kelp, ally, ally head, enemy, enemy head) once on protocol 3
        self.tile_lines: list[str] = []  # 49 x "x y hasPearl pearlIn", row by row from the top left
        self.body_lines: list[str] = []  # "team id x y facing isHead" per dragon part in view
        self.edge_lines: list[str] = []  # 8 rows of 7 horizontal edges, then 7 rows of 8 vertical
        self.head_x = 0
        self.head_y = 0


def init(read=None) -> Turn:
    """Reads the init block (ID, TEAM, MAP, UNIT_LIMIT), as helper.init does."""
    read = read or sys.stdin.readline
    dragon_id = int(read().split()[1])
    team = read().split()[1]
    _, width, height = read().split()
    unit_limit = int(read().split()[1])
    return Turn(dragon_id, team, int(width), int(height), unit_limit)


def update(turn: Turn, read=None) -> bool:
    """Reads the next round block into `turn`, as helper.update does. Returns False once
    the game is over (ENDGAME); raises EOFError if the input ends mid-game.

    Protocol 3 (claudeswarm1 replies with PROTOCOL 3 every turn, see end_turn): sonar
    values are u64 and an `ECHOES k a ah e eh` line follows the messages; it is read
    into turn.echoes when present (else None), so both versions parse."""
    read = read or sys.stdin.readline
    first = read()
    while first == "\n":
        first = read()
    if first == "":
        raise EOFError("unexpected end of controller input")
    if first.startswith("ENDGAME"):
        return False
    turn.round = int(first.split()[1])
    turn.facing = read().split()[1]
    turn.length = int(read().split()[1])
    turn.unit_count = int(read().split()[1])
    num_sonar = int(read().split()[1])
    turn.sonar = [int(read()) for _ in range(num_sonar)]
    line = read()
    if line.startswith("ECHOES"):
        # protocol 3 (after a reply with PROTOCOL 3): five echo counts before the tiles
        turn.echoes = tuple(map(int, line.split()[1:6]))
        turn.tile_lines = [read() for _ in range(_TILE_LINES)]
    else:
        turn.echoes = None
        turn.tile_lines = [line] + [read() for _ in range(_TILE_LINES - 1)]
    num_parts = int(read().split()[1])
    turn.body_lines = [read() for _ in range(num_parts)]
    turn.edge_lines = [read() for _ in range(_EDGE_LINES)]
    x, y, _, _ = turn.tile_lines[_TILE_LINES // 2].split()   # the middle tile is the head
    turn.head_x, turn.head_y = int(x), int(y)
    return True


def end_turn() -> None:
    """Ends the turn and flushes everything printed, as helper.end_turn does, asking for
    protocol 3 (64-bit sonar values and echoes, documentation/official/protocol-upgrade.md)."""
    print("PROTOCOL 3\nENDTURN", flush=True)
