// Port of v22 tests/test_intel.py (61 tests; 61 ported, 0 not ported: see NOT_PORTED).
// intel.board: what a dragon remembers from sonar and what it sends.
#include "check.hh"
#include "communication.hpp"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "pseudoqueen.hpp"
#include "pt_fake.hh"
#include "selfbody.hpp"
#include <algorithm>

using namespace pt;
namespace comm = communication;

namespace {
constexpr int W = 30, H = 30;
const std::vector<XY> BODY3{{10, 10}, {10, 11}, {10, 12}};   // head (10, 10) facing north
constexpr int END = 450;                                      // inside the last MERGE_ROUNDS rounds

using Dragon = std::pair<std::vector<XY>, int>;               // (xys head first, id)
using Q3 = std::optional<std::tuple<int, int, int>>;
using Claims = std::vector<std::pair<int, int>>;
using Merge = std::vector<std::tuple<int, int, int>>;

Q3 Q(int x, int y, int r) { return std::make_tuple(x, y, r); }
std::optional<std::tuple<int, int>> P(int x, int y) { return std::make_tuple(x, y); }

// An ENEMIES word: enemy heads xys seen in round rnd, queen part q true in round qrnd (default rnd).
// lens: each head's (length, sure) (spec 2026-10-09-enoptl §8; none: 0, unsure).
std::uint64_t enemies(const std::vector<XY>& xys, int rnd, XY q = {25, 2}, std::optional<int> qrnd = std::nullopt,
                      const std::vector<std::pair<int, bool>>& lens = {})
{
    return comm::encode_enemies(xys, rnd, q.first, q.second, qrnd ? *qrnd : rnd, lens);
}

struct Opt {
    int dragon_id = 5;
    std::vector<XY> body_xys = BODY3;
    std::vector<std::uint64_t> sonar;
    std::vector<Dragon> allies, enemies;
    Team team = Team::A;
};

// A dragon of team `team` (A unless given); allies / enemies: [(xys head first, id)].
struct Setup {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
};

Setup setup(int now, const Opt& o)
{
    Team other = o.team == Team::A ? Team::B : Team::A;
    Setup s{FakeCt(W, H, o.body_xys[0], 3, o.dragon_id, o.team, D::NORTH, -1), mapping::Map(W, H), selfbody::SelfBody()};
    s.ct.set_body(o.body_xys);
    for (const auto& [xys, did] : o.allies) s.ct.place(xys, did, o.team);
    for (const auto& [xys, did] : o.enemies) s.ct.place(xys, did, other);
    s.ct.sonar_in = o.sonar;
    s.m.update(s.ct, now);
    s.body.update(s.ct, s.m);
    return s;
}

Setup update(int now, const policy::Policy& pol, Opt o = {})
{
    if (&pol == &policy::QUEEN) o.dragon_id = 0;
    Setup s = setup(now, o);
    intel::board.update(s.ct, s.m, now, pol);
    return s;
}
Setup update(int now, Opt o = {}) { return update(now, policy::NORMAL, std::move(o)); }
Opt sonar(std::vector<std::uint64_t> w) { Opt o; o.sonar = std::move(w); return o; }

std::string rs(const comm::Decoded& d)
{
    auto xs = [](const std::vector<std::pair<int, int>>& v) {
        std::string s = "[";
        for (std::size_t i = 0; i < v.size(); ++i)
            s += (i ? ", (" : "(") + std::to_string(v[i].first) + ", " + std::to_string(v[i].second) + ")";
        return s + "]";
    };
    auto n = [](auto... a) { std::string s; ((s += ", " + std::to_string(a)), ...); return s; };
    return std::visit(
        [&](const auto& v) -> std::string {
            using T = std::decay_t<decltype(v)>;
            if constexpr (std::is_same_v<T, comm::QueenPosMsg>) return "(1" + n(v.x, v.y, v.r4) + ")";
            else if constexpr (std::is_same_v<T, comm::EnemiesMsg>) return "(2, " + xs(v.xys) + n(v.r4, v.qx, v.qy, v.qr4) + ")";
            else if constexpr (std::is_same_v<T, comm::StatusMsg>) return "(3" + n(v.x, v.y, v.length) + ")";
            else if constexpr (std::is_same_v<T, comm::DistressMsg>) return "(4" + n(v.id, v.qx, v.qy, v.side) + (v.pseudo ? n(1, v.length, v.sender) : std::string()) + ")";
            else if constexpr (std::is_same_v<T, comm::PearlClaimMsg>) return "(5, " + xs(v.xys) + ")";
            else if constexpr (std::is_same_v<T, comm::QueenClaimMsg>) return "(6" + n(v.qx, v.qy, v.qr4) + ", " + xs(v.xys) + ")";
            else if constexpr (std::is_same_v<T, comm::PortalProbeMsg>) return "(7" + n(v.x, v.y, v.length, v.stuck, v.intent) + ")";
            else return "(8" + n(v.mask, v.has ? 1 : 0, v.x, v.y) + ")";   // TASK (spec 2026-10-06-child-task)
        },
        d);
}
using Word = std::optional<std::string>;
Word R(const comm::Decoded& d) { return rs(d); }

// The decoded words sent this turn, checking each went out in all four directions.
Word sent_words(FakeCt& ct)
{
    std::vector<std::pair<std::string, std::uint64_t>> words;
    for (const auto& s : ct.sent)
        if (startswith(s, "SONAR")) words.emplace_back(split(s)[1], std::stoull(split(s)[2]));
    if (words.empty()) return std::nullopt;
    std::vector<std::string> dirs;
    std::set<std::uint64_t> uniq;
    for (const auto& [d, w] : words) { dirs.push_back(d); uniq.insert(w); }
    CHECK_EQ(dirs, (Strs{"N", "E", "S", "W"}));
    CHECK_EQ(uniq.size(), 1u);
    auto dec = comm::decode(words[0].second);
    if (!dec) return std::nullopt;
    return rs(*dec);
}

Word send(Setup& s, int now, const policy::Policy& pol = policy::NORMAL)
{
    actions::move(s.ct, D::NORTH);          // head after the move: (10, 9)
    s.body.predict(s.ct, s.m);
    s.ct.sent.clear();
    intel::board.send(s.ct, s.m, s.body, now, pol);
    return sent_words(s.ct);
}

// intel.claimed as a dict: compare as sorted pairs (dict equality ignores order).
void claimed_is(Claims want)
{
    Claims got = items(intel::claimed);
    std::sort(got.begin(), got.end());
    std::sort(want.begin(), want.end());
    CHECK_EQ(got, want);
}
}  // namespace

// --- receiving: the queen's position ---

