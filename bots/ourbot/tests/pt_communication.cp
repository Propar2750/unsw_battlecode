// Port of v22 tests/test_communication.py (37 tests; 37 ported, 0 not ported: see NOT_PORTED).
// Spec 2026-10-06-child-task §1: the type is 4 bits (63..60), so every hand-built offset here is one lower than the
// Python's; the TASK tests at the end are C++ only. Spec 2026-10-07-queen-room-tiers-distress A1 replaced the
// 3-id DISTRESS word: its three Python tests (round trip, first three packed, four rejected) became the two
// C++-only distress tests below.
// Differences of mechanics only: decode takes a uint64_t, so Python's decode(-1) has no C++ counterpart (the
// negative word is dropped from test_foreign_words_are_rejected); SonarCt is replaced by FakeCt, whose sent
// lists the "SONAR <dir> <word>" lines.
#include "check.hh"
#include "pt_fake.hh"
#include "communication.hpp"
#include "hyperparameters.hpp"

using namespace pt;
namespace comm = communication;

namespace {
using u64 = std::uint64_t;
constexpr u64 ONE = 1;
const u64 OLD_TAG_WORD = (u64{0xB07A} << 48) | (u64{5} << 42) | (u64{6} << 36) | (u64{7} << 26);

using XYs = std::vector<std::pair<int, int>>;
using QueenT = std::tuple<int, int, int>;
using EnemiesT = std::tuple<XYs, int, int, int, int>;
using StatusT = std::tuple<int, int, int>;
using QueenClaimT = std::tuple<int, int, int, XYs>;
using ProbeT = std::tuple<int, int, int, int, int>;
using TaskT = std::tuple<int, bool, int, int>;

// Python's decode(w) result minus the type tag; throws (the test fails) if the type is not T.
template <class T> T dec(u64 w)
{
    auto d = comm::decode(w);
    return std::get<T>(d.value());
}
QueenT queen_t(u64 w) { auto m = dec<comm::QueenPosMsg>(w); return {m.x, m.y, m.r4}; }
EnemiesT enemies_t(u64 w) { auto m = dec<comm::EnemiesMsg>(w); return {m.xys, m.r4, m.qx, m.qy, m.qr4}; }
using Lens = std::vector<std::pair<int, bool>>;   // spec 2026-10-09-enoptl §8: (length, sure) per slot
Lens lens_t(u64 w) { return dec<comm::EnemiesMsg>(w).lens; }
StatusT status_t(u64 w) { auto m = dec<comm::StatusMsg>(w); return {m.x, m.y, m.length}; }
using DistressT = std::tuple<int, int, int, int>;
DistressT distress_t(u64 w) { auto m = dec<comm::DistressMsg>(w); return {m.id, m.qx, m.qy, m.side}; }
XYs claim_t(u64 w) { return dec<comm::PearlClaimMsg>(w).xys; }
QueenClaimT qclaim_t(u64 w) { auto m = dec<comm::QueenClaimMsg>(w); return {m.qx, m.qy, m.qr4, m.xys}; }
ProbeT probe_t(u64 w) { auto m = dec<comm::PortalProbeMsg>(w); return {m.x, m.y, m.length, m.stuck, m.intent}; }
TaskT task_t(u64 w) { auto m = dec<comm::TaskMsg>(w); return {m.mask, m.has, m.x, m.y}; }

bool rejected(u64 w) { return !comm::decode(w).has_value(); }

comm::MergeTarget heard(const std::vector<std::tuple<int, int, int>>& msgs, int now, int length = 5)
{
    comm::MergeTarget t;
    t.hear(msgs, now, length);
    return t;
}
using OXY = std::optional<std::pair<int, int>>;
}  // namespace

PT_TEST(communication__test_checksum_is_the_popcount_of_bits_63_to_6)
{
    CHECK_EQ(comm::checksum(0), 0);
    CHECK_EQ(comm::checksum(0x3F), 0);   // the check bits themselves don't count
    CHECK_EQ(comm::checksum(ONE << 6), 1);
    CHECK_EQ(comm::checksum(~u64{0}), 58);
}

PT_TEST(communication__test_queen_pos_round_trips)
{
    for (auto [x, y, rnd] : std::vector<std::tuple<int, int, int>>{{0, 0, 0}, {63, 63, 3}, {17, 40, 401}, {5, 0, 498}})
        CHECK_EQ(queen_t(comm::encode_queen(x, y, rnd)), (QueenT{x, y, rnd % 4}));
}

PT_TEST(communication__test_status_round_trips_and_caps_length)
{
    for (auto [x, y, n] : std::vector<std::tuple<int, int, int>>{{0, 0, 0}, {63, 63, 1023}, {17, 40, 3}, {5, 0, 512}})
        CHECK_EQ(status_t(comm::encode_status(x, y, n)), (StatusT{x, y, n}));
    CHECK_EQ(status_t(comm::encode_status(7, 9, 1024)), (StatusT{7, 9, 1023}));
    CHECK_EQ(status_t(comm::encode_status(7, 9, 5000)), (StatusT{7, 9, 1023}));
}

