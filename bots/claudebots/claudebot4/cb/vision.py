"""The only module that reads the game's view of this turn.

`observe_turn(turn, world)` (from a protocol.Turn, what main.py uses) and
`observe(ct, game, world)` (from the official helper's objects) convert the 7x7 window
into plain ints, write the static and dynamic layers of the WorldMap, and return a
Snapshot of this turn. When the world carries a symmetry.SymmetryTracker (world.sym),
it is updated at the end of every observation, and a tile whose static data was only
inferred from its mirror is checked against what is seen (WorldMap.confirm_tile_edges).
Everything downstream works on the Snapshot and the WorldMap,
never on protocol or helper types, so every other module can be unit-tested without them.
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


# protocol edge text -> world edge kind; any other text is a portal id
_TEXT_KIND = {".": EDGE_OPEN, "w": EDGE_KELP}
_PORTAL4 = (EDGE_PORTAL,) * 4
_NO_PIDS = (-1,) * 4
_SIZE = 7   # the window is 7x7 (helper.Constants.VISION_SIZE)


def observe_turn(turn, world: WorldMap) -> Snapshot:
    """Reads this turn's window from a protocol.Turn (the raw protocol lines main.py
    reads without the official helper) into `world` and returns the Snapshot.
    Same result as observe() on the helper objects built from the same input."""
    now = turn.round
    parts, visible = _read_lines(world, now, turn.team, turn.body_lines, turn.tile_lines,
                                 turn.edge_lines)
    return Snapshot(now, turn.dragon_id, turn.team, turn.length, turn.unit_count, turn.unit_limit,
                    LETTER_TO_DIR.get(turn.facing, 0), turn.head_y * world.w + turn.head_x,
                    parts, visible, list(turn.sonar), world.w, world.h)


def observe(ct, game, world: WorldMap) -> Snapshot:
    """Reads this turn's window from the official helper's objects into `world` and
    returns the Snapshot.

    Edge cases: a tile whose helper object is malformed is skipped rather than fatal;
    edges already known are not re-written (the map is static); a window larger than
    the map (tiny maps) simply observes the same tile more than once.

    The window is read from the raw protocol lines the helper keeps (ct.vision._tile_lines
    etc.), the same reader observe_turn uses, rather than from its Tile objects: building
    49 Tile, Position and Edge objects costs several million points in the judge. A
    controller without those lines (a test double) goes through the Tile objects; both
    readers produce the same Snapshot and the same writes into `world`.
    """
    vision = getattr(ct, "vision", None)
    if not getattr(vision, "_tile_lines", None):
        return _observe_tiles(ct, game, world)
    now = game.get_round_num()
    my_id = ct.get_id()
    my_team = ct.get_team().value
    parts, visible = _read_lines(world, now, my_team, vision._body_lines, vision._tile_lines,
                                 vision._edge_lines)
    return _snapshot(ct, game, world, now, my_id, my_team, parts, visible)


def _snapshot(ct, game, world: WorldMap, now: int, my_id: int, my_team: str, parts: list,
              visible: list) -> Snapshot:
    hp = ct.get_position()
    head = hp.y * world.w + hp.x
    return Snapshot(now, my_id, my_team, ct.get_length(), ct.get_unit_count(),
                    game.get_unit_limit(), LETTER_TO_DIR.get(ct.get_dir().value, 0), head,
                    parts, visible, ct.get_sonar_messages(), world.w, world.h)


def _read_lines(world: WorldMap, now: int, my_team: str, body_lines, tile_lines,
                edge_lines) -> tuple[list, list]:
    """Parses the window's protocol lines into `world`; returns (parts, visible).

    Formats: tiles "x y hasPearl pearlIn" row by row from the top left; dragon parts
    "team id x y facing isHead"; 8 rows of 7 horizontal edges (the north side of each
    row, then the south side of the last), then 7 rows of 8 vertical edges (the west
    side of each column, then the east side of the last), each "." open, "w" kelp or a
    portal id. Parts are listed in window order, as the Tile reader lists them.
    """
    w = world.w
    part_by_idx: dict[int, Part] = {}
    part_at: dict[int, int] = {}
    for line in body_lines:
        team, dragon_id, x, y, facing, is_head = line.split()
        idx = int(y) * w + int(x)
        dragon_id = int(dragon_id)
        is_mine = team == my_team
        is_head = is_head == "1"
        facing = LETTER_TO_DIR.get(facing, 0)
        part_by_idx[idx] = Part(idx, dragon_id, is_mine, is_head, facing)
        part_at[idx] = pack_part(is_mine, is_head, facing, dragon_id)

    nums = list(map(int, " ".join(tile_lines).split()))
    visible = [y * w + x for x, y in zip(nums[0::4], nums[1::4])]
    parts = [part_by_idx[idx] for idx in visible if idx in part_by_idx] if part_by_idx else []
    world.observe_tiles(visible, now, nums[2::4], nums[3::4], part_at)

    edge_known = world.edge
    mirrored = world.mirrored
    horizontal = vertical = None
    confirm = None
    for i, idx in enumerate(visible):
        base = idx * 4
        if EDGE_UNKNOWN not in edge_known[base:base + 4]:
            if mirrored[idx]:
                # inferred from the mirror, now in view: checked after this loop (rare)
                confirm = confirm or []
                confirm.append((i, idx))
            continue
        if horizontal is None:
            horizontal = " ".join(edge_lines[:_SIZE + 1]).split()
            vertical = " ".join(edge_lines[_SIZE + 1:]).split()
        west = i + i // _SIZE
        texts = (horizontal[i], vertical[west + 1], horizontal[i + _SIZE], vertical[west])
        kinds = list(map(_TEXT_KIND.get, texts, _PORTAL4))
        if EDGE_PORTAL in kinds:
            pids = [-1 if k != EDGE_PORTAL else int(t) for k, t in zip(kinds, texts)]
        else:
            pids = _NO_PIDS
        world.set_tile_edges(idx, kinds, pids)
    if confirm:
        horizontal = " ".join(edge_lines[:_SIZE + 1]).split()
        vertical = " ".join(edge_lines[_SIZE + 1:]).split()
        for i, idx in confirm:
            west = i + i // _SIZE
            texts = (horizontal[i], vertical[west + 1], horizontal[i + _SIZE], vertical[west])
            kinds = list(map(_TEXT_KIND.get, texts, _PORTAL4))
            pids = [-1 if k != EDGE_PORTAL else int(t) for k, t in zip(kinds, texts)]
            world.confirm_tile_edges(idx, kinds, pids)
    if world.sym is not None:
        world.sym.update(now, visible)
    return parts, visible


def _observe_tiles(ct, game, world: WorldMap) -> Snapshot:
    """observe() from the helper's Tile objects (ct.get_tiles())."""
    w = world.w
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
        if world.mirrored[idx]:
            kinds = [_EDGE_KIND.get(e.edge_type.value, EDGE_UNKNOWN) for e in edges]
            world.confirm_tile_edges(idx, kinds, [e.portal_id for e in edges])
            continue
        for d in range(4):
            if edge_known[base + d] == EDGE_UNKNOWN:
                e = edges[d]
                kind = _EDGE_KIND.get(e.edge_type.value, EDGE_UNKNOWN)
                if kind != EDGE_UNKNOWN:
                    set_edge(idx, d, kind, e.portal_id)
    if world.sym is not None:
        world.sym.update(now, visible)

    return _snapshot(ct, game, world, now, my_id, my_team, parts, visible)