PT_TEST(intel__test_heard_queen_pos_is_stored_with_its_round)
{
    update(100, sonar({comm::encode_queen(20, 21, 99)}));
    CHECK_EQ(intel::board.queen, Q(20, 21, 99));
    CHECK_EQ(intel::board.queen_xy(100), P(20, 21));
}

PT_TEST(intel__test_age_wraps_round_mod_4)
{
    update(4, sonar({comm::encode_queen(1, 2, 3)}));                // r4 3 heard at round 4: age 1
    CHECK_EQ(intel::board.queen, Q(1, 2, 3));
    intel::board.reset();
    update(5, sonar({comm::encode_queen(1, 2, 3)}));                // age 2: still usable
    CHECK_EQ(intel::board.queen, Q(1, 2, 3));
    intel::board.reset();
    update(102, sonar({comm::encode_queen(1, 2, 99)}));             // r4 3 at round 102 (r4 2): age 3
    CHECK_EQ(intel::board.queen, std::nullopt);
}

PT_TEST(intel__test_a_round_before_0_is_dropped)
{
    update(1, sonar({comm::encode_queen(1, 2, 3)}));                // age 2 would be round -1
    CHECK_EQ(intel::board.queen, std::nullopt);
}

PT_TEST(intel__test_heard_position_expires_after_queen_pos_max_age)
{
    update(100, sonar({comm::encode_queen(20, 21, 100)}));
    CHECK_EQ(intel::board.queen_xy(100 + hp::QUEEN_POS_MAX_AGE), P(20, 21));
    CHECK_EQ(intel::board.queen_xy(101 + hp::QUEEN_POS_MAX_AGE), std::nullopt);
    CHECK_EQ(intel::board.queen, std::nullopt);
}

PT_TEST(intel__test_queen_seen_in_view_beats_an_older_heard_one)
{
    Opt o = sonar({comm::encode_queen(20, 21, 99)});
    o.allies = {{{{12, 9}, {12, 10}}, 0}};
    update(100, o);
    CHECK_EQ(intel::board.queen, Q(12, 9, 100));
}

PT_TEST(intel__test_seen_queen_wins_a_tie_with_a_heard_one)
{
    Opt o = sonar({comm::encode_queen(20, 21, 100)});
    o.allies = {{{{12, 9}, {12, 10}}, 0}};
    update(100, o);
    CHECK_EQ(intel::board.queen, Q(12, 9, 100));
}

PT_TEST(intel__test_an_ally_that_is_not_the_queen_is_not_taken_for_her)
{
    Opt o;
    o.allies = {{{{12, 9}, {12, 10}}, 6}};
    update(100, o);
    CHECK_EQ(intel::board.queen, std::nullopt);
}

PT_TEST(intel__test_team_b_sees_its_queen_with_id_0)
{
    // Ladder: team B can hold id 0 (spec 2026-10-02-queen-id.md 5.1).
    Opt o;
    o.team = Team::B;
    o.allies = {{{{12, 8}, {12, 9}}, 0}};
    auto s = update(100, o);
    CHECK_EQ(intel::board.queen, Q(12, 8, 100));
    CHECK_EQ(s.m.reserved, (std::set<int>{s.m.idx(12, 7), s.m.idx(13, 8), s.m.idx(12, 9), s.m.idx(11, 8)}));
}

PT_TEST(intel__test_an_enemy_queen_head_is_not_taken_for_ours)
{
    // Spec 2026-10-02-queen-id.md 5.2: an enemy head with id 0 or 1 is never our queen.
    for (int eid : {0, 1}) {
        reset();
        Opt o;
        o.enemies = {{{{12, 8}, {12, 9}}, eid}};
        auto s = update(100, o);
        CHECK_EQ(intel::board.queen, std::nullopt);
        CHECK_EQ(s.m.reserved, (std::set<int>{}));
    }
}

PT_TEST(intel__test_newest_heard_round_wins_and_the_stored_one_counts)
{
    update(100, sonar({comm::encode_queen(1, 1, 98), comm::encode_queen(2, 2, 100), comm::encode_queen(3, 3, 99)}));
    CHECK_EQ(intel::board.queen, Q(2, 2, 100));
    update(101, sonar({comm::encode_queen(4, 4, 99)}));            // older than the stored one: kept
    CHECK_EQ(intel::board.queen, Q(2, 2, 100));
}

PT_TEST(intel__test_the_queen_ignores_queen_pos_and_a_normal_dragon_ignores_enemies)
{
    update(100, policy::QUEEN, sonar({comm::encode_queen(20, 21, 100)}));
    CHECK(intel::board.queen == std::nullopt && intel::board.merge_msgs.empty());
    update(100, sonar({enemies({{20, 20}}, 100)}));
    CHECK(intel::board.reported.empty());
}

PT_TEST(intel__test_positions_off_the_map_are_dropped)
{
    update(100, sonar({comm::encode_queen(40, 2, 100)}));           // x >= W
    CHECK_EQ(intel::board.queen, std::nullopt);
}

PT_TEST(intel__test_normal_adopts_the_queen_part_of_enemies_up_to_age_2)
{
    for (int qrnd : {100, 99, 98}) {                                // ages 0, 1, 2
        intel::board.reset();
        update(100, sonar({enemies({{3, 3}}, 100, {20, 21}, qrnd)}));
        CHECK_EQ(intel::board.queen, Q(20, 21, qrnd));
        CHECK(intel::board.reported.empty());                       // the enemy slots stay ignored
    }
    intel::board.reset();
    update(100, sonar({enemies({{3, 3}}, 100, {20, 21}, 97)}));     // age 3: no information
    CHECK_EQ(intel::board.queen, std::nullopt);
}

PT_TEST(intel__test_enemies_queen_part_and_queen_pos_newest_round_wins)
{
    update(100, sonar({comm::encode_queen(1, 1, 99), enemies({{3, 3}}, 100, {2, 2}, 100)}));
    CHECK_EQ(intel::board.queen, Q(2, 2, 100));
    intel::board.reset();
    update(100, sonar({enemies({{3, 3}}, 100, {2, 2}, 98), comm::encode_queen(1, 1, 99)}));
    CHECK_EQ(intel::board.queen, Q(1, 1, 99));
    update(101, sonar({enemies({{3, 3}}, 101, {4, 4}, 98)}));       // older than the stored one: kept
    CHECK_EQ(intel::board.queen, Q(1, 1, 99));
}

PT_TEST(intel__test_enemies_queen_part_never_goes_into_merge_msgs)
{
    update(END, sonar({enemies({{3, 3}}, END, {20, 21}, END)}));
    CHECK(intel::board.merge_msgs.empty());
    CHECK_EQ(intel::board.queen, Q(20, 21, END));
}

