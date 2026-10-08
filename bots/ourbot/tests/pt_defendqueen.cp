// Port of v22 tests/test_defendqueen.py (11 tests; 11 ported, 0 not ported: see NOT_PORTED).
// The Python autouse fixture also sets normal_turn._first = False (issue #9, removed): nothing to port.
#include "check.hh"
#include "defendqueen.hpp"
#include "enemy_length.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "normal_turn.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "selfbody.hpp"
#include <map>
#include <string>
#include <vector>

using namespace pt;

namespace {

constexpr int NOW = 50;
const std::vector<XY> US4 = {{11, 9}, {11, 10}, {11, 11}, {11, 12}};   // head (11, 9) facing north, length 4
const XY QUEEN = {12, 7};                                              // the queen's stored head

struct Rig {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
};

using Enemies = std::vector<std::pair<std::vector<XY>, int>>;   // xys head first, id
using Lengths = std::map<int, std::pair<bool, int>>;            // id -> (sure, n)

// A normal dragon (id 5, team A); queen: the stored queen position (nullopt: unknown).
Rig setup(const Enemies& enemies = {}, const Lengths& lengths = {}, const std::set<XYD>& kelp = {},
          std::optional<XY> queen = QUEEN, int queen_round = NOW, const std::vector<XY>& body_xys = US4,
          int w = 20, int h = 20)
{
    FakeCt ct(w, h, body_xys[0], 3, 5, Team::A, D::NORTH, -1);
    ct.set_body(body_xys);
    for (const auto& [xys, did] : enemies) ct.place(xys, did, Team::B);
    for (const auto& k : kelp) ct.kelp.insert(k);
    mapping::Map m(w, h);
    selfbody::SelfBody body;
    m.update(ct, NOW);
    body.update(ct, m);
    enemy_length::enemies.update(ct, m);
    for (const auto& [did, sn] : lengths) enemy_length::enemies.table.set(did, {NOW, sn.first, sn.second});
    if (queen) intel::board.queen = std::make_tuple(queen->first, queen->second, queen_round);
    return Rig{std::move(ct), std::move(m), std::move(body)};
}

const Enemies NEXT_TO_US = {{{{12, 9}, {13, 9}}, 9}};   // an enemy head next to us, 2 steps from the queen

}  // namespace

PT_TEST(defendqueen__test_trades_into_a_threat_that_sees_and_can_reach_the_queen)
{
    auto [ct, m, body] = setup(NEXT_TO_US, {{9, {true, 8}}});   // 2 free steps: reaches her
    CHECK(defendqueen::defend(ct, m, body, NOW) == true);
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
}

PT_TEST(defendqueen__test_no_trade_when_the_enemy_cannot_reach_her)
{
    auto [ct, m, body] = setup(NEXT_TO_US, {{9, {true, 2}}});   // 1 free step, can't pay for a 2nd
    CHECK(defendqueen::defend(ct, m, body, NOW) == false);
    CHECK(ct.sent.empty());
}

PT_TEST(defendqueen__test_unsure_length_counts_as_a_threat)
{
    auto [ct, m, body] = setup(NEXT_TO_US, {{9, {false, 2}}});   // "at least 2": 2 + QUEEN_UNSURE_EXTRA (2) for the queen
    CHECK(defendqueen::defend(ct, m, body, NOW) == true);
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
}

PT_TEST(defendqueen__test_no_trade_when_the_enemy_cannot_see_her)
{
    auto [ct, m, body] = setup(NEXT_TO_US, {{9, {true, 20}}}, {}, XY{12, 2});   // 7 rows off
    CHECK(defendqueen::defend(ct, m, body, NOW) == false);
}

PT_TEST(defendqueen__test_no_trade_when_kelp_keeps_it_from_her)
{
    std::set<XYD> walls = {{12, 7, S}, {12, 7, E}, {12, 7, W}, {12, 7, N}};
    auto [ct, m, body] = setup(NEXT_TO_US, {{9, {true, 20}}}, walls);
    CHECK(defendqueen::defend(ct, m, body, NOW) == false);
}

PT_TEST(defendqueen__test_no_trade_when_our_sprint_cannot_reach_the_threat)
{
    // a threat right next to the queen, 6 steps from us: past SPRINT_ATTACK_MAX_STEPS
    auto [ct, m, body] = setup({{{{14, 6}, {14, 7}}, 9}}, {{9, {true, 8}}}, {}, XY{14, 4});
    CHECK_EQ(defendqueen::threats(m, m.idx(14, 4), NOW), (std::vector<int>{m.idx(14, 6)}));
    CHECK(defendqueen::defend(ct, m, body, NOW) == false);
}

PT_TEST(defendqueen__test_no_queen_position_no_defense)
{
    auto [ct, m, body] = setup(NEXT_TO_US, {{9, {true, 8}}}, {}, std::nullopt);
    CHECK(defendqueen::defend(ct, m, body, NOW) == false);
}

PT_TEST(defendqueen__test_a_queen_position_too_old_is_forgotten)
{
    {
        auto [ct, m, body] = setup(NEXT_TO_US, {{9, {true, 8}}}, {}, QUEEN, NOW - 3);
        CHECK(defendqueen::defend(ct, m, body, NOW) == false);
    }
    {
        auto [ct, m, body] = setup(NEXT_TO_US, {{9, {true, 8}}}, {}, QUEEN, NOW - 2);
        CHECK(defendqueen::defend(ct, m, body, NOW) == true);
    }
}

PT_TEST(defendqueen__test_closest_threat_to_the_queen_first)
{
    // two threats we can reach: (12, 9) 2 from the queen, (11, 7) next to her
    Enemies enemies = {{{{12, 9}, {13, 9}}, 9}, {{{11, 7}, {10, 7}}, 11}};
    auto [ct, m, body] = setup(enemies, {{9, {true, 8}}, {11, {true, 8}}});
    CHECK_EQ(defendqueen::threats(m, m.idx(QUEEN.first, QUEEN.second), NOW),
             (std::vector<int>{m.idx(11, 7), m.idx(12, 9)}));
    CHECK(defendqueen::defend(ct, m, body, NOW) == true);
    CHECK_EQ(ct.sent, (Strs{"MOVE NN"}));
}

PT_TEST(defendqueen__test_debug_logs_the_trade)
{
    config::DEBUG = true;
    auto [ct, m, body] = setup(NEXT_TO_US, {{9, {true, 8}}}, {}, QUEEN, NOW - 1);
    CHECK(defendqueen::defend(ct, m, body, NOW) == true);
    CHECK(!ct.logs.empty());
    if (ct.logs.empty()) return;
    CHECK_EQ(ct.logs.back(), "DEFENDQ " + std::to_string(NOW) + " " + std::to_string(m.idx(12, 9)) + " 12,7 1 1");
}

PT_TEST(defendqueen__test_normal_turn_defends_the_queen)
{
    // unsure length 2: not definitely longer than us, so the attack step leaves it to defendqueen
    auto [ct, m, body] = setup(NEXT_TO_US, {{9, {false, 2}}});
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "defendqueen");
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
}