// spec 2026-10-09-enoptl §8: 2 slots (was 3), each with its (length, sure)
PT_TEST(communication__test_enemies_round_trip_one_to_two_with_the_queen_part)
{
    const XYs xys{{0, 0}, {63, 63}};
    const Lens lens{{31, true}, {0, false}};
    const XYs queens{{0, 0}, {63, 63}, {63, 0}, {0, 63}, {17, 40}};
    for (int n = 1; n < 3; ++n)
        for (auto [qx, qy] : queens)
            for (int r = 0; r < 4; ++r)          // every enemy r4 and every queen r4
                for (int qr = 0; qr < 4; ++qr) {
                    XYs head(xys.begin(), xys.begin() + n);
                    Lens hl(lens.begin(), lens.begin() + n);
                    u64 w = comm::encode_enemies(head, 100 + r, qx, qy, 200 + qr, hl);
                    CHECK_EQ(enemies_t(w), (EnemiesT{head, r, qx, qy, qr}));
                    CHECK_EQ(lens_t(w), hl);
                }
}

// spec 2026-10-09-enoptl §8: every (length, sure) pair in either slot comes back as sent
PT_TEST(communication__test_enemies_lengths_and_sure_round_trip_per_slot)
{
    for (int a = 0; a < 32; ++a)
        for (bool sa : {false, true})
            for (auto [b, sb] : Lens{{0, false}, {31, true}, {2, true}, {5, false}}) {
                const u64 w = comm::encode_enemies({{12, 34}, {56, 7}}, 1, 9, 8, 2, {{a, sa}, {b, sb}});
                CHECK_EQ(lens_t(w), (Lens{{a, sa}, {b, sb}}));
                CHECK_EQ(enemies_t(w), (EnemiesT{XYs{{12, 34}, {56, 7}}, 1, 9, 8, 2}));
            }
}

PT_TEST(communication__test_enemies_length_is_capped_at_31)
{
    CHECK_EQ(comm::MAX_REPORTED_LENGTH, 31);
    CHECK_EQ(lens_t(comm::encode_enemies({{1, 2}, {3, 4}}, 0, 5, 6, 0, {{32, true}, {500, false}})),
             (Lens{{31, true}, {31, false}}));
}

PT_TEST(communication__test_enemies_slot_without_a_length_sends_zero_unsure)
{
    CHECK_EQ(lens_t(comm::encode_enemies({{1, 2}, {3, 4}}, 0, 5, 6, 0)), (Lens{{0, false}, {0, false}}));
    CHECK_EQ(lens_t(comm::encode_enemies({{1, 2}, {3, 4}}, 0, 5, 6, 0, {{7, true}})), (Lens{{7, true}, {0, false}}));
}

PT_TEST(communication__test_enemies_more_than_two_packs_the_first_two)
{
    const XYs xys{{1, 1}, {2, 2}, {3, 3}, {4, 4}, {5, 5}};
    CHECK_EQ(comm::MAX_REPORTED, 2);
    const u64 w = comm::encode_enemies(xys, 0, 9, 8, 1, {{3, true}, {4, false}, {5, true}});
    CHECK_EQ(enemies_t(w), (EnemiesT{XYs(xys.begin(), xys.begin() + 2), 0, 9, 8, 1}));
    CHECK_EQ(lens_t(w), (Lens{{3, true}, {4, false}}));
}

PT_TEST(communication__test_enemies_with_three_or_four_entries_is_rejected)
{
    for (u64 c : {u64{2}, u64{3}}) {   // n-1 = 2 or 3: only 2 slots exist
        u64 w = (u64{static_cast<u64>(comm::TYPE_ENEMIES)} << 60) | (c << 58) | (ONE << 52);
        CHECK(rejected(w | comm::checksum(w)));
        w = (comm::encode_enemies({{1, 2}}, 0, 3, 4, 0, {{5, true}}) & ~(u64{3} << 58)) | (c << 58);   // n-1 forced
        w = (w & ~u64{0x3F}) | static_cast<u64>(comm::checksum(w));
        CHECK(rejected(w));
    }
}

PT_TEST(communication__test_enemies_queen_part_does_not_spill_into_the_enemy_part)
{
    auto a = dec<comm::EnemiesMsg>(comm::encode_enemies({{5, 6}, {7, 8}}, 1, 0, 0, 0, {{2, false}, {3, true}}));
    auto b = dec<comm::EnemiesMsg>(comm::encode_enemies({{5, 6}, {7, 8}}, 1, 63, 63, 3, {{2, false}, {3, true}}));
    CHECK_EQ(a.xys, (XYs{{5, 6}, {7, 8}}));
    CHECK_EQ(a.r4, 1);
    CHECK_EQ(b.xys, (XYs{{5, 6}, {7, 8}}));
    CHECK_EQ(b.r4, 1);
    CHECK_EQ(a.lens, (Lens{{2, false}, {3, true}}));   // spec 2026-10-09-enoptl §8
    CHECK_EQ(b.lens, (Lens{{2, false}, {3, true}}));
}

