"""Decode a ``.replay`` file into a ``model.Match``. The only code that knows the file format.

A replay is one packed Cap'n Proto message whose root is a ``Replay`` struct: the map text, the two bot
names, a flat list of events and the game result. This module is a port of the official viewer's decoder
(unswbc 1.1.0, see ``FORMAT.md``): the capnp reader, the event conversion, the map-text parser and the
round-by-round state reconstruction. ``to_json`` gives the exact structure that
``dev/dump_golden.mjs`` produces from the official JavaScript, which the golden tests compare against.

Public API: ``decode(data) -> Match``, ``to_json(match) -> dict``, ``ReplayError``.

Edge cases, all handled the way the official viewer handles them:

* Events before the first ``round_start`` go to ``Match.init_events`` and are **not** applied to
  ``Match.initial_state`` (real replays repeat each spawn there as a ``dragon_update``).
* A round with no events (only its ``round_start``) is a ``Round`` with ``events == ()`` and the previous
  state carried over. A replay with no ``round_start`` at all has ``rounds == ()``.
* A dragon that dies in the first round (or any round) is in the state before that round and absent from
  that round's ``state_after``; its ``dragon_death`` event carries the reason.
* A split changes the parent's body to ``parent_body`` and adds a new dragon ``child_id`` in the same
  round's ``state_after``. Events for dragon ids that do not exist (already dead) change nothing.
* The initial state has no pearls: pearls appear only through ``tile_change`` events.
"""

from __future__ import annotations

import re
import struct
from typing import Optional

from .model import (
    Action,
    DebugDraw,
    DragonState,
    Edge,
    Event,
    GameResult,
    Instructions,
    MapInfo,
    Match,
    PearlRespawn,
    Point,
    Portal,
    Round,
    Snapshot,
    TeamStanding,
)

__all__ = ["ReplayError", "decode", "to_json"]

MAX_FORMAT_VERSION = 2


class ReplayError(Exception):
    """The bytes are not a replay this decoder understands.

    ``offset`` is a byte offset: into the input file for errors in the packed encoding and the segment
    table, into the unpacked message (segment table included) for errors in pointers, structs and field
    values, and ``None`` for errors in the embedded map text.
    """

    def __init__(self, offset: Optional[int], msg: str):
        super().__init__(f"offset {offset}: {msg}" if offset is not None else msg)
        self.offset = offset
        self.msg = msg


# --------------------------------------------------------------------------------------------------
# Cap'n Proto: unpacking, framing and a minimal read-only pointer reader.


def _unpack(data: bytes) -> bytes:
    """Undo capnp packing. Each tag byte says which of the next word's 8 bytes follow; tag 0x00 is
    followed by a count of extra zero words, tag 0xFF by 8 literal bytes, a count, and that many literal
    words. A stream may end right after a 0x00/0xFF word without its count (treated as count 0)."""
    out = bytearray()
    i, n = 0, len(data)
    while i < n:
        tag = data[i]
        i += 1
        if tag == 0x00:
            out += bytes(8)
            if i < n:
                out += bytes(8 * data[i])
                i += 1
        elif tag == 0xFF:
            if i + 8 > n:
                raise ReplayError(i, "truncated packed word")
            out += data[i:i + 8]
            i += 8
            if i < n:
                count = data[i]
                i += 1
                if i + 8 * count > n:
                    raise ReplayError(i, "truncated packed literal run")
                out += data[i:i + 8 * count]
                i += 8 * count
        else:
            word = bytearray(8)
            for bit in range(8):
                if tag & (1 << bit):
                    if i >= n:
                        raise ReplayError(i, "truncated packed word")
                    word[bit] = data[i]
                    i += 1
            out += word
    return bytes(out)


_U16 = struct.Struct("<H").unpack_from
_U32 = struct.Struct("<I").unpack_from
_I32 = struct.Struct("<i").unpack_from
_U64 = struct.Struct("<Q").unpack_from
_PTR = struct.Struct("<iI").unpack_from  # low half signed (offsets are signed), high half unsigned


