"""Plain-text rendering of a ``state.Board`` for agents (no colour, deterministic).

Layout (see ``documentation/ai/replayview-spec.md``)::

    round 17 (after)  focus: botv1 #0 (len 11) head=(5,3) heading=E   vision x 2..8 y 0..6
                1
         8 9 0 0 1 2
             * * * *
         - - -              <- edge row: '-' kelp / portal label on the N edge of the row below
     2 *  . . A a . .        <- tile row; '|' or a portal label between two tiles
    legend:
      A = botv1 #0 len 11 head (5,3) facing E  [focus]
      ...

Tiles sit on a doubled grid: tile k of the window is at grid column 2k+1, and the even columns hold the
vertical edges (the W edge of each tile, plus the E edge of the last one). Edge rows work the same way
vertically; an edge row with nothing on it is left out to keep frames short.
"""

from __future__ import annotations

from typing import Optional

from .geom import canon_edge, wrap_range
from .model import DragonState, Edge, Point
from .state import Board
from .vision import vision_axes

OUR_LETTERS = "ABCDEFGHIJKLM"
ENEMY_LETTERS = "NOPQRSTUVWXYZ"
PORTAL_CHARS = "0123456789abcdefghijklmnopqrstuvwxyz"
PREFIX = 5   # width of the row label: "yy * "


def portal_char(label: int) -> str:
    """Display char of a portal label: 0-9 then a-z; ``?`` past 35."""
    return PORTAL_CHARS[label] if 0 <= label < len(PORTAL_CHARS) else "?"


def window(board: Board, crop: Optional[tuple[int, int, int]]) -> tuple[list[int], list[int]]:
    """Columns and rows shown: the whole board, or ``cx-r..cx+r`` x ``cy-r..cy+r`` wrapped.

    A crop at least as wide as the board shows each column once, starting at 0.
    """
    if crop is None:
        return list(range(board.width)), list(range(board.height))
    cx, cy, r = crop
    return wrap_range(cx % board.width, r, board.width), wrap_range(cy % board.height, r, board.height)


def assign_letters(dragons: list[DragonState], ours: str, focus: Optional[int]) -> dict[int, str]:
    """Head letter per dragon id for one frame.

    Team ``ours`` gets A-M with the focus dragon first (so it is always ``A``), the rest by id; the
    other team gets N-Z by id. Dragons past the 13 letters of their side get ``#`` (body ``+``).
    """
    mine = sorted((d for d in dragons if d.team == ours), key=lambda d: (d.id != focus, d.id))
    theirs = sorted((d for d in dragons if d.team != ours), key=lambda d: d.id)
    out: dict[int, str] = {}
    for group, letters in ((mine, OUR_LETTERS), (theirs, ENEMY_LETTERS)):
        for i, d in enumerate(group):
            out[d.id] = letters[i] if i < len(letters) else "#"
    return out


def _body_char(head_char: str) -> str:
    return "+" if head_char == "#" else head_char.lower()


def _tile_chars(board: Board, cols: list[int], rows: list[int], ours: str,
                focus: Optional[int]) -> tuple[dict[Point, str], dict[int, str], list[DragonState]]:
    """Char per visible tile, the letters given out, and the dragons in view (in letter order)."""
    shown = set((x, y) for x in cols for y in rows)
    in_view = [d for d in board.dragons if any(p in shown for p in d.body)]
    letters = assign_letters(in_view, ours, focus)
    chars = {p: ("o" if p in board.pearls else ".") for p in shown}
    for d in in_view:                              # bodies first, heads on top
        for p in d.body[1:]:
            if p in shown:
                chars[p] = _body_char(letters[d.id])
    for d in in_view:
        if d.head in shown:
            chars[d.head] = letters[d.id]
    order = sorted(in_view, key=lambda d: (d.team != ours, letters[d.id] == "#", letters[d.id], d.id))
    return chars, letters, order


def _edge_char(board: Board, e: Edge, kelp: str) -> str:
    e = canon_edge(e, board.width, board.height)
    if e in board.kelp:
        return kelp
    label = board.portals.get(e)
    return portal_char(label) if label is not None else " "


def _tile_line(board: Board, y: int, cols: list[int], chars: dict[Point, str]) -> str:
    parts = []
    for x in cols:
        parts.append(_edge_char(board, Edge(x, y, "W"), "|"))
        parts.append(chars[(x, y)])
    parts.append(_edge_char(board, Edge(cols[-1] + 1, y, "W"), "|"))
    return "".join(parts)


