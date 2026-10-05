"""Rebuilds, from a replay, the exact stdin the engine wrote to each dragon of one team, turn by turn.

The replay records the whole board as events (``tools/replayview/FORMAT.md``). Walking those events in order
gives the board at the moment each ``turn_start`` fires, which is what the engine serialised for that
dragon (``documentation/official/protocol.md``):

- init block (``ID TEAM MAP UNIT_LIMIT``) on the first turn of a process: a dragon's first turn, or the turn
  after a TLE (the engine restarts a timed-out bot with a fresh init block);
- ``ROUND`` = the replay round number (0-based, as the engine sends it);
- ``DIR`` / ``LENGTH`` from the dragon's live body, ``UNIT_COUNT`` = living dragons of its team;
- ``NUM_MSGS`` + values: every ``sonar_ping`` whose ``hit_id`` is this dragon since its last turn, in event
  order (pings of both teams are in ladder replays);
- ``ECHOES``: the ``hit_kind`` counts of the pings this dragon cast on its previous turn (``empty``/no hit adds
  nothing). The engine sends it once the dragon has replied ``PROTOCOL 3`` (our bot does every turn), and a
  split child inherits that from its parent: so only a map dragon's first turn lacks it (checked on tee
  recordings: children get ``ECHOES 0 0 0 0 0`` on their first turn). A restarted process keeps it;
- 49 tile lines with ``pearlIn`` from a ``PearlClock`` (ladder replays hide pearl timers, see pearls.py);
- ``DRAGON_BODIES``: every segment of every living dragon inside the 7x7 window. A head faces its heading; a
  body segment faces the way to the head, i.e. the direction the head stepped when it left that tile (kept
  per segment, so it is right across portals too);
- horizontal then vertical edge rows (``.``, ``w``, or the portal id).

Edge cases:
- A split child's segments are the parent's tail reversed; segment j faces the opposite of the parent segment
  that pointed at it (the one a step closer to the parent's tail), i.e. towards the child's head. Its head faces
  ``child_facing``.
- Initial dragons (map ``DRAGON`` lines) face from their first two segments (``initial_state``), and body
  segments face their wrapped neighbour towards the head.
- A dragon that dies this round is skipped by the engine; it simply has no ``turn_start``.
- Pings cast before a dragon's first turn (e.g. hitting a fresh split child) wait in its inbox.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterator, Optional

from tools.replayview.geom import canon_edge, crossed_edge, neighbour
from tools.replayview.model import Edge, Event, Match, Point

OPP = {"N": "S", "S": "N", "E": "W", "W": "E"}
KINDS = ("kelp", "ally", "allyHead", "enemy", "enemyHead")


def dir_between(a: Point, b: Point, w: int, h: int) -> Optional[str]:
    """The direction of a single wrapped step from a to b, or None if they are not neighbours."""
    for d in "NESW":
        if neighbour(a, d, w, h) == b:
            return d
    return None


@dataclass
class Dragon:
    id: int
    team: str
    body: list[Point]          # head first
    facing: list[str]          # facing[0] is the heading; facing[i>0] points towards body[i-1]


@dataclass
class TurnInput:
    """One turn of one dragon of the watched team, with what the replay says it did."""

    round: int
    dragon: int
    new_process: bool
    text: str                                   # exact stdin for this turn (init block first when new_process)
    msgs: list[int]
    echoes: Optional[tuple[int, int, int, int, int]]
    head: Point
    length: int
    action: Optional[dict] = None               # {"kind": "move", "steps": "NE"} | split | suicide | None
    tle: bool = False
    instructions: Optional[int] = None
    exceeded: bool = False
    pings: list[tuple[str, int]] = field(default_factory=list)   # (direction, value) cast this turn
    died: Optional[str] = None                  # death reason, if it died during its own turn


def action_dict(e: Event) -> Optional[dict]:
    a = e.action
    if a is None:
        return None
    if a.kind == "move":
        return {"kind": "move", "steps": "".join(a.steps)}
    if a.kind == "split":
        return {"kind": "split", "count": a.child_segment_count}
    return {"kind": a.kind}


class World:
    """The live board while walking a replay's events."""

    def __init__(self, match: Match):
        self.m = match
        info = match.map
        self.w, self.h = info.width, info.height
        self.unit_limit = info.unit_limit or 64
        self.kelp = {canon_edge(e, self.w, self.h) for e in info.kelp_edges}
        self.portal_id: dict[Edge, int] = {}
        for p in info.portals:
            for e in p.ends:
                self.portal_id[canon_edge(e, self.w, self.h)] = p.id
        self.dragons: dict[int, Dragon] = {}
        for d in match.initial_state.dragons:
            facing = [d.facing]
            for i in range(1, len(d.body)):
                facing.append(dir_between(d.body[i], d.body[i - 1], self.w, self.h) or d.facing)
            self.dragons[d.id] = Dragon(d.id, d.team, list(d.body), facing)
        self.pearls: set[Point] = set()
        self.round = -1

    # --- events -------------------------------------------------------------------------------------------
    def apply(self, e: Event) -> None:
        t = e.type
        if t == "tile_change":
            (self.pearls.add if e.has_pearl else self.pearls.discard)(e.tile)
        elif t == "dragon_update":
            d = self.dragons.get(e.id)
            if d is None:
                return
            d.body.insert(0, e.head)
            d.facing[0] = e.facing           # the segment it left now points the way the head went
            d.facing.insert(0, e.facing)
            while len(d.body) > 1 and d.body[-1] != e.tail:
                d.body.pop()
                d.facing.pop()
        elif t == "dragon_split":
            p = self.dragons.get(e.parent_id)
            old_f = p.facing if p else []
            n = len(e.parent_body)
            total = n + len(e.child_body)
            child_f = [e.child_facing]
            for j in range(1, len(e.child_body)):
                k = total - j                # parent index of the child's segment j-1
                child_f.append(OPP[old_f[k]] if k < len(old_f) else e.child_facing)
            if p:
                p.body = list(e.parent_body)
                p.facing = old_f[:n]
            self.dragons[e.child_id] = Dragon(e.child_id, e.team, list(e.child_body), child_f)
        elif t == "dragon_death":
            self.dragons.pop(e.id, None)

    # --- serialising one turn -----------------------------------------------------------------------------
    def edge_symbol(self, p: Point, d: str) -> str:
        e = crossed_edge(p, d, self.w, self.h)
        if e in self.kelp:
            return "w"
        pid = self.portal_id.get(e)
        return "." if pid is None else str(pid)

    def turn_text(self, d: Dragon, rnd: int, msgs: list[int], echoes, pearl_in) -> str:
        w, h = self.w, self.h
        hx, hy = d.body[0]
        cols = [(hx - 3 + c) % w for c in range(7)]
        rows = [(hy - 3 + r) % h for r in range(7)]
        team_count = sum(1 for o in self.dragons.values() if o.team == d.team)
        out = [f"ROUND {rnd}", f"DIR {d.facing[0]}", f"LENGTH {len(d.body)}", f"UNIT_COUNT {team_count}",
               f"NUM_MSGS {len(msgs)}"]
        out += [str(v) for v in msgs]
        if echoes is not None:
            out.append("ECHOES " + " ".join(map(str, echoes)))
        window = set()
        for y in rows:
            for x in cols:
                window.add((x, y))
                out.append(f"{x} {y} {1 if (x, y) in self.pearls else 0} {pearl_in((x, y), rnd)}")
        parts = []
        for o in sorted(self.dragons.values(), key=lambda o: o.id):
            for i, p in enumerate(o.body):
                if p in window:
                    parts.append(f"{o.team} {o.id} {p[0]} {p[1]} {o.facing[i]} {1 if i == 0 else 0}")
        out.append(f"DRAGON_BODIES {len(parts)}")
        out += parts
        for r in range(8):                     # north edge of each row, then the south edge of the last
            y = rows[r] if r < 7 else rows[6]
            out.append(" ".join(self.edge_symbol((x, y), "N" if r < 7 else "S") for x in cols))
        for y in rows:                         # west edge of each column, then the east edge of the last
            out.append(" ".join([self.edge_symbol((x, y), "W") for x in cols] + [self.edge_symbol((cols[6], y), "E")]))
        return "\n".join(out) + "\n"