PT_TEST(intel__test_off_map_queen_part_is_dropped_and_off_map_slots_alone_are_dropped)
{
    update(100, sonar({enemies({{3, 3}}, 100, {40, 2})}));          // queen x >= W
    CHECK_EQ(intel::board.queen, std::nullopt);
    update(100, sonar({enemies({{40, 3}}, 100, {20, 21})}));        // an off-map slot: queen part still used
    CHECK_EQ(intel::board.queen, Q(20, 21, 100));
}

// --- receiving: enemy reports (the queen) ---

PT_TEST(intel__test_the_queen_ignores_the_queen_part_and_uses_the_enemy_slots)
{
    update(100, policy::QUEEN, sonar({enemies({{20, 20}, {22, 22}}, 100, {25, 25}, 100)}));
    CHECK(intel::board.queen == std::nullopt && intel::board.merge_msgs.empty());
    CHECK_EQ(intel::board.reported, (std::vector<int>{20 * W + 20, 22 * W + 22}));
    update(100, policy::QUEEN, sonar({enemies({{20, 20}}, 100, {25, 25}, 97)}));   // queen part age 3: slots still used
    CHECK_EQ(intel::board.reported, (std::vector<int>{20 * W + 20}));
}

PT_TEST(intel__test_the_queen_uses_enemy_slots_when_the_queen_part_is_off_map)
{
    update(100, policy::QUEEN, sonar({enemies({{20, 20}, {40, 1}}, 100, {63, 63})}));
    CHECK_EQ(intel::board.reported, (std::vector<int>{20 * W + 20}));
}

PT_TEST(intel__test_queen_keeps_reports_up_to_age_1_each_tile_once)
{
    std::vector<std::uint64_t> words{enemies({{20, 20}, {21, 20}}, 100), enemies({{21, 20}, {1, 25}}, 99),
                                     enemies({{5, 25}}, 98)};       // age 2: dropped
    update(100, policy::QUEEN, sonar(words));
    CHECK_EQ(intel::board.reported, (std::vector<int>{20 * W + 20, 20 * W + 21, 25 * W + 1}));
}

PT_TEST(intel__test_reports_inside_the_queens_view_are_dropped)
{
    std::vector<std::uint64_t> words{enemies({{13, 13}, {14, 10}, {7, 7}}, 100), enemies({{10, 6}}, 100)};
    update(100, policy::QUEEN, sonar(words));                       // her head (10, 10)
    CHECK_EQ(intel::board.reported, (std::vector<int>{10 * W + 14, 6 * W + 10}));
}

PT_TEST(intel__test_reports_are_rebuilt_each_turn)
{
    update(100, policy::QUEEN, sonar({enemies({{20, 20}}, 100)}));
    CHECK(!intel::board.reported.empty());
    CHECK(!intel::board.reported_len.empty());
    update(101, policy::QUEEN);
    CHECK(intel::board.reported.empty());
    CHECK(intel::board.reported_len.empty());   // spec 2026-10-09-enoptl §8: rebuilt with reported
}

using LS = std::vector<std::pair<int, bool>>;   // spec 2026-10-09-enoptl §8: (length, sure) per reported tile

// spec 2026-10-09-enoptl §8: the raw (length, sure) as sent, no QUEEN_UNSURE_EXTRA folded in
PT_TEST(intel__test_reported_len_is_the_raw_length_and_sure)
{
    update(100, policy::QUEEN, sonar({enemies({{20, 20}, {22, 22}}, 100, {25, 2}, std::nullopt, {{3, true}, {2, false}})}));
    CHECK_EQ(intel::board.reported, (std::vector<int>{20 * W + 20, 22 * W + 22}));
    CHECK_EQ(intel::board.reported_len, (LS{{3, true}, {2, false}}));
    update(100, policy::QUEEN, sonar({enemies({{20, 20}}, 100, {25, 2}, std::nullopt, {{40, true}})}));
    CHECK_EQ(intel::board.reported_len, (LS{{31, true}}));   // sent capped at 31
    update(100, policy::QUEEN, sonar({enemies({{20, 20}}, 100)}));
    CHECK_EQ(intel::board.reported_len, (LS{{0, false}}));   // a slot sent without a length
}

// spec 2026-10-09-enoptl §8: the same tile heard twice keeps its first-heard place and the larger length, whichever
// word carried it, and is sure only if both reports were sure
PT_TEST(intel__test_reported_len_heard_twice_keeps_the_max_and_sure_only_if_both_sure)
{
    std::vector<std::uint64_t> words{enemies({{20, 20}, {21, 20}}, 100, {25, 2}, std::nullopt, {{3, true}, {5, true}}),
                                     enemies({{21, 20}, {20, 20}}, 99, {25, 2}, std::nullopt, {{2, true}, {6, false}})};
    update(100, policy::QUEEN, sonar(words));
    CHECK_EQ(intel::board.reported, (std::vector<int>{20 * W + 20, 20 * W + 21}));
    // (20, 20): 3 sure + 6 unsure -> (6, unsure); (21, 20): 5 sure + 2 sure -> (5, sure)
    CHECK_EQ(intel::board.reported_len, (LS{{6, false}, {5, true}}));
    // the shorter report unsure: the length stays the larger (sure) one's, but it is no longer sure
    update(100, policy::QUEEN, sonar({enemies({{20, 20}}, 100, {25, 2}, std::nullopt, {{7, true}}),
                                      enemies({{20, 20}}, 100, {25, 2}, std::nullopt, {{4, false}})}));
    CHECK_EQ(intel::board.reported_len, (LS{{7, false}}));
    // both slots of one word on the same tile follow the same rule
    update(100, policy::QUEEN, sonar({enemies({{20, 20}, {20, 20}}, 100, {25, 2}, std::nullopt, {{2, true}, {3, true}})}));
    CHECK_EQ(intel::board.reported, (std::vector<int>{20 * W + 20}));
    CHECK_EQ(intel::board.reported_len, (LS{{3, true}}));
}

// spec 2026-10-09-enoptl §8: a report dropped inside her view drops its length too (stay parallel)
PT_TEST(intel__test_reported_len_follows_reports_dropped_inside_her_view)
{
    update(100, policy::QUEEN, sonar({enemies({{13, 13}, {14, 10}}, 100, {25, 2}, std::nullopt, {{7, true}, {4, true}}),
                                      enemies({{20, 20}}, 100, {25, 2}, std::nullopt, {{9, false}})}));
    CHECK_EQ(intel::board.reported, (std::vector<int>{10 * W + 14, 20 * W + 20}));   // (13, 13) is in her view
    CHECK_EQ(intel::board.reported_len, (LS{{4, true}, {9, false}}));
}

