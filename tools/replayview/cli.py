"""Command line: ``python -m tools.replayview {deaths,show,events} <replay> ...``.

Every error a user can cause (unreadable or corrupt replay, a ``--team`` that matches no side or both,
a round the replay does not have, a dragon id that never existed, negative sizes) prints one line to
stderr and exits with code 2.
"""

from __future__ import annotations

import argparse
import sys
from typing import Optional

from .ascii import render
from .decode import ReplayError, decode
from .model import Event, Match, Point
from .state import (Death, board_at, deaths_in_round, find_team, lifespans, round_index,
                    team_labels)


class UsageError(Exception):
    """A bad argument or unreadable input: reported on one line, exit code 2."""


class _Parser(argparse.ArgumentParser):
    def error(self, message):   # one line, no usage dump
        raise UsageError(message)


# --------------------------------------------------------------------------------------------------
# Small formatting helpers


def _pt(p: Point) -> str:
    return f"({p[0]},{p[1]})"


def _who(match: Match, team: str, did: int) -> str:
    return f"{team_labels(match).get(team, team)} #{did}"


def _log_lines(match: Match, round_number: int, ids: Optional[set[int]], teams: dict[int, str]) -> list[str]:
    """``dragon_log`` / ``dragon_indicator`` lines of a round, for ``ids`` (None = every dragon).

    ``teams`` maps dragon id -> team letter (from ``lifespans``); unknown ids show team ``?``.
    """
    r = match.rounds[round_index(match, round_number)]
    out = []
    for e in r.events:
        if e.type in ("dragon_log", "dragon_indicator") and (ids is None or e.id in ids):
            kind = "log" if e.type == "dragon_log" else "indicator"
            out.append(f"{kind} ({_who(match, teams.get(e.id, '?'), e.id)}, round {round_number}): {e.text}")
    return out


def _summary(match: Match, team: str, n_deaths: int) -> str:
    labels = team_labels(match)
    res = match.result
    if res.winner:
        winner = f"winner {res.winner} {labels[res.winner]} by {res.end_reason}"
    else:
        winner = f"no winner ({res.end_reason})" if res.terminated else "unfinished"
    stats = ", ".join(f"{t}: dragons {s.dragon_count} longest {s.longest_dragon} total {s.total_length}"
                      for t, s in (("A", res.team_a), ("B", res.team_b)))
    first = match.rounds[0].round if match.rounds else 0
    last = match.rounds[-1].round if match.rounds else -1
    return (f"match {labels['A']} (A, {match.team_a}) vs {labels['B']} (B, {match.team_b}) | "
            f"map {match.map.name or '?'} {match.map.width}x{match.map.height} | "
            f"rounds {len(match.rounds)} ({first}..{last}) | {winner} | end {stats} | "
            f"{labels[team]} deaths {n_deaths}")


# --------------------------------------------------------------------------------------------------
# Death descriptions


def _cell_name(match: Match, d: Death, hit) -> str:
    if hit.index == 0:
        part = "head"
    elif hit.index == hit.length - 1:
        part = f"tail (segment {hit.index} of len {hit.length})"
    else:
        part = f"body segment {hit.index} of len {hit.length}"
    if hit.dragon_id == d.id:
        return f"own {part}"
    return f"{_who(match, hit.team, hit.dragon_id)} {part}"


def _collision(match: Match, d: Death) -> str:
    if d.turn_of is not None and d.turn_of != d.id:
        who = _who(match, d.hit.team, d.hit.dragon_id) if d.hit else f"#{d.turn_of}"
        return f"hit by: {who} head, moving into this head on its own turn"
    if d.target is None:
        return ""
    if d.kelp:
        side = d.action.steps[len(d.path)]
        return f"collided with: kelp on the {side} edge of {_pt(d.head)}"
    if d.hit is None:
        return "collided with: nothing on the target tile"
    return f"collided with: {_cell_name(match, d, d.hit)}"


def death_move_line(match: Match, d: Death) -> str:
    """One line saying what the dying dragon did in its death round and what it ran into."""
    a = d.action
    if a is None:
        move = "no action recorded"
    elif a.kind == "move":
        route = [d.start, *d.path]
        if d.target is not None and d.target != route[-1]:
            route.append(d.target)
        move = f"head {' -> '.join(_pt(p) for p in route)} [steps: {','.join(a.steps or ())}]"
    elif a.kind == "split":
        move = f"split (child_segment_count {a.child_segment_count})"
    else:
        move = a.kind
    tail = _collision(match, d)
    return f"death move: {move} reason {d.reason}" + (f"; {tail}" if tail else "")


