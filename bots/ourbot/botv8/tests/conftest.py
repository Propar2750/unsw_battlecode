"""Test scaffolding for bots/ourbot/botv8.

Puts the bot directory on sys.path (modules import flat: `import helper`) and
provides FakeCt, a stand-in for helper.Controller that builds the 7x7 window
from a dict board and doubles as a tiny "engine" for multi-turn tests. Autouse
fixtures empty the shared enemy table (enemy_length.enemies), the sonar memory
(intel.board), the pearl veto (pearls.veto), the pearl claims (pearls.claimed,
the same dict as intel.claimed) and the endgame merge target
(communication.merge_target) around every test.
"""
import os
import sys

BOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BOT_DIR not in sys.path:
    sys.path.insert(0, BOT_DIR)

import pytest  # noqa: E402

import communication  # noqa: E402
import enemy_length  # noqa: E402
import intel  # noqa: E402
from helper import Direction, DragonPart, Edge, EdgeType, Position, Team, Tile  # noqa: E402

DIRS = [Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST]   # by int N=0 E=1 S=2 W=3
OFF = [(0, -1), (1, 0), (0, 1), (-1, 0)]
_EMPTY_H = Edge(True, EdgeType.EMPTY)
_EMPTY_V = Edge(False, EdgeType.EMPTY)


@pytest.fixture(autouse=True)
def fresh_enemy_table():
    """Every test starts with an empty shared enemy table (enemy_length.enemies), so no
    test sees lengths another test left behind."""
    enemy_length.enemies.table.clear()
    yield
    enemy_length.enemies.table.clear()


@pytest.fixture(autouse=True)
def fresh_intel():
    """Every test starts with an empty sonar memory (intel.board): no queen position or
    enemy report left behind by another test."""
    intel.board.reset()
    yield
    intel.board.reset()


@pytest.fixture(autouse=True)
def fresh_pearl_veto():
    """Every test starts with an empty pearl veto (pearls.veto): any test that runs
    find_nearest_pearl (directly or via normal_turn / queen_turn) may write it, and a
    later find_remembered_pearl would skip those tiles."""
    import pearls   # not at the top: test_lazy_imports imports conftest and checks pearls stays unloaded
    pearls.veto.clear()
    yield
    pearls.veto.clear()


@pytest.fixture(autouse=True)
def fresh_pearl_claims():
    """Every test starts with no pearl claimed (pearls.claimed): any test that runs
    intel.board.update on a claim word writes it, and a later pearl search would skip
    those tiles. The dict lives in intel (pearls.claimed is the same one), so this
    doesn't import pearls (test_lazy_imports)."""
    intel.claimed.clear()
    yield
    intel.claimed.clear()


@pytest.fixture(autouse=True)
def fresh_merge_target():
    """Every test starts with no endgame merge target (communication.merge_target):
    intel.board.send relays it in the endgame (spec docs/specs/2026-10-03-merge-v2.md §2),
    so a target left behind by another test would change what a dragon sends."""
    communication.merge_target.best = None
    yield
    communication.merge_target.best = None


def dir_between(a, b, w, h):
    """Direction int d such that one wrapped step from a in d lands on b, else None."""
    for d, (dx, dy) in enumerate(OFF):
        if ((a[0] + dx) % w, (a[1] + dy) % h) == tuple(b):
            return d
    return None