// spec 2026-10-09-enoptl §8: a normal dragon never decodes the enemy slots
PT_TEST(intel__test_normal_keeps_no_reported_len)
{
    update(100, policy::NORMAL, sonar({enemies({{20, 20}}, 100, {25, 2}, std::nullopt, {{3, true}})}));
    CHECK(intel::board.reported.empty());
    CHECK(intel::board.reported_len.empty());
}

PT_TEST(intel__test_reset_clears_reported_len)
{
    update(100, policy::QUEEN, sonar({enemies({{20, 20}}, 100, {25, 2}, std::nullopt, {{3, true}})}));
    CHECK_EQ(intel::board.reported_len, (LS{{3, true}}));
    intel::board.reset();
    CHECK(intel::board.reported_len.empty());
}

// --- receiving: merge messages ---

PT_TEST(intel__test_own_status_echo_is_dropped_from_merge_msgs)
{
    update(END, sonar({comm::encode_status(10, 10, 3), comm::encode_status(15, 15, 9)}));
    CHECK_EQ(intel::board.merge_msgs, (Merge{{15, 15, 9}}));
}

PT_TEST(intel__test_queen_pos_of_age_0_is_a_max_length_merge_msg)
{
    update(END, sonar({comm::encode_queen(20, 21, END), comm::encode_queen(5, 5, END - 1),
                       comm::encode_status(15, 15, 9)}));
    CHECK_EQ(intel::board.merge_msgs, (Merge{{20, 21, comm::MAX_LENGTH}, {15, 15, 9}}));
}

PT_TEST(intel__test_garbage_words_are_ignored)
{
    update(100, sonar({0, 12345, ~std::uint64_t{0}}));
    CHECK(intel::board.merge_msgs.empty() && intel::board.queen == std::nullopt);
}

// --- sending ---

PT_TEST(intel__test_queen_sends_her_head_after_the_move_with_round_now)
{
    auto s = update(100, policy::QUEEN);
    CHECK_EQ(send(s, 100, policy::QUEEN), R(comm::QueenPosMsg{10, 9, 100 % 4}));
}

PT_TEST(intel__test_queen_sends_queen_pos_in_the_endgame_too)
{
    auto s = update(END, policy::QUEEN);
    CHECK_EQ(send(s, END, policy::QUEEN), R(comm::QueenPosMsg{10, 9, END % 4}));
}

PT_TEST(intel__test_normal_sends_status_in_the_endgame_even_with_enemies_near_the_queen)
{
    Opt o = sonar({comm::encode_queen(12, 12, END)});
    o.enemies = {{{{13, 13}, {14, 13}}, 9}};
    auto s = update(END, o);
    CHECK_EQ(send(s, END), R(comm::StatusMsg{10, 9, 3}));
}

// spec 2026-10-09-enoptl §8: the closest 2 (was 3)
PT_TEST(intel__test_normal_sends_the_closest_2_enemy_heads_and_the_queen_over_a_relay)
{
    Opt o = sonar({comm::encode_queen(10, 7, 100)});
    o.enemies = {{{{13, 13}, {13, 14}}, 9},          // cheb 6 from the queen: outside the box
                 {{{12, 7}, {12, 8}}, 11},           // cheb 2, manh 2: third, left out
                 {{{7, 9}, {6, 9}}, 13},             // cheb 3, manh 5
                 {{{9, 8}, {8, 8}}, 15},             // cheb 1, manh 2
                 {{{11, 8}, {11, 9}}, 17},           // cheb 1, manh 2: same as (9, 8), higher tile index
                 {{{13, 10}, {13, 11}}, 19}};        // cheb 3, manh 6: fifth, left out
    auto s = update(100, o);
    CHECK_EQ(send(s, 100), R(comm::EnemiesMsg{{{9, 8}, {11, 8}}, 0, 10, 7, 0}));
}

// spec 2026-10-09-enoptl §8: each slot's (length, sure) is the enemy_length table's for that head's
// id; length capped at 31; a head with no record (never live) sends (4 * SPRINT_ATTACK_MAX_STEPS, sure)
PT_TEST(intel__test_enemies_word_carries_each_heads_table_length_and_sure)
{
    Opt o = sonar({comm::encode_queen(10, 7, 100)});
    o.enemies = {{{{12, 7}, {12, 8}}, 11},           // cheb 2: second
                 {{{9, 8}, {8, 8}}, 15}};            // cheb 1: first
    auto s = update(100, o);
    auto lens_sent = [&]() {
        send(s, 100);
        for (const auto& line : s.ct.sent)
            if (startswith(line, "SONAR"))
                return std::get<comm::EnemiesMsg>(comm::decode(std::stoull(split(line)[2])).value()).lens;
        return std::vector<std::pair<int, bool>>{};
    };
    enemy_length::enemies.table.set(11, {100, true, 3});
    enemy_length::enemies.table.set(15, {100, false, 2});
    CHECK_EQ(lens_sent(), (std::vector<std::pair<int, bool>>{{2, false}, {3, true}}));
    enemy_length::enemies.table.set(15, {100, true, 45});
    CHECK_EQ(lens_sent(), (std::vector<std::pair<int, bool>>{{31, true}, {3, true}}));
    enemy_length::enemies.table.clear();
    CHECK_EQ(lens_sent(), (std::vector<std::pair<int, bool>>{{4 * hp::SPRINT_ATTACK_MAX_STEPS, true},
                                                             {4 * hp::SPRINT_ATTACK_MAX_STEPS, true}}));
}

PT_TEST(intel__test_enemies_word_carries_the_stored_queen_position_and_its_round)
{
    Opt o = sonar({comm::encode_queen(10, 7, 99)});
    o.enemies = {{{{12, 7}, {12, 8}}, 11}};
    auto s = update(101, o);
    CHECK_EQ(send(s, 101), R(comm::EnemiesMsg{{{12, 7}}, 101 % 4, 10, 7, 99 % 4}));
}

PT_TEST(intel__test_enemy_bodies_are_not_reported)
{
    auto s = update(100, sonar({comm::encode_queen(10, 7, 100)}));
    s.ct.place({{25, 25}, {12, 7}}, 9, Team::B, std::nullopt, {{{25, 25}, D::NORTH}, {{12, 7}, D::NORTH}});
    s.m.update(s.ct, 100);
    CHECK(intel::board.enemies_near_queen(s.m, std::make_tuple(10, 7), 100).empty());
}

PT_TEST(intel__test_relay_carries_the_stored_round)
{
    auto s = update(101, sonar({comm::encode_queen(20, 21, 99)}));
    CHECK_EQ(send(s, 101), R(comm::QueenPosMsg{20, 21, 99 % 4}));
}

