"""Typed sonar packets with a checksum (spec docs/specs/2026-10-02-sonar.md §1), plus the merge helpers."""
import communication as comm
from helper import Direction as D


class SonarCt:
    """Just the sonar-sending part of helper.Controller."""

    def __init__(self):
        self.sent = []

    def send_sonar(self, d, word):
        self.sent.append((d, word))
        return True


OLD_TAG_WORD = (0xB07A << 48) | (5 << 42) | (6 << 36) | (7 << 26)    # the old TEAM_TAG format's (5, 6, 7)


def test_checksum_is_the_popcount_of_bits_63_to_6():
    assert comm.checksum(0) == 0
    assert comm.checksum(0x3F) == 0                       # the check bits themselves don't count
    assert comm.checksum(1 << 6) == 1
    assert comm.checksum((1 << 64) - 1) == 58


def test_queen_pos_round_trips():
    for x, y, rnd in [(0, 0, 0), (63, 63, 3), (17, 40, 401), (5, 0, 498)]:
        assert comm.decode(comm.encode_queen(x, y, rnd)) == (comm.TYPE_QUEEN_POS, x, y, rnd % 4)


def test_status_round_trips_and_caps_length():
    for x, y, n in [(0, 0, 0), (63, 63, 1023), (17, 40, 3), (5, 0, 512)]:
        assert comm.decode(comm.encode_status(x, y, n)) == (comm.TYPE_STATUS, x, y, n)
    assert comm.decode(comm.encode_status(7, 9, 1024)) == (comm.TYPE_STATUS, 7, 9, 1023)
    assert comm.decode(comm.encode_status(7, 9, 5000)) == (comm.TYPE_STATUS, 7, 9, 1023)


def test_enemies_round_trip_one_to_three_with_the_queen_part():
    xys = [(0, 0), (63, 63), (12, 34)]
    queens = [(0, 0), (63, 63), (63, 0), (0, 63), (17, 40)]
    for n in range(1, 4):
        for qx, qy in queens:
            for r in range(4):                               # every enemy r4 and every queen r4
                for qr in range(4):
                    w = comm.encode_enemies(xys[:n], 100 + r, qx, qy, 200 + qr)
                    assert comm.decode(w) == (comm.TYPE_ENEMIES, xys[:n], r, qx, qy, qr)


def test_enemies_more_than_three_packs_the_first_three():
    xys = [(1, 1), (2, 2), (3, 3), (4, 4), (5, 5)]
    assert comm.MAX_REPORTED == 3
    assert comm.decode(comm.encode_enemies(xys, 0, 9, 8, 1)) == (comm.TYPE_ENEMIES, xys[:3], 0, 9, 8, 1)


def test_enemies_with_four_entries_is_rejected():
    w = (comm.TYPE_ENEMIES << 61) | (3 << 59) | (1 << 53)       # n-1 = 3: only 3 slots exist
    assert comm.decode(w | comm.checksum(w)) is None
    w = comm.encode_enemies([(1, 2)], 0, 3, 4, 0) | (3 << 59)   # a real word with n-1 forced to 3
    w = (w & ~0x3F) | comm.checksum(w)
    assert comm.decode(w) is None


def test_enemies_queen_part_does_not_spill_into_the_enemy_part():
    a = comm.decode(comm.encode_enemies([(5, 6), (7, 8)], 1, 0, 0, 0))
    b = comm.decode(comm.encode_enemies([(5, 6), (7, 8)], 1, 63, 63, 3))
    assert a[1:3] == b[1:3] == ([(5, 6), (7, 8)], 1)


def test_distress_round_trips_one_to_three_ids():
    ids = [2, 65535, 37]
    for n in range(1, 4):
        assert comm.decode(comm.encode_distress(ids[:n])) == (comm.TYPE_DISTRESS, ids[:n])


def test_distress_packs_the_first_three_and_masks_ids_to_16_bits():
    assert comm.decode(comm.encode_distress([4, 5, 6, 7])) == (comm.TYPE_DISTRESS, [4, 5, 6])
    assert comm.decode(comm.encode_distress([65536 + 9])) == (comm.TYPE_DISTRESS, [9])


def test_distress_with_four_ids_is_rejected():
    w = (comm.TYPE_DISTRESS << 61) | (3 << 59) | (1 << 43)      # n-1 = 3: only 3 slots exist
    assert comm.decode(w | comm.checksum(w)) is None


