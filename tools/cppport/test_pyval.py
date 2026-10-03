import enum
from pathlib import Path

import pytest

from tools.cppport.pyval import PyObj, Ref, decode, encode

FIXTURE = Path(__file__).parent / "fixtures" / "pyval_samples.txt"
LINES = FIXTURE.read_text().splitlines()


@pytest.mark.parametrize("line", LINES)
def test_fixture_round_trip(line):
    assert encode(decode(line)) == line


def test_fixture_not_empty():
    assert len(LINES) >= 30


def test_direct_encodings():
    assert encode({3, 1, 2}) == "s{1,2,3}"
    assert encode((5,)) == "(5,)"
    assert encode(()) == "()"
    assert encode(True) == "T" and encode(False) == "F" and encode(None) == "N"
    assert encode(1) == "1"
    assert encode(2**64 - 1) == "18446744073709551615"
    assert encode(-3) == "-3"
    assert encode(0.5) == "f0.5"
    assert encode(float("inf")) == "finf"
    assert encode(float("nan")) == "fnan"
    assert encode('a"b\\c\nd') == r'"a\"b\\c\nd"'
    assert encode({(1, 2): "x", 3: [1]}) == '{(1,2):"x",3:[1]}'
    assert encode(set()) == "s{}" and encode({}) == "{}" and encode([]) == "[]"
    assert encode(Ref("QUEEN")) == "&QUEEN"
    assert encode({(1, 0), (0, 2), (0, 1)}) == "s{(0,1),(0,2),(1,0)}"


def test_set_of_incomparable_sorts_by_text():
    assert encode({1, "a"}) == 's{"a",1}'


def test_enum_and_objects():
    class Direction(enum.Enum):
        NORTH = "N"

    assert encode(Direction.NORTH) == '@Direction{value="N"}'

    class Slotted:
        __slots__ = ("a", "b")
        def __init__(self): self.a = 1; self.b = [2]

    class Child(Slotted):
        __slots__ = ("c",)
        def __init__(self): super().__init__(); self.c = None

    class Plain:
        def __init__(self): self.z = 1; self.a = (2,)

    assert encode(Slotted()) == "@Slotted{a=1,b=[2]}"
    assert encode(Child()) == "@Child{a=1,b=[2],c=N}"
    assert encode(Plain()) == "@Plain{z=1,a=(2,)}"
    o = decode("@T{x=1,y=@U{}}")
    assert isinstance(o, PyObj) and o.type == "T" and o.fields["y"].type == "U"


def test_hook():
    class A: pass
    def hook(o):
        return "&A" if isinstance(o, A) else None
    assert encode([A(), 1], hook) == "[&A,1]"


def test_decode_values():
    assert decode("(1,)") == (1,)
    assert decode("s{1,2}") == {1, 2}
    assert decode("&x") == Ref("x")
    assert decode("T") is True and decode("N") is None
    assert decode("18446744073709551615") == 2**64 - 1


@pytest.mark.parametrize("bad", [
    "", "[1,2", "1,2)", "(1,2", "{1:2", "s{1", "[1]x", "1 2", "N N", "[1,]", "(1,2,)",
    "{1}", "{1:}", '"abc', '"a\\x"', "@T", "@T{x}", "@T{x=1", "&", "f", "007", "-0", "-", "s", "[,]", "{1:2,}",
])
def test_decode_rejects(bad):
    with pytest.raises(ValueError):
        decode(bad)
