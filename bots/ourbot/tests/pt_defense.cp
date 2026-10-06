// Port of v22 tests/test_defense.py (11 tests; 11 ported, 0 not ported: see NOT_PORTED).
#include "check.hh"
#include "defense.hpp"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"
#include "selfbody.hpp"
#include <map>
#include <set>
#include <string>
#include <tuple>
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

// choose with each end's trap class seeded into safety's turn cache (as pt_queen_survival.cp's fake_choose).
// cands: (tile, dist, steps, class, reached) in path order; tile t's after-body is [t].
std::tuple<int, int, int, int> seeded_choose(const mapping::Map& m,
                                             const std::vector<std::tuple<int, int, int, int, int>>& cands,
                                             const std::set<int>& flagged = {})
{
    safety::clear_cache();
    auto& cache = safety::_turn_cache(m, NOW);
    defense::Ends ends;
    defense::Dist dist;
    for (const auto& [t, d, steps, code, reached] : cands) {
        safety::SafetyKey key;
        key.body = {t};
        key.room_tiles = checks::room_tiles(checks::Room::R3);   // #41: the level defense reads trap classes at
        key.cross_portals = defense::POL.cross_portals;
        cache.set(key, safety::SafetyVal(std::make_tuple(code, reached)));
        ends.set(t, defense::End{std::vector<int>(static_cast<std::size_t>(steps), N), {}, {t}});
        dist.set(t, d);
    }
    return defense::choose(m, ends, flagged, dist, NOW);
}
using C = std::tuple<int, int, int, int>;
using Cands = std::vector<std::tuple<int, int, int, int, int>>;
const int ROOM = safety::ROOM, MAYBE = safety::UNCERTAIN_DEAD_END, TRAPPED = safety::DEAD_END;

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