// Spec 2026-10-07-queen-room-tiers-distress A1 (C++ only): one id, the queen's head and the side.
PT_TEST(communication__test_distress_round_trips_id_queen_head_and_side)
{
    for (const DistressT& t : {DistressT{2, 0, 0, 0}, DistressT{65535, 63, 63, 3}, DistressT{37, 10, 20, 1},
                               DistressT{5, 63, 0, 2}})
        CHECK_EQ(distress_t(comm::encode_distress(std::get<0>(t), std::get<1>(t), std::get<2>(t), std::get<3>(t))), t);
}

PT_TEST(communication__test_distress_masks_each_field_to_its_width)
{
    CHECK_EQ(distress_t(comm::encode_distress(65536 + 9, 64 + 3, 64 + 4, 4 + 1)), (DistressT{9, 3, 4, 1}));
}

// --- the pseudo queen's distress fields (spec 2026-10-09-pseudo-queen §3, §7; C++ only) ---

namespace {
using PseudoT = std::tuple<int, int, int, int, bool, int, int>;   // id, qx, qy, side, pseudo, length, sender
PseudoT pseudo_t(u64 w)
{
    auto m = dec<comm::DistressMsg>(w);
    return {m.id, m.qx, m.qy, m.side, m.pseudo, m.length, m.sender};
}
}  // namespace

PT_TEST(communication__pseudo_distress_round_trips_the_new_fields)
{
    CHECK_EQ(pseudo_t(comm::encode_distress(37, 10, 20, 1, true, 60, 1234)), (PseudoT{37, 10, 20, 1, true, 60, 1234}));
    CHECK_EQ(pseudo_t(comm::encode_distress(65535, 63, 63, 3, true, 255, 32767)),
             (PseudoT{65535, 63, 63, 3, true, 255, 32767}));
    CHECK_EQ(pseudo_t(comm::encode_distress(2, 0, 0, 0, true, 0, 0)), (PseudoT{2, 0, 0, 0, true, 0, 0}));
}

PT_TEST(communication__pseudo_distress_queen_word_is_the_old_encoding)
{
    // the A1 word: id 59..44, qx 43..38, qy 37..32, side 31..30, bits 29..6 zero
    for (const DistressT& t : {DistressT{2, 0, 0, 0}, DistressT{65535, 63, 63, 3}, DistressT{37, 10, 20, 1}}) {
        const auto [id, qx, qy, side] = t;
        u64 old = (u64{4} << 60) | (u64(id) << 44) | (u64(qx) << 38) | (u64(qy) << 32) | (u64(side) << 30);
        old |= static_cast<u64>(comm::checksum(old));
        CHECK_EQ(comm::encode_distress(id, qx, qy, side), old);
        CHECK_EQ(comm::encode_distress(id, qx, qy, side, false, 0, 0), old);
        CHECK_EQ(pseudo_t(old), (PseudoT{id, qx, qy, side, false, 0, 0}));
    }
}

PT_TEST(communication__pseudo_distress_length_is_capped_not_masked)
{
    CHECK_EQ(std::get<5>(pseudo_t(comm::encode_distress(5, 1, 2, 3, true, 256, 9))), 255);   // 256 & 0xFF would be 0
    CHECK_EQ(std::get<5>(pseudo_t(comm::encode_distress(5, 1, 2, 3, true, 1000, 9))), 255);
    CHECK_EQ(std::get<5>(pseudo_t(comm::encode_distress(5, 1, 2, 3, true, 254, 9))), 254);
}

PT_TEST(communication__pseudo_distress_sender_is_masked_to_15_bits)
{
    CHECK_EQ(std::get<6>(pseudo_t(comm::encode_distress(5, 1, 2, 3, true, 40, 32768 + 7))), 7);
    CHECK_EQ(std::get<6>(pseudo_t(comm::encode_distress(5, 1, 2, 3, true, 40, 32767))), 32767);
}

PT_TEST(communication__pseudo_distress_fields_sit_at_bits_29_to_6)
{
    const u64 w = comm::encode_distress(0, 0, 0, 0, true, 0xAB, 0x5A5A);
    CHECK_EQ(static_cast<int>((w >> 29) & 1), 1);
    CHECK_EQ(static_cast<int>((w >> 21) & 0xFF), 0xAB);
    CHECK_EQ(static_cast<int>((w >> 6) & 0x7FFF), 0x5A5A);
    CHECK_EQ((w >> 30) & ((ONE << 30) - 1), u64{0});   // id, qx, qy, side all 0
    CHECK_EQ(static_cast<int>(w & 0x3F), comm::checksum(w));
    for (int bit = 0; bit < 64; ++bit) CHECK(rejected(w ^ (ONE << bit)));
}

