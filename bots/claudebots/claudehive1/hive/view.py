"""The only module that reads a round block: turns a protocol.Turn into a View and
writes what it saw into the WorldMap.

A View is this turn's picture in plain ints: our head, length and counts, every
dragon part in the 7x7 window, what we know of each other dragon's length, and the
`blocked` table the searches use (tile -> the last step number at which it is still
occupied; our own tail frees up as we move, everyone else's body is treated as fixed).
"""
from .grid import LETTER_TO_DIR
from .world import EDGE_KELP, EDGE_OPEN, EDGE_PORTAL, WorldMap

SIZE = 7                 # the window is 7x7 around the head
FOREVER = 1 << 30        # vacate step of a tile that never frees up
_TEXT_KIND = {".": EDGE_OPEN, "w": EDGE_KELP}
_PORTAL4 = (EDGE_PORTAL,) * 4
_NO_PIDS = (-1,) * 4
# window position (0..48) -> True when it is on the outer ring (Chebyshev distance 3)
_BORDER = tuple(i % SIZE in (0, SIZE - 1) or i // SIZE in (0, SIZE - 1) for i in range(SIZE * SIZE))


class Dragon:
    """Another dragon with at least one part in view.

    count  its parts in view: a lower bound on its length
    exact  True when no part of it is on the window's outer ring, so the whole body is
           in view and count is its length (a body that leaves through a portal would
           fool this; that is rare and only makes us misjudge one comparison)
    head   its head's tile, or -1 when the head is out of view
    """
    __slots__ = ("id", "mine", "head", "count", "exact")

    def __init__(self, dragon_id: int, mine: bool):
        self.id = dragon_id
        self.mine = mine
        self.head = -1
        self.count = 0
        self.exact = True

    def __repr__(self) -> str:
        return f"Dragon({self.id}, mine={self.mine}, head={self.head}, n={self.count}, exact={self.exact})"


class View:
    __slots__ = ("round", "my_id", "length", "units", "limit", "facing", "head", "w", "h",
                 "window", "occupied", "dragons", "blocked", "body")

    def __init__(self, round_num: int, my_id: int, length: int, units: int, limit: int,
                 facing: int, head: int, w: int, h: int):
        self.round = round_num
        self.my_id = my_id
        self.length = length
        self.units = units
        self.limit = limit
        self.facing = facing
        self.head = head
        self.w = w
        self.h = h
        self.occupied: dict = {}   # tile -> dragon id, every part in view (ours included)
        self.dragons: dict = {}    # id -> Dragon, every other dragon in view
        self.blocked: dict = {}    # tile -> last step at which it is still occupied
        self.body: list = [head]   # our own segments head first, as far as they could be traced
        self.window: dict = {}     # tile -> its position 0..48 in this turn's 7x7 window

    def heads(self, mine: bool) -> list:
        """The other dragons of one side whose head is in view (ours excluded)."""
        return [d for d in self.dragons.values() if d.mine == mine and d.head >= 0]


def observe(turn, world: WorldMap) -> View:
    """Reads a protocol.Turn into `world` and returns this turn's View.

    Edge cases: a window wider than a tiny map lists some tiles twice (the last copy
    wins, which is the same tile); parts of our own body that cannot be chained from
    the head (out of view, or across a portal we have not linked) stay blocked forever;
    known edges are not parsed again.
    """
    w = world.w
    view = View(turn.round, turn.dragon_id, turn.length, turn.unit_count, turn.unit_limit,
                LETTER_TO_DIR.get(turn.facing, 0), turn.head_y * w + turn.head_x, w, world.h)
    nums = list(map(int, " ".join(turn.tile_lines).split()))
    visible = [y * w + x for x, y in zip(nums[0::4], nums[1::4])]
    pos = view.window = {idx: i for i, idx in enumerate(visible)}
    _write_tiles(world, turn.round, visible, nums[2::4], nums[3::4])
    _write_edges(world, visible, turn.edge_lines)
    _read_parts(view, world, turn.team, turn.body_lines, pos)
    return view


def _write_tiles(world: WorldMap, now: int, visible, pearls, pearl_ins) -> None:
    last_seen, pearl, next_spawn = world.last_seen, world.pearl, world.next_spawn
    for idx, has, pin in zip(visible, pearls, pearl_ins):
        last_seen[idx] = now
        pearl[idx] = has
        next_spawn[idx] = -1 if pin < 0 else now + pin


def _write_edges(world: WorldMap, visible, edge_lines) -> None:
    """8 rows of 7 horizontal edges (north of each row, then south of the last), then
    7 rows of 8 vertical edges (west of each column, then east of the last); each is
    "." open, "w" kelp or a portal id."""
    edge = world.edge
    horizontal = vertical = None
    for i, idx in enumerate(visible):
        base = idx * 4
        if edge[base] and edge[base + 1] and edge[base + 2] and edge[base + 3]:
            continue
        if horizontal is None:
            horizontal = " ".join(edge_lines[:SIZE + 1]).split()
            vertical = " ".join(edge_lines[SIZE + 1:]).split()
        west = i + i // SIZE
        texts = (horizontal[i], vertical[west + 1], horizontal[i + SIZE], vertical[west])
        kinds = list(map(_TEXT_KIND.get, texts, _PORTAL4))
        if EDGE_PORTAL in kinds:
            pids = [-1 if k != EDGE_PORTAL else int(t) for k, t in zip(kinds, texts)]
        else:
            pids = _NO_PIDS
        world.set_tile_edges(idx, kinds, pids)


def _read_parts(view: View, world: WorldMap, my_team: str, body_lines, pos: dict) -> None:
    """Fills view.occupied, view.dragons, view.body and view.blocked from the part lines
    ("team id x y facing isHead"; a body part's facing points towards its head)."""
    w = view.w
    me = view.my_id
    occupied, dragons = view.occupied, view.dragons
    towards = {}                       # our body part -> the tile of the next part towards the head
    nbr = world.nbr
    for line in body_lines:
        team, did, x, y, facing, is_head = line.split()
        did = int(did)
        idx = int(y) * w + int(x)
        occupied[idx] = did
        if did == me:
            if is_head != "1":
                towards[nbr[idx * 4 + LETTER_TO_DIR.get(facing, 0)]] = idx
            continue
        dragon = dragons.get(did)
        if dragon is None:
            dragon = dragons[did] = Dragon(did, team == my_team)
        dragon.count += 1
        if is_head == "1":
            dragon.head = idx
        if _BORDER[pos.get(idx, 0)]:
            dragon.exact = False
    blocked = view.blocked
    for idx in occupied:
        blocked[idx] = FOREVER
    # chain our own body from the head: segment i (head = 0) frees up after length - i steps
    length = view.length
    body = view.body
    cur = view.head
    blocked[cur] = length          # our head's tile becomes the neck and frees up last
    while cur in towards and len(body) < length:
        cur = towards.pop(cur)
        blocked[cur] = length - len(body)
        body.append(cur)
    # The neck is always the tile behind our heading, even when it is out of view on the
    # far side of a portal we just came through: never step back into it.
    neck = nbr[view.head * 4 + ((view.facing + 2) & 3)]
    if neck >= 0 and length >= 2 and blocked.get(neck, 0) < length - 1:
        blocked[neck] = length - 1
