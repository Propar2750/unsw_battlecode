"""state: boards at a moment, lifespans, and death analysis."""

from pathlib import Path

import pytest

from tools.replayview.decode import decode
from tools.replayview.model import Edge
from tools.replayview.state import (apply_events, board_at, deaths_in_round, find_team, lifespans,
                                    round_index, short_name, team_labels)
from tools.replayview.tests.builders import (act, act_split, death, dragon, match, pearl, split, turn,
                                             upd)

GOLDEN = Path(__file__).parent / "golden"


def _golden(name):
    return decode((GOLDEN / f"{name}.replay").read_bytes())


# --- teams --------------------------------------------------------------------------------------

def test_team_names():
    m = match([])
    assert short_name("bots/claudebots/claudebot9") == "claudebot9"
    assert team_labels(m) == {"A": "botv1", "B": "claudebot9"}
    assert find_team(m, "botv1") == "A"
    assert find_team(m, "claudebot") == "B"
    m2 = match([], team_a="bots/claudebots/claudebot9", team_b="bots/botv1")
    assert find_team(m2, "botv1") == "B"
    for bad in ("nosuchbot", "bots", ""):
        with pytest.raises(ValueError):
            find_team(m, bad)


def test_mirror_match_labels_differ():
    m = match([], team_a="bots/botv1", team_b="bots/botv1")
    assert team_labels(m) == {"A": "botv1(A)", "B": "botv1(B)"}
    with pytest.raises(ValueError, match="both"):
        find_team(m, "botv1")


# --- boards -------------------------------------------------------------------------------------

def _two_rounds():
    d0 = dragon(0, "A", (2, 2), (1, 2), (0, 2))
    return match([[turn(0), act(0, "E"), upd(0, (3, 2), (1, 2))],
                  [pearl((5, 5), True), turn(0), act(0, "E"), upd(0, (4, 2), (2, 2))]], dragons=[d0])


def test_board_before_and_after():
    m = _two_rounds()
    assert board_at(m, 0, "before").dragon(0).body == ((2, 2), (1, 2), (0, 2))
    assert board_at(m, 0).dragon(0).body == ((3, 2), (2, 2), (1, 2))
    assert board_at(m, 1, "before").dragon(0).body == ((3, 2), (2, 2), (1, 2))
    b = board_at(m, 1)
    assert b.dragon(0).body == ((4, 2), (3, 2), (2, 2))
    assert b.pearls == {(5, 5)}
    assert (b.round, b.when, b.width, b.height) == (1, "after", 10, 10)
    assert b.occupant((4, 2))[1] == 0 and b.occupant((2, 2))[1] == 2
    assert b.occupant((1, 2)) is None


def test_bad_round_or_when():
    m = _two_rounds()
    for bad in (-1, 2, 100):
        with pytest.raises(ValueError):
            board_at(m, bad)
    with pytest.raises(ValueError):
        board_at(m, 0, "during")
    with pytest.raises(ValueError):
        round_index(match([]), 0)


def test_growth_keeps_tail():
    d0 = dragon(0, "A", (2, 2), (1, 2))
    m = match([[pearl((3, 2), False), upd(0, (3, 2), (1, 2))]], dragons=[d0])
    assert board_at(m, 0).dragon(0).body == ((3, 2), (2, 2), (1, 2))


def test_kelp_and_portals_are_canonical():
    m = match([[]], kelp=[(3, 10, "N")], portals=[((10, 4, "W"), (2, 2, "W"))])
    b = board_at(m, 0)
    assert Edge(3, 0, "N") in b.kelp
    assert b.portals == {Edge(0, 4, "W"): 0, Edge(2, 2, "W"): 0}


@pytest.mark.parametrize("name", ["arena", "colosseum", "autarky1"])
def test_apply_events_reproduces_decoder(name):
    m = _golden(name)
    for r in m.rounds:
        assert apply_events(board_at(m, r.round, "before").snapshot, r.events) == r.state_after


# --- deaths -------------------------------------------------------------------------------------

def test_hit_wall():
    d0 = dragon(0, "A", (2, 2), (1, 2))
    m = match([[turn(0), act(0, "E"), death(0, "hit_wall")]], dragons=[d0], kelp=[(3, 2, "W")])
    (d,) = deaths_in_round(m, 0)
    assert (d.reason, d.target, d.kelp, d.hit, d.length, d.head) == ("hit_wall", (3, 2), True, None, 2, (2, 2))


def test_hit_self_across_the_wrap():
    d0 = dragon(0, "A", (0, 0), (0, 9), (9, 9), (9, 0))      # a square around the corner
    m = match([[turn(0), act(0, "W"), death(0, "hit_self")]], dragons=[d0])
    (d,) = deaths_in_round(m, 0)
    assert d.target == (9, 0) and not d.kelp
    assert (d.hit.dragon_id, d.hit.index, d.hit.length) == (0, 3, 4)


