// Hand tests for communication: bit layout and edge cases from the module spec.
#include "check.hh"
#include "communication.hpp"
#include <iostream>
#include <sstream>

using namespace communication;

TEST(communication_layout_and_roundtrip) {
    std::uint64_t w = encode_status(5, 6, 5000);                 // length capped at 1023
    CHECK_EQ(static_cast<int>(w >> 60), TYPE_STATUS);
    CHECK_EQ(static_cast<int>(w & 0x3F), checksum(w));
    auto d = decode(w);
    CHECK(d.has_value());
    CHECK_EQ(std::get<StatusMsg>(*d).length, 1023);
    CHECK_EQ(std::get<StatusMsg>(*d).x, 5);
    // a flipped payload bit breaks the check
    CHECK(!decode(w ^ (std::uint64_t{1} << 40)).has_value());
    // type 0 / all-zero is never sent and decodes to None
    CHECK(!decode(0).has_value());
}

TEST(communication_seal_masks_negative_as_twos_complement) {
    CHECK_EQ(_seal(TYPE_QUEEN_POS, {{-1, 6}, {0, 6}, {0, 2}}), _seal(TYPE_QUEEN_POS, {{63, 6}, {0, 6}, {0, 2}}));
}

TEST(communication_enemies_n_minus_1_equals_3_rejected) {
    // an empty report packs n-1 = -1 -> 3: four entries, dropped by decode
    CHECK(!decode(encode_enemies({}, 0, 0, 0, 0)).has_value());
    auto d = decode(encode_enemies({{1, 2}, {3, 4}, {5, 6}, {7, 8}}, 1, 9, 10, 2));   // first 2 packed (spec 2026-10-08-queen-realistic-length §2)
    CHECK(d.has_value());
    CHECK_EQ(std::get<EnemiesMsg>(*d).xys.size(), std::size_t{2});
}

// Spec 2026-10-07-queen-room-tiers-distress A1: id 59..44, qx 43..38, qy 37..32, side 31..30, bits 29..6 zero.
TEST(communication_distress_layout) {
    const std::uint64_t w = encode_distress(0xABCD, 37, 21, 2);
    CHECK_EQ(static_cast<int>(w >> 60), TYPE_DISTRESS);
    CHECK_EQ(static_cast<int>((w >> 44) & 0xFFFF), 0xABCD);
    CHECK_EQ(static_cast<int>((w >> 38) & 0x3F), 37);
    CHECK_EQ(static_cast<int>((w >> 32) & 0x3F), 21);
    CHECK_EQ(static_cast<int>((w >> 30) & 3), 2);
    CHECK_EQ(w & ((std::uint64_t{1} << 30) - 1) & ~std::uint64_t{0x3F}, std::uint64_t{0});
    CHECK_EQ(static_cast<int>(w & 0x3F), checksum(w));
}

TEST(communication_type7_decodes_and_type8_sets_the_top_bit) {
    // spec 2026-10-06-child-task §1: with a 4-bit type, 7 = 0b0111 no longer sets bit 63; TASK (8) does
    std::uint64_t w = encode_probe(63, 63, 1023, 1, 1);
    CHECK(!(w >> 63));
    auto d = decode(w);
    CHECK(d.has_value());
    CHECK_EQ(std::get<PortalProbeMsg>(*d).intent, 1);
    std::uint64_t t = encode_task(7, true, 1, 2);
    CHECK(t >> 63);
    CHECK_EQ(std::get<TaskMsg>(*decode(t)).y, 2);
}

TEST(communication_merge_target_last_heard_wins_on_ties) {
    MergeTarget m;
    m.hear({{1, 1, 10}, {2, 2, 10}, {3, 3, 8}}, 100, 5);
    CHECK(m.best.has_value());
    CHECK_EQ(std::get<0>(*m.best), 2);                           // >=: the last of equal length
    CHECK(!m.get(100, 10).has_value());                          // not longer than us any more
}
