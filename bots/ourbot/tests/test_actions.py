import actions
from conftest import FakeCt
from helper import Direction as D


def setup_function():
    actions.take()      # clear module state between tests


def test_move_records_and_forwards():
    ct = FakeCt(10, 10, head=(5, 5))
    actions.move(ct, D.EAST)
    assert ct.sent == ["MOVE E"]
    assert actions.take() == ("move", [D.EAST])


def test_moves_records_a_copy_of_the_list():
    ct = FakeCt(10, 10, head=(5, 5))
    dirs = [D.NORTH, D.NORTH, D.EAST]
    actions.moves(ct, dirs)
    dirs.append(D.WEST)
    assert ct.sent == ["MOVE NNE"]
    assert actions.take() == ("move", [D.NORTH, D.NORTH, D.EAST])


def test_split_records_and_forwards():
    ct = FakeCt(10, 10, head=(5, 5))
    actions.split(ct, 2)
    assert ct.sent == ["SPLIT 2"]
    assert actions.take() == ("split", 2)


def test_last_action_wins():
    ct = FakeCt(10, 10, head=(5, 5))
    actions.move(ct, D.NORTH)
    actions.split(ct, 2)
    actions.move(ct, D.SOUTH)
    assert actions.take() == ("move", [D.SOUTH])


def test_take_clears():
    ct = FakeCt(10, 10, head=(5, 5))
    actions.move(ct, D.NORTH)
    assert actions.take() is not None
    assert actions.take() is None