PT_TEST(communication__test_words_fit_u64_type_on_top_check_at_the_bottom)
{
    for (auto [w, typ] : std::vector<std::pair<u64, int>>{
             {comm::encode_queen(63, 63, 3), 1},
             {comm::encode_enemies({{63, 63}, {63, 63}, {63, 63}}, 3, 63, 63, 3), 2},
             {comm::encode_status(63, 63, 5000), 3},
             {comm::encode_distress(65535, 63, 63, 3), 4}}) {
        CHECK_EQ(static_cast<int>(w >> 60), typ);
        CHECK_EQ(static_cast<int>(w & 0x3F), comm::checksum(w));
    }
}

PT_TEST(communication__test_unused_low_payload_bits_are_zero)
{
    auto low = [](u64 w, int bits) { return (w & ((ONE << bits) - 1) & ~u64{0x3F}) == 0; };
    CHECK(low(comm::encode_queen(63, 63, 3), 46));
    CHECK(low(comm::encode_enemies({{63, 63}, {63, 63}, {63, 63}}, 3, 63, 63, 3), 6));
    CHECK(low(comm::encode_status(63, 63, 1023), 38));
    CHECK(low(comm::encode_distress(65535, 63, 63, 3), 30));
}

PT_TEST(communication__test_a_flipped_bit_fails_the_check)
{
    for (u64 w : {comm::encode_queen(10, 20, 1), comm::encode_enemies({{3, 4}, {5, 6}}, 2, 7, 8, 1),
                  comm::encode_status(1, 2, 3), comm::encode_distress(300, 7, 8, 2)})
        for (int bit = 0; bit < 64; ++bit) CHECK(rejected(w ^ (ONE << bit)));
}

PT_TEST(communication__test_type_zero_and_the_zero_word_are_rejected)
{
    CHECK(rejected(0));
    u64 w = (ONE << 40) | (ONE << 30);
    CHECK(rejected(w | comm::checksum(w)));   // type 0 with a matching check
}

PT_TEST(communication__test_foreign_words_are_rejected)
{
    CHECK(rejected(OLD_TAG_WORD));
    CHECK(rejected(1806));
    CHECK(rejected(~u64{0}));
    // Python also rejects decode(-1); a uint64_t cannot be negative (the case adapter maps it to None).
}

PT_TEST(communication__test_send_all_sends_same_word_in_four_directions)
{
    FakeCt ct(20, 20, {5, 5});
    u64 w = comm::encode_status(4, 5, 6);
    comm::send_all(ct, w);
    const std::string s = std::to_string(w);
    CHECK_EQ(ct.sent, (Strs{"SONAR N " + s, "SONAR E " + s, "SONAR S " + s, "SONAR W " + s}));
}

PT_TEST(communication__test_suicide_next_to_longer_ally)
{
    CHECK(comm::should_suicide({{8, 8, 10}}, 5, 5, 6, 20, 20));   // dx = dy = 3
}

PT_TEST(communication__test_no_suicide_for_shorter_or_equal_ally)
{
    CHECK(!comm::should_suicide({{6, 6, 6}, {7, 7, 5}}, 5, 5, 6, 20, 20));
}

PT_TEST(communication__test_no_suicide_when_longer_ally_out_of_vision)
{
    CHECK(!comm::should_suicide({{9, 5, 10}}, 5, 5, 6, 20, 20));   // dx = 4
    CHECK(!comm::should_suicide({{5, 1, 10}}, 5, 5, 6, 20, 20));   // dy = 4
}

PT_TEST(communication__test_vision_range_wraps_round_the_map)
{
    CHECK(comm::should_suicide({{18, 1, 10}}, 1, 18, 6, 20, 20));    // dx = dy = 3 across the edges
    CHECK(!comm::should_suicide({{17, 1, 10}}, 1, 18, 6, 20, 20));   // dx = 4 across the edge
}

PT_TEST(communication__test_any_qualifying_message_is_enough)
{
    std::vector<std::tuple<int, int, int>> msgs{{5, 5, 2}, {15, 15, 50}, {4, 6, 7}};
    CHECK(comm::should_suicide(msgs, 5, 5, 6, 20, 20));
    CHECK(!comm::should_suicide({}, 5, 5, 6, 20, 20));
}

PT_TEST(communication__test_merge_target_ages_out_after_max_age)
{
    int age = hp::MERGE_TARGET_MAX_AGE;
    auto t = heard({{3, 4, 10}}, 100);
    CHECK_EQ(t.get(100 + age, 5), (OXY{{3, 4}}));
    CHECK_EQ(t.get(100 + age + 1, 5), std::nullopt);
    t.hear({}, 100 + age + 1, 5);
    CHECK(!t.best.has_value());
}

