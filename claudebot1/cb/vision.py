"""The only module that reads the official helper's objects.

`observe(ct, game, world)` converts the 7x7 window into plain ints, writes the
static and dynamic layers of the WorldMap, and returns a Snapshot of this turn.
Everything downstream works on the Snapshot and the WorldMap, never on helper types,
so every other module can be unit-tested without the helper.
"""
from .geometry import LETTER_TO_DIR
from .world import EDGE_KELP, EDGE_OPEN, EDGE_PORTAL, EDGE_UNKNOWN, WorldMap, pack_part

# helper.EdgeType values -> world edge kinds
_EDGE_KIND = {0: EDGE_OPEN, 1: EDGE_KELP, 2: EDGE_PORTAL}


class Part:
    """One visible dragon segment as plain ints."""
    __slots__ = ("idx", "dragon_id", "is_mine", "is_head", "facing")

    def __init__(self, idx: int, dragon_id: int, is_mine: bool, is_head: bool, facing: int):
        self.idx = idx
        self.dragon_id = dragon_id
        self.is_mine = is_mine
        self.is_head = is_head
        self.facing = facing

    def __repr__(self) -> str:
        return f"Part(idx={self.idx}, id={self.dragon_id}, mine={self.is_mine}, head={self.is_head}, f={self.facing})"


class Snapshot:
    """Everything about this turn that is not map memory."""
    __slots__ = ("round", "my_id", "my_team", "length", "unit_count", "unit_limit",
                 "facing", "head", "parts", "visible", "sonar", "w", "h")

    def __init__(self, round_num: int, my_id: int, my_team: str, length: int, unit_count: int,
                 unit_limit: int, facing: int, head: int, parts: list, visible: list,
                 sonar: list, w: int, h: int):
        self.round = round_num
        self.my_id = my_id
        self.my_team = my_team
        self.length = length
        self.unit_count = unit_count
        self.unit_limit = unit_limit
        self.facing = facing
        self.head = head
        self.parts = parts          # list[Part] in the window, ours included
        self.visible = visible      # list[int] tile indices in the window (49, may repeat on tiny maps)
        self.sonar = sonar          # list[int] messages received this turn
        self.w = w
        self.h = h


def _edge_kind(edge) -> int:
    try:
        return _EDGE_KIND.get(edge.get_edge_type().value, EDGE_UNKNOWN)
    except AttributeError:
        return EDGE_UNKNOWN


def observe(ct, game, world: WorldMap) -> Snapshot:
    """Reads this turn's window into `world` and returns the Snapshot.

    Edge cases: a tile whose helper object is malformed is skipped rather than fatal;
    edges already known are not re-written (the map is static); a window larger than
    the map (tiny maps) simply observes the same tile more than once.
    """
    w, h = world.w, world.h
    now = game.get_round_num()
    my_id = ct.get_id()
    my_team = ct.get_team().value
    parts: list[Part] = []
    visible: list[int] = []
    part_at: dict[int, int] = {}

    tiles = ct.get_tiles()
    # first pass: dragon parts, so occupancy can be written with the tile
    for tile in tiles:
        dp = tile.get_dragon()
        if dp is None:
            continue
        pos = tile.get_position()
        idx = pos.y * w + pos.x
        is_mine = dp.get_team().value == my_team
        facing = LETTER_TO_DIR.get(dp.get_dir().value, 0)
        parts.append(Part(idx, dp.get_id(), is_mine, dp.is_head(), facing))
        part_at[idx] = pack_part(is_mine, dp.is_head(), facing, dp.get_id())

    edge_known = world.edge
    set_edge = world.set_edge
    for tile in tiles:
        pos = tile.get_position()
        idx = pos.y * w + pos.x
        visible.append(idx)
        world.observe_tile(idx, now, tile.has_pearl(), tile.get_pearl_time(), part_at.get(idx, 0))
        base = idx * 4
        edges = tile._edges  # (N, E, S, W) in helper order; avoids 4 method calls per tile
        for d in range(4):
            if edge_known[base + d] == EDGE_UNKNOWN:
                e = edges[d]
                kind = _EDGE_KIND.get(e.edge_type.value, EDGE_UNKNOWN)
                if kind != EDGE_UNKNOWN:
                    set_edge(idx, d, kind, e.portal_id)

    hp = ct.get_position()
    head = hp.y * w + hp.x
    return Snapshot(now, my_id, my_team, ct.get_length(), ct.get_unit_count(),
                    game.get_unit_limit(), LETTER_TO_DIR.get(ct.get_dir().value, 0), head,
                    parts, visible, ct.get_sonar_messages(), w, h)
