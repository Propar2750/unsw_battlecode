"""ascii.render on small hand-built boards, compared against exact strings."""

import pytest

from tools.replayview.ascii import assign_letters, portal_char, render
from tools.replayview.state import board_at
from tools.replayview.tests.builders import dragon, match, pearl


def _board(dragons=(), w=6, h=5, kelp=(), portals=(), pearls=(), **kw):
    m = match([[pearl(p, True) for p in pearls]], dragons=dragons, w=w, h=h, kelp=kelp, portals=portals, **kw)
    return board_at(m, 0)


def test_full_board_with_kelp_and_portals():
    b = _board(
        dragons=[dragon(0, "A", (1, 1), (0, 1)), dragon(1, "B", (4, 3), (4, 2), facing="S")],
        kelp=[(2, 1, "W"), (1, 3, "N"), (5, 5, "N")],          # (5,5,N) is the bottom boundary = (5,0,N)
        portals=[((3, 0, "W"), (0, 4, "N"))], pearls=[(3, 2)])
    assert render(b) == "\n".join([
        "round 0 (after)",
        "      0 1 2 3 4 5",
        "                -",
        " 0    . . .0. . .",
        " 1    a A|. . . .",
        " 2    . . . o n .",
        "        -",
        " 3    . . . . N .",
        "      0",
        " 4    . . . . . .",
        "                -",
        "legend:",
        "  A = botv1 #0 len 2 head (1,1) facing E",
        "  N = claudebot9 #1 len 2 head (4,3) facing S",
        "  . empty   o pearl   | - kelp   0-9/a-z on an edge = portal label",
    ])


def test_focus_crop_that_wraps_with_mark():
    b = _board(dragons=[dragon(0, "B", (0, 0), (5, 0)), dragon(1, "A", (2, 2), (2, 3))],
               w=12, h=10, kelp=[(0, 9, "W")])
    out = render(b, focus=0, crop=(0, 0, 2), marks={(1, 0): "X"})
    assert out == "\n".join([
        "round 0 (after)  focus: claudebot9 #0 (len 2) head=(0,0) heading=E   vision x 9..3 y 7..3",
        "      1 1",
        "      0 1 0 1 2",
        "      * * * * *",
        " 8 *  . . . . .",
        " 9 *  . .|. . .",
        " 0 *  . . A X .",
        " 1 *  . . . . .",
        " 2 *  . . . . N",
        "legend:",
        "  A = claudebot9 #0 len 2 head (0,0) facing E  [focus]",
        "  N = botv1 #1 len 2 head (2,2) facing E",
        "  X = marked tile (1,0)",
        "  . empty   o pearl   | - kelp   0-9/a-z on an edge = portal label"
        "   * on a ruler = inside focus vision",
    ])
    # Its body at (5,0) is out of the window, so only the head shows. 'ours' defaults to the focus
    # team (B), so the botv1 dragon gets an enemy letter.


def test_ours_gets_first_letters_and_focus_is_a():
    b = _board(dragons=[dragon(0, "A", (0, 0)), dragon(1, "B", (1, 1)), dragon(2, "B", (2, 2)),
                        dragon(3, "A", (3, 3))])
    out = render(b, focus=2, ours="B")
    assert " 2 *  . . A . . ." in out and " 1 *  . B . . . ." in out
    assert " 0 *  N . . . . ." in out and " 3 *  . . . O . ." in out
    assert render(b, ours="B").count("\n  A = claudebot9 #1") == 1


def test_letters_run_out():
    ours = [dragon(i, "A", (i % 6, i // 6)) for i in range(15)]
    b = _board(dragons=ours, w=6, h=5)
    letters = assign_letters(list(b.dragons), "A", focus=14)
    assert letters[14] == "A" and letters[0] == "B" and letters[11] == "M"
    assert letters[12] == "#" and letters[13] == "#"
    out = render(b, focus=14)
    assert " 2 *  # # A . . ." in out
    assert out.count("\n  # = botv1") == 2


def test_overflow_bodies_are_plus():
    enemies = [dragon(i, "B", (i, 0), (i, 1)) for i in range(14)]
    b = _board(dragons=enemies, w=14, h=3)
    out = render(b)
    assert " 0    N O P Q R S T U V W X Y Z #" in out
    assert " 1    n o p q r s t u v w x y z +" in out


def test_only_dragons_in_view_get_letters():
    b = _board(dragons=[dragon(0, "A", (0, 0)), dragon(1, "A", (9, 9))], w=12, h=12)
    out = render(b, focus=0, crop=(0, 0, 1))
    assert "#1" not in out


def test_bad_focus_raises():
    b = _board(dragons=[dragon(0, "A", (0, 0))])
    with pytest.raises(ValueError):
        render(b, focus=5)


def test_portal_chars():
    assert [portal_char(i) for i in (0, 9, 10, 35, 36, -1)] == ["0", "9", "a", "z", "?", "?"]
