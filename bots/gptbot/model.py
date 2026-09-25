"""Small runtime value objects and the only helper-to-model adapter."""

N, E, S, W = range(4)
LETTERS = "NESW"


class Snapshot:
    __slots__ = ("round", "id", "team", "w", "h", "limit", "length", "units",
                 "head", "facing", "tiles", "parts", "edges", "messages")

    def __init__(self, round_num, dragon_id, team, w, h, limit, length, units,
                 head, facing, tiles, parts, edges, messages=()):
        self.round, self.id, self.team = round_num, dragon_id, team
        self.w, self.h, self.limit = w, h, limit
        self.length, self.units, self.head, self.facing = length, units, head, facing
        # tiles: cell -> (pearl, countdown); parts: cell -> (id, team, head, dir)
        # edges: (cell, direction, kind [1=open,2=kelp,3=portal], portal_id)
        self.tiles, self.parts, self.edges, self.messages = tiles, parts, edges, messages


def observe(ct, game):
    tiles, parts, edges = {}, {}, []
    w, h = game.get_map_size()
    for tile in ct.get_tiles():
        p = tile.get_position()
        cell = p.y * w + p.x
        tiles[cell] = (tile.has_pearl(), tile.get_pearl_time())
        part = tile.get_dragon()
        if part is not None:
            parts[cell] = (part.get_id(), part.get_team().value,
                           part.is_head(), LETTERS.index(part.get_dir().value))
        # Official helper stores immutable edges in N/E/S/W order.
        for d, edge in enumerate(tile._edges):
            edges.append((cell, d, edge.get_edge_type().value + 1, edge.get_portal_id()))
    p = ct.get_position()
    return Snapshot(game.get_round_num(), ct.get_id(), ct.get_team().value,
                    w, h, game.get_unit_limit(), ct.get_length(), ct.get_unit_count(),
                    p.y * w + p.x, LETTERS.index(ct.get_dir().value),
                    tiles, parts, edges, ct.get_sonar_messages())


class Action:
    __slots__ = ("moves", "child", "intent")

    def __init__(self, moves=(), child=0, intent="safe"):
        self.moves, self.child, self.intent = tuple(moves), child, intent

    def wire(self):
        if self.child:
            return "SPLIT " + str(self.child)
        return "MOVE " + "".join(LETTERS[d] for d in self.moves)


class Result:
    __slots__ = ("status", "body", "eaten", "facing", "victim", "child", "uncertainty")

    def __init__(self, status, body, eaten=frozenset(), facing=0, victim=None,
                 child=(), uncertainty=0):
        self.status, self.body, self.eaten, self.facing = status, tuple(body), eaten, facing
        self.victim, self.child, self.uncertainty = victim, child, uncertainty

    @property
    def safe(self):
        return self.status == "safe"


class Budget:
    __slots__ = ("deadline", "nodes")

    def __init__(self, started, seconds=0.068, nodes=240):
        self.deadline, self.nodes = started + seconds, nodes

    def available(self, reserve=0):
        from time import perf_counter
        return self.nodes > 0 and perf_counter() < self.deadline - reserve

    def spend(self, n=1):
        self.nodes -= n
