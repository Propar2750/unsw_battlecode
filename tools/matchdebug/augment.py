"""Writes a copy of a ladder replay with our bot's thinking added, for the official replay viewer (VS Code).

Ladder replays carry no bot output. After a matchdebug run we have, for every turn of ours, the bot's LOG
lines, its drawings and the functions it called. This adds them to the replay as the events the engine itself
writes for a local game (``dragonLog``, ``dragonIndicator``, ``debugDraw``), right after that dragon's
``turnStart``, where a local game has them (the engine applies LOG/DOT/LINE while it reads the reply, before
the action). The official viewer then shows them: logs as "dragon N: text" (its "hide unselected logs" option
keeps only the selected dragon's), the indicator as the dragon's label, the drawings on the board.

Per turn of ours:
- indicator: the planner and what it did (from the bot's ``TURN r ROLE did`` log, e.g. ``QUEEN split``), with
  ``DIFF`` in front when the bot now moves differently from the ladder;
- logs: ``DIFF bot now <x>, ladder did <y>`` on such turns; the bot's DEBUG LOG lines; one ``calls:`` line,
  the functions the planner called that turn, in order;
- with ``full`` (a dragon / round range): the whole call tree, one indented line per function, with call
  count and microseconds (``unswbc::update`` = waiting for input, shown without time);
- drawings: the bot's DOT / LINE commands.

How the file is changed (no byte of the original is re-encoded): the unpacked capnp message gets one extra
segment holding a new event list. A copied event keeps its data word, and its pointer becomes a far pointer
whose landing pad is the original event's own pointer word (a far pointer is copied as is), so every original
event still points at its original content. New events and their texts live in the new segment. The Replay
struct's ``events`` pointer is turned into a far pointer to the new list. The message is then packed again.

Edge cases: a struct list whose elements are not 1 data word + 1 pointer (other replay versions) is refused;
texts are UTF-8 and capped at 2000 bytes per line; an empty LOG line is kept (the engine keeps them too).
"""

from __future__ import annotations

import struct
from typing import Optional

from tools.replayview.decode import _Message, _root, _unpack

P = struct.Struct("<Q")
MAX_TEXT = 2000
KIND_LOG, KIND_INDICATOR, KIND_DRAW = 6, 7, 8


def _ptr_struct(off_words: int, dw: int, pc: int) -> int:
    return ((off_words & 0x3FFFFFFF) << 2) | ((dw | (pc << 16)) << 32)


def _ptr_list(off_words: int, size: int, count: int) -> int:
    return ((off_words & 0x3FFFFFFF) << 2) | 1 | ((size | (count << 3)) << 32)


def _ptr_far(word: int, seg: int) -> int:
    return (word << 3) | 2 | (seg << 32)


class _Seg:
    """The new segment: a growing list of 64-bit words."""

    def __init__(self):
        self.w: list[int] = []

    def alloc(self, n: int) -> int:
        at = len(self.w)
        self.w.extend([0] * n)
        return at

    def point(self, slot: int, target: int, dw: int, pc: int):
        self.w[slot] = _ptr_struct(target - slot - 1, dw, pc)

    def text(self, slot: int, s: str):
        raw = s.encode("utf-8")[:MAX_TEXT].replace(b"\0", b" ") + b"\0"   # byte count includes the NUL
        n = (len(raw) + 7) // 8
        at = self.alloc(n)
        b = raw.ljust(8 * n, b"\0")
        for k in range(n):
            self.w[at + k] = P.unpack_from(b, 8 * k)[0]
        self.w[slot] = _ptr_list(at - slot - 1, 2, len(raw))

    def point_xy(self, slot: int, x: int, y: int):
        at = self.alloc(1)
        self.w[at] = (x & 0xFFFFFFFF) | ((y & 0xFFFFFFFF) << 32)
        self.point(slot, at, 1, 0)


