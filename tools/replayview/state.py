"""Boards at a moment of a match, dragon lifespans, and what each death looked like.

Round numbers here are the numbers from the replay (``Round.round``, 0-based in real replays), not list
indices. ``rounds[i].state_after`` is the board after round i; the board before round i is
``rounds[i-1].state_after``, or ``Match.initial_state`` for the first round.

Death reasons are the ones the replay records on ``dragon_death`` events; nothing is inferred.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from typing import Optional

from .geom import is_kelp, kelp_set, portal_labels, step
from .model import Action, DragonState, Event, MapInfo, Match, Point, Snapshot

WHENS = ("after", "before")


# --------------------------------------------------------------------------------------------------
# Team names


def short_name(team_path: str) -> str:
    """``bots/claudebots/claudebot9`` -> ``claudebot9``. An empty name stays empty."""
    return team_path.rstrip("/").rsplit("/", 1)[-1]


def team_labels(match: Match) -> dict[str, str]:
    """Display label per team letter: the short bot name, with ``(A)``/``(B)`` added when both sides
    run the same bot (a mirror match), so labels always tell the teams apart."""
    a, b = short_name(match.team_a), short_name(match.team_b)
    if a == b:
        return {"A": f"{a}(A)", "B": f"{b}(B)"}
    return {"A": a, "B": b}


def find_team(match: Match, needle: str) -> str:
    """The team letter whose bot name contains ``needle``.

    Raises ValueError when it matches neither side or both (e.g. a mirror match, or an empty needle).
    """
    hits = [t for t, name in (("A", match.team_a), ("B", match.team_b)) if needle and needle in name]
    if len(hits) != 1:
        which = "both teams" if hits else "no team"
        raise ValueError(f"--team {needle!r} matches {which} ({match.team_a!r} vs {match.team_b!r})")
    return hits[0]


# --------------------------------------------------------------------------------------------------
# Boards


@dataclass(frozen=True)
class Board:
    """The board at one moment: static map plus the dragons and pearls of a snapshot.

    ``round`` is the round number and ``when`` is ``"after"`` or ``"before"`` it. ``labels`` maps
    team letter -> display name. Kelp and portal edges are canonical (see ``geom.canon_edge``).
    """

    info: MapInfo
    labels: dict[str, str] = field(hash=False)
    round: int
    when: str
    snapshot: Snapshot

    @property
    def width(self) -> int:
        return self.info.width

    @property
    def height(self) -> int:
        return self.info.height

    @property
    def dragons(self) -> tuple[DragonState, ...]:
        return self.snapshot.dragons

    @cached_property
    def pearls(self) -> frozenset[Point]:
        return frozenset(self.snapshot.pearls)

    @property
    def kelp(self):
        return kelp_set(self.info)

    @property
    def portals(self):
        return portal_labels(self.info)

    def dragon(self, dragon_id: int) -> Optional[DragonState]:
        return self.snapshot.dragon(dragon_id)

    @cached_property
    def _cells(self) -> dict[Point, tuple[DragonState, int]]:
        # Heads win over bodies if two cells ever overlap (not expected in real replays).
        out: dict[Point, tuple[DragonState, int]] = {}
        for d in self.dragons:
            for i, p in reversed(list(enumerate(d.body))):
                if i == 0 or p not in out:
                    out[p] = (d, i)
        return out

    def occupant(self, p: Point) -> Optional[tuple[DragonState, int]]:
        """``(dragon, index)`` of the dragon cell on tile ``p`` (index 0 = head), or None."""
        return self._cells.get(p)


def round_index(match: Match, round_number: int) -> int:
    """List index of the round numbered ``round_number``. Raises ValueError if the replay has no such round."""
    first = match.rounds[0].round if match.rounds else 0
    i = round_number - first
    if 0 <= i < len(match.rounds) and match.rounds[i].round == round_number:
        return i
    for i, r in enumerate(match.rounds):   # numbering with gaps: fall back to a search
        if r.round == round_number:
            return i
    last = match.rounds[-1].round if match.rounds else None
    raise ValueError(f"round {round_number} is not in this replay (rounds {first}..{last})")


def snapshot_at(match: Match, round_number: int, when: str = "after") -> Snapshot:
    """The snapshot after (or before) round ``round_number``. Raises ValueError on a bad round or ``when``."""
    if when not in WHENS:
        raise ValueError(f"when must be one of {WHENS}, not {when!r}")
    i = round_index(match, round_number)
    if when == "after":
        return match.rounds[i].state_after
    return match.rounds[i - 1].state_after if i > 0 else match.initial_state


def board_at(match: Match, round_number: int, when: str = "after") -> Board:
    """The board after (default) or before round ``round_number``.

    ``before`` the first round is the initial state (map dragons, no pearls). Raises ValueError for a
    round the replay does not have or an unknown ``when``.
    """
    snap = snapshot_at(match, round_number, when)
    return Board(info=match.map, labels=team_labels(match), round=round_number, when=when,
                 snapshot=snap)


# --------------------------------------------------------------------------------------------------
# Replaying events inside a round


class _Live:
    """Mutable board used to step through a round event by event (same rules as ``FORMAT.md`` §4)."""

    def __init__(self, snap: Snapshot):
        self.dragons: dict[int, list] = {d.id: [d.team, d.facing, list(d.body)] for d in snap.dragons}
        self.pearls: set[Point] = set(snap.pearls)

    def apply(self, e: Event) -> None:
        if e.type == "tile_change":
            (self.pearls.add if e.has_pearl else self.pearls.discard)(e.tile)
        elif e.type == "dragon_update" and e.id in self.dragons:
            d = self.dragons[e.id]
            d[1] = e.facing
            d[2].insert(0, e.head)
            while len(d[2]) > 1 and d[2][-1] != e.tail:
                d[2].pop()
        elif e.type == "dragon_split":
            if e.parent_id in self.dragons:
                self.dragons[e.parent_id][2] = list(e.parent_body)
            self.dragons[e.child_id] = [e.team, e.child_facing, list(e.child_body)]
        elif e.type == "dragon_death":
            self.dragons.pop(e.id, None)

    def snapshot(self) -> Snapshot:
        dragons = tuple(DragonState(id=i, team=t, facing=f, body=tuple(b))
                        for i, (t, f, b) in sorted(self.dragons.items()))
        return Snapshot(dragons=dragons, pearls=tuple(sorted(self.pearls, key=lambda p: (p[1], p[0]))))


def apply_events(snap: Snapshot, events) -> Snapshot:
    """``snap`` with ``events`` applied in order. Events for unknown dragons are ignored, like the viewer."""
    live = _Live(snap)
    for e in events:
        live.apply(e)
    return live.snapshot()


# --------------------------------------------------------------------------------------------------
# Deaths


@dataclass(frozen=True)
class Hit:
    """The dragon cell a dying head ran into. ``index`` 0 is the head; ``length`` is that dragon's length."""

    dragon_id: int
    team: str
    index: int
    length: int