def test_words_fit_u64_type_on_top_check_at_the_bottom():
    for w, typ in [(comm.encode_queen(63, 63, 3), 1), (comm.encode_enemies([(63, 63)] * 3, 3, 63, 63, 3), 2),
                   (comm.encode_status(63, 63, 5000), 3), (comm.encode_distress([65535] * 3), 4)]:
        assert 0 <= w < 1 << 64
        assert w >> 61 == typ
        assert w & 0x3F == comm.checksum(w)


def test_unused_low_payload_bits_are_zero():
    assert comm.encode_queen(63, 63, 3) & ((1 << 47) - 1) & ~0x3F == 0
    assert comm.encode_enemies([(63, 63)] * 3, 3, 63, 63, 3) & ((1 << 7) - 1) & ~0x3F == 0
    assert comm.encode_status(63, 63, 1023) & ((1 << 39) - 1) & ~0x3F == 0
    assert comm.encode_distress([65535] * 3) & ((1 << 11) - 1) & ~0x3F == 0


def test_a_flipped_bit_fails_the_check():
    for w in (comm.encode_queen(10, 20, 1), comm.encode_enemies([(3, 4), (5, 6)], 2, 7, 8, 1),
              comm.encode_status(1, 2, 3), comm.encode_distress([7, 300])):
        for bit in range(64):
            assert comm.decode(w ^ (1 << bit)) is None, bit


def test_type_zero_and_the_zero_word_are_rejected():
    assert comm.decode(0) is None
    w = (1 << 40) | (1 << 30)
    assert comm.decode(w | comm.checksum(w)) is None      # type 0 with a matching check


def test_foreign_words_are_rejected():
    assert comm.decode(OLD_TAG_WORD) is None
    assert comm.decode(1806) is None
    assert comm.decode((1 << 64) - 1) is None
    assert comm.decode(-1) is None


def test_send_all_sends_same_word_in_four_directions():
    ct = SonarCt()
    w = comm.encode_status(4, 5, 6)
    comm.send_all(ct, w)
    assert ct.sent == [(D.NORTH, w), (D.EAST, w), (D.SOUTH, w), (D.WEST, w)]


def test_suicide_next_to_longer_ally():
    assert comm.should_suicide([(8, 8, 10)], 5, 5, 6, 20, 20)        # dx = dy = 3


def test_no_suicide_for_shorter_or_equal_ally():
    assert not comm.should_suicide([(6, 6, 6), (7, 7, 5)], 5, 5, 6, 20, 20)


def test_equal_ally_suicide_only_with_ties():
    """spec docs/specs/2026-10-03-merge-v2.md §1: the caller passes ties when we have no merge target."""
    assert comm.should_suicide([(8, 8, 6)], 5, 5, 6, 20, 20, ties=True)
    assert not comm.should_suicide([(8, 8, 6)], 5, 5, 6, 20, 20, ties=False)
    assert not comm.should_suicide([(8, 8, 5)], 5, 5, 6, 20, 20, ties=True)    # shorter: never
    assert not comm.should_suicide([(9, 5, 6)], 5, 5, 6, 20, 20, ties=True)    # equal, dx = 4: out of range
    assert comm.should_suicide([(8, 8, 10)], 5, 5, 6, 20, 20, ties=True)       # longer: as before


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
    assert _heard([(1, 1, 8), (2, 2, 8)], 100).get(100, 5) == (2, 2)      # same length, same round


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


# --- merge target with relays (spec docs/specs/2026-10-03-merge-v2.md §2) ---

def _relayed(relays, now, msgs=(), length=5):
    t = comm.MergeTarget()
    t.hear(list(msgs), now, length, relays)
    return t


def test_merge_target_stores_the_sighting_round():
    assert _heard([(3, 4, 10)], 100).best == (3, 4, 10, 100)                # direct: the round heard
    assert _relayed([(3, 4, 10, 97)], 100).best == (3, 4, 10, 97)           # relay: its sighting round


def test_merge_target_longest_wins_over_direct_and_relayed():
    assert _relayed([(1, 1, 30, 95)], 100, msgs=[(2, 2, 20)]).get(100, 5) == (1, 1)
    assert _relayed([(1, 1, 10, 100)], 100, msgs=[(2, 2, 20)]).get(100, 5) == (2, 2)
    assert _relayed([(1, 1, 10, 99), (3, 3, 12, 94)], 100).get(100, 5) == (3, 3)


def test_merge_target_equal_length_newest_sighting_wins():
    assert _relayed([(1, 1, 20, 99), (2, 2, 20, 97)], 100).get(100, 5) == (1, 1)
    assert _relayed([(2, 2, 20, 97), (1, 1, 20, 99)], 100).get(100, 5) == (1, 1)
    assert _relayed([(1, 1, 20, 99)], 100, msgs=[(2, 2, 20)]).get(100, 5) == (2, 2)   # direct: round 100