class FakeCt:
    """helper.Controller stand-in. Board state is plain dicts/sets the test edits directly."""

    def __init__(self, w, h, head, length=3, dragon_id=0, team=Team.A,
                 heading=Direction.NORTH, pearl_time=5):
        self.w, self.h = w, h
        self.head_xy = tuple(head)
        self.length = length
        self.dragon_id = dragon_id
        self.team = team
        self.heading = heading
        self.pearl_time = pearl_time
        self.parts = {}       # (x, y) -> (dragon_id, Team, Direction, is_head)
        self.pearls = set()   # (x, y)
        self.kelp = set()     # (x, y, d): the edge on side d of tile (x, y); either side works
        self.portals = {}     # (x, y, d) -> portal id; either side works
        self.logs = []        # output_log lines
        self.sent = []        # raw commands make_move/make_moves/do_split would print
        self.unit_count = 1   # our team's dragons; can_split needs unit_count < unit_limit
        self.unit_limit = 10
        self.sonar_in = []    # u64 words get_sonar_messages returns

    # --- helper.Controller API used by botv5 ---
    def get_id(self):
        return self.dragon_id

    def get_team(self):
        return self.team

    def get_length(self):
        return self.length

    def get_unit_count(self):
        return self.unit_count

    def get_dir(self):
        return self.heading

    def get_position(self):
        return Position(*self.head_xy)

    def output_log(self, *msg):
        self.logs.append(" ".join(str(x) for x in msg))

    def make_move(self, d):
        self.sent.append("MOVE " + d.value)

    def make_moves(self, dirs):
        self.sent.append("MOVE " + "".join(d.value for d in dirs))

    def can_split(self, child_size):
        return 2 <= child_size and self.length - child_size >= 2 and self.unit_count < self.unit_limit

    def do_split(self, k):
        self.sent.append(f"SPLIT {k}")

    def get_sonar_messages(self):
        return list(self.sonar_in)

    def send_sonar(self, d, word):
        self.sent.append(f"SONAR {d.value} {word}")
        return True

    def _edge(self, x, y, d):
        dx, dy = OFF[d]
        other = ((x + dx) % self.w, (y + dy) % self.h, (d + 2) & 3)
        horizontal = d in (0, 2)
        for key in ((x, y, d), other):
            if key in self.kelp:
                return Edge(horizontal, EdgeType.KELP)
            if key in self.portals:
                return Edge(horizontal, EdgeType.PORTAL, self.portals[key])
        return _EMPTY_H if horizontal else _EMPTY_V

    def get_tiles(self):
        """The 49 tiles around the head, row by row from the top left, wrapped."""
        hx, hy = self.head_xy
        out = []
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                x, y = (hx + dx) % self.w, (hy + dy) % self.h
                part = None
                if (x, y) in self.parts:
                    pid, team, facing, is_head = self.parts[(x, y)]
                    part = DragonPart(Position(x, y), pid, team, facing, is_head)
                edges = tuple(self._edge(x, y, d) for d in range(4))
                out.append(Tile(Position(x, y), part, self.pearl_time, (x, y) in self.pearls, edges))
        return out

    # --- test conveniences: the "engine" ---
    def place(self, xys, dragon_id, team, heading=None, facings=None):
        """Put a dragon on the board. xys is head first. A body segment faces the
        previous tile (towards the head); pass facings={(x, y): Direction} for
        segments that aren't grid neighbours (portal crossings)."""
        facings = facings or {}
        xys = [tuple(p) for p in xys]
        for i, xy in enumerate(xys):
            if xy in facings:
                facing = facings[xy]
            elif i == 0:
                if heading is not None:
                    facing = heading
                else:
                    d = dir_between(xys[1], xy, self.w, self.h)
                    facing = DIRS[d] if d is not None else Direction.NORTH
            else:
                d = dir_between(xy, xys[i - 1], self.w, self.h)
                if d is None:
                    raise ValueError(f"{xy} -> {xys[i-1]} not neighbours; pass facings")
                facing = DIRS[d]
            self.parts[xy] = (dragon_id, team, facing, i == 0)

    def set_body(self, xys, heading=None, facings=None):
        """Replace our own dragon: head at xys[0], length len(xys), heading derived unless given."""
        self.parts = {k: v for k, v in self.parts.items() if v[0] != self.dragon_id}
        self.place(xys, self.dragon_id, self.team, heading, facings)
        self.head_xy = tuple(xys[0])
        self.length = len(xys)
        self.heading = self.parts[self.head_xy][2]