@dataclass(frozen=True)
class Death:
    """One ``dragon_death`` event with the move that led to it.

    * ``start`` is the head before round ``round``; ``head`` is where the head was when it died, after
      any steps it completed this round (``path`` lists the head after each completed step).
    * ``turn_of`` is the dragon whose turn it was. It differs from ``id`` when the dragon was killed on
      someone else's turn (a head-to-head where the other dragon moved into it).
    * ``target`` is the tile it moved or tried to move into: the next step of its move when it died on
      its own turn with steps left; its own head when it was hit on another dragon's turn; None
      otherwise (no action, a split, suicide, or all steps done on its own turn).
    * ``kelp`` is True when that next step crossed kelp. ``hit`` is what occupied ``target`` just before
      the first death of that turn (so both sides of a head-to-head see each other), or None. For a
      dragon killed on another dragon's turn, ``hit`` is that dragon's head (index 0).
    """

    id: int
    team: str
    round: int
    reason: str
    length: int
    start: Point
    head: Point
    path: tuple[Point, ...]
    action: Optional[Action]
    turn_of: Optional[int]
    target: Optional[Point]
    kelp: bool
    hit: Optional[Hit]


def _occupant(dragons: dict[int, list], p: Point) -> Optional[Hit]:
    for did, (team, _, body) in dragons.items():
        for i, q in enumerate(body):
            if q == p:
                return Hit(did, team, i, len(body))
    return None


