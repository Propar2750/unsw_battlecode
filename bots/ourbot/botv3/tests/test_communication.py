import communication as comm
from helper import Direction as D
from helper import Position


class SonarCt:
    """Just the sonar part of helper.Controller."""

    def __init__(self, head=(0, 0), messages=()):
        self.head = Position(*head)
        self.messages = list(messages)
        self.sent = []

    def get_position(self):
        return self.head

    def get_sonar_messages(self):
        return list(self.messages)

    def send_sonar(self, d, word):
        self.sent.append((d, word))
        return True


def test_round_trip_edges():
    for x, y, n in [(0, 0, 0), (63, 63, 1023), (17, 40, 3), (5, 0, 512)]:
        assert comm.decode(comm.encode(x, y, n)) == (x, y, n)


def test_word_fits_u64_and_unused_bits_are_zero():
    w = comm.encode(63, 63, 1023)
    assert 0 <= w < 1 << 64
    assert w & ((1 << 26) - 1) == 0


def test_length_is_capped_not_spilled_into_y():
    assert comm.decode(comm.encode(7, 9, 1024)) == (7, 9, 1023)
    assert comm.decode(comm.encode(7, 9, 5000)) == (7, 9, 1023)


def test_foreign_words_are_dropped():
    assert comm.decode(0) is None
    assert comm.decode(1806) is None
    assert comm.decode((1 << 64) - 1) is None
    assert comm.decode(comm.encode(1, 2, 3) ^ (1 << 48)) is None


def test_send_all_sends_same_word_in_four_directions():
    ct = SonarCt()
    comm.send_all(ct, 4, 5, 6)
    w = comm.encode(4, 5, 6)
    assert ct.sent == [(D.NORTH, w), (D.EAST, w), (D.SOUTH, w), (D.WEST, w)]


def test_read_keeps_order_drops_foreign_and_own():
    msgs = [comm.encode(1, 1, 3), 12345, comm.encode(8, 8, 10), comm.encode(2, 2, 4)]
    ct = SonarCt(head=(8, 8), messages=msgs)
    assert comm.read(ct) == [(1, 1, 3), (2, 2, 4)]


def test_read_with_no_messages():
    assert comm.read(SonarCt()) == []
