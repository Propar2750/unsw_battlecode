"""Types for a decoded replay. Types only: no decoding, no game logic.

Everything here is a frozen dataclass built by ``decode.decode``. See ``FORMAT.md`` for how each
field maps to the replay file and to the golden JSON.

Conventions used throughout:

* ``Point`` is ``(x, y)``. Coordinates are tile coordinates on a torus of ``MapInfo.width`` x
  ``MapInfo.height``; the replay stores them already wrapped.
* A dragon body is head first: ``body[0]`` is the head, ``body[-1]`` the tail.
* Teams are ``"A"`` (``Match.team_a``) and ``"B"`` (``Match.team_b``). Directions are ``"N" "E" "S" "W"``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

Point = tuple[int, int]


@dataclass(frozen=True)
class Edge:
    """A tile edge in canonical form: ``side`` is ``"N"`` (top of tile (x, y)) or ``"W"`` (left of it).

    Edges on the far boundary use ``y == height`` (``"N"``) or ``x == width`` (``"W"``); on the torus those
    are the same edges as ``y == 0`` / ``x == 0``. They are kept as written in the map, not folded.
    """

    x: int
    y: int
    side: str


@dataclass(frozen=True)
class Portal:
    """A portal joining two edges.

    ``id`` is the portal id from the map's EDGE lines. ``label`` is the viewer's display label: the index
    (in ascending-id order) of the first portal that joins the same pair of wrapped edges, so duplicates
    share a label.
    """

    id: int
    label: int
    ends: tuple[Edge, Edge]


@dataclass(frozen=True)
class PearlRespawn:
    """Pearl respawn window of one tile, from a ``TILE x y min max`` map line. Tiles not listed are 0..0."""

    x: int
    y: int
    min_rounds: int
    max_rounds: int


@dataclass(frozen=True)
class DragonState:
    """One dragon at one moment. ``body`` is head first and never empty in real replays.

    A dragon made by a split has a fresh ``id`` (the split event's ``child_id``); its parent keeps its id.
    """

    id: int
    team: str
    facing: str
    body: tuple[Point, ...]

    @property
    def head(self) -> Point:
        return self.body[0]


@dataclass(frozen=True)
class Snapshot:
    """Board contents that change during a match.

    ``dragons`` are the living dragons sorted by id. ``pearls`` are the tiles holding a pearl, row-major.
    The initial snapshot has no pearls: pearls only appear through ``tile_change`` events.
    """

    dragons: tuple[DragonState, ...]
    pearls: tuple[Point, ...]

    def dragon(self, dragon_id: int) -> Optional[DragonState]:
        """The dragon with this id, or None if it is not alive in this snapshot."""
        for d in self.dragons:
            if d.id == dragon_id:
                return d
        return None


@dataclass(frozen=True)
class MapInfo:
    """The static map, parsed from the map text embedded in the replay.

    ``kelp_edges`` lists horizontal edges row by row, then vertical edges row by row (the viewer's order).
    ``dragons`` are the starting dragons (ids in file order, team from the DRAGON line).
    ``name``, ``symmetry`` and ``unit_limit`` are None when the map text does not give them.
    """

    width: int
    height: int
    name: Optional[str]
    symmetry: Optional[str]
    unit_limit: Optional[int]
    pearl_respawn: tuple[PearlRespawn, ...]
    kelp_edges: tuple[Edge, ...]
    portals: tuple[Portal, ...]
    dragons: tuple[DragonState, ...]
    text: str


@dataclass(frozen=True)
class Action:
    """What a dragon asked to do. ``kind`` is ``"move"`` (``steps``), ``"split"`` (``child_segment_count``)
    or ``"suicide"``. Fields not used by the kind are None."""

    kind: str
    steps: Optional[tuple[str, ...]] = None
    child_segment_count: Optional[int] = None


@dataclass(frozen=True)
class Instructions:
    """Instruction usage of a turn (not recorded by the golden replays)."""

    count: int
    exceeded: bool


@dataclass(frozen=True)
class DebugDraw:
    """A debug drawing: ``shape`` is ``"line"`` or ``"dot"``; colour is 0-255 RGB."""

    shape: str
    from_: Point
    to: Point
    red: int
    green: int
    blue: int


@dataclass(frozen=True)
class Event:
    """One replay event. ``type`` says which of the other fields are set; the rest are None.

    ==================  ===========================================================================
    type                fields
    ==================  ===========================================================================
    round_start         round            (only as a round delimiter; never inside ``Round.events``)
    turn_start          id               (the dragon whose turn starts)
    pearl_countdown     tile, countdown
    tile_change         tile, has_pearl  (pearl eaten -> False, pearl spawned -> True)
    dragon_action       id, action (may be None), instructions (may be None), tle
    engine_log          id, text
    dragon_log          id, text         (bot log output)
    dragon_indicator    id, text
    debug_draw          id, draw
    dragon_update       id, facing, head, tail   (one step of a move)
    dragon_split        parent_id, child_id, team, child_facing, parent_body, child_body
    dragon_death        id, reason       (hit_wall, hit_self, hit_other_body, hit_head_to_head,
                                          no_valid_action)
    sonar_ping          sender_id, direction, value, origin, end, hit_id, hit_kind
    ==================  ===========================================================================
    """

    type: str
    id: Optional[int] = None
    round: Optional[int] = None
    tile: Optional[Point] = None
    countdown: Optional[int] = None
    has_pearl: Optional[bool] = None
    action: Optional[Action] = None
    instructions: Optional[Instructions] = None
    tle: Optional[bool] = None
    text: Optional[str] = None
    draw: Optional[DebugDraw] = None
    facing: Optional[str] = None
    head: Optional[Point] = None
    tail: Optional[Point] = None
    parent_id: Optional[int] = None
    child_id: Optional[int] = None
    team: Optional[str] = None
    child_facing: Optional[str] = None
    parent_body: Optional[tuple[Point, ...]] = None
    child_body: Optional[tuple[Point, ...]] = None
    reason: Optional[str] = None
    sender_id: Optional[int] = None
    direction: Optional[str] = None
    value: Optional[int] = None
    origin: Optional[Point] = None
    end: Optional[Point] = None
    hit_id: Optional[int] = None
    hit_kind: Optional[str] = None


@dataclass(frozen=True)
class Round:
    """One round: its events in file order and the board after all of them.

    ``round`` is the number from the round's ``round_start`` event (0-based in real replays).
    ``events`` may be empty. A dragon that dies this round is absent from ``state_after``; a dragon
    created by a split this round is present.
    """

    round: int
    events: tuple[Event, ...]
    state_after: Snapshot


@dataclass(frozen=True)
class TeamStanding:
    dragon_count: int
    longest_dragon: int
    total_length: int


@dataclass(frozen=True)
class GameResult:
    """How the match ended. ``end_reason`` is ``"team_eliminated"`` or ``"round_limit"``;
    ``winner`` is ``"A"``, ``"B"`` or None (draw, or unfinished when ``terminated`` is False)."""

    terminated: bool
    end_reason: str
    winner: Optional[str]
    team_a: TeamStanding
    team_b: TeamStanding


@dataclass(frozen=True)
class Match:
    """A whole decoded replay.

    ``init_events`` are the events before the first ``round_start``; like the official viewer, they are
    not applied to ``initial_state``. ``rounds[i].state_after`` is the board at the end of round i, so the
    board *before* round i is ``rounds[i-1].state_after`` (or ``initial_state`` for i == 0).
    """

    format_version: int
    seed: Optional[int]
    team_a: str
    team_b: str
    result: GameResult
    map: MapInfo
    init_events: tuple[Event, ...]
    initial_state: Snapshot
    rounds: tuple[Round, ...]