def turns(match: Match, team: str, pearl_in) -> Iterator[tuple[TurnInput, World]]:
    """Every turn of ``team``'s dragons, in engine order, with the exact stdin each received.

    The TurnInput is yielded once its turn's events are all read (action, pings, death), together with the
    World as it stands at the end of that turn. ``pearl_in(tile, round)`` gives the countdown a tile shows.
    """
    world = World(match)
    inbox: dict[int, list[int]] = {}
    echo: dict[int, list[int]] = {}
    turns_done: dict[int, int] = {}            # dragon -> turns played by its current process
    restart: set[int] = set()
    proto3: set[int] = set()                   # dragons the engine already sends ECHOES to
    cur: Optional[TurnInput] = None
    for rnd in match.rounds:
        world.round = rnd.round
        for e in rnd.events:
            if e.type == "turn_start":
                if cur is not None:
                    yield cur, world
                    cur = None
                d = world.dragons.get(e.id)
                if d is None:
                    continue
                msgs = inbox.pop(e.id, [])
                ech = echo.pop(e.id, [0] * 5)
                if d.team != team:
                    continue
                new = e.id not in turns_done or e.id in restart
                restart.discard(e.id)
                if new:
                    turns_done[e.id] = 0
                ech = tuple(ech) if e.id in proto3 else None
                proto3.add(e.id)
                text = world.turn_text(d, rnd.round, msgs, ech, pearl_in)
                if new:
                    text = f"ID {d.id}\nTEAM {d.team}\nMAP {world.w} {world.h}\nUNIT_LIMIT {world.unit_limit}\n" + text
                turns_done[e.id] += 1
                cur = TurnInput(rnd.round, e.id, new, text, msgs, ech, d.body[0], len(d.body))
                continue
            if e.type == "sonar_ping":
                if e.hit_id is not None:
                    inbox.setdefault(e.hit_id, []).append(e.value)
                if e.hit_kind in KINDS:
                    echo.setdefault(e.sender_id, [0] * 5)[KINDS.index(e.hit_kind)] += 1
                if cur is not None and e.sender_id == cur.dragon:
                    cur.pings.append((e.direction, e.value))
            elif e.type == "dragon_action" and cur is not None and e.id == cur.dragon:
                cur.action = action_dict(e)
                cur.tle = bool(e.tle)
                if e.tle:
                    restart.add(e.id)
                if e.instructions is not None:
                    cur.instructions = e.instructions.count
                    cur.exceeded = e.instructions.exceeded
            elif e.type == "dragon_split" and e.parent_id in proto3:
                proto3.add(e.child_id)
            elif e.type == "dragon_death" and cur is not None and e.id == cur.dragon:
                cur.died = e.reason
            world.apply(e)
        if cur is not None:
            yield cur, world
            cur = None