PT_TEST(communication__test_merge_target_longest_of_this_turn_ties_last_read)
{
    CHECK_EQ(heard({{1, 1, 8}, {2, 2, 12}, {3, 3, 9}}, 100).get(100, 5), (OXY{{2, 2}}));
    CHECK_EQ(heard({{1, 1, 8}, {2, 2, 8}}, 100).get(100, 5), (OXY{{2, 2}}));
}

PT_TEST(communication__test_merge_target_newer_shorter_but_longer_than_us_overrides)
{
    auto t = heard({{1, 1, 20}}, 100);
    t.hear({{2, 2, 8}}, 101, 5);
    CHECK_EQ(t.get(101, 5), (OXY{{2, 2}}));
}

PT_TEST(communication__test_merge_target_newer_ally_not_longer_than_us_does_not_override)
{
    auto t = heard({{1, 1, 20}}, 100);
    t.hear({{2, 2, 5}, {3, 3, 4}}, 101, 5);
    CHECK_EQ(t.get(101, 5), (OXY{{1, 1}}));
}

PT_TEST(communication__test_merge_target_not_longer_than_us_is_none)
{
    auto t = heard({{1, 1, 5}}, 100, 4);
    CHECK_EQ(t.get(100, 5), std::nullopt);
    CHECK_EQ(t.get(100, 6), std::nullopt);
    CHECK_EQ(t.get(100, 4), (OXY{{1, 1}}));
    CHECK(!heard({{1, 1, 5}}, 100, 5).best.has_value());
}

PT_TEST(communication__test_merge_target_empty_msgs_keep_old)
{
    auto t = heard({{1, 1, 8}}, 100);
    t.hear({}, 103, 5);
    CHECK_EQ(t.get(103, 5), (OXY{{1, 1}}));
    CHECK_EQ(comm::MergeTarget().get(0, 0), std::nullopt);
}

// --- pearl claims (issue #43: tile lists) ---

PT_TEST(communication__test_pearl_claim_round_trips)
{
    for (auto [x, y] : std::vector<std::pair<int, int>>{{0, 0}, {63, 63}, {17, 40}, {5, 0}})
        CHECK_EQ(claim_t(comm::encode_claim({{x, y}})), (XYs{{x, y}}));
}

PT_TEST(communication__test_pearl_claim_round_trips_one_to_four_tiles)
{
    const XYs all{{63, 0}, {17, 40}, {0, 63}, {63, 63}};
    CHECK_EQ(comm::MAX_CLAIMS, 4);
    for (int n = 1; n <= 4; ++n) {
        const XYs xys(all.begin(), all.begin() + n);
        CHECK_EQ(claim_t(comm::encode_claim(xys)), xys);
    }
}

PT_TEST(communication__test_pearl_claim_keeps_the_first_four_tiles)
{
    const XYs xys{{1, 2}, {3, 4}, {5, 6}, {7, 8}, {9, 10}};
    CHECK_EQ(claim_t(comm::encode_claim(xys)), XYs(xys.begin(), xys.begin() + 4));
}

PT_TEST(communication__test_queen_claim_round_trips_every_queen_r4)
{
    for (auto [qx, qy, cx, cy] : std::vector<std::tuple<int, int, int, int>>{{0, 0, 0, 0}, {63, 63, 63, 63}, {17, 40, 3, 9}, {63, 0, 0, 63}})
        for (int qr = 0; qr < 4; ++qr)
            CHECK_EQ(qclaim_t(comm::encode_queen_claim(qx, qy, 200 + qr, {{cx, cy}})), (QueenClaimT{qx, qy, qr, XYs{{cx, cy}}}));
}

PT_TEST(communication__test_queen_claim_round_trips_one_to_three_tiles)
{
    const XYs all{{63, 0}, {17, 40}, {63, 63}};
    CHECK_EQ(comm::MAX_QUEEN_CLAIMS, 3);
    for (int n = 1; n <= 3; ++n) {
        const XYs xys(all.begin(), all.begin() + n);
        CHECK_EQ(qclaim_t(comm::encode_queen_claim(63, 63, 3, xys)), (QueenClaimT{63, 63, 3, xys}));
        CHECK_EQ(qclaim_t(comm::encode_queen_claim(0, 0, 0, xys)), (QueenClaimT{0, 0, 0, xys}));
    }
}

PT_TEST(communication__test_queen_claim_keeps_the_first_three_tiles)
{
    const XYs xys{{1, 2}, {3, 4}, {5, 6}, {7, 8}};
    CHECK_EQ(qclaim_t(comm::encode_queen_claim(9, 9, 1, xys)), (QueenClaimT{9, 9, 1, XYs(xys.begin(), xys.begin() + 3)}));
}

PT_TEST(communication__test_queen_claim_with_four_entries_is_rejected)
{
    u64 w = (u64{static_cast<u64>(comm::TYPE_QUEEN_CLAIM)} << 60) | (u64{3} << 44) | (ONE << 38);   // n-1 = 3: only 3 slots
    CHECK(rejected(w | comm::checksum(w)));
    w = comm::encode_queen_claim(1, 2, 0, {{3, 4}}) | (u64{3} << 44);   // a real word with n-1 forced to 3
    w = (w & ~u64{0x3F}) | static_cast<u64>(comm::checksum(w));
    CHECK(rejected(w));
}