def test_merge_target_relay_older_than_max_age_is_ignored_on_hearing():
    import hyperparameters
    age = hyperparameters.MERGE_TARGET_MAX_AGE
    assert _relayed([(1, 1, 20, 100 - age)], 100).best == (1, 1, 20, 100 - age)
    assert _relayed([(1, 1, 20, 100 - age - 1)], 100).best is None
    t = _heard([(2, 2, 8)], 99)
    t.hear([], 100, 5, [(1, 1, 20, 100 - age - 1)])                           # the old target stays
    assert t.get(100, 5) == (2, 2)


def test_merge_target_expiry_counts_from_the_sighting_round():
    import hyperparameters
    age = hyperparameters.MERGE_TARGET_MAX_AGE
    t = _relayed([(1, 1, 20, 95)], 100)
    assert t.get(95 + age, 5) == (1, 1)
    assert t.get(95 + age + 1, 5) is None
    t.hear([], 95 + age + 1, 5)
    assert t.best is None


def test_merge_target_relay_not_longer_than_us_is_ignored():
    assert _relayed([(1, 1, 5, 100), (2, 2, 4, 100)], 100).best is None
    t = _heard([(3, 3, 9)], 99)
    t.hear([], 100, 5, [(1, 1, 5, 100)])
    assert t.get(100, 5) == (3, 3)


def test_merge_target_an_older_shorter_relay_keeps_the_fresher_target():
    """"Longer or not older": an older relayed sighting never overwrites a fresher target."""
    t = _heard([(3, 3, 30)], 100)
    t.hear([], 101, 5, [(1, 1, 8, 98)])
    assert t.best == (3, 3, 30, 100)


def test_merge_target_a_longer_relay_replaces_even_if_older():
    t = _heard([(3, 3, 30)], 100)
    t.hear([], 101, 5, [(1, 1, 40, 98)])
    assert t.best == (1, 1, 40, 98)


def test_merge_target_a_relay_not_older_replaces_even_if_shorter():
    t = _heard([(3, 3, 30)], 100)
    t.hear([], 101, 5, [(1, 1, 8, 100)])                                  # same sighting round
    assert t.best == (1, 1, 8, 100)
    t.hear([], 102, 5, [(2, 2, 6, 101)])                                  # newer
    assert t.best == (2, 2, 6, 101)


def test_merge_target_an_older_relay_replaces_an_invalid_target():
    import hyperparameters
    age = hyperparameters.MERGE_TARGET_MAX_AGE
    t = comm.MergeTarget()
    t.best = (3, 3, 30, 100 - age - 1)                                     # expired
    t.hear([], 100, 5, [(1, 1, 8, 100 - age)])
    assert t.best == (1, 1, 8, 100 - age)
    t.best = (3, 3, 6, 100)                                                # no longer longer than us (6)
    t.hear([], 100, 6, [(1, 1, 8, 97)])
    assert t.best == (1, 1, 8, 97)


def test_merge_target_a_direct_message_always_replaces():
    t = _relayed([(3, 3, 30, 100)], 100)
    t.hear([(2, 2, 8)], 101, 5)
    assert t.best == (2, 2, 8, 101)


def test_merge_target_ignores_messages_on_our_body():
    """"Ignore targets on our body": own is our body's tile indices (y * w + x) at the start of the turn."""
    w = 20
    own = {4 * w + 3, 5 * w + 3}
    t = comm.MergeTarget()
    t.hear([(3, 4, 30)], 100, 5, [(3, 5, 40, 99)], own, w)              # both on our body: dropped
    assert t.best is None
    t.hear([(3, 4, 30), (8, 8, 9)], 100, 5, [(3, 5, 40, 99)], own, w)   # the one off our body is kept
    assert t.best == (8, 8, 9, 100)


def test_merge_target_on_our_body_is_not_rechecked_later():
    w = 20
    t = _heard([(3, 4, 30)], 100)
    t.hear([], 101, 5, (), {4 * w + 3}, w)                              # filtered at hearing only
    assert t.get(101, 5) == (3, 4)


# --- pearl claims (spec docs/specs/2026-10-02-pearl-claims.md §1) ---

def test_pearl_claim_round_trips():
    for x, y in [(0, 0), (63, 63), (17, 40), (5, 0)]:
        assert comm.decode(comm.encode_claim(x, y)) == (comm.TYPE_PEARL_CLAIM, x, y)