class _Message:
    """Unpacked message: ``buf`` plus the (start, end) byte range of every segment."""

    def __init__(self, buf: bytes):
        self.buf = buf
        if len(buf) < 8:
            raise ReplayError(0, "message too short for a segment table")
        count = _U32(buf, 0)[0] + 1
        header = 4 + 4 * count
        header += header % 8
        if header + 4 * count > len(buf) or count > len(buf):
            raise ReplayError(0, f"segment table for {count} segments does not fit")
        self.segs: list[tuple[int, int]] = []
        pos = header
        for k in range(count):
            size = _U32(buf, 4 + 4 * k)[0] * 8
            if pos + size > len(buf):
                raise ReplayError(4 + 4 * k, f"segment {k} ({size} bytes) runs past the end")
            self.segs.append((pos, pos + size))
            pos += size
        if self.segs[0][1] - self.segs[0][0] < 8:
            raise ReplayError(header, "segment 0 has no root pointer")

    def seg(self, index: int, at: int) -> tuple[int, int]:
        if index >= len(self.segs):
            raise ReplayError(at, f"far pointer to missing segment {index}")
        return self.segs[index]

    def resolve(self, seg: int, off: int) -> Optional[tuple[int, int, int, int]]:
        """Follow the pointer at absolute ``off`` in segment ``seg``.

        Returns None for a null pointer, else ``(kind, target_seg, content_off, high_word)`` where kind is
        0 (struct) or 1 (list) and ``high_word`` is the size/element info from the (landing) pointer."""
        buf = self.buf
        lo, hi = _PTR(buf, off)
        if lo == 0 and hi == 0:
            return None
        kind = lo & 3
        if kind == 2:
            double = (lo >> 2) & 1
            start, end = self.seg(hi, off)
            pad = start + ((lo & 0xFFFFFFFF) >> 3) * 8
            if pad + (16 if double else 8) > end:
                raise ReplayError(off, "far pointer landing pad out of bounds")
            lo2, hi2 = _PTR(buf, pad)
            if not double:
                k2 = lo2 & 3
                if k2 not in (0, 1):
                    raise ReplayError(pad, "far pointer lands on a non struct/list pointer")
                return k2, hi, pad + 8 + (lo2 >> 2) * 8, hi2
            if lo2 & 3 != 2 or (lo2 >> 2) & 1:
                raise ReplayError(pad, "double-far landing pad is not a single far pointer")
            cstart, _ = self.seg(hi2, pad)
            lo3, hi3 = _PTR(buf, pad + 8)
            k3 = lo3 & 3
            if k3 not in (0, 1):
                raise ReplayError(pad + 8, "double-far tag is not a struct/list pointer")
            return k3, hi2, cstart + ((lo2 & 0xFFFFFFFF) >> 3) * 8, hi3
        if kind == 3:
            raise ReplayError(off, "capability pointer in a replay")
        return kind, seg, off + 8 + (lo >> 2) * 8, hi