PT_TEST(intel__test_nothing_sent_when_nothing_is_known)
{
    auto s = update(100);
    CHECK_EQ(send(s, 100), std::nullopt);
}

PT_TEST(intel__test_endgame_with_unknown_head_falls_through_to_the_relay)
{
    auto s = update(END, sonar({comm::encode_queen(20, 21, END)}));
    s.body.predicted = std::nullopt;
    intel::board.send(s.ct, s.m, s.body, END, policy::NORMAL);
    CHECK_EQ(sent_words(s.ct), R(comm::QueenPosMsg{20, 21, END % 4}));
}

// --- distress (spec docs/specs/2026-10-02-distress.md 2; one ally and a square since spec
// 2026-10-07-queen-room-tiers-distress A1-A3) ---

namespace {
// The heard order (qx, qy, side), or (-1, -1, -1) when none.
std::tuple<int, int, int> order()
{
    const auto& o = intel::board.distress_order;
    return o ? std::make_tuple(o->qx, o->qy, o->side) : std::make_tuple(-1, -1, -1);
}
// The queen's call (id, side, qx, qy), or (-1, -1, -1, -1) when none.
std::tuple<int, int, int, int> call()
{
    const auto& c = intel::board.distress;
    return c ? std::make_tuple(c->id, c->side, c->qx, c->qy) : std::make_tuple(-1, -1, -1, -1);
}
}  // namespace

PT_TEST(intel__test_named_normal_dragon_stores_the_order)
{
    update(100, sonar({comm::encode_distress(5, 11, 12, 3)}));      // we are id 5
    CHECK_EQ(order(), std::make_tuple(11, 12, 3));
}

PT_TEST(intel__test_a_distress_naming_others_orders_nobody)
{
    update(100, sonar({comm::encode_distress(7, 11, 12, 3)}));
    CHECK(!intel::board.distress_order.has_value());
}

PT_TEST(intel__test_an_off_map_distress_square_is_dropped)
{
    update(100, sonar({comm::encode_distress(5, W, 12, 3), comm::encode_distress(5, 11, H, 3)}));
    CHECK(!intel::board.distress_order.has_value());
}

PT_TEST(intel__test_the_queen_ignores_distress)
{
    update(100, policy::QUEEN, sonar({comm::encode_distress(0, 11, 12, 3)}));   // even one naming her id
    CHECK(!intel::board.distress_order.has_value());
}

PT_TEST(intel__test_order_and_distress_are_cleared_each_turn)
{
    update(100, sonar({comm::encode_distress(5, 11, 12, 3), comm::encode_distress(5, 11, 12, 3)}));
    CHECK(intel::board.distress_order.has_value());
    intel::board.distress = intel::DistressCall{9, 0, 1, 2};
    update(101);
    CHECK(!intel::board.distress_order.has_value() && !intel::board.distress.has_value());
}

PT_TEST(intel__test_queen_sends_distress_instead_of_queen_pos)
{
    auto s = update(100, policy::QUEEN);
    intel::board.distress = intel::DistressCall{7, 2, 10, 10};
    CHECK_EQ(send(s, 100, policy::QUEEN), R(comm::DistressMsg{7, 10, 10, 2}));
}

PT_TEST(intel__test_call_distress_names_candidate_now_mod_n_in_nesw_order)
{
    // queen (id 0) head (10, 10) facing north, neck south; ally 9 west, ally 7 north, enemy 11 east.
    // Candidates N (7), W (9): round 100 names 100 % 2 = 0 (7 north), round 101 names 1 (9 west).
    Opt o;
    o.allies = {{{{9, 10}, {8, 10}}, 9}, {{{10, 9}, {10, 8}}, 7}};
    o.enemies = {{{{11, 10}, {12, 10}}, 11}};
    auto s = update(100, policy::QUEEN, o);
    intel::board.call_distress(s.ct, s.m, s.m.idx(10, 10), 100);
    CHECK_EQ(call(), std::make_tuple(7, 0, 10, 10));
    auto s2 = update(101, policy::QUEEN, o);
    intel::board.call_distress(s2.ct, s2.m, s2.m.idx(10, 10), 101);
    CHECK_EQ(call(), std::make_tuple(9, 3, 10, 10));
}

PT_TEST(intel__test_call_distress_skips_enemies_her_own_body_and_old_sightings)
{
    Opt o;
    o.allies = {{{{9, 10}, {8, 10}}, 9}};
    o.enemies = {{{{11, 10}, {12, 10}}, 11}};
    auto s = update(100, policy::QUEEN, o);
    s.m.last_seen[static_cast<std::size_t>(s.m.idx(9, 10))] = 99;   // the ally was seen last round
    intel::board.call_distress(s.ct, s.m, s.m.idx(10, 10), 100);
    CHECK(!intel::board.distress.has_value());
    intel::board.distress = intel::DistressCall{9, 3, 10, 10};
    intel::board.call_distress(s.ct, s.m, -1, 100);                 // head unknown: cleared, nothing is sent
    CHECK(!intel::board.distress.has_value());
}

PT_TEST(intel__test_call_distress_one_dragon_on_two_sides_is_two_candidates)
{
    // one ally wrapped round her head: its body on her N (10, 9) and W (9, 10) sides
    Opt o;
    o.allies = {{{{11, 9}, {10, 9}, {9, 9}, {9, 10}}, 9}};
    auto s = update(100, policy::QUEEN, o);
    intel::board.call_distress(s.ct, s.m, s.m.idx(10, 10), 100);
    CHECK_EQ(call(), std::make_tuple(9, 0, 10, 10));
    auto s2 = update(101, policy::QUEEN, o);
    intel::board.call_distress(s2.ct, s2.m, s2.m.idx(10, 10), 101);
    CHECK_EQ(call(), std::make_tuple(9, 3, 10, 10));
}

// --- pseudo queen distress (spec 2026-10-09-pseudo-queen §3, §7; C++ only) ---

namespace {
// The heard order as (qx, qy, side, pseudo, length, sender), or all -1 when none.
std::tuple<int, int, int, int, int, int> order6()
{
    const auto& o = intel::board.distress_order;
    return o ? std::make_tuple(o->qx, o->qy, o->side, o->pseudo ? 1 : 0, o->length, o->sender)
             : std::make_tuple(-1, -1, -1, -1, -1, -1);
}
// Our dragon (id `id`, turn-start length `length`, pseudo queen or not) hears `words` in round 460.
Setup hear(const std::vector<std::uint64_t>& words, int length, bool pseudo, int id = 5)
{
    pseudoqueen::active = pseudo;
    Opt o;
    o.dragon_id = id;
    o.sonar = words;
    Setup s = setup(460, o);
    s.ct.length = length;
    intel::board.update(s.ct, s.m, 460, policy::NORMAL);
    return s;
}
std::uint64_t pseudo_word(int sender, int length, int qx = 11, int qy = 12, int side = 3, int named = 5)
{
    return comm::encode_distress(named, qx, qy, side, true, length, sender);
}
}  // namespace