def _edge_line(board: Board, y: int, cols: list[int]) -> str:
    """The horizontal edges on the N side of row ``y`` (``y`` may be ``height``: wraps to 0)."""
    return "".join(" " + _edge_char(board, Edge(x, y, "N"), "-") for x in cols) + " "


def _rulers(cols: list[int], vcols: set[int]) -> list[str]:
    tens = "".join(" " + (str(x // 10) if x >= 10 else " ") for x in cols)
    units = "".join(" " + str(x % 10) for x in cols)
    stars = "".join(" " + ("*" if x in vcols else " ") for x in cols)
    lines = [tens, units] + ([stars] if vcols else [])
    return [(" " * PREFIX + s).rstrip() for s in lines if s.strip()]


def _focus_line(board: Board, d: DragonState) -> str:
    vx, vy = vision_axes(board.info, d.head)
    return (f"focus: {board.labels.get(d.team, d.team)} #{d.id} (len {len(d.body)}) "
            f"head=({d.head[0]},{d.head[1]}) heading={d.facing}   "
            f"vision x {vx[0]}..{vx[-1]} y {vy[0]}..{vy[-1]}")


def _legend(board: Board, order: list[DragonState], letters: dict[int, str], focus: Optional[int],
            marks: dict[Point, str]) -> list[str]:
    lines = ["legend:"]
    for d in order:
        tag = "  [focus]" if d.id == focus else ""
        lines.append(f"  {letters[d.id]} = {board.labels.get(d.team, d.team)} #{d.id} len {len(d.body)} "
                     f"head ({d.head[0]},{d.head[1]}) facing {d.facing}{tag}")
    for p, c in sorted(marks.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        lines.append(f"  {c} = marked tile ({p[0]},{p[1]})")
    key = "  . empty   o pearl   | - kelp   0-9/a-z on an edge = portal label"
    if focus is not None:
        key += "   * on a ruler = inside focus vision"
    lines.append(key)
    return lines


def render(board: Board, *, focus: Optional[int] = None, crop: Optional[tuple[int, int, int]] = None,
           ours: Optional[str] = None, marks: Optional[dict[Point, str]] = None,
           title: Optional[str] = None) -> str:
    """Render ``board`` as text.

    * ``focus``: a dragon id on the board. It gets letter ``A``, its vision rows and columns get ``*`` on
      the rulers, and the header describes it. Raises ValueError if it is not on the board.
    * ``crop``: ``(cx, cy, radius)``; None shows the whole board.
    * ``ours``: team letter that gets A-M (default: the focus dragon's team, else ``"A"``).
    * ``marks``: tile -> char drawn over whatever is there (e.g. ``X`` for a death target); marks
      outside the window are listed in the legend but not drawn.
    * ``title``: first words of the header (default ``round N (after|before)``).
    """
    marks = dict(marks or {})
    fd = board.dragon(focus) if focus is not None else None
    if focus is not None and fd is None:
        raise ValueError(f"focus dragon #{focus} is not on the board of round {board.round} ({board.when})")
    ours = ours or (fd.team if fd else "A")
    cols, rows = window(board, crop)
    chars, letters, order = _tile_chars(board, cols, rows, ours, focus)
    for p, c in marks.items():
        p = (p[0] % board.width, p[1] % board.height)
        if p in chars:
            chars[p] = c
    vcols, vrows = (set(a) for a in vision_axes(board.info, fd.head)) if fd else (set(), set())

    header = title or f"round {board.round} ({board.when})"
    lines = [header + (f"  {_focus_line(board, fd)}" if fd else "")]
    lines += _rulers(cols, vcols)
    for i, y in enumerate(rows):
        edges = _edge_line(board, y, cols)
        if edges.strip():
            lines.append((" " * PREFIX + edges).rstrip())
        lines.append((f"{y:>2} {'*' if y in vrows else ' '} " + _tile_line(board, y, cols, chars)).rstrip())
    last = _edge_line(board, rows[-1] + 1, cols)
    if last.strip():
        lines.append((" " * PREFIX + last).rstrip())
    lines += _legend(board, order, letters, focus, marks)
    return "\n".join(lines)