PT_TEST(communication__test_queen_claim_parts_do_not_spill_into_each_other)
{
    auto a = dec<comm::QueenClaimMsg>(comm::encode_queen_claim(0, 0, 0, {{5, 6}}));
    auto b = dec<comm::QueenClaimMsg>(comm::encode_queen_claim(63, 63, 3, {{5, 6}}));
    auto c = dec<comm::QueenClaimMsg>(comm::encode_queen_claim(7, 8, 1, {{63, 63}, {63, 63}, {63, 63}}));
    CHECK_EQ(a.xys, (XYs{{5, 6}}));
    CHECK_EQ(b.xys, (XYs{{5, 6}}));
    CHECK_EQ((QueenT{c.qx, c.qy, c.qr4}), (QueenT{7, 8, 1}));
}

PT_TEST(communication__test_queen_claim_queen_part_reads_like_queen_pos)
{
    // The first 14 payload bits sit where QUEEN_POS keeps x, y, r4.
    auto q = dec<comm::QueenPosMsg>(comm::encode_queen(20, 21, 99));
    auto qc = dec<comm::QueenClaimMsg>(comm::encode_queen_claim(20, 21, 99, {{4, 5}, {6, 7}, {8, 9}}));
    CHECK_EQ((QueenT{q.x, q.y, q.r4}), (QueenT{qc.qx, qc.qy, qc.qr4}));
}

PT_TEST(communication__test_claim_words_fit_u64_type_on_top_check_at_the_bottom_unused_bits_zero)
{
    // full words: PEARL_CLAIM ends at bit 10 (2 + 4 * 12 payload bits), QUEEN_CLAIM at bit 8 (14 + 2 + 3 * 12)
    const XYs four{{63, 63}, {63, 63}, {63, 63}, {63, 63}};
    for (auto [w, typ, low] : std::vector<std::tuple<u64, int, int>>{
             {comm::encode_claim(four), 5, 10}, {comm::encode_queen_claim(63, 63, 3, four), 6, 8}}) {
        CHECK_EQ(static_cast<int>(w >> 60), typ);
        CHECK_EQ(static_cast<int>(w & 0x3F), comm::checksum(w));
        CHECK_EQ(w & ((ONE << low) - 1) & ~u64{0x3F}, u64{0});
        CHECK_EQ(w >> low & 1, u64{1});   // the lowest payload bit is used
    }
    // one tile: the unused slots are zero
    CHECK_EQ(comm::encode_claim({{63, 63}}) & ((ONE << 46) - 1) & ~u64{0x3F}, u64{0});
    CHECK_EQ(comm::encode_queen_claim(63, 63, 3, {{63, 63}}) & ((ONE << 32) - 1) & ~u64{0x3F}, u64{0});
}

PT_TEST(communication__test_claim_words_fail_the_check_on_a_flipped_bit)
{
    for (u64 w : {comm::encode_claim({{10, 20}}), comm::encode_queen_claim(10, 20, 1, {{30, 40}}),
                  comm::encode_claim({{1, 2}, {3, 4}, {5, 6}, {7, 8}}),
                  comm::encode_queen_claim(10, 20, 1, {{1, 2}, {3, 4}, {5, 6}})})
        for (int bit = 0; bit < 64; ++bit) CHECK(rejected(w ^ (ONE << bit)));
}

// --- portal probe ---

PT_TEST(communication__test_probe_round_trip)
{
    CHECK_EQ(probe_t(comm::encode_probe(12, 40, 5, 1, 0)), (ProbeT{12, 40, 5, 1, 0}));
    CHECK_EQ(probe_t(comm::encode_probe(0, 63, 2, 0, 1)), (ProbeT{0, 63, 2, 0, 1}));
}

PT_TEST(communication__test_probe_length_capped)
{
    CHECK_EQ(dec<comm::PortalProbeMsg>(comm::encode_probe(1, 1, 5000, 0, 0)).length, comm::MAX_LENGTH);
}

PT_TEST(communication__test_probe_bad_check_rejected)
{
    u64 w = comm::encode_probe(3, 4, 6, 1, 1);
    CHECK(rejected(w ^ (ONE << 40)));
}

PT_TEST(communication__test_probe_type_is_seven_and_others_unchanged)
{
    CHECK_EQ(comm::TYPE_PORTAL_PROBE, 7);
    CHECK_EQ(queen_t(comm::encode_queen(3, 4, 1)), (QueenT{3, 4, 1}));
    CHECK_EQ(claim_t(comm::encode_claim({{5, 6}})), (XYs{{5, 6}}));
}

// --- child task (spec 2026-10-06-child-task §1, C++ only) ---

