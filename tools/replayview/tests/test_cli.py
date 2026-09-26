"""cli: the three commands on real replays and hand-built matches, and the error paths."""

import io
from argparse import Namespace
from pathlib import Path

import pytest

from tools.replayview.cli import cmd_deaths, cmd_events, cmd_show, death_move_line, main
from tools.replayview.decode import decode
from tools.replayview.state import deaths_in_round
from tools.replayview.tests.builders import act, death, dragon, log, match, pearl, turn, upd

GOLDEN = Path(__file__).parent / "golden"
ARENA = str(GOLDEN / "arena.replay")
AUTARKY = str(GOLDEN / "autarky1.replay")


def _run(*argv):
    out, err = io.StringIO(), io.StringIO()
    code = main(list(argv), out=out, err=err)
    return code, out.getvalue(), err.getvalue()


def _recorded_deaths(path, team):
    m = decode(Path(path).read_bytes())
    alive = {d.id: d.team for d in m.initial_state.dragons}
    out = []
    for r in m.rounds:
        for e in r.events:
            if e.type == "dragon_split":
                alive[e.child_id] = e.team
            if e.type == "dragon_death" and alive[e.id] == team:
                out.append((r.round, e.id))
    return out


@pytest.mark.parametrize("path", [ARENA, AUTARKY])
def test_deaths_on_golden_replays(path):
    code, out, err = _run("deaths", path, "--team", "botv1")
    assert code == 0 and err == ""
    recorded = _recorded_deaths(path, "A")
    assert recorded
    headers = [line for line in out.splitlines() if line.startswith("DEATH ")]
    assert len(headers) == len(recorded)
    for (rnd, did), h in zip(sorted(recorded), headers):
        assert h.startswith(f"DEATH botv1 #{did} round {rnd} reason ")
    assert out.count("DEATH FRAME") == len(recorded)
    assert out.count("\ndeath move: ") == len(recorded)
    first = out.splitlines()[0]
    assert "winner B claudebot9 by team_eliminated" in first
    assert f"botv1 deaths {len(recorded)}" in first


def test_arena_death_block():
    code, out, _ = _run("deaths", ARENA, "--before", "2", "--radius", "3")
    assert code == 0
    assert "DEATH botv1 #0 round 17 reason hit_head_to_head len 11 at (5,3)" in out
    assert "round 15 (after)" in out and "round 16 (after)" in out and "round 14 (after)" not in out
    assert "round 17 DEATH FRAME: board before round 17" in out
    assert " 3 *  o a a A X . o" in out            # X on the tile it moved into
    assert ("death move: head (4,3) -> (5,3) [steps: E] reason hit_head_to_head; "
            "hit by: claudebot9 #1 head") in out
    assert "same round: claudebot9 #1 died, reason hit_head_to_head, len 4 at (5,4)" in out


def test_death_line_names_the_body_hit():
    m = decode(Path(AUTARKY).read_bytes())
    (d,) = [x for x in deaths_in_round(m, 50) if x.id == 10]
    assert death_move_line(m, d) == ("death move: head (10,10) -> (10,11) [steps: S] reason hit_other_body; "
                                     "collided with: botv1 #8 body segment 2 of len 7")
    (d,) = deaths_in_round(m, 3)
    assert death_move_line(m, d).endswith("reason hit_wall; collided with: kelp on the E edge of (19,0)")


def _logged_match():
    """botv1 is team B here. Its dragon 1 logs every round and dies hitting its own body in round 2."""
    d0 = dragon(0, "A", (0, 0), (9, 0))
    d1 = dragon(1, "B", (5, 5), (5, 6), (4, 6), (4, 5), (3, 5), facing="N")
    return match([
        [turn(1), log(1, "r0 thinking"), act(1, "E"), upd(1, (6, 5), (4, 5)), log(0, "enemy talk")],
        [turn(1), log(1, "r1 turning"), _indicator(1, "going S"), act(1, "S"), upd(1, (6, 6), (4, 6))],
        [turn(1), log(1, "r2 oops"), act(1, "W"), death(1, "hit_self"), pearl((6, 6), True)],
    ], dragons=[d0, d1], team_a="bots/claudebots/claudebot9", team_b="bots/botv1")