PT_TEST(intel__pseudo_a_normal_dragon_keeps_a_pseudo_order_with_its_fields)
{
    hear({pseudo_word(77, 60)}, 70, false);   // longer than the caller: a normal dragon still obeys
    CHECK_EQ(order6(), std::make_tuple(11, 12, 3, 1, 60, 77));
}

PT_TEST(intel__pseudo_a_normal_dragon_keeps_a_queen_order_untagged)
{
    hear({comm::encode_distress(5, 11, 12, 3)}, 70, false);
    CHECK_EQ(order6(), std::make_tuple(11, 12, 3, 0, 0, 0));
}

PT_TEST(intel__pseudo_queen_keeps_a_longer_callers_order)
{
    hear({pseudo_word(77, 61)}, 60, true);
    CHECK_EQ(order6(), std::make_tuple(11, 12, 3, 1, 61, 77));
}

PT_TEST(intel__pseudo_queen_ignores_a_shorter_callers_order)
{
    config::DEBUG = true;
    auto s = hear({pseudo_word(77, 60)}, 70, true);   // the spec's example: 70 ignores 60
    CHECK(!intel::board.distress_order.has_value());
    CHECK(!s.ct.logs.empty() && s.ct.logs.back() == "DISTRESS ignore 460 77 60 70");
}

PT_TEST(intel__pseudo_queen_tie_smaller_id_wins)
{
    hear({pseudo_word(3, 50)}, 50, true, 5);   // equal length, the caller's id 3 < ours 5: it wins, we obey
    CHECK_EQ(order6(), std::make_tuple(11, 12, 3, 1, 50, 3));
    hear({pseudo_word(9, 50)}, 50, true, 5);   // the caller's id 9 > ours: we win, ignore it
    CHECK(!intel::board.distress_order.has_value());
}

PT_TEST(intel__pseudo_queen_lengths_255_and_over_compare_as_255)
{
    hear({pseudo_word(9, 300)}, 400, true, 5);   // both capped at 255: the id rule decides (ours 5 < 9: ignore)
    CHECK(!intel::board.distress_order.has_value());
    hear({pseudo_word(3, 300)}, 400, true, 5);   // 3 < 5: obey
    CHECK_EQ(order6(), std::make_tuple(11, 12, 3, 1, 255, 3));
}

PT_TEST(intel__pseudo_queen_keeps_a_real_queens_order)
{
    hear({comm::encode_distress(5, 11, 12, 3)}, 200, true);
    CHECK_EQ(order6(), std::make_tuple(11, 12, 3, 0, 0, 0));
}

PT_TEST(intel__pseudo_the_real_queen_ignores_pseudo_orders)
{
    update(460, policy::QUEEN, sonar({comm::encode_distress(0, 11, 12, 3, true, 60, 77)}));
    CHECK(!intel::board.distress_order.has_value());
}

PT_TEST(intel__pseudo_a_real_queens_order_beats_any_pseudo_order)
{
    const std::uint64_t q = comm::encode_distress(5, 20, 21, 1);
    hear({pseudo_word(77, 60), q}, 40, false);
    CHECK_EQ(order6(), std::make_tuple(20, 21, 1, 0, 0, 0));
    hear({q, pseudo_word(77, 60)}, 40, false);
    CHECK_EQ(order6(), std::make_tuple(20, 21, 1, 0, 0, 0));
}

PT_TEST(intel__pseudo_within_one_kind_the_first_kept_wins)
{
    hear({pseudo_word(77, 60, 11, 12, 3), pseudo_word(78, 61, 14, 15, 0)}, 40, false);
    CHECK_EQ(order6(), std::make_tuple(11, 12, 3, 1, 60, 77));
    // a pseudo queen of length 60: the first word (shorter caller) is dropped, the second kept
    hear({pseudo_word(77, 50, 11, 12, 3), pseudo_word(78, 61, 14, 15, 0)}, 60, true);
    CHECK_EQ(order6(), std::make_tuple(14, 15, 0, 1, 61, 78));
}

PT_TEST(intel__pseudo_words_naming_others_or_off_map_are_dropped)
{
    hear({pseudo_word(77, 60, 11, 12, 3, 7), pseudo_word(77, 60, W, 12, 3), pseudo_word(77, 60, 11, H, 3)}, 20, false);
    CHECK(!intel::board.distress_order.has_value());
}

PT_TEST(intel__pseudo_call_distress_tags_the_call_while_active)
{
    Opt o;
    o.allies = {{{{11, 10}, {12, 10}}, 9}};   // east of our head (10, 10)
    pseudoqueen::active = true;
    auto s = setup(460, o);
    s.ct.length = 40;
    intel::board.call_distress(s.ct, s.m, s.m.idx(10, 10), 460);
    CHECK(intel::board.distress == (intel::DistressCall{9, 1, 10, 10, true, 40, 5}));
    pseudoqueen::active = false;
    intel::board.call_distress(s.ct, s.m, s.m.idx(10, 10), 460);
    CHECK(intel::board.distress == (intel::DistressCall{9, 1, 10, 10}));   // the queen's untagged call
}

PT_TEST(intel__pseudo_normal_send_sends_the_pseudo_distress_word)
{
    auto s = update(460);        // a normal-policy process (id 5), inside the merge window
    s.ct.length = 40;            // turn-start length; the predicted body (3 tiles) is what is sent when known
    intel::board.distress = intel::DistressCall{9, 1, 10, 10, true, 40, 5};
    actions::move(s.ct, D::NORTH);
    s.body.predict(s.ct, s.m);
    s.ct.sent.clear();
    intel::board.send(s.ct, s.m, s.body, 460, policy::NORMAL);
    CHECK_EQ(sent_words(s.ct), R(comm::DistressMsg{9, 10, 10, 1, true, 3, 5}));   // not STATUS
    s.body.predicted = std::nullopt;                                             // head unknown: ct.get_length()
    s.ct.sent.clear();
    intel::board.send(s.ct, s.m, s.body, 460, policy::NORMAL);
    CHECK_EQ(sent_words(s.ct), R(comm::DistressMsg{9, 10, 10, 1, true, 40, 5}));
    std::uint64_t w = 0;
    for (const auto& x : s.ct.sent) w = std::stoull(split(x).at(2));
    CHECK_EQ(w, comm::encode_distress(9, 10, 10, 1, true, 40, 5));
}

