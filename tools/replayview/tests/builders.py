"""Tiny helpers to hand-build ``Match`` objects for tests.

``match(rounds_events, dragons=..., ...)`` computes each ``state_after`` with ``state.apply_events``,
so tests only list events. Events are made with the short constructors below.
"""

from tools.replayview.model import (Action, DragonState, Edge, Event, GameResult, MapInfo, Match,
                                    Portal, Round, Snapshot, TeamStanding)
from tools.replayview.state import apply_events


def dragon(did, team, *body, facing="E"):
    return DragonState(id=did, team=team, facing=facing, body=tuple(body))


def mapinfo(w=10, h=10, kelp=(), portals=(), dragons=(), name="Test"):
    return MapInfo(width=w, height=h, name=name, symmetry=None, unit_limit=None, pearl_respawn=(),
                   kelp_edges=tuple(Edge(*k) for k in kelp),
                   portals=tuple(Portal(i, i, (Edge(*a), Edge(*b))) for i, (a, b) in enumerate(portals)),
                   dragons=tuple(dragons), text="")


def match(rounds_events, dragons=(), w=10, h=10, kelp=(), portals=(), pearls=(),
          team_a="bots/botv1", team_b="bots/claudebots/claudebot9", winner=None):
    info = mapinfo(w, h, kelp, portals, dragons)
    snap = Snapshot(dragons=tuple(sorted(dragons, key=lambda d: d.id)), pearls=tuple(pearls))
    initial = snap
    rounds = []
    for i, evs in enumerate(rounds_events):
        snap = apply_events(snap, evs)
        rounds.append(Round(round=i, events=tuple(evs), state_after=snap))
    standing = TeamStanding(0, 0, 0)
    result = GameResult(terminated=True, end_reason="round_limit", winner=winner,
                        team_a=standing, team_b=standing)
    return Match(format_version=2, seed=None, team_a=team_a, team_b=team_b, result=result, map=info,
                 init_events=(), initial_state=initial, rounds=tuple(rounds))


def turn(did):
    return Event(type="turn_start", id=did)


def act(did, *steps):
    return Event(type="dragon_action", id=did, action=Action("move", steps=tuple(steps)), tle=False)


def act_split(did, n):
    return Event(type="dragon_action", id=did, action=Action("split", child_segment_count=n), tle=False)


def upd(did, head, tail, facing="E"):
    return Event(type="dragon_update", id=did, facing=facing, head=head, tail=tail)


def split(parent, child, team, parent_body, child_body, facing="E"):
    return Event(type="dragon_split", parent_id=parent, child_id=child, team=team, child_facing=facing,
                 parent_body=tuple(parent_body), child_body=tuple(child_body))


def death(did, reason):
    return Event(type="dragon_death", id=did, reason=reason)


def pearl(tile, has):
    return Event(type="tile_change", tile=tile, has_pearl=has)


def log(did, text, kind="dragon_log"):
    return Event(type=kind, id=did, text=text)