def _death(match: Match, number: int, e: Event, live: _Live, frozen: dict, turn_of, actions,
           paths, starts) -> Death:
    team, _, body = live.dragons[e.id]
    head = body[0]
    action = actions.get(e.id)
    path = tuple(paths.get(e.id, ()))
    target, kelp, hit = None, False, None
    if turn_of is not None and turn_of != e.id:
        # Killed on another dragon's turn: that dragon's head ran into ours.
        target = head
        if turn_of in frozen:
            other = frozen[turn_of]
            hit = Hit(turn_of, other[0], 0, len(other[2]))
    elif action is not None and action.kind == "move" and len(path) < len(action.steps or ()):
        d = action.steps[len(path)]
        target = step(head, d, match.map)
        kelp = is_kelp(head, d, match.map)
        hit = _occupant(frozen, target)
    return Death(id=e.id, team=team, round=number, reason=e.reason, length=len(body),
                 start=starts.get(e.id, head), head=head, path=path, action=action, turn_of=turn_of,
                 target=target, kelp=kelp, hit=hit)


def deaths_in_round(match: Match, round_number: int) -> list[Death]:
    """Every death in round ``round_number``, in event order. Raises ValueError on a bad round.

    Deaths of dragons the board does not know (malformed replays) are skipped.
    """
    i = round_index(match, round_number)
    before = snapshot_at(match, round_number, "before")
    live = _Live(before)
    starts = {d.id: d.head for d in before.dragons}
    actions: dict[int, Optional[Action]] = {}
    paths: dict[int, list[Point]] = {}
    turn_of, frozen, out = None, None, []
    for e in match.rounds[i].events:
        if e.type in ("turn_start", "dragon_action") and e.id != turn_of:
            turn_of, frozen = e.id, None
        if e.type == "dragon_action":
            actions[e.id] = e.action
        elif e.type == "dragon_update":
            paths.setdefault(e.id, []).append(e.head)
        elif e.type == "dragon_split":
            starts.setdefault(e.child_id, e.child_body[0])
        elif e.type == "dragon_death" and e.id in live.dragons:
            if frozen is None:
                frozen = {k: [v[0], v[1], list(v[2])] for k, v in live.dragons.items()}
            out.append(_death(match, round_number, e, live, frozen, turn_of, actions, paths, starts))
        live.apply(e)
    return out


# --------------------------------------------------------------------------------------------------
# Lifespans


@dataclass(frozen=True)
class Lifespan:
    """One dragon from birth to death.

    ``first_round`` is the first round it takes part in: the first round of the match for dragons from
    the map (``origin == "spawn"``), or the round of the split that made it (``origin == "split"``,
    ``parent_id`` set). ``death`` is None for a dragon still alive at the end; then ``final_length`` is
    its length after the last round. ``last_round`` is the last round whose ``state_after`` holds it
    (None if it died in the round it was born).
    """

    id: int
    team: str
    first_round: int
    origin: str
    parent_id: Optional[int]
    last_round: Optional[int]
    death: Optional[Death]
    final_length: Optional[int]

    @property
    def death_round(self) -> Optional[int]:
        return self.death.round if self.death else None

    @property
    def reason(self) -> Optional[str]:
        return self.death.reason if self.death else None

    @property
    def length_at_death(self) -> Optional[int]:
        return self.death.length if self.death else None


def lifespans(match: Match) -> list[Lifespan]:
    """Every dragon of the match, sorted by id. See ``Lifespan`` for the fields."""
    first = match.rounds[0].round if match.rounds else 0
    born: dict[int, tuple[str, int, str, Optional[int]]] = {
        d.id: (d.team, first, "spawn", None) for d in match.initial_state.dragons}
    deaths: dict[int, Death] = {}
    for r in match.rounds:
        for e in r.events:
            if e.type == "dragon_split" and e.child_id not in born:
                born[e.child_id] = (e.team, r.round, "split", e.parent_id)
        if any(e.type == "dragon_death" for e in r.events):
            for d in deaths_in_round(match, r.round):
                deaths.setdefault(d.id, d)
    final = match.rounds[-1].state_after if match.rounds else match.initial_state
    out = []
    for did, (team, first_round, origin, parent) in sorted(born.items()):
        death = deaths.get(did)
        last = _last_round(match, death, first_round)
        alive = final.dragon(did)
        out.append(Lifespan(id=did, team=team, first_round=first_round, origin=origin, parent_id=parent,
                            last_round=last, death=death,
                            final_length=len(alive.body) if alive else None))
    return out


def _last_round(match: Match, death: Optional[Death], first_round: int) -> Optional[int]:
    """Last round whose ``state_after`` holds the dragon; None if there is none."""
    if not match.rounds:
        return None
    if death is None:
        return match.rounds[-1].round
    i = round_index(match, death.round)
    if i == 0 or match.rounds[i - 1].round < first_round:
        return None
    return match.rounds[i - 1].round
