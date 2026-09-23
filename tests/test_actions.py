import pytest

from cb import geometry as g
from cb.actions import Action, Move, Split


def test_move_serialises_directions_in_order():
    assert Move([g.N, g.N, g.E]).to_line() == "MOVE NNE"
    assert Move([g.W]).to_line() == "MOVE W"
    assert Move([g.S, g.W, g.N, g.E]).to_line() == "MOVE SWNE"


def test_move_accepts_any_iterable_and_copies_it():
    dirs = (g.E, g.E)
    m = Move(dirs)
    assert m.dirs == [g.E, g.E]
    assert m.to_line() == "MOVE EE"
    assert repr(m) == "Move(EE)"


def test_move_rejects_empty():
    with pytest.raises(ValueError):
        Move([])
    with pytest.raises(ValueError):
        Move(())


@pytest.mark.parametrize("bad", [[4], [-1], [g.N, 7], ["N"], [None]])
def test_move_rejects_bad_directions(bad):
    with pytest.raises((ValueError, TypeError)):
        Move(bad)


def test_split_serialises_count():
    assert Split(2).to_line() == "SPLIT 2"
    assert Split(5).to_line() == "SPLIT 5"
    assert Split(3).count == 3
    assert repr(Split(3)) == "Split(3)"


@pytest.mark.parametrize("count", [1, 0, -2])
def test_split_rejects_child_shorter_than_two(count):
    with pytest.raises(ValueError):
        Split(count)


def test_base_action_has_no_line():
    with pytest.raises(NotImplementedError):
        Action().to_line()