class _Struct:
    """A struct view. A null struct reads every field as zero and every pointer as null.

    A struct written with a smaller data or pointer section than the schema expects reads the missing
    fields as zero / null (standard capnp). capnp-es gets the same values by copying such a struct into
    a full-size one on first access.

    Bounds are checked per field when it is read (a DataView read in capnp-es): a struct whose declared
    size runs past its segment is fine as long as the fields actually read lie inside it."""

    __slots__ = ("m", "seg", "end", "data", "dlen", "ptrs", "pcount")

    def __init__(self, m: _Message, seg: int, data: int, dlen: int, pcount: int):
        self.m, self.seg, self.data, self.dlen = m, seg, data, dlen
        self.ptrs, self.pcount = data + dlen, pcount
        self.end = m.segs[seg][1] if m.segs else 0

    @classmethod
    def null(cls, m: _Message) -> "_Struct":
        return cls(m, 0, 0, 0, 0)

    def _field(self, off: int, size: int) -> bool:
        if off + size > self.dlen:
            return False
        if self.data + off + size > self.end:
            raise ReplayError(self.data + off, "struct field lies outside its segment")
        return True

    def u8(self, off: int) -> int:
        return self.m.buf[self.data + off] if self._field(off, 1) else 0

    def u16(self, off: int) -> int:
        return _U16(self.m.buf, self.data + off)[0] if self._field(off, 2) else 0

    def u32(self, off: int) -> int:
        return _U32(self.m.buf, self.data + off)[0] if self._field(off, 4) else 0

    def i32(self, off: int) -> int:
        return _I32(self.m.buf, self.data + off)[0] if self._field(off, 4) else 0

    def u64(self, off: int) -> int:
        return _U64(self.m.buf, self.data + off)[0] if self._field(off, 8) else 0

    def bit(self, n: int) -> bool:
        return bool(self.u8(n // 8) & (1 << (n % 8)))

    def _ptr(self, i: int) -> Optional[tuple[int, int, int, int]]:
        if i >= self.pcount:
            return None
        at = self.ptrs + 8 * i
        if at + 8 > self.end:
            raise ReplayError(at, "struct pointer lies outside its segment")
        return self.m.resolve(self.seg, at)

    def has(self, i: int) -> bool:
        return self._ptr(i) is not None

    def struct(self, i: int) -> "_Struct":
        r = self._ptr(i)
        if r is None:
            return _Struct.null(self.m)
        kind, seg, off, hi = r
        if kind != 0:
            raise ReplayError(self.ptrs + 8 * i, "expected a struct pointer")
        return _make_struct(self.m, seg, off, hi & 0xFFFF, hi >> 16)

    def _list(self, i: int) -> Optional[tuple[int, int, int, int]]:
        r = self._ptr(i)
        if r is None:
            return None
        kind, seg, off, hi = r
        if kind != 1:
            raise ReplayError(self.ptrs + 8 * i, "expected a list pointer")
        return seg, off, hi & 7, hi >> 3

    def text(self, i: int) -> str:
        r = self._list(i)
        if r is None:
            return ""
        seg, off, size, count = r
        if size != 2:
            raise ReplayError(off, "text is not a byte list")
        if count == 0:
            raise ReplayError(off, "text without its NUL terminator")
        _check_range(self.m, seg, off, count - 1)
        raw = self.m.buf[off:off + count - 1]
        return raw.decode("utf-8", errors="replace")

    def u16_list(self, i: int) -> list[int]:
        r = self._list(i)
        if r is None:
            return []
        seg, off, size, count = r
        if size == 7:  # capnp-es ignores the element size here except for composite lists
            raise ReplayError(off, "expected a list of 16-bit values")
        _check_range(self.m, seg, off, 2 * count)
        return [_U16(self.m.buf, off + 2 * k)[0] for k in range(count)]

    def struct_list(self, i: int) -> list["_Struct"]:
        r = self._list(i)
        if r is None:
            return []
        seg, off, size, _words = r
        if size != 7:
            raise ReplayError(off, "expected a composite (struct) list")
        # Like capnp-es, trust the tag's element count and size (not the pointer's word count), and
        # only require the elements themselves to lie inside the segment.
        _check_range(self.m, seg, off, 8)
        tag_lo, tag_hi = _PTR(self.m.buf, off)
        count = tag_lo >> 2
        dw, pc = tag_hi & 0xFFFF, tag_hi >> 16
        step = 8 * (dw + pc)
        if count < 0 or count > 64 * len(self.m.buf):  # capnp-es's traversal limit is 64x the input size
            raise ReplayError(off, f"composite list claims {count} elements")
        base = off + 8
        _check_range(self.m, seg, base, count * step)
        return [_Struct(self.m, seg, base + k * step, 8 * dw, pc) for k in range(count)]


def _check_range(m: _Message, seg: int, off: int, nbytes: int) -> None:
    start, end = m.segs[seg]
    if off < start or off + nbytes > end:
        raise ReplayError(off, f"{nbytes} bytes at this offset fall outside segment {seg}")


def _make_struct(m: _Message, seg: int, off: int, dwords: int, pcount: int) -> _Struct:
    start, _ = m.segs[seg]
    if off < start:
        raise ReplayError(off, f"struct starts before segment {seg}")
    return _Struct(m, seg, off, 8 * dwords, pcount)


def _root(m: _Message) -> _Struct:
    start, _ = m.segs[0]
    r = m.resolve(0, start)
    if r is None or r[0] != 0:
        raise ReplayError(start, "root pointer is not a struct")
    _, seg, off, hi = r
    return _make_struct(m, seg, off, hi & 0xFFFF, hi >> 16)


# --------------------------------------------------------------------------------------------------
# Schema values -> model (the viewer's Tf / wf / Cf / Nf).

_DIRS = ("N", "E", "S", "W")
_TEAMS = ("A", "B")
_REASONS = ("hit_wall", "hit_self", "hit_other_body", "hit_head_to_head", "no_valid_action")
_END_REASONS = ("team_eliminated", "round_limit")
_SHAPES = ("line", "dot")
_HIT_KINDS = (None, "empty", "kelp", "ally", "allyHead", "enemy", "enemyHead")


def _enum(table: tuple, value: int, what: str, s: _Struct):
    if 0 <= value < len(table):
        return table[value]
    raise ReplayError(s.data, f"unknown {what} ordinal {value}")


def _point(s: _Struct) -> Point:
    return (s.i32(0), s.i32(4))


def _event(e: _Struct, version: int) -> Event:
    kind = e.u16(0)
    v = e.struct(0)
    if kind == 0:
        return Event("round_start", round=v.i32(0))
    if kind == 1:
        return Event("turn_start", id=v.i32(0))
    if kind == 2:
        return Event("pearl_countdown", tile=_point(v.struct(0)), countdown=v.i32(0))
    if kind == 3:
        return Event("tile_change", tile=_point(v.struct(0)), has_pearl=v.bit(0))
    if kind == 4:
        action = None
        if v.has(0):
            a = v.struct(0)
            which = a.u16(0)
            if which == 0:
                action = Action("move", steps=tuple(_enum(_DIRS, d, "Direction", a) for d in a.u16_list(0)))
            elif which == 1:
                action = Action("split", child_segment_count=a.i32(4))
            elif which == 2:
                action = Action("suicide")
            else:
                raise ReplayError(a.data, f"unknown action kind {which}")
        instructions = None
        if v.has(1):
            ins = v.struct(1)
            instructions = Instructions(count=ins.u64(0), exceeded=ins.bit(64))
        return Event("dragon_action", id=v.i32(0), action=action, instructions=instructions, tle=v.bit(32))
    if kind in (5, 6, 7):
        name = ("engine_log", "dragon_log", "dragon_indicator")[kind - 5]
        return Event(name, id=v.i32(0), text=v.text(0))
    if kind == 8:
        d = v.struct(0)
        shape = d.u16(0)
        if shape not in (0, 1):
            raise ReplayError(d.data, f"unknown debug shape {shape}")
        draw = DebugDraw(shape=_SHAPES[shape], from_=_point(d.struct(0)), to=_point(d.struct(1)),
                         red=d.u8(2), green=d.u8(3), blue=d.u8(4))
        return Event("debug_draw", id=v.i32(0), draw=draw)
    if kind == 9:
        return Event("dragon_update", id=v.i32(0), facing=_enum(_DIRS, v.u16(4), "Direction", v),
                     head=_point(v.struct(0)), tail=_point(v.struct(1)))
    if kind == 10:
        return Event("dragon_split", parent_id=v.i32(0), child_id=v.i32(4),
                     team=_enum(_TEAMS, v.u16(8), "Team", v),
                     child_facing=_enum(_DIRS, v.u16(10), "Direction", v),
                     parent_body=tuple(_point(p) for p in v.struct_list(0)),
                     child_body=tuple(_point(p) for p in v.struct_list(1)))
    if kind == 11:
        return Event("dragon_death", id=v.i32(0), reason=_enum(_REASONS, v.u16(4), "DragonDeathReason", v))
    if kind == 12:
        result = v.u16(6)
        if result not in (0, 1):
            raise ReplayError(v.data, "unknown sonar result")
        return Event("sonar_ping", sender_id=v.i32(0), direction=_enum(_DIRS, v.u16(4), "Direction", v),
                     value=v.u32(8) if version < 2 else v.u64(16),
                     origin=_point(v.struct(0)), end=_point(v.struct(1)),
                     hit_id=v.i32(12) if result == 1 else None,
                     hit_kind=_HIT_KINDS[v.u16(24)] if v.u16(24) < len(_HIT_KINDS) else None)
    raise ReplayError(e.data, f"unknown event kind {kind}")


def _standing(s: _Struct) -> TeamStanding:
    return TeamStanding(dragon_count=s.i32(0), longest_dragon=s.i32(4), total_length=s.i32(8))


def _result(r: _Struct) -> GameResult:
    end = r.u16(2)
    if end >= len(_END_REASONS):
        raise ReplayError(r.data, "unsupported game result (end reason)")
    which = r.u16(4)
    if which not in (0, 1):
        raise ReplayError(r.data, "unsupported game result (winner)")
    winner = _enum(_TEAMS, r.u16(6), "Team", r) if which == 1 else None
    return GameResult(terminated=r.bit(0), end_reason=_END_REASONS[end], winner=winner,
                      team_a=_standing(r.struct(0)), team_b=_standing(r.struct(1)))


# --------------------------------------------------------------------------------------------------
# Map text (the viewer's Ra.fromMapText).

_ALIASES = {"SNAKE": "DRAGON", "SNAKE_COUNT": "DRAGON_COUNT"}
_SYMMETRIES = ("x", "y", "xy")
# JavaScript's whitespace (for String.trim and /\s+/), which differs from Python's str.split / str.strip.
_JS_WS = "[\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]"
_JS_SPLIT = re.compile(_JS_WS + "+")
_JS_TRIM = re.compile(f"^{_JS_WS}+|{_JS_WS}+$")
_JS_INT = re.compile(r"[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?")


def _js_number(s: str) -> Optional[int]:
    """JavaScript ``Number(s)`` restricted to whole results; None where JS gives NaN or a fraction."""
    if _JS_INT.fullmatch(s):
        f = float(s)
        return int(f) if f.is_integer() else None
    m = re.fullmatch(r"0([xXoObB])([0-9a-fA-F]+)", s)
    if m:
        try:
            return int(m.group(2), {"x": 16, "o": 8, "b": 2}[m.group(1).lower()])
        except ValueError:
            return None
    return None


def _ints(fields: list[str], start: int, what: str) -> list[int]:
    out = []
    for f in fields[start:]:
        v = _js_number(f)
        if v is None:
            raise ReplayError(None, f"{what} needs whole numbers: {' '.join(fields)}")
        out.append(v)
    return out


def _need(values: list[int], n: int, line: str) -> None:
    if len(values) < n:
        raise ReplayError(None, f"too few numbers in map line: {line}")


def _jsmod(a: int, b: int) -> int:
    r = abs(a) % abs(b)
    return -r if a < 0 else r


def _facing(body: list[Point], w: int, h: int) -> str:
    if len(body) < 2:
        return "E"
    (hx, hy), (nx, ny) = body[0], body[1]
    a, o = _jsmod(hx - nx + w, w), _jsmod(hy - ny + h, h)
    if a == 1:
        return "E"
    if a == w - 1:
        return "W"
    if o == 1:
        return "S"
    if o == h - 1:
        return "N"
    return "E"


def _edge_slot(edge_id: int, w: int, h: int) -> tuple[bool, int, Edge]:
    row, col = edge_id // (w + 1), edge_id % (w + 1)
    if row < 0 or row > 2 * h:
        raise ReplayError(None, f"edge id {edge_id} is outside the boundary grid")
    if row % 2 == 0:
        if col >= w:
            raise ReplayError(None, f"edge id {edge_id} is a horizontal padding slot")
        return True, (row // 2) * w + col, Edge(col, row // 2, "N")
    y = (row - 1) // 2
    return False, y * (w + 1) + col, Edge(col, y, "W")


def _edge_key(e: Edge, w: int, h: int) -> str:
    if e.side == "N":
        kind, x, y = "H", e.x, e.y
    elif e.side == "S":
        kind, x, y = "H", e.x, e.y + 1
    elif e.side == "W":
        kind, x, y = "V", e.x, e.y
    else:
        kind, x, y = "V", e.x + 1, e.y
    if kind == "H" and y == h:
        y = 0
    if kind == "V" and x == w:
        x = 0
    return f"{kind}:{x},{y}"


def _parse_map(text: str) -> MapInfo:
    w = h = 0
    unit_limit = symmetry = name = None
    hedges: list[int] = []
    vedges: list[int] = []
    respawn: list[tuple[int, int]] = []
    portal_ends: dict[int, list[Edge]] = {}
    dragons: list[DragonState] = []
    declared = {"TILE": -1, "EDGE": -1, "DRAGON": -1}
    seen = {"TILE": 0, "EDGE": 0, "DRAGON": 0}
    for raw in text.split("\n"):
        line = raw[:-1] if raw.endswith("\r") else raw
        line = _JS_TRIM.sub("", line)
        if not line or line.startswith("#"):
            continue
        if line == "END":
            break
        fields = _JS_SPLIT.split(line)
        key = _ALIASES.get(fields[0], fields[0])
        if key == "MAP":
            vals = _ints(fields, 1, "MAP")
            _need(vals, 2, line)
            w, h = vals[0], vals[1]
            if w <= 0 or h <= 0:
                raise ReplayError(None, f"map must be at least 1x1, got {w}x{h}")
            hedges = [0] * ((h + 1) * w)
            vedges = [0] * (h * (w + 1))
            respawn = [(0, 0)] * (w * h)
            continue
        if w == 0:
            raise ReplayError(None, f'MAP must come before "{line}"')
        if key == "ROUNDS":
            pass
        elif key == "UNIT_LIMIT":
            vals = _ints(fields, 1, "UNIT_LIMIT")
            if len(fields) != 2 or vals[0] <= 0:
                raise ReplayError(None, f"UNIT_LIMIT needs one positive count: {line}")
            unit_limit = vals[0]
        elif key == "MAP_NAME":
            name = _JS_TRIM.sub("", line[len(key):]) or None
        elif key == "SYMMETRY":
            if len(fields) != 2 or fields[1] not in _SYMMETRIES:
                raise ReplayError(None, f"SYMMETRY must be one of x, y, xy: {line}")
            symmetry = fields[1]
        elif key in ("TILE_COUNT", "EDGE_COUNT", "DRAGON_COUNT"):
            vals = _ints(fields, 1, key)
            _need(vals, 1, line)
            declared[key[:-6]] = vals[0]
        elif key == "TILE":
            vals = _ints(fields, 1, "TILE")
            _need(vals, 4, line)
            x, y, lo, hi = vals[:4]
            if not (0 <= x < w and 0 <= y < h):
                raise ReplayError(None, f"TILE ({x},{y}) is out of bounds")
            respawn[y * w + x] = (lo, hi)
            seen["TILE"] += 1
        elif key == "EDGE":
            vals = _ints(fields, 1, "EDGE")
            _need(vals, 2, line)
            edge_id, etype = vals[0], vals[1]
            horizontal, index, edge = _edge_slot(edge_id, w, h)
            value = 1 if etype == 1 else 2 if etype == 2 else 0
            (hedges if horizontal else vedges)[index] = value
            if etype == 2:
                _need(vals, 3, line)
                if vals[2] < 0:
                    raise ReplayError(None, f"EDGE {edge_id} is a portal without a portal id")
                portal_ends.setdefault(vals[2], []).append(edge)
            seen["EDGE"] += 1
        elif key == "DRAGON":
            vals = _ints(fields, 1, "DRAGON")
            _need(vals, 2, line)
            team, count, coords = vals[0], vals[1], vals[2:]
            if len(coords) != 2 * count:
                raise ReplayError(None, f"DRAGON declares {count} segments but lists {len(coords) / 2:g}")
            body = [(coords[k], coords[k + 1]) for k in range(0, len(coords), 2)]
            dragons.append(DragonState(id=len(dragons), team="A" if team == 0 else "B",
                                       facing=_facing(body, w, h), body=tuple(body)))
            seen["DRAGON"] += 1
        else:
            raise ReplayError(None, f'unrecognised map line "{line}"')
    if w == 0:
        raise ReplayError(None, "map has no MAP line")
    for k in ("TILE", "EDGE", "DRAGON"):
        if declared[k] != seen[k]:
            raise ReplayError(None, f"{k}_COUNT says {declared[k]} but the file holds {seen[k]}")
    portals: list[Portal] = []
    first_label: dict[str, int] = {}
    for i, pid in enumerate(sorted(portal_ends)):
        ends = portal_ends[pid]
        if len(ends) != 2:
            raise ReplayError(None, f"portal {pid} joins {len(ends)} edges, expected 2")
        pair = "|".join(sorted([_edge_key(ends[0], w, h), _edge_key(ends[1], w, h)]))
        label = first_label.setdefault(pair, i)
        portals.append(Portal(id=pid, label=label, ends=(ends[0], ends[1])))
    kelp = [Edge(x, y, "N") for y in range(h + 1) for x in range(w) if hedges[y * w + x] == 1]
    kelp += [Edge(x, y, "W") for y in range(h) for x in range(w + 1) if vedges[y * (w + 1) + x] == 1]
    pearl_respawn = tuple(PearlRespawn(i % w, i // w, lo, hi) for i, (lo, hi) in enumerate(respawn)
                          if lo != 0 or hi != 0)
    return MapInfo(width=w, height=h, name=name, symmetry=symmetry, unit_limit=unit_limit,
                   pearl_respawn=pearl_respawn, kelp_edges=tuple(kelp), portals=tuple(portals),
                   dragons=tuple(dragons), text=text)


# --------------------------------------------------------------------------------------------------
# Round reconstruction (the viewer's So / bo / Xa / Va).


class _Board:
    """Mutable state while replaying events. Dragon bodies are lists, head first."""

    def __init__(self, info: MapInfo):
        self.w, self.h = info.width, info.height
        self.pearl = bytearray(info.width * info.height)
        self.dragons: dict[int, tuple[str, str, list[Point]]] = {
            d.id: (d.team, d.facing, list(d.body)) for d in info.dragons}

    def apply(self, e: Event) -> None:
        t = e.type
        if t == "tile_change":
            x, y = e.tile
            idx = y * self.w + x
            if 0 <= idx < len(self.pearl):
                self.pearl[idx] = 1 if e.has_pearl else 0
        elif t == "dragon_update":
            d = self.dragons.get(e.id)
            if d is None:
                return
            team, _, body = d
            body.insert(0, e.head)
            while len(body) > 1 and body[-1] != e.tail:
                body.pop()
            self.dragons[e.id] = (team, e.facing, body)
        elif t == "dragon_split":
            parent = self.dragons.get(e.parent_id)
            if parent is not None:
                self.dragons[e.parent_id] = (parent[0], parent[1], list(e.parent_body))
            self.dragons[e.child_id] = (e.team, e.child_facing, list(e.child_body))
        elif t == "dragon_death":
            self.dragons.pop(e.id, None)

    def snapshot(self) -> Snapshot:
        dragons = tuple(DragonState(id=i, team=team, facing=facing, body=tuple(body))
                        for i, (team, facing, body) in sorted(self.dragons.items()))
        pearls = tuple((i % self.w, i // self.w) for i, p in enumerate(self.pearl) if p)
        return Snapshot(dragons=dragons, pearls=pearls)


def decode(data: bytes) -> Match:
    """Decode the bytes of a ``.replay`` file.

    Raises ``ReplayError`` for anything the official viewer would reject (bad packing or framing,
    out-of-bounds pointers, format version above 2, unknown enum values, a malformed map text) and for
    truncated or garbage input.
    """
    data = bytes(data)
    if not data:
        raise ReplayError(0, "empty file")
    m = _Message(_unpack(data))
    root = _root(m)
    version = root.u32(0)
    if version > MAX_FORMAT_VERSION:
        raise ReplayError(root.data, f"Replay format {version} requires a newer viewer "
                                     f"(this viewer supports up to {MAX_FORMAT_VERSION}).")
    events = [_event(e, version) for e in root.struct_list(3)]
    info = _parse_map(root.text(0))
    result = _result(root.struct(4))
    seed = root.u64(8) if root.u16(4) == 1 else None

    board = _Board(info)
    initial = board.snapshot()
    init_events: list[Event] = []
    rounds: list[tuple[int, list[Event]]] = []
    for e in events:
        if e.type == "round_start":
            rounds.append((e.round, []))
        elif not rounds:
            init_events.append(e)
        else:
            rounds[-1][1].append(e)
    built = []
    for number, evs in rounds:
        for e in evs:
            board.apply(e)
        built.append(Round(round=number, events=tuple(evs), state_after=board.snapshot()))
    return Match(format_version=version, seed=seed, team_a=root.text(1), team_b=root.text(2),
                 result=result, map=info, init_events=tuple(init_events), initial_state=initial,
                 rounds=tuple(built))


# --------------------------------------------------------------------------------------------------
# JSON (the golden structure; see FORMAT.md section 5).


def _pt(p: Point) -> list[int]:
    return [p[0], p[1]]


def _edge_json(e: Edge) -> dict:
    return {"side": e.side, "x": e.x, "y": e.y}


def _dragon_json(d: DragonState) -> dict:
    return {"body": [_pt(p) for p in d.body], "facing": d.facing, "id": d.id, "team": d.team}


def _snapshot_json(s: Snapshot) -> dict:
    return {"dragons": [_dragon_json(d) for d in s.dragons], "pearls": [_pt(p) for p in s.pearls]}


def _event_json(e: Event) -> dict:
    t = e.type
    if t == "round_start":
        return {"type": t, "round": e.round}
    if t == "turn_start":
        return {"type": t, "id": e.id}
    if t == "pearl_countdown":
        return {"type": t, "tile": _pt(e.tile), "countdown": e.countdown}
    if t == "tile_change":
        return {"type": t, "tile": _pt(e.tile), "has_pearl": e.has_pearl}
    if t == "dragon_action":
        action = None
        if e.action is not None:
            a = e.action
            if a.kind == "move":
                action = {"kind": "move", "steps": list(a.steps)}
            elif a.kind == "split":
                action = {"kind": "split", "child_segment_count": a.child_segment_count}
            else:
                action = {"kind": a.kind}
        instructions = None
        if e.instructions is not None:
            instructions = {"count": e.instructions.count, "exceeded": e.instructions.exceeded}
        return {"type": t, "id": e.id, "action": action, "instructions": instructions, "tle": e.tle}
    if t in ("engine_log", "dragon_log", "dragon_indicator"):
        return {"type": t, "id": e.id, "text": e.text}
    if t == "debug_draw":
        d = e.draw
        return {"type": t, "id": e.id, "draw": {"shape": d.shape, "from": _pt(d.from_), "to": _pt(d.to),
                                                "red": d.red, "green": d.green, "blue": d.blue}}
    if t == "dragon_update":
        return {"type": t, "id": e.id, "facing": e.facing, "head": _pt(e.head), "tail": _pt(e.tail)}
    if t == "dragon_split":
        return {"type": t, "parent_id": e.parent_id, "child_id": e.child_id, "team": e.team,
                "child_facing": e.child_facing, "parent_body": [_pt(p) for p in e.parent_body],
                "child_body": [_pt(p) for p in e.child_body]}
    if t == "dragon_death":
        return {"type": t, "id": e.id, "reason": e.reason}
    if t == "sonar_ping":
        return {"type": t, "sender_id": e.sender_id, "direction": e.direction, "value": str(e.value),
                "origin": _pt(e.origin), "end": _pt(e.end), "hit_id": e.hit_id, "hit_kind": e.hit_kind}
    raise ValueError(f"unknown event type {t}")


def _standing_json(s: TeamStanding) -> dict:
    return {"dragon_count": s.dragon_count, "longest_dragon": s.longest_dragon, "total_length": s.total_length}


def to_json(match: Match) -> dict:
    """The match as the golden JSON structure (plain dicts/lists; compare with ``==``)."""
    mp = match.map
    r = match.result
    return {
        "format_version": match.format_version,
        "seed": None if match.seed is None else str(match.seed),
        "teams": {"A": match.team_a, "B": match.team_b},
        "result": {"terminated": r.terminated, "end_reason": r.end_reason, "winner": r.winner,
                   "team_a": _standing_json(r.team_a), "team_b": _standing_json(r.team_b)},
        "map": {
            "width": mp.width, "height": mp.height, "name": mp.name, "symmetry": mp.symmetry,
            "unit_limit": mp.unit_limit,
            "pearl_respawn": [{"x": p.x, "y": p.y, "min_rounds": p.min_rounds, "max_rounds": p.max_rounds}
                              for p in mp.pearl_respawn],
            "kelp_edges": [_edge_json(e) for e in mp.kelp_edges],
            "portals": [{"id": p.id, "label": p.label, "ends": [_edge_json(x) for x in p.ends]}
                        for p in mp.portals],
            "dragons": [_dragon_json(d) for d in mp.dragons],
            "text": mp.text,
        },
        "init_events": [_event_json(e) for e in match.init_events],
        "initial_state": _snapshot_json(match.initial_state),
        "rounds": [{"round": rd.round, "events": [_event_json(e) for e in rd.events],
                    "state_after": _snapshot_json(rd.state_after)} for rd in match.rounds],
    }