def _pack(buf: bytes) -> bytes:
    """capnp packing (a 0xFF word is followed by an empty literal run, which is valid)."""
    out = bytearray()
    words = [buf[i:i + 8] for i in range(0, len(buf), 8)]
    i = 0
    while i < len(words):
        w = words[i]
        tag = 0
        for b in range(8):
            if w[b]:
                tag |= 1 << b
        out.append(tag)
        if tag == 0:
            n = 0
            while i + 1 + n < len(words) and n < 255 and not any(words[i + 1 + n]):
                n += 1
            out.append(n)
            i += 1 + n
            continue
        out += bytes(x for x in w if x)
        if tag == 0xFF:
            out.append(0)
        i += 1
    return bytes(out)


def augment(raw: bytes, inserts: dict[int, list[tuple]]) -> bytes:
    """``raw``: the replay file (packed capnp). ``inserts``: index of a ``turnStart`` event in the replay's
    event list -> new events to put right after it: ``("log"|"indicator", dragon, text)`` or
    ``("dot", dragon, x, y, r, g, b)`` / ``("line", dragon, x0, y0, x1, y1, r, g, b)``."""
    buf = bytearray(_unpack(raw))
    m = _Message(bytes(buf))
    root = _root(m)
    ev_slot = root.ptrs + 8 * 3                         # Replay.events
    r = m.resolve(root.seg, ev_slot)
    if r is None or r[0] != 1:
        raise ValueError("replay has no event list")
    _kind, eseg, eoff, hi = r
    tag_lo, tag_hi = struct.unpack_from("<iI", buf, eoff)
    count, dw, pc = tag_lo >> 2, tag_hi & 0xFFFF, tag_hi >> 16
    if (dw, pc) != (1, 1):
        raise ValueError(f"unexpected Event layout {dw} data words, {pc} pointers")
    seg_start = m.segs[eseg][0]
    new_id = len(m.segs)
    total = count + sum(len(v) for v in inserts.values())
    s = _Seg()
    pad = s.alloc(1)
    tag = s.alloc(1)
    elems = s.alloc(2 * total)
    s.w[pad] = _ptr_list(tag - pad - 1, 7, 2 * total)
    s.w[tag] = ((total & 0x3FFFFFFF) << 2) | ((1 | (1 << 16)) << 32)
    k = 0
    for i in range(count):
        base = eoff + 8 + 16 * i
        data, ptr = P.unpack_from(buf, base)[0], P.unpack_from(buf, base + 8)[0]
        s.w[elems + 2 * k] = data
        if ptr == 0:
            s.w[elems + 2 * k + 1] = 0
        elif ptr & 3 == 2:
            s.w[elems + 2 * k + 1] = ptr                # far pointers are absolute: valid anywhere
        else:
            s.w[elems + 2 * k + 1] = _ptr_far((base + 8 - seg_start) // 8, eseg)
        k += 1
        for ev in inserts.get(i, ()):
            _write_event(s, elems + 2 * k, ev)
            k += 1
    # Replay.events -> far pointer to the landing pad (word 0 of the new segment)
    struct.pack_into("<Q", buf, ev_slot, _ptr_far(pad, new_id))
    segs = [bytes(buf[a:b]) for a, b in m.segs] + [b"".join(P.pack(w) for w in s.w)]
    head = struct.pack("<I", len(segs) - 1) + b"".join(struct.pack("<I", len(x) // 8) for x in segs)
    if len(head) % 8:
        head += b"\0" * (8 - len(head) % 8)
    return _pack(head + b"".join(segs))


def _write_event(s: _Seg, at: int, ev: tuple):
    kind = ev[0]
    if kind in ("log", "indicator"):
        s.w[at] = KIND_LOG if kind == "log" else KIND_INDICATOR
        body = s.alloc(2)                               # EventDragonLog: id i32 @0, text ptr0
        s.w[body] = ev[1] & 0xFFFFFFFF
        s.point(at + 1, body, 1, 1)
        s.text(body + 1, ev[2])
    else:
        s.w[at] = KIND_DRAW
        body = s.alloc(2)                               # EventDebugDraw: id i32 @0, draw ptr0
        s.w[body] = ev[1] & 0xFFFFFFFF
        s.point(at + 1, body, 1, 1)
        d = s.alloc(3)                                  # DebugDraw: shape u16 @0, rgb u8 @2..4, from, to
        if kind == "dot":
            _, _, x, y, rr, gg, bb = ev
            x1, y1, shape = x, y, 1
        else:
            _, _, x, y, x1, y1, rr, gg, bb = ev
            shape = 0
        s.w[d] = shape | ((rr & 255) << 16) | ((gg & 255) << 24) | ((bb & 255) << 32)
        s.point(body + 1, d, 1, 2)
        s.point_xy(d + 1, x, y)
        s.point_xy(d + 2, x1, y1)


# --- what goes in, from a sim.run result -------------------------------------------------------------

def _short(name: str) -> str:
    from tools.matchdebug.sim import qualified_name
    q = qualified_name(name.replace("(anonymous namespace)", "{anon}")).replace("{anon}::", "")
    return q.replace("std::__1::", "std::")


def _tree_lines(steps, fns, depth=0, out=None):
    out = [] if out is None else out
    for fn, calls, us, kids in steps:
        n = _short(fns[fn])
        wait = n.startswith(("unswbc::update", "unswbc::init"))
        out.append(f"{'  ' * depth}{n} x{calls}" + ("" if wait else f" {us}us"))
        _tree_lines(kids, fns, depth + 1, out)
    return out


def _planner_calls(steps, fns) -> Optional[str]:
    for fn, _c, _u, kids in steps:
        n = _short(fns[fn])
        if n.endswith("execute_turn"):
            return f"calls: {n} > " + ", ".join(_short(fns[k[0]]) for k in kids) if kids else f"calls: {n}"
    return None


def inserts_for(match, result: dict, full: Optional[tuple[set, range]] = None, act_text=None) -> dict[int, list]:
    """Map each of our turns in ``result`` to the events to insert after its turnStart. ``full`` =
    (dragon ids or empty for all, rounds) that get the whole call tree."""
    # flat index of each turnStart in the replay's event list (init events come first, then each round's
    # roundStart followed by its events: that is the order of the list in the file)
    idx: dict[tuple[int, int], int] = {}
    i = len(match.init_events)
    for rnd in match.rounds:
        i += 1                                          # the roundStart event
        for e in rnd.events:
            if e.type == "turn_start":
                idx[(rnd.round, e.id)] = i
            i += 1
    fns = result["fn_names"]
    out: dict[int, list] = {}
    for t in result["turns"]:
        at = idx.get((t["round"], t["dragon"]))
        if at is None:
            continue
        d = t["dragon"]
        evs = []
        turn_log = next((l for l in t["sim"]["logs"] if l.startswith("TURN ")), None)
        label = " ".join(turn_log.split()[2:]) if turn_log else (t["sim"]["indicator"] or "")
        if t["status"] == "diff":
            label = "DIFF " + label
            evs.append(("log", d, f"DIFF bot now {act_text(t['sim']['action'])}, ladder did {act_text(t['replay']['action'])}"))
        if t["status"] == "tle":
            evs.append(("log", d, "TLE on the ladder: the bot was killed this turn (not compared)"))
        if label:
            evs.append(("indicator", d, label))
        evs += [("log", d, l) for l in t["sim"]["logs"]]
        pc = _planner_calls(t["trace"], fns) if t["trace"] else None
        if pc:
            evs.append(("log", d, pc))
        if full and t["trace"] and (not full[0] or d in full[0]) and t["round"] in full[1]:
            evs.append(("log", d, f"--- call tree, round {t['round']} ---"))
            evs += [("log", d, l) for l in _tree_lines(t["trace"], fns)]
        for dr in t["sim"]["draws"]:
            evs.append(("dot", d, *dr[1:]) if dr[0] == "DOT" else ("line", d, *dr[1:]))
        out[at] = evs
    return out