# --------------------------------------------------------------------------------------------------
# Commands


def _load(path: str) -> Match:
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        raise UsageError(f"cannot read {path}: {e.strerror or e}") from None
    try:
        return decode(data)
    except ReplayError as e:
        raise UsageError(f"cannot decode {path}: {e}") from None
    except Exception as e:  # noqa: BLE001 - a corrupt file must never give a traceback
        raise UsageError(f"cannot decode {path}: {type(e).__name__}: {e}") from None


def _team(match: Match, needle: str) -> str:
    try:
        return find_team(match, needle)
    except ValueError as e:
        raise UsageError(str(e)) from None


def _round(match: Match, n: int, flag: str) -> int:
    try:
        return round_index(match, n)
    except ValueError as e:
        raise UsageError(f"{flag}: {e}") from None


def _non_negative(value: int, flag: str) -> None:
    if value < 0:
        raise UsageError(f"{flag} must be >= 0, not {value}")


def _frame(match: Match, n: int, focus: int, radius: int, teams: dict[int, str]) -> list[str]:
    b = board_at(match, n, "after")
    d = b.dragon(focus)
    out = [render(b, focus=focus, crop=(d.head[0], d.head[1], radius))]
    out += _log_lines(match, n, {focus}, teams)
    return out


def _death_frame(match: Match, d: Death, radius: int, teams: dict[int, str]) -> list[str]:
    b = board_at(match, d.round, "before")
    title = f"round {d.round} DEATH FRAME: board before round {d.round}, X = tile #{d.id} moved into"
    marks = {d.target: "X"} if d.target is not None else {}
    if b.dragon(d.id) is not None:
        frame = render(b, focus=d.id, crop=(d.start[0], d.start[1], radius), marks=marks, title=title)
    else:
        title += f" (#{d.id} was born this round, so it is not on this board)"
        frame = render(b, crop=(d.head[0], d.head[1], radius), marks=marks, ours=d.team, title=title)
    out = [frame, death_move_line(match, d)]
    others = [o for o in deaths_in_round(match, d.round) if o.id != d.id]
    for o in others:
        out.append(f"same round: {_who(match, o.team, o.id)} died, reason {o.reason}, "
                   f"len {o.length} at {_pt(o.head)}")
    out += _log_lines(match, d.round, {d.id}, teams)
    return out


def cmd_deaths(match: Match, args) -> list[str]:
    _non_negative(args.before, "--before")
    _non_negative(args.radius, "--radius")
    team = _team(match, args.team)
    spans = {s.id: s for s in lifespans(match)}
    teams = {i: s.team for i, s in spans.items()}
    deaths = sorted((s.death for s in spans.values() if s.death and s.team == team),
                    key=lambda d: (d.round, d.id))
    out = [_summary(match, team, len(deaths))]
    if not deaths:
        out.append(f"no {team_labels(match)[team]} deaths")
    for d in deaths:
        s = spans[d.id]
        born = f"from split of #{s.parent_id}" if s.origin == "split" else "from the map"
        out += ["", f"DEATH {_who(match, d.team, d.id)} round {d.round} reason {d.reason} "
                    f"len {d.length} at {_pt(d.head)}",
                f"born round {s.first_round} ({born})"]
        first = round_index(match, d.round)
        for i in range(max(0, first - args.before), first):
            n = match.rounds[i].round
            if match.rounds[i].state_after.dragon(d.id) is not None:
                out += [""] + _frame(match, n, d.id, args.radius, teams)
        out += [""] + _death_frame(match, d, args.radius, teams)
    return out


def _ours(match: Match, needle: Optional[str]) -> str:
    if needle is not None:
        return _team(match, needle)
    try:
        return find_team(match, "botv1")
    except ValueError:
        return "A"


def cmd_show(match: Match, args) -> list[str]:
    _non_negative(args.radius, "--radius")
    start = _round(match, args.round, "--round")
    end = _round(match, args.to, "--to") if args.to is not None else start
    if end < start:
        raise UsageError(f"--to {args.to} is before --round {args.round}")
    ours = _ours(match, args.team)
    teams = {s.id: s.team for s in lifespans(match)}
    if args.dragon is not None and args.dragon not in teams:
        raise UsageError(f"--dragon {args.dragon}: no dragon with that id in this replay")
    out = []
    for i in range(start, end + 1):
        n = match.rounds[i].round
        b = board_at(match, n)
        d = b.dragon(args.dragon) if args.dragon is not None else None
        if out:
            out.append("")
        if d is not None:
            out.append(render(b, focus=d.id, crop=(d.head[0], d.head[1], args.radius)))
            out += _log_lines(match, n, {d.id}, teams)
            continue
        if args.dragon is not None:
            out.append(f"dragon #{args.dragon} is not on the board after round {n}; full board:")
        out.append(render(b, ours=ours))
        out += _log_lines(match, n, None, teams)
    return out