PT_TEST(intel__pseudo_queen_send_is_unchanged)
{
    auto s = update(460, policy::QUEEN);
    intel::board.distress = intel::DistressCall{7, 2, 10, 10};
    actions::move(s.ct, D::NORTH);
    s.body.predict(s.ct, s.m);
    s.ct.sent.clear();
    intel::board.send(s.ct, s.m, s.body, 460, policy::QUEEN);
    std::uint64_t w = 0;
    for (const auto& x : s.ct.sent) w = std::stoull(split(x).at(2));
    CHECK_EQ(w, comm::encode_distress(7, 10, 10, 2));
}

// --- pearl claims: receiving (spec docs/specs/2026-10-02-pearl-claims.md 4) ---

PT_TEST(intel__test_a_heard_claim_blacklists_the_tile_this_round_and_the_next)
{
    update(100, sonar({comm::encode_claim({{4, 5}})}));
    claimed_is({{5 * W + 4, 100 + hp::PEARL_CLAIM_ROUNDS - 1}});
    claimed_is({{5 * W + 4, 101}});
}

PT_TEST(intel__test_a_repeated_claim_extends_and_never_shortens)
{
    update(100, sonar({comm::encode_claim({{4, 5}})}));
    update(101, sonar({comm::encode_claim({{4, 5}})}));
    claimed_is({{5 * W + 4, 102}});
    intel::claimed.set(5 * W + 4, 110);
    update(102, sonar({comm::encode_claim({{4, 5}})}));
    claimed_is({{5 * W + 4, 110}});
}

PT_TEST(intel__test_several_claims_in_one_turn_are_all_kept)
{
    update(100, sonar({comm::encode_claim({{4, 5}}), comm::encode_queen_claim(20, 21, 100, {{6, 7}})}));
    claimed_is({{5 * W + 4, 101}, {7 * W + 6, 101}});
}

PT_TEST(intel__test_an_off_map_claim_is_dropped)
{
    update(100, sonar({comm::encode_claim({{40, 5}}), comm::encode_claim({{4, 30}}),
                       comm::encode_queen_claim(20, 21, 100, {{63, 1}})}));
    claimed_is({});
    CHECK_EQ(intel::board.queen, Q(20, 21, 100));                  // an off-map claim part leaves the queen part usable
}

PT_TEST(intel__test_a_claim_for_our_last_claim_is_ignored)
{
    intel::board.claims = {5 * W + 4};                             // what we claimed last turn
    update(100, sonar({comm::encode_claim({{4, 5}}), comm::encode_queen_claim(20, 21, 100, {{4, 5}}),
                       comm::encode_claim({{6, 7}})}));
    claimed_is({{7 * W + 6, 101}});
    CHECK(intel::board.last_claims == std::vector<int>{5 * W + 4} && intel::board.claims.empty());
}

PT_TEST(intel__test_claim_rolls_over_into_last_claim_every_update)
{
    intel::board.claims = {77, 78};
    update(100);
    CHECK_EQ(intel::board.last_claims, (std::vector<int>{77, 78}));
    CHECK(intel::board.claims.empty());
    update(101);
    CHECK(intel::board.last_claims.empty() && intel::board.claims.empty());
    update(102, sonar({comm::encode_claim({{17, 2}, {18, 2}})}));    // last_claims empty: 77, 78 were two turns ago
    claimed_is({{77, 103}, {78, 103}});
}

// issue #43: one word, several tiles
PT_TEST(intel__test_a_multi_tile_claim_blacklists_every_tile)
{
    update(100, sonar({comm::encode_claim({{4, 5}, {6, 7}, {8, 9}, {1, 1}}),
                       comm::encode_queen_claim(20, 21, 100, {{2, 3}, {12, 13}, {14, 15}})}));
    claimed_is({{5 * W + 4, 101}, {7 * W + 6, 101}, {9 * W + 8, 101}, {1 * W + 1, 101},
                {3 * W + 2, 101}, {13 * W + 12, 101}, {15 * W + 14, 101}});
    CHECK_EQ(intel::board.queen, Q(20, 21, 100));
}

PT_TEST(intel__test_a_tile_in_last_claims_is_skipped_the_rest_of_the_word_is_kept)
{
    intel::board.claims = {7 * W + 6, 3 * W + 2};                  // what we claimed last turn
    update(100, sonar({comm::encode_claim({{4, 5}, {6, 7}, {8, 9}}),
                       comm::encode_queen_claim(20, 21, 100, {{2, 3}, {12, 13}})}));
    claimed_is({{5 * W + 4, 101}, {9 * W + 8, 101}, {13 * W + 12, 101}});
}

PT_TEST(intel__test_off_map_tiles_of_a_multi_tile_claim_are_dropped_alone)
{
    update(100, sonar({comm::encode_claim({{40, 5}, {4, 5}, {4, 30}})}));
    claimed_is({{5 * W + 4, 101}});
}

PT_TEST(intel__test_the_queen_ignores_claims)
{
    update(100, policy::QUEEN, sonar({comm::encode_claim({{4, 5}}), comm::encode_queen_claim(20, 21, 100, {{6, 7}})}));
    claimed_is({});
    CHECK(intel::board.queen == std::nullopt && intel::board.merge_msgs.empty());
}

PT_TEST(intel__test_queen_claim_queen_part_is_exactly_a_queen_pos)
{
    for (int age : {0, 1, 2, 3}) {
        reset();
        int now = END;                                             // merge_msgs too
        update(now, sonar({comm::encode_queen(20, 21, now - age), comm::encode_status(15, 15, 9)}));
        auto want = std::make_pair(intel::board.queen, intel::board.merge_msgs);
        intel::board.reset();
        update(now, sonar({comm::encode_queen_claim(20, 21, now - age, {{4, 5}}), comm::encode_status(15, 15, 9)}));
        CHECK(std::make_pair(intel::board.queen, intel::board.merge_msgs) == want);
        claimed_is({{5 * W + 4, now + 1}});
    }
}

PT_TEST(intel__test_queen_claim_queen_part_off_map_or_before_round_0_is_dropped)
{
    update(100, sonar({comm::encode_queen_claim(40, 2, 100, {{4, 5}})}));
    CHECK_EQ(intel::board.queen, std::nullopt);
    claimed_is({{5 * W + 4, 101}});
    intel::claimed.clear();
    update(1, sonar({comm::encode_queen_claim(1, 2, 3, {{4, 5}})}));   // age 2 would be round -1
    CHECK_EQ(intel::board.queen, std::nullopt);
    claimed_is({{5 * W + 4, 2}});
}

PT_TEST(intel__test_claims_switched_off_drop_type_5_and_6_whole)
{
    hp::PEARL_CLAIMS = false;
    update(100, sonar({comm::encode_claim({{4, 5}}), comm::encode_queen_claim(20, 21, 100, {{6, 7}})}));
    claimed_is({});
    CHECK(intel::board.queen == std::nullopt && intel::board.merge_msgs.empty());
}

