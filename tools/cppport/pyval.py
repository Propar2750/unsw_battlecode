"""pyval: text encoding of Python values for the C++ port's golden cases (spec §7.1).

Grammar, one value per line, no whitespace outside strings:
  N | T | F | int | f<repr(float)> | "str" (escapes \\ \" \n only)
  [a,b] | (a,b) | (a,) | {k:v,...} (insertion order) | s{a,b} (sorted)
  @Type{field=v,...} | &name
Mirrored by bots/ourbot/cpptests/pyval.hpp.
"""
import enum
import re
from dataclasses import dataclass, field

_INT = re.compile(r"0|-?[1-9][0-9]*")
_FLOAT = re.compile(r"[0-9A-Za-z+\-.]+")
_NAME = re.compile(r"[A-Za-z0-9_.]+")


@dataclass
class PyObj:
    type: str
    fields: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Ref:
    name: str


def _str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r") + '"'


def _sorted_texts(items, enc):
    """Canonical set order, independent of hash order: all ints or all strs sort by value; all tuples sort by
    value only if every pair is comparable; anything else sorts the whole set by encoded text."""
    if all(type(x) is int for x in items) or all(type(x) is str for x in items):
        return [enc(x) for x in sorted(items)]
    if all(type(x) is tuple for x in items):
        try:
            for a in items:
                for b in items:
                    a < b
            return [enc(x) for x in sorted(items)]
        except TypeError:
            pass
    return sorted(enc(x) for x in items)


def _obj_fields(obj):
    cls = type(obj)
    if not hasattr(obj, "__dict__") and not any("__slots__" in c.__dict__ for c in cls.__mro__ if c is not object):
        raise TypeError(f"pyval: cannot encode value of type {cls.__name__}")
    out = []
    for cls in reversed(type(obj).__mro__):
        slots = cls.__dict__.get("__slots__", ())
        if isinstance(slots, str):
            slots = (slots,)
        for s in slots:
            if s in ("__dict__", "__weakref__"):
                continue
            if hasattr(obj, s):
                out.append((s, getattr(obj, s)))
    if hasattr(obj, "__dict__"):
        out.extend(vars(obj).items())
    return out


def encode(obj, hook=None):
    """Encode obj; if hook(obj) returns a str, that str is used for obj (checked at every level)."""
    def enc(o):
        if hook is not None:
            h = hook(o)
            if isinstance(h, str):
                return h
        if o is None:
            return "N"
        if o is True:
            return "T"
        if o is False:
            return "F"
        if isinstance(o, enum.Enum):
            return "@" + type(o).__name__ + "{value=" + enc(o.value) + "}"
        if isinstance(o, int):
            return str(int(o))
        if isinstance(o, float):
            return "f" + repr(o)
        if isinstance(o, str):
            return _str(o)
        if isinstance(o, Ref):
            return "&" + o.name
        if isinstance(o, PyObj):
            return "@" + o.type + "{" + ",".join(k + "=" + enc(v) for k, v in o.fields.items()) + "}"
        if isinstance(o, list):
            return "[" + ",".join(enc(x) for x in o) + "]"
        if isinstance(o, tuple):
            return "(" + ",".join(enc(x) for x in o) + ("," if len(o) == 1 else "") + ")"
        if isinstance(o, dict):
            return "{" + ",".join(enc(k) + ":" + enc(v) for k, v in o.items()) + "}"
        if isinstance(o, (set, frozenset)):
            return "s{" + ",".join(_sorted_texts(list(o), enc)) + "}"
        return "@" + type(o).__name__ + "{" + ",".join(k + "=" + enc(v) for k, v in _obj_fields(o)) + "}"
    return enc(obj)


class _Parser:
    def __init__(self, s):
        self.s = s
        self.i = 0

    def err(self, msg):
        raise ValueError(f"pyval: {msg} at offset {self.i}")

    def peek(self):
        return self.s[self.i] if self.i < len(self.s) else ""

    def eat(self, c):
        if self.peek() != c:
            self.err(f"expected {c!r}")
        self.i += 1

    def match(self, rx):
        m = rx.match(self.s, self.i)
        if not m:
            self.err("bad token")
        self.i = m.end()
        return m.group()

    def seq(self, close, item):
        """Parse 'item (, item)* close' (or just close if empty); returns (items, trailing_comma)."""
        out = []
        trailing = False
        if self.peek() == close:
            self.i += 1
            return out, trailing
        while True:
            out.append(item())
            c = self.peek()
            if c == ",":
                self.i += 1
                if self.peek() == close:
                    self.i += 1
                    return out, True
            elif c == close:
                self.i += 1
                return out, False
            else:
                self.err(f"expected ',' or {close!r}")

    def value(self):
        c = self.peek()
        if c == "":
            self.err("unexpected end")
        if c == "N":
            self.i += 1
            return None
        if c == "T":
            self.i += 1
            return True
        if c == "F":
            self.i += 1
            return False
        if c == "f":
            self.i += 1
            tok = self.match(_FLOAT)
            try:
                return float(tok)
            except ValueError:
                self.err("bad float")
        if c == '"':
            return self.string()
        if c == "[":
            self.i += 1
            items, trailing = self.seq("]", self.value)
            if trailing:
                self.err("trailing comma in list")
            return items
        if c == "(":
            self.i += 1
            items, trailing = self.seq(")", self.value)
            if trailing != (len(items) == 1):
                self.err("bad tuple comma")
            return tuple(items)
        if c == "{":
            self.i += 1
            return self.dict_body()
        if c == "s":
            self.i += 1
            self.eat("{")
            items, trailing = self.seq("}", self.value)
            if trailing:
                self.err("trailing comma in set")
            self.hashable(items)
            return set(items)
        if c == "@":
            self.i += 1
            name = self.match(_NAME)
            self.eat("{")
            items, trailing = self.seq("}", self.field)
            if trailing:
                self.err("trailing comma in object")
            return PyObj(name, dict(items))
        if c == "&":
            self.i += 1
            return Ref(self.match(_NAME))
        if c == "-" or c.isdigit():
            return int(self.match(_INT))
        self.err("unexpected character")

    def field(self):
        name = self.match(_NAME)
        self.eat("=")
        return name, self.value()

    def pair(self):
        k = self.value()
        self.eat(":")
        return k, self.value()

    def dict_body(self):
        items, trailing = self.seq("}", self.pair)
        if trailing:
            self.err("trailing comma in dict")
        self.hashable([k for k, _ in items])
        return dict(items)

    def hashable(self, xs):
        for x in xs:
            try:
                hash(x)
            except TypeError:
                self.err("unhashable set element / dict key")

    def string(self):
        self.eat('"')
        out = []
        while True:
            c = self.peek()
            if c == "":
                self.err("unterminated string")
            self.i += 1
            if c == '"':
                return "".join(out)
            if c == "\\":
                e = self.peek()
                self.i += 1
                if e == "n":
                    out.append("\n")
                elif e == "r":
                    out.append("\r")
                elif e in ('"', "\\"):
                    out.append(e)
                else:
                    self.err("bad escape")
            else:
                out.append(c)


def decode(s):
    p = _Parser(s)
    v = p.value()
    if p.i != len(s):
        p.err("trailing characters")
    return v