PT_TEST(communication__test_type_is_four_bits_and_task_is_eight)
{
    CHECK_EQ(comm::TYPE_TASK, 8);
    for (auto [w, typ] : std::vector<std::pair<u64, int>>{
             {comm::encode_queen(63, 63, 3), 1}, {comm::encode_enemies({{63, 63}}, 3, 63, 63, 3), 2},
             {comm::encode_status(63, 63, 1023), 3}, {comm::encode_distress(65535, 63, 63, 3), 4},
             {comm::encode_claim({{63, 63}}), 5}, {comm::encode_queen_claim(63, 63, 3, {{63, 63}}), 6},
             {comm::encode_probe(63, 63, 1023, 1, 1), 7}, {comm::encode_task(7, true, 63, 63), 8}}) {
        CHECK_EQ(static_cast<int>(w >> 60), typ);
        CHECK_EQ(static_cast<int>(w & 0x3F), comm::checksum(w));
        CHECK(comm::decode(w).has_value());
        CHECK_EQ(static_cast<int>(comm::decode(w)->index()) + 1, typ);
    }
}

// spec 2026-10-09-enoptl §8: 2 + 2 * 18 + 2 + 14 = 54
PT_TEST(communication__test_enemies_with_two_tiles_and_max_fields_uses_all_54_payload_bits)
{
    const u64 w = comm::encode_enemies({{63, 63}, {63, 63}}, 3, 63, 63, 3, {{31, true}, {31, true}});
    // n-1 = 1 is 0b01: payload bit 59 clear, bit 58 set; every other payload bit (57..6) is set
    CHECK_EQ(w >> 59 & 1, u64{0});
    CHECK_EQ(w >> 58 & 1, u64{1});
    CHECK_EQ(w >> 6 & ((ONE << 52) - 1), (ONE << 52) - 1);
    CHECK_EQ(enemies_t(w), (EnemiesT{XYs{{63, 63}, {63, 63}}, 3, 63, 63, 3}));
    CHECK_EQ(lens_t(w), (Lens{{31, true}, {31, true}}));
}

// spec 2026-10-09-enoptl §8: slot i is x 57-18i, y 51-18i, length 45-18i (5 bits), sure 40-18i
PT_TEST(communication__test_enemies_slot_layout)
{
    const u64 w = comm::encode_enemies({{0b101010, 0b010101}, {0b110011, 0b001100}}, 0, 0, 0, 0,
                                       {{0b10110, true}, {0b01001, false}});
    CHECK_EQ(w >> 52 & 0x3F, u64{0b101010});
    CHECK_EQ(w >> 46 & 0x3F, u64{0b010101});
    CHECK_EQ(w >> 41 & 0x1F, u64{0b10110});
    CHECK_EQ(w >> 40 & 1, u64{1});
    CHECK_EQ(w >> 34 & 0x3F, u64{0b110011});
    CHECK_EQ(w >> 28 & 0x3F, u64{0b001100});
    CHECK_EQ(w >> 23 & 0x1F, u64{0b01001});
    CHECK_EQ(w >> 22 & 1, u64{0});
}

PT_TEST(communication__test_task_round_trips_with_and_without_a_target)
{
    for (int mask = 0; mask < 8; ++mask)
        for (auto [x, y] : std::vector<std::pair<int, int>>{{0, 0}, {63, 63}, {17, 40}, {63, 0}}) {
            CHECK_EQ(task_t(comm::encode_task(mask, true, x, y)), (TaskT{mask, true, x, y}));
            CHECK_EQ(task_t(comm::encode_task(mask, false, x, y)), (TaskT{mask, false, 0, 0}));   // no target: 0, 0
        }
    CHECK_EQ(task_t(comm::encode_task(0b1111, true, 64 + 5, 64 + 6)), (TaskT{7, true, 5, 6}));   // masked to 3 / 6 bits
}

PT_TEST(communication__test_task_layout_and_unused_bits_zero)
{
    const u64 w = comm::encode_task(0b101, true, 63, 63);
    CHECK_EQ(w >> 57 & 7, u64{5});          // mask 59..57
    CHECK_EQ(w >> 56 & 1, u64{1});          // has 56
    CHECK_EQ(w >> 50 & 0x3F, u64{63});      // x 55..50
    CHECK_EQ(w >> 44 & 0x3F, u64{63});      // y 49..44
    CHECK_EQ(w & ((ONE << 44) - 1) & ~u64{0x3F}, u64{0});
    for (int bit = 0; bit < 64; ++bit) CHECK(rejected(w ^ (ONE << bit)));
}

// --- tail attack (spec 2026-10-07-tail-attack §4, C++ only): the TASK word's attack order ---

