// Port of v22 tests/test_defense.py (11 tests; 11 ported, 0 not ported: see NOT_PORTED).
#include "check.hh"
#include "defense.hpp"
#include "enemy_length.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"
#include "selfbody.hpp"
#include <map>
#include <set>
#include <string>
#include <vector>

using namespace pt;

namespace {

constexpr int NOW = 50;
const std::vector<XY> QUEEN3 = {{10, 10}, {10, 11}, {10, 12}};   // head (10, 10) facing north

struct Rig {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
};

using Enemies = std::vector<std::pair<std::vector<XY>, int>>;
using Lengths = std::map<int, std::pair<bool, int>>;

// The queen (id 0, team A); enemies: head-first xys + id; lengths: id -> (sure, n) overrides.
Rig setup(const std::vector<XY>& body_xys, const Enemies& enemies = {}, const std::set<XYD>& kelp = {},
          const Lengths& lengths = {}, int w = 20, int h = 20)
{
    FakeCt ct(w, h, body_xys[0], 3, 0, Team::A, D::NORTH, -1);
    ct.set_body(body_xys);
    for (const auto& [xys, did] : enemies) ct.place(xys, did, Team::B);
    for (const auto& k : kelp) ct.kelp.insert(k);
    mapping::Map m(w, h);
    selfbody::SelfBody body;
    m.update(ct, NOW);
    body.update(ct, m);
    enemy_length::enemies.update(ct, m);
    for (const auto& [did, sn] : lengths) enemy_length::enemies.table.set(did, {NOW, sn.first, sn.second});
    return Rig{std::move(ct), std::move(m), std::move(body)};
}

// Every edge not seen yet becomes a seen open edge (kelp stays): a board known beyond the 7x7 view.
void see_rest(mapping::Map& m)
{
    for (int idx = 0; idx < m.n; ++idx)
        for (int d = 0; d < 4; ++d)
            if (m.edge[static_cast<std::size_t>(idx * 4 + d)] == 0) m.set_edge(idx, d, 1, -1);
}

}  // namespace

PT_TEST(defense__test_no_enemy_no_defense)
{
    auto [ct, m, body] = setup(QUEEN3);
    CHECK(defense::defend(ct, m, body, NOW) == false);
    CHECK(ct.sent.empty());
}

PT_TEST(defense__test_enemy_that_cannot_reach_is_no_trigger)
{
    auto [ct, m, body] = setup(QUEEN3, {{{{13, 7}, {14, 7}}, 9}}, {}, {{9, {true, 2}}});
    CHECK(defense::defend(ct, m, body, NOW) == false);
}

PT_TEST(defense__test_hides_on_a_safe_tile_far_from_the_threat)
{
    // a length-2 enemy head at (12, 10) reaches only (11, 10); N and W are safe, W is 5 steps away for it
    // (round the queen's body), N only 3. Both have room on a known board.
    auto [ct, m, body] = setup(QUEEN3, {{{{12, 10}, {13, 10}}, 9}}, {}, {{9, {true, 2}}});
    see_rest(m);
    CHECK(defense::defend(ct, m, body, NOW) == true);
    CHECK_EQ(ct.sent, (Strs{"MOVE W"}));
}

PT_TEST(defense__test_room_beats_fog_that_is_only_maybe_room)
{
    // as above with only the 7x7 view seen: from W the room search stops at fog before 75 tiles (MAYBE),
    // from N it finds her trail (ROOM)
    auto [ct, m, body] = setup(QUEEN3, {{{{12, 10}, {13, 10}}, 9}}, {}, {{9, {true, 2}}});
    auto ends = defense::end_tiles(m, body.tiles, m.idx(10, 10), NOW, 3);
    CHECK_EQ(std::get<0>(safety::trap_class(m, std::get<2>(ends.get(m.idx(9, 10))), NOW, defense::POL)),
             safety::UNKNOWN_NO_PATH);
    CHECK(defense::defend(ct, m, body, NOW) == true);
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(defense__test_room_beats_distance_among_safe_tiles)
{
    // W is a one-tile pocket (kelp all round): unreachable for the enemy but a dead end. N has room.
    std::set<XYD> pocket = {{9, 10, N}, {9, 10, W}, {9, 10, S}};
    auto [ct, m, body] = setup(QUEEN3, {{{{12, 10}, {13, 10}}, 9}}, pocket, {{9, {true, 2}}});
    CHECK(defense::defend(ct, m, body, NOW) == true);
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(defense__test_no_safe_tile_takes_the_furthest)
{
    // an unmeasured enemy (full reach) two tiles off: every end is flagged; W is furthest round our body
    auto [ct, m, body] = setup(QUEEN3, {{{{12, 9}, {13, 9}}, 9}});
    see_rest(m);   // every end has room
    enemy_length::enemies.table.clear();   // no record: the queen assumes full reach
    CHECK(defense::defend(ct, m, body, NOW) == true);
    CHECK_EQ(ct.sent, (Strs{"MOVE W"}));
}

PT_TEST(defense__test_longer_queen_considers_sprint_ends)
{
    std::vector<XY> long5 = {{10, 10}, {10, 11}, {10, 12}, {10, 13}, {10, 14}};   // 2 free steps
    auto [ct, m, body] = setup(long5);
    auto ends = defense::end_tiles(m, body.tiles, m.idx(10, 10), NOW, 5);
    CHECK(ends.contains(m.idx(10, 8)));
    CHECK_EQ(std::get<0>(ends.get(m.idx(10, 8))), (std::vector<int>{N, N}));
    CHECK(ends.contains(m.idx(11, 9)));   // 2 steps, round a corner
}

PT_TEST(defense__test_no_legal_step_returns_false)
{
    std::set<XYD> box = {{10, 10, N}, {10, 10, E}, {10, 10, W}};
    auto [ct, m, body] = setup(QUEEN3, {{{{12, 10}, {13, 10}}, 9}}, box, {{9, {true, 2}}});
    CHECK(defense::defend(ct, m, body, NOW) == false);
}

PT_TEST(defense__test_debug_line)
{
    config::DEBUG = true;
    auto [ct, m, body] = setup(QUEEN3, {{{{12, 10}, {13, 10}}, 9}}, {}, {{9, {true, 2}}});
    see_rest(m);
    defense::defend(ct, m, body, NOW);
    CHECK(!ct.logs.empty());
    if (ct.logs.empty()) return;
    CHECK_EQ(ct.logs.back(), "DEFENSE " + std::to_string(NOW) + " " + std::to_string(m.idx(9, 10)) +
                                 " safe=1 trap=ROOM reached=75 dist=5 steps=1 checked=1");
}

// --- sonar reports (spec docs/specs/2026-10-02-sonar.md §6) ---

PT_TEST(defense__test_a_reported_enemy_alone_does_not_trigger_defense)
{
    auto [ct, m, body] = setup(QUEEN3);
    intel::board.reported = {m.idx(10, 6)};   // could see every tile she can end on
    CHECK(defense::defend(ct, m, body, NOW) == false);
    CHECK(ct.sent.empty());
}

PT_TEST(defense__test_defense_avoids_a_tile_a_reported_enemy_could_see)
{
    // as test_hides_on_a_safe_tile_far_from_the_threat (W chosen over N), but a reported enemy head at
    // (6, 10) could see W (9, 10) and not N (10, 9): N now
    auto [ct, m, body] = setup(QUEEN3, {{{{12, 10}, {13, 10}}, 9}}, {}, {{9, {true, 2}}});
    intel::board.reported = {m.idx(6, 10)};
    CHECK(defense::defend(ct, m, body, NOW) == true);
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}