def _indicator(did, text):
    return log(did, text, kind="dragon_indicator")


def test_deaths_with_logs_and_botv1_on_side_b():
    m = _logged_match()
    out = "\n".join(cmd_deaths(m, Namespace(team="botv1", before=5, radius=6)))
    assert "DEATH botv1 #1 round 2 reason hit_self len 5 at (6,6)" in out
    assert "log (botv1 #1, round 0): r0 thinking" in out
    assert "log (botv1 #1, round 1): r1 turning" in out
    assert "indicator (botv1 #1, round 1): going S" in out
    assert "log (botv1 #1, round 2): r2 oops" in out
    assert "enemy talk" not in out
    assert "death move: head (6,6) -> (5,6) [steps: W] reason hit_self; collided with: own body segment 3 of len 5" in out
    # botv1 is side B yet still gets letter A as the focus.
    assert "A = botv1 #1 len 5" in out and "N = claudebot9 #0" in out


def test_no_deaths():
    m = _logged_match()
    out = cmd_deaths(m, Namespace(team="claudebot", before=5, radius=3))
    assert out[1] == "no claudebot9 deaths"


def test_show_full_and_focused():
    code, out, _ = _run("show", ARENA, "--round", "16")
    assert code == 0 and out.startswith("round 16 (after)\n") and "focus" not in out
    code, out, _ = _run("show", ARENA, "--round", "15", "--to", "16", "--dragon", "0", "--radius", "2")
    assert code == 0
    assert out.count("focus: botv1 #0") == 2
    code, out, _ = _run("show", ARENA, "--round", "17", "--dragon", "0")
    assert "dragon #0 is not on the board after round 17; full board:" in out


def test_show_logs_for_all_dragons_without_focus():
    m = _logged_match()
    out = "\n".join(cmd_show(m, Namespace(round=0, to=None, dragon=None, radius=6, team=None)))
    assert "log (botv1 #1, round 0): r0 thinking" in out and "log (claudebot9 #0, round 0): enemy talk" in out
    assert "A = botv1 #1" in out     # --team defaults to botv1 when present


def test_events():
    code, out, _ = _run("events", ARENA)
    lines = out.splitlines()
    assert code == 0
    assert "round 0 spawn botv1 #0 len 3 head (3,5)" in lines
    assert "round 9 split claudebot9 #1 -> #2 parent len 2 child len 2 child head (9,9)" in lines
    assert "round 17 pearl botv1 #0 ate (5,3)" in lines
    assert "round 17 death botv1 #0 reason hit_head_to_head len 11 at (5,3)" in lines
    code, out, _ = _run("events", ARENA, "--team", "botv1")
    assert out and all("botv1" in line for line in out.splitlines())
    m = _logged_match()
    lines = cmd_events(m, Namespace(team="botv1"))
    assert "round 1 indicator botv1 #1: going S" in lines


@pytest.mark.parametrize("argv", [
    ["deaths", "/no/such/file.replay"],
    ["deaths", str(Path(__file__))],                     # not a replay
    ["deaths", ARENA, "--team", "nosuchbot"],
    ["deaths", ARENA, "--team", "bots"],                 # matches both sides
    ["events", ARENA, "--team", ""],
    ["show", ARENA, "--round", "999"],
    ["show", ARENA, "--round", "-1"],
    ["show", ARENA, "--round", "x"],
    ["show", ARENA, "--round", "5", "--to", "2"],
    ["show", ARENA, "--round", "5", "--dragon", "99"],
    ["deaths", ARENA, "--before", "-1"],
    ["show", ARENA],                                     # --round missing
    [],
])
def test_errors_exit_2_with_one_line(argv):
    code, out, err = _run(*argv)
    assert code == 2 and out == ""
    assert err.startswith("replayview: error: ") and err.count("\n") == 1


def test_empty_file(tmp_path):
    p = tmp_path / "empty.replay"
    p.write_bytes(b"")
    code, _, err = _run("deaths", str(p))
    assert code == 2 and "empty file" in err