def test_queen_claim_round_trips_every_queen_r4():
    for qx, qy, cx, cy in [(0, 0, 0, 0), (63, 63, 63, 63), (17, 40, 3, 9), (63, 0, 0, 63)]:
        for qr in range(4):
            w = comm.encode_queen_claim(qx, qy, 200 + qr, cx, cy)
            assert comm.decode(w) == (comm.TYPE_QUEEN_CLAIM, qx, qy, qr, cx, cy)


def test_queen_claim_parts_do_not_spill_into_each_other():
    a = comm.decode(comm.encode_queen_claim(0, 0, 0, 5, 6))
    b = comm.decode(comm.encode_queen_claim(63, 63, 3, 5, 6))
    c = comm.decode(comm.encode_queen_claim(7, 8, 1, 63, 63))
    assert a[4:] == b[4:] == (5, 6)
    assert c[1:4] == (7, 8, 1)


def test_queen_claim_queen_part_reads_like_queen_pos():
    """The first 14 payload bits sit where QUEEN_POS keeps x, y, r4."""
    q = comm.decode(comm.encode_queen(20, 21, 99))
    qc = comm.decode(comm.encode_queen_claim(20, 21, 99, 4, 5))
    assert q[1:] == qc[1:4]


def test_claim_words_fit_u64_type_on_top_check_at_the_bottom_unused_bits_zero():
    for w, typ, low in [(comm.encode_claim(63, 63), 5, 49), (comm.encode_queen_claim(63, 63, 3, 63, 63), 6, 35)]:
        assert 0 <= w < 1 << 64
        assert w >> 61 == typ
        assert w & 0x3F == comm.checksum(w)
        assert w & ((1 << low) - 1) & ~0x3F == 0


def test_claim_words_fail_the_check_on_a_flipped_bit():
    for w in (comm.encode_claim(10, 20), comm.encode_queen_claim(10, 20, 1, 30, 40)):
        for bit in range(64):
            assert comm.decode(w ^ (1 << bit)) is None, bit


# --- merge relays (spec docs/specs/2026-10-03-merge-v2.md §2) ---

def test_target_round_trips_with_r16():
    for x, y, n, rnd in [(0, 0, 0, 0), (63, 63, 1023, 15), (17, 40, 3, 401), (5, 0, 512, 498)]:
        assert comm.decode(comm.encode_target(x, y, n, rnd)) == (comm.TYPE_TARGET, x, y, n, rnd % 16)


def test_target_caps_length_at_1023():
    assert comm.decode(comm.encode_target(7, 9, 1024, 3)) == (comm.TYPE_TARGET, 7, 9, 1023, 3)
    assert comm.decode(comm.encode_target(7, 9, 5000, 3)) == (comm.TYPE_TARGET, 7, 9, 1023, 3)


def test_target_r16_wraps():
    assert comm.decode(comm.encode_target(1, 2, 3, 16))[4] == 0
    assert comm.decode(comm.encode_target(1, 2, 3, 31))[4] == 15
    assert comm.decode(comm.encode_target(1, 2, 3, 495))[4] == 15


def test_target_fields_do_not_spill_into_each_other():
    assert comm.decode(comm.encode_target(0, 0, 1023, 0)) == (comm.TYPE_TARGET, 0, 0, 1023, 0)
    assert comm.decode(comm.encode_target(63, 63, 0, 0)) == (comm.TYPE_TARGET, 63, 63, 0, 0)
    assert comm.decode(comm.encode_target(0, 0, 0, 15)) == (comm.TYPE_TARGET, 0, 0, 0, 15)


def test_target_word_fits_u64_type_7_on_top_check_at_the_bottom_unused_bits_zero():
    w = comm.encode_target(63, 63, 1023, 15)
    assert 0 <= w < 1 << 64
    assert w >> 61 == 7 == comm.TYPE_TARGET
    assert w & 0x3F == comm.checksum(w)
    assert w & ((1 << 35) - 1) & ~0x3F == 0


def test_target_word_fails_the_check_on_a_flipped_bit():
    w = comm.encode_target(10, 20, 30, 5)
    for bit in range(64):
        assert comm.decode(w ^ (1 << bit)) is None, bit


def test_every_type_7_word_with_a_matching_check_is_a_target():
    """Type 7 was the last free type: a type-7 word passing the check now always decodes."""
    for payload in (0, 1 << 40, (1 << 61) - 1 & ~0x3F):
        w = (7 << 61) | payload
        assert comm.decode(w | comm.checksum(w))[0] == comm.TYPE_TARGET