def test_hit_other_body_and_sprint_path():
    d0 = dragon(0, "A", (2, 2), (1, 2), (0, 2))
    d1 = dragon(1, "B", (4, 1), (4, 2), (4, 3), facing="N")
    m = match([[turn(0), act(0, "E", "E"), upd(0, (3, 2), (1, 2)), death(0, "hit_other_body")]],
              dragons=[d0, d1])
    (d,) = deaths_in_round(m, 0)
    assert d.start == (2, 2) and d.head == (3, 2) and d.path == ((3, 2),)
    assert d.target == (4, 2)
    assert (d.hit.dragon_id, d.hit.team, d.hit.index) == (1, "B", 1)


def test_head_to_head_both_sides():
    # 0 moves E to (3,2); then 1 moves N into 0's new head. Both deaths come on 1's turn.
    d0 = dragon(0, "A", (2, 2), (1, 2))
    d1 = dragon(1, "B", (3, 3), (3, 4), facing="N")
    m = match([[turn(0), act(0, "E"), upd(0, (3, 2), (2, 2)),
                turn(1), act(1, "N"), death(0, "hit_head_to_head"), pearl((3, 2), True),
                death(1, "hit_head_to_head")]], dragons=[d0, d1])
    victim, mover = deaths_in_round(m, 0)
    assert victim.id == 0 and victim.turn_of == 1 and victim.target == (3, 2)
    assert (victim.hit.dragon_id, victim.hit.index) == (1, 0)
    assert mover.id == 1 and mover.turn_of == 1 and mover.target == (3, 2)
    # The victim is already gone when the mover's death is written; the hit still names it.
    assert (mover.hit.dragon_id, mover.hit.index, mover.hit.length) == (0, 0, 2)


def test_no_valid_action_has_no_target():
    d0 = dragon(0, "A", (2, 2), (1, 2))
    m = match([[turn(0), act_split(0, 5), death(0, "no_valid_action")],
               ], dragons=[d0])
    (d,) = deaths_in_round(m, 0)
    assert d.reason == "no_valid_action" and d.target is None and d.hit is None
    assert d.action.kind == "split"
    m = match([[turn(0), death(0, "no_valid_action")]], dragons=[d0])
    (d,) = deaths_in_round(m, 0)
    assert d.action is None and d.target is None


def test_unknown_dragon_death_is_skipped():
    m = match([[death(7, "hit_wall")]], dragons=[dragon(0, "A", (1, 1))])
    assert deaths_in_round(m, 0) == []


# --- lifespans ----------------------------------------------------------------------------------

def test_lifespans_splits_and_survivors():
    d0 = dragon(0, "A", (4, 4), (3, 4), (2, 4), (1, 4))
    d1 = dragon(1, "B", (8, 8), (8, 7))
    m = match([
        [turn(0), act_split(0, 2), split(0, 2, "A", [(4, 4), (3, 4)], [(1, 4), (2, 4)], facing="W")],
        [turn(2), act(2, "W"), death(2, "hit_wall")],
        [turn(0), act(0, "E"), upd(0, (5, 4), (4, 4)),
         turn(1), act_split(1, 1), split(1, 3, "B", [(8, 8)], [(8, 7)]), death(3, "hit_self")],
    ], dragons=[d0, d1], kelp=[(1, 4, "W")])
    spans = {s.id: s for s in lifespans(m)}
    assert sorted(spans) == [0, 1, 2, 3]
    s0 = spans[0]
    assert (s0.origin, s0.first_round, s0.death, s0.last_round, s0.final_length) == ("spawn", 0, None, 2, 2)
    s2 = spans[2]
    assert (s2.origin, s2.parent_id, s2.team, s2.first_round) == ("split", 0, "A", 0)
    assert (s2.death_round, s2.reason, s2.length_at_death, s2.last_round) == (1, "hit_wall", 2, 0)
    s3 = spans[3]   # born and died in the same round
    assert (s3.first_round, s3.death_round, s3.last_round, s3.final_length) == (2, 2, None, None)


def test_lifespans_on_golden_match_decode():
    for name in ("arena", "autarky1"):
        m = _golden(name)
        spans = lifespans(m)
        recorded = [(r.round, e.id, e.reason) for r in m.rounds for e in r.events if e.type == "dragon_death"]
        assert sorted((s.death_round, s.id, s.reason) for s in spans if s.death) == sorted(recorded)
        final_ids = {d.id for d in m.rounds[-1].state_after.dragons}
        assert {s.id for s in spans if s.death is None} == final_ids
        for s in spans:
            if s.death and s.death.reason != "no_valid_action":
                assert s.death.target is not None


def test_arena_head_to_head():
    m = _golden("arena")
    victim, mover = deaths_in_round(m, 17)
    assert (victim.id, victim.head, victim.target, victim.hit.dragon_id) == (0, (5, 3), (5, 3), 1)
    assert (mover.id, mover.target, mover.hit.dragon_id, mover.hit.index) == (1, (5, 3), 0, 0)