PT_TEST(communication__test_task_attack_fields_round_trip)
{
    auto t = dec<comm::TaskMsg>(comm::encode_task(0b101, true, 7, 3, true, 63, 0, 65535));
    CHECK_EQ(t.mask, 0b101);
    CHECK(t.has);
    CHECK_EQ(t.x, 7);
    CHECK_EQ(t.y, 3);
    CHECK(t.atk);
    CHECK_EQ(t.ax, 63);
    CHECK_EQ(t.ay, 0);
    CHECK_EQ(t.aid, 65535);
    t = dec<comm::TaskMsg>(comm::encode_task(0b111, false, 9, 9, false, 5, 5, 5));   // atk 0: ax = ay = aid = 0
    CHECK(!t.has);
    CHECK(!t.atk);
    CHECK_EQ(t.ax, 0);
    CHECK_EQ(t.ay, 0);
    CHECK_EQ(t.aid, 0);
    t = dec<comm::TaskMsg>(comm::encode_task(0b010, true, 1, 2));   // child-task's call: no order
    CHECK(!t.atk);
    CHECK_EQ(task_t(comm::encode_task(0b010, true, 1, 2)), (TaskT{0b010, true, 1, 2}));
}

PT_TEST(communication__test_task_attack_layout_and_unused_bits_zero)
{
    const u64 w = comm::encode_task(0b101, true, 63, 63, true, 63, 63, 0xFFFF);
    CHECK_EQ(w >> 43 & 1, u64{1});          // atk 43
    CHECK_EQ(w >> 37 & 0x3F, u64{63});      // ax 42..37
    CHECK_EQ(w >> 31 & 0x3F, u64{63});      // ay 36..31
    CHECK_EQ(w >> 15 & 0xFFFF, u64{0xFFFF});   // aid 30..15
    CHECK_EQ(w & ((ONE << 15) - 1) & ~u64{0x3F}, u64{0});   // 14..6 zero
    for (int bit = 0; bit < 64; ++bit) CHECK(rejected(w ^ (ONE << bit)));
}

// --- child-task memory (spec 2026-10-07-child-task-memory, C++ only): birth tile ---

PT_TEST(communication__test_task_birth_round_trip)
{
    // atk 0, born: ax, ay carry the birth tile
    auto t = dec<comm::TaskMsg>(comm::encode_task(0b011, true, 7, 3, false, 63, 1, 0, true));
    CHECK_EQ(task_t(comm::encode_task(0b011, true, 7, 3, false, 63, 1, 0, true)), (TaskT{0b011, true, 7, 3}));
    CHECK(!t.atk);
    CHECK(t.born);
    CHECK_EQ(t.ax, 63);
    CHECK_EQ(t.ay, 1);
    CHECK_EQ(t.aid, 0);
    // atk 0, not born: ax = ay = 0
    t = dec<comm::TaskMsg>(comm::encode_task(0b111, false, 0, 0, false, 9, 9, 9, false));
    CHECK(!t.born);
    CHECK_EQ(t.ax, 0);
    CHECK_EQ(t.ay, 0);
    // atk 1: the order keeps ax, ay, aid; born is sent (and read) as 0 even when asked for
    t = dec<comm::TaskMsg>(comm::encode_task(0b101, true, 1, 2, true, 40, 41, 300, true));
    CHECK(t.atk);
    CHECK(!t.born);
    CHECK_EQ(t.ax, 40);
    CHECK_EQ(t.ay, 41);
    CHECK_EQ(t.aid, 300);
}

PT_TEST(communication__test_task_memory_layout_and_unused_bits_zero)
{
    const u64 w = comm::encode_task(0b101, true, 63, 63, false, 63, 63, 0, true);
    CHECK_EQ(w >> 43 & 1, u64{0});          // atk 43
    CHECK_EQ(w >> 37 & 0x3F, u64{63});      // ax 42..37 = birth x
    CHECK_EQ(w >> 31 & 0x3F, u64{63});      // ay 36..31 = birth y
    CHECK_EQ(w >> 15 & 0xFFFF, u64{0});     // aid 30..15
    CHECK_EQ(w >> 14 & 1, u64{1});          // born 14
    CHECK_EQ(w >> 6 & 0xFF, u64{0});        // bits 13..6: unused
    for (int bit = 0; bit < 64; ++bit) CHECK(rejected(w ^ (ONE << bit)));
    // a word with atk = 1 and bit 14 set (not ours to send) decodes born = false
    const u64 a = comm::encode_task(0b101, true, 1, 1, true, 2, 2, 2) | (ONE << 14);
    const u64 sealed = (a & ~u64{0x3F}) | static_cast<u64>(comm::checksum(a));
    CHECK(!dec<comm::TaskMsg>(sealed).born);
}

PT_TEST(communication__test_types_nine_to_fifteen_are_rejected)
{
    for (u64 typ = 9; typ < 16; ++typ) {
        u64 w = (typ << 60) | (ONE << 40);
        CHECK(rejected(w | comm::checksum(w)));
    }
    u64 w = (u64{0} << 60) | (ONE << 40);   // type 0 still rejected
    CHECK(rejected(w | comm::checksum(w)));
}