// --- pearl claims: sending (spec docs/specs/2026-10-02-pearl-claims.md 3) ---

PT_TEST(intel__test_a_claim_alone_sends_pearl_claim)
{
    auto s = update(100);
    intel::board.claims = {s.m.idx(4, 5)};
    CHECK_EQ(send(s, 100), R(comm::PearlClaimMsg{{{4, 5}}}));
}

PT_TEST(intel__test_a_known_queen_and_a_claim_send_queen_claim_with_her_stored_round)
{
    auto s = update(101, sonar({comm::encode_queen(20, 21, 99)}));
    intel::board.claims = {s.m.idx(4, 5)};
    CHECK_EQ(send(s, 101), R(comm::QueenClaimMsg{20, 21, 99 % 4, {{4, 5}}}));
}

PT_TEST(intel__test_a_known_queen_without_a_claim_still_sends_queen_pos)
{
    auto s = update(101, sonar({comm::encode_queen(20, 21, 99)}));
    CHECK(intel::board.claims.empty());
    CHECK_EQ(send(s, 101), R(comm::QueenPosMsg{20, 21, 99 % 4}));
}

PT_TEST(intel__test_enemies_near_the_queen_beat_a_claim)
{
    Opt o = sonar({comm::encode_queen(10, 7, 100)});
    o.enemies = {{{{12, 7}, {12, 8}}, 11}};
    auto s = update(100, o);
    intel::board.claims = {s.m.idx(4, 5)};
    CHECK_EQ(send(s, 100), R(comm::EnemiesMsg{{{12, 7}}, 0, 10, 7, 0}));
}

PT_TEST(intel__test_the_endgame_sends_status_not_a_claim)
{
    auto s = update(END, sonar({comm::encode_queen(20, 21, END)}));
    intel::board.claims = {s.m.idx(4, 5)};
    CHECK_EQ(send(s, END), R(comm::StatusMsg{10, 9, 3}));
    auto s2 = update(END);
    intel::board.claims = {s2.m.idx(4, 5)};
    CHECK_EQ(send(s2, END), R(comm::StatusMsg{10, 9, 3}));
}

PT_TEST(intel__test_endgame_with_unknown_head_falls_through_to_the_claim)
{
    auto s = update(END);
    intel::board.claims = {s.m.idx(4, 5)};
    s.body.predicted = std::nullopt;
    intel::board.send(s.ct, s.m, s.body, END, policy::NORMAL);
    CHECK_EQ(sent_words(s.ct), R(comm::PearlClaimMsg{{{4, 5}}}));
}

PT_TEST(intel__test_the_queens_word_ignores_a_claim)
{
    auto s = update(100, policy::QUEEN);
    intel::board.claims = {s.m.idx(4, 5)};                            // can't happen; her branch never reads it
    CHECK_EQ(send(s, 100, policy::QUEEN), R(comm::QueenPosMsg{10, 9, 100 % 4}));
}

// issue #43: the claimed tiles go out in route order, the queen claim keeps the first 3
PT_TEST(intel__test_several_claims_alone_send_one_pearl_claim)
{
    auto s = update(100);
    intel::board.claims = {s.m.idx(4, 5), s.m.idx(6, 7), s.m.idx(1, 2), s.m.idx(3, 3)};
    CHECK_EQ(send(s, 100), R(comm::PearlClaimMsg{{{4, 5}, {6, 7}, {1, 2}, {3, 3}}}));
}

PT_TEST(intel__test_a_known_queen_and_several_claims_send_queen_claim_with_the_first_three)
{
    auto s = update(101, sonar({comm::encode_queen(20, 21, 99)}));
    intel::board.claims = {s.m.idx(4, 5), s.m.idx(6, 7), s.m.idx(1, 2), s.m.idx(3, 3)};
    CHECK_EQ(send(s, 101), R(comm::QueenClaimMsg{20, 21, 99 % 4, {{4, 5}, {6, 7}, {1, 2}}}));
}

PT_TEST(intel__test_no_claims_send_no_claim_word)
{
    auto s = update(100);
    CHECK(intel::board.claims.empty());
    CHECK_EQ(send(s, 100), std::nullopt);                          // no queen, no claims: nothing
}

// --- portal probes (spec docs/specs/2026-10-03-portal-probe.md 3-4) ---

PT_TEST(intel__test_probe_words_are_collected)
{
    hp::PORTAL_PROBE = true;
    update(100, sonar({comm::encode_probe(3, 4, 5, 1, 0)}));
    CHECK_EQ(intel::board.probes, (std::vector<std::tuple<int, int, int, int, int>>{{3, 4, 5, 1, 0}}));
    update(101);
    CHECK(intel::board.probes.empty());                            // emptied every turn
}

PT_TEST(intel__test_probe_word_is_not_a_claim)
{
    hp::PORTAL_PROBE = true;
    update(100, sonar({comm::encode_probe(3, 4, 5, 1, 0)}));
    claimed_is({});
    CHECK_EQ(intel::board.queen, std::nullopt);
    CHECK(intel::board.merge_msgs.empty());
}

PT_TEST(intel__test_queen_and_switch_off_ignore_probes)
{
    update(100, policy::QUEEN, sonar({comm::encode_probe(3, 4, 5, 1, 0)}));
    CHECK(intel::board.probes.empty());
    hp::PORTAL_PROBE = false;
    update(100, sonar({comm::encode_probe(3, 4, 5, 1, 0)}));
    CHECK(intel::board.probes.empty());
    claimed_is({});
}

// --- TASK words (spec 2026-10-06-child-task §1, C++ only): intel skips them ---

PT_TEST(intel__test_task_words_are_ignored_by_normal_dragons_and_the_queen)
{
    // a TASK word whose x, y would be a claim / queen position if read as one: nothing is stored, nothing throws
    for (const policy::Policy* pol : {&policy::NORMAL, &policy::QUEEN}) {
        pt::reset();
        update(100, *pol, sonar({comm::encode_task(0b111, true, 4, 5), comm::encode_task(0b001, false, 0, 0)}));
        CHECK_EQ(intel::board.queen, std::nullopt);
        CHECK(intel::board.merge_msgs.empty());
        CHECK(intel::board.probes.empty());
        CHECK(!intel::board.distress_order.has_value());
        claimed_is({});
    }
    // the words after a TASK word are still read
    update(100, sonar({comm::encode_task(0b111, true, 4, 5), comm::encode_queen(20, 21, 99)}));
    CHECK_EQ(intel::board.queen, Q(20, 21, 99));
}
