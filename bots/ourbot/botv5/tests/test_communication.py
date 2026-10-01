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


def test_suicide_next_to_longer_ally():
    assert comm.should_suicide([(8, 8, 10)], 5, 5, 6, 20, 20)        # dx = dy = 3


def test_no_suicide_for_shorter_or_equal_ally():
    assert not comm.should_suicide([(6, 6, 6), (7, 7, 5)], 5, 5, 6, 20, 20)


def test_no_suicide_when_longer_ally_out_of_vision():
    assert not comm.should_suicide([(9, 5, 10)], 5, 5, 6, 20, 20)     # dx = 4
    assert not comm.should_suicide([(5, 1, 10)], 5, 5, 6, 20, 20)     # dy = 4


def test_vision_range_wraps_round_the_map():
    assert comm.should_suicide([(18, 1, 10)], 1, 18, 6, 20, 20)       # dx = dy = 3 across the edges
    assert not comm.should_suicide([(17, 1, 10)], 1, 18, 6, 20, 20)   # dx = 4 across the edge


def test_any_qualifying_message_is_enough():
    msgs = [(5, 5, 2), (15, 15, 50), (4, 6, 7)]
    assert comm.should_suicide(msgs, 5, 5, 6, 20, 20)
    assert not comm.should_suicide([], 5, 5, 6, 20, 20)


def _heard(msgs, now, length=5):
    t = comm.MergeTarget()
    t.hear(msgs, now, length)
    return t


def test_merge_target_ages_out_after_max_age():
    import hyperparameters
    age = hyperparameters.MERGE_TARGET_MAX_AGE
    t = _heard([(3, 4, 10)], 100)
    assert t.get(100 + age, 5) == (3, 4)
    assert t.get(100 + age + 1, 5) is None
    t.hear([], 100 + age + 1, 5)
    assert t.best is None


def test_merge_target_longest_of_this_turn_ties_last_read():
    assert _heard([(1, 1, 8), (2, 2, 12), (3, 3, 9)], 100).get(100, 5) == (2, 2)
    assert _heard([(1, 1, 8), (2, 2, 8)], 100).get(100, 5) == (2, 2)


def test_merge_target_newer_shorter_but_longer_than_us_overrides():
    t = _heard([(1, 1, 20)], 100)
    t.hear([(2, 2, 8)], 101, 5)
    assert t.get(101, 5) == (2, 2)


def test_merge_target_newer_ally_not_longer_than_us_does_not_override():
    t = _heard([(1, 1, 20)], 100)
    t.hear([(2, 2, 5), (3, 3, 4)], 101, 5)
    assert t.get(101, 5) == (1, 1)


def test_merge_target_not_longer_than_us_is_none():
    t = _heard([(1, 1, 5)], 100, length=4)
    assert t.get(100, 5) is None
    assert t.get(100, 6) is None
    assert t.get(100, 4) == (1, 1)
    assert _heard([(1, 1, 5)], 100, length=5).best is None


def test_merge_target_empty_msgs_keep_old():
    t = _heard([(1, 1, 8)], 100)
    t.hear([], 103, 5)
    assert t.get(103, 5) == (1, 1)
    assert comm.MergeTarget().get(0, 0) is None