PT_TEST(defense__test_hides_on_a_safe_tile)
{
    // a length-2 enemy head at (12, 10) reaches only (11, 10); N and W are safe and both have room on a known
    // board. defense-r05 (spec 2026-10-06-defense-r05 §3): distance is measured for flagged ends only, so N and W
    // tie on it (was W, 5 walking steps for the enemy against N's 3) and BFS order takes N.
    auto [ct, m, body] = setup(QUEEN3, {{{{12, 10}, {13, 10}}, 9}}, {}, {{9, {true, 2}}});
    see_rest(m);
    CHECK(defense::defend(ct, m, body, NOW) == true);
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(defense__test_room_beats_fog_that_is_only_maybe_room)
{
    // as above with only the 7x7 view seen: from W the room search stops at fog before 75 tiles (MAYBE),
    // from N it finds her trail (ROOM)
    // room-40 (spec docs/specs/2026-10-05-room-40.md): the queen needs 40 tiles now, which W reaches in the
    // open 7x7 view, so kelp seals W's side to rows 8..12, x <= 11 (W reaches 29 tiles, then fog); N's trail
    // is inside it
    std::set<XYD> walls;
    for (int x = 7; x <= 13; ++x) {
        walls.insert({x, 8, N});
        walls.insert({x, 13, N});
    }
    for (int y : {8, 9, 11, 12}) walls.insert({11, y, E});   // (11, 10) stays open: the enemy's one step
    auto [ct, m, body] = setup(QUEEN3, {{{{12, 10}, {13, 10}}, 9}}, walls, {{9, {true, 2}}});
    auto ends = defense::end_tiles(m, body.tiles, m.idx(10, 10), NOW, 3);
    CHECK_EQ(std::get<0>(safety::trap_class(m, std::get<2>(ends.get(m.idx(9, 10))), NOW, checks::Room::R3,
                                            defense::POL)),
             safety::UNCERTAIN_DEAD_END);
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

PT_TEST(defense__test_end_tiles_depth_is_free_steps_only)
{
    // defense-r05 §1: length 17 has 5 free steps; the old DEFENSE_MAX_STEPS = 4 cap is gone
    std::vector<XY> long17;
    for (int y = 10; y < 19; ++y) long17.push_back({10, y});
    for (int y = 18; y >= 11; --y) long17.push_back({11, y});
    auto [ct, m, body] = setup(long17);
    CHECK_EQ(static_cast<int>(body.tiles.size()), 17);
    auto ends = defense::end_tiles(m, body.tiles, m.idx(10, 10), NOW, 17);
    // ends are seen this round: (13, 8) is 5 steps inside the 7x7 view
    CHECK(ends.contains(m.idx(13, 8)));
    if (ends.contains(m.idx(13, 8))) CHECK_EQ(std::get<0>(ends.get(m.idx(13, 8))).size(), 5u);
    for (const auto& kv : ends) CHECK(std::get<0>(kv.second).size() <= 5u);
    auto ends16 = defense::end_tiles(m, body.tiles, m.idx(10, 10), NOW, 16);   // 4 free steps
    CHECK(!ends16.contains(m.idx(13, 8)) && ends16.contains(m.idx(13, 9)));
}

// --- defense-r05 §3: an end is flagged only by a head whose 7x7 box holds it ---

PT_TEST(defense__test_flag_ends_only_ends_in_a_heads_7x7_box)
{
    // an enemy head (12, 10) with no length record (full reach): (15, 10) is in its box, 3 steps; (16, 10) is
    // outside it (dx 4) although 4 steps would reach it
    auto [ct, m, body] = setup(QUEEN3, {{{{12, 10}, {12, 11}}, 9}});
    see_rest(m);
    enemy_length::enemies.table.clear();
    const int in_box = m.idx(15, 10), out_box = m.idx(16, 10), h = m.idx(12, 10);
    CHECK(safety::_can_reach(m, h, out_box, 4 * hp::SPRINT_ATTACK_MAX_STEPS, {out_box}, NOW));
    defense::Ends ends;
    ends.set(out_box, defense::End{{E}, {}, {out_box}});
    ends.set(in_box, defense::End{{E}, {}, {in_box}});
    const defense::Flags f = defense::flag_ends(m, ends, NOW);
    CHECK_EQ(f.reached_by_head, (std::set<int>{in_box}));
    CHECK_EQ(f.flagged, (std::set<int>{in_box}));
    CHECK_EQ(f.dist.get(in_box), 3);
    CHECK_EQ(f.dist.get(out_box), defense::NO_REACH());
}

PT_TEST(defense__test_flag_ends_dist_is_the_nearest_head_through_her_after_body)
{
    // two heads see (10, 9) (N): (12, 9) in 2 steps, (10, 6) in 3; the after-body [(10, 10), (10, 9)] is
    // in the way of neither. W (9, 10): (12, 9) needs 4 round her (in its box: dx 3); (10, 6) can't see it (dy 4).
    auto [ct, m, body] = setup(QUEEN3, {{{{12, 9}, {13, 9}}, 9}, {{{10, 7}, {11, 7}}, 11}});
    see_rest(m);
    enemy_length::enemies.table.clear();
    const auto ends = defense::end_tiles(m, body.tiles, m.idx(10, 10), NOW, 3);
    const defense::Flags f = defense::flag_ends(m, ends, NOW);
    CHECK_EQ(f.dist.get(m.idx(10, 9)), 2);
    CHECK_EQ(f.dist.get(m.idx(9, 10)), 4);
    CHECK_EQ(f.dist.get(m.idx(11, 10)), 2);
    CHECK_EQ(f.flagged, f.reached_by_head);
    CHECK_EQ(f.flagged.size(), 3u);
}

PT_TEST(defense__test_flag_ends_reports_and_portal_sides_flag_with_no_reach)
{
    // no head in view: a portal-side end and an end a reported enemy could see and reach are flagged, dist
    // NO_REACH, and nothing is reached by a head (defend does not trigger on them alone)
    auto [ct, m, body] = setup(QUEEN3);
    see_rest(m);
    m.set_edge(m.idx(9, 10), W, 3, 4);
    intel::board.reported = {m.idx(14, 10)};   // sees and reaches E (11, 10) only
    const auto ends = defense::end_tiles(m, body.tiles, m.idx(10, 10), NOW, 3);
    const defense::Flags f = defense::flag_ends(m, ends, NOW);
    CHECK(f.reached_by_head.empty());
    CHECK_EQ(f.flagged, (std::set<int>{m.idx(9, 10), m.idx(11, 10)}));
    for (const auto& kv : ends) CHECK_EQ(f.dist.get(kv.first), defense::NO_REACH());
    CHECK(defense::defend(ct, m, body, NOW) == false);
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
    // defense-r05: N (see test_hides_on_a_safe_tile); an unflagged end's dist is NO_REACH (6). Her trail gives
    // N room before 40 tiles.
    CHECK_EQ(ct.logs.back(), "DEFENSE " + std::to_string(NOW) + " " + std::to_string(m.idx(10, 9)) +
                                 " safe=1 trap=ROOM reached=32 dist=6 steps=1 checked=1");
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
    // as test_hides_on_a_safe_tile (N chosen over W), but a reported enemy head at (10, 6) could see N (10, 9)
    // and reach it, and could see neither W (9, 10) nor E: W now
    // defense-r05: was a report at (6, 10) moving her off W onto N; with N first in BFS order the report must
    // flag N for the test to tell
    auto [ct, m, body] = setup(QUEEN3, {{{{12, 10}, {13, 10}}, 9}}, {}, {{9, {true, 2}}});
    intel::board.reported = {m.idx(10, 6)};
    CHECK(defense::defend(ct, m, body, NOW) == true);
    CHECK_EQ(ct.sent, (Strs{"MOVE W"}));
}

// --- #34: choose ranks a sure dead end below any flag and checks past the cap while the best end is one
// (spec docs/specs/2026-10-04-queen-death-34.md §1b, §1c) ---

PT_TEST(defense__test_choose_takes_a_clear_fog_end_over_a_flagged_room_one)
{
    hp::DEFENSE_ROOM_CHECKS = 8;
    const mapping::Map m(16, 16);
    // before #34 the key led with the code, so the flagged ROOM end (1) won
    CHECK(seeded_choose(m, {{1, 9, 1, ROOM, 75}, {2, 1, 1, MAYBE, 3}}, {1}) == (C{2, MAYBE, 3, 2}));
}

PT_TEST(defense__test_choose_still_takes_a_flagged_room_end_over_a_clear_dead_end)
{
    hp::DEFENSE_ROOM_CHECKS = 8;
    const mapping::Map m(16, 16);
    CHECK(seeded_choose(m, {{1, 9, 1, TRAPPED, 30}, {2, 1, 1, ROOM, 75}}, {2}) == (C{2, ROOM, 75, 2}));
}

PT_TEST(defense__test_choose_checks_past_the_cap_while_every_end_so_far_is_a_dead_end)
{
    hp::DEFENSE_ROOM_CHECKS = 8;
    const mapping::Map m(16, 16);
    Cands cands;
    for (int t = 1; t < 11; ++t) cands.emplace_back(t, 20 - t, 1, TRAPPED, t);   // clear: checked first
    cands.emplace_back(11, 5, 1, ROOM, 75);   // flagged: 11th in check order
    cands.emplace_back(12, 1, 1, TRAPPED, 99);   // flagged, nearer the threats: after 11, never checked
    const C r = seeded_choose(m, cands, {11, 12});
    CHECK(r == (C{11, ROOM, 75, 11}));   // before #34: the cap stopped at 8, end 8 (most reached), TRAPPED
}

PT_TEST(defense__test_choose_stops_at_the_cap_when_a_room_or_fog_end_is_in_the_first_eight)
{
    hp::DEFENSE_ROOM_CHECKS = 8;
    const mapping::Map m(16, 16);
    Cands cands;
    for (int t = 1; t < 11; ++t) cands.emplace_back(t, 20 - t, 1, t == 3 ? MAYBE : TRAPPED, 1);
    cands.emplace_back(11, 0, 1, ROOM, 75);   // nearest to the threats: never checked, as before #34
    CHECK(seeded_choose(m, cands) == (C{3, MAYBE, 1, 8}));
}

PT_TEST(defense__test_choose_checks_every_end_when_all_are_dead_ends)
{
    hp::DEFENSE_ROOM_CHECKS = 8;
    const mapping::Map m(16, 16);
    Cands cands;
    for (int t = 1; t < 13; ++t) cands.emplace_back(t, 20 - t, 1, TRAPPED, t == 11 ? 40 : t);
    const C r = seeded_choose(m, cands, {12});
    CHECK(r == (C{11, TRAPPED, 40, 12}));   // the biggest pocket, found past the cap
}

// --- #34: a sonar report flags an end only if its enemy could reach it past her body after that end's path
// (spec docs/specs/2026-10-04-queen-death-34.md §2) ---

PT_TEST(defense__test_defense_ignores_a_report_walled_off_by_kelp)
{
    // as test_defense_avoids_a_tile_a_reported_enemy_could_see, but kelp north of y = 8, x = 7..13 walls the
    // reported head (10, 6) off from N (10, 9) (more than 5 steps round): N is not flagged, so N as with no report
    // defense-r05: was the mirror case (report (6, 10), kelp west of x = 7, W kept); see the test above
    std::set<XYD> kelp;
    for (int x = 7; x < 14; ++x) kelp.insert({x, 8, N});
    auto [ct, m, body] = setup(QUEEN3, {{{{12, 10}, {13, 10}}, 9}}, kelp, {{9, {true, 2}}});
    see_rest(m);
    intel::board.reported = {m.idx(10, 6)};
    const int n_end = m.idx(10, 9);
    CHECK(!safety::reported_danger(m, n_end, {m.idx(10, 11), m.idx(10, 10), n_end}, NOW));
    CHECK(defense::defend(ct, m, body, NOW) == true);
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}