def _event_lines(match: Match, n: int, events: tuple[Event, ...], teams: dict[int, str]) -> list[tuple[int, str]]:
    """``(dragon id, line)`` for the interesting events of one round."""
    out: list[tuple[int, str]] = []
    deaths = iter(deaths_in_round(match, n)) if any(e.type == "dragon_death" for e in events) else iter(())
    eaten: set[Point] = set()
    for e in events:
        if e.type == "tile_change" and not e.has_pearl:
            eaten.add(e.tile)
        elif e.type == "dragon_update" and e.head in eaten:
            eaten.discard(e.head)
            out.append((e.id, f"round {n} pearl {_who(match, teams.get(e.id, '?'), e.id)} ate {_pt(e.head)}"))
        elif e.type == "dragon_split":
            out.append((e.child_id, f"round {n} split {_who(match, e.team, e.parent_id)} -> #{e.child_id} "
                                    f"parent len {len(e.parent_body)} child len {len(e.child_body)} "
                                    f"child head {_pt(e.child_body[0])}"))
        elif e.type == "dragon_death":
            d = next((x for x in deaths if x.id == e.id), None)
            extra = f" len {d.length} at {_pt(d.head)}" if d else ""
            out.append((e.id, f"round {n} death {_who(match, teams.get(e.id, '?'), e.id)} "
                              f"reason {e.reason}{extra}"))
        elif e.type in ("dragon_log", "dragon_indicator"):
            kind = "log" if e.type == "dragon_log" else "indicator"
            out.append((e.id, f"round {n} {kind} {_who(match, teams.get(e.id, '?'), e.id)}: {e.text}"))
    return out


def cmd_events(match: Match, args) -> list[str]:
    team = _team(match, args.team) if args.team is not None else None
    spans = lifespans(match)
    teams = {s.id: s.team for s in spans}
    first = match.rounds[0].round if match.rounds else 0
    lines = [(d.id, f"round {first} spawn {_who(match, d.team, d.id)} len {len(d.body)} head {_pt(d.head)}")
             for d in match.initial_state.dragons]
    for r in match.rounds:
        lines += _event_lines(match, r.round, r.events, teams)
    return [line for did, line in lines if team is None or teams.get(did) == team]


# --------------------------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="python -m tools.replayview", description="Render .replay files as text for agents.")
    sub = p.add_subparsers(dest="command", required=True)
    d = sub.add_parser("deaths", help="every death of one team, with board frames before it")
    d.add_argument("replay")
    d.add_argument("--team", default="botv1", help="substring of the team's bot name (default botv1)")
    d.add_argument("--before", type=int, default=5, help="rounds shown before the death round (default 5)")
    d.add_argument("--radius", type=int, default=6, help="crop radius around the head (default 6)")
    s = sub.add_parser("show", help="the board after round N (or N..M)")
    s.add_argument("replay")
    s.add_argument("--round", type=int, required=True)
    s.add_argument("--to", type=int)
    s.add_argument("--dragon", type=int, help="focus and crop on this dragon id")
    s.add_argument("--radius", type=int, default=6)
    s.add_argument("--team", help="team that gets letters A-M (default botv1 if present, else A)")
    e = sub.add_parser("events", help="one line per spawn, split, death, pearl eaten, log")
    e.add_argument("replay")
    e.add_argument("--team", help="only lines about this team's dragons")
    return p


COMMANDS = {"deaths": cmd_deaths, "show": cmd_show, "events": cmd_events}


def main(argv: Optional[list[str]] = None, out=None, err=None) -> int:
    """Run the CLI. Returns the exit code (0 ok, 2 usage or input error)."""
    out = out or sys.stdout
    err = err or sys.stderr
    try:
        args = build_parser().parse_args(argv)
        match = _load(args.replay)
        lines = COMMANDS[args.command](match, args)
    except UsageError as e:
        print(f"replayview: error: {e}", file=err)
        return 2
    out.write("\n".join(lines) + "\n")
    return 0
