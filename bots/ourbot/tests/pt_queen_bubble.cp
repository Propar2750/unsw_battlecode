// Port of v22 tests/test_queen_bubble.py (17 tests; 17 ported, 0 not ported).
#include "check.hh"
#include "checks.hpp"
#include "defense.hpp"
#include "explorer.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include "pearls.hpp"
#include "policy.hpp"
#include "pseudoqueen.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "routes.hpp"
#include "safety.hpp"
#include <optional>
#include <set>
#include <tuple>
#include <vector>

using namespace pt;

namespace {
const int NOW = 5;

mapping::Map open_board(int w = 20, int h = 20)
{
    mapping::Map m = see_all(blank(w, h, NOW));
    m.my_team = 0;
    return m;
}

// Our body, n long, straight south of head (facing north): tail first.
std::vector<int> column(const mapping::Map& m, int n, XY head = {5, 7})
{
    const auto [x, y] = head;
    std::vector<XY> xys;
    for (int i = 0; i < n; ++i) xys.push_back({x, (y + n - 1 - i) % m.h});
    return tiles(m, xys);
}

std::vector<int> rep(int d, int n) { return std::vector<int>(static_cast<std::size_t>(n), d); }

// This turn's plan along dirs with the dragon's own enemy and friendly levels and no room check, no_room(pol): the
// levels the sprint tests ran with before #41.
movement::TurnPlan turn(const mapping::Map& m, const std::vector<int>& body, const std::vector<int>& dirs,
                        const policy::Policy& pol)
{
    return movement::plan_turn(m, body, body.back(), dirs, NOW, {}, checks::no_room(pol), pol);
}

// A linked portal on the east edges of a and b: east from a lands east of b ((15, 15)), 20 walking steps away.
int portal_pair(mapping::Map& m, XY a = {5, 5}, XY b = {14, 15}, int pid = 7)
{
    m.set_edge(m.idx(a.first, a.second), E, 3, pid);
    m.set_edge(m.idx(b.first, b.second), E, 3, pid);
    return m.idx(b.first + 1, b.second);
}

// Spec 2026-10-09-queen-seen-portals: the queen crosses a linked portal whose exit she sees this round. b's end of a
// portal_pair (b and the tile east of it: the exits of the two portal slots on a's side) last seen a round ago, so
// from a's side the pair is a wall to her again.
void unsee_far_end(mapping::Map& m, XY b = {14, 15})
{
    m.last_seen.at(static_cast<std::size_t>(m.idx(b.first, b.second))) = NOW - 1;
    m.last_seen.at(static_cast<std::size_t>(m.idx(b.first + 1, b.second))) = NOW - 1;
}

// Open 20x20, our body north-going at (5, 7)..(5, 5), a pearl only reachable by the portal east of (5, 5).
struct PearlBoard {
    mapping::Map m;
    std::vector<int> body;
    int exit_;
};
PearlBoard pearl_board()
{
    PearlBoard b{open_board(), {}, 0};
    b.exit_ = portal_pair(b.m);
    unsee_far_end(b.m);   // the pearl's side not in view this round: the queen can't cross
    b.body = tiles(b.m, std::vector<XY>{{5, 7}, {5, 6}, {5, 5}});
    stamp_self(b.m, b.body);
    put_pearl(b.m, 15, 15);
    return b;
}
}  // namespace

// --- §1 the bubble ------------------------------------------------------------

PT_TEST(queen_bubble__test_policy_sprint_radius)
{
    CHECK_EQ(policy::NORMAL.sprint_radius, 3);   // VISION_RADIUS: the 7x7 view
    CHECK(policy::QUEEN.sprint_radius == hp::QUEEN_SPRINT_RADIUS && hp::QUEEN_SPRINT_RADIUS == 1);
}

PT_TEST(queen_bubble__test_queen_straight_sprint_is_cut_to_one_step)
{
    const mapping::Map m = open_board();
    const std::vector<int> body = column(m, 9);   // 3 free steps
    CHECK_EQ(turn(m, body, rep(N, 3), policy::NORMAL).steps, rep(N, 3));
    CHECK_EQ(turn(m, body, rep(N, 3), policy::QUEEN).steps, std::vector<int>{N});
}

PT_TEST(queen_bubble__test_queen_l_shaped_sprint_keeps_two_steps_inside_the_3x3)
{
    const mapping::Map m = open_board();
    const std::vector<int> body = column(m, 9);
    // (5, 7) -> N (5, 6) -> E (6, 6), a corner of the 3x3 -> E (7, 6) is 2 away: cut
    CHECK_EQ(turn(m, body, {N, E, E}, policy::NORMAL).steps, (std::vector<int>{N, E, E}));
    CHECK_EQ(turn(m, body, {N, E, E}, policy::QUEEN).steps, (std::vector<int>{N, E}));
}

PT_TEST(queen_bubble__test_queen_bubble_wraps_round_the_board)
{
    const mapping::Map m = open_board();
    const std::vector<int> body = column(m, 9, {0, 7});   // head on the west edge
    // W wraps to (19, 7), 1 away; N to (19, 6), still a corner; W to (18, 6) is 2 away
    CHECK_EQ(turn(m, body, {W, N, W}, policy::QUEEN).steps, (std::vector<int>{W, N}));
}

PT_TEST(queen_bubble__test_queen_sprint_sends_one_step_on_a_straight_path)
{
    const mapping::Map m = open_board();
    const std::vector<int> body = column(m, 9);
    FakeCt ct(20, 20, {5, 7});
    CHECK_EQ(movement::sprint(ct, turn(m, body, rep(N, 3), policy::QUEEN), NOW), std::vector<int>{N});
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

// C++ only (spec 2026-10-09-pseudo-queen §4b): a pseudo queen (pseudoqueen::active, policy::QUEEN) sprints in a
// normal dragon's bubble; the same plan with active false is cut at the queen's 3x3.
PT_TEST(queen_bubble__pseudo_queen_sprints_past_the_queen_bubble)
{
    const mapping::Map m = open_board();
    const std::vector<int> body = column(m, 9);   // 3 free steps
    CHECK_EQ(turn(m, body, rep(N, 3), policy::QUEEN).steps, std::vector<int>{N});
    CHECK_EQ(turn(m, body, {N, E, E}, policy::QUEEN).steps, (std::vector<int>{N, E}));
    pseudoqueen::active = true;
    CHECK_EQ(turn(m, body, rep(N, 3), policy::QUEEN).steps, rep(N, 3));
    CHECK_EQ(turn(m, body, {N, E, E}, policy::QUEEN).steps, (std::vector<int>{N, E, E}));
    pseudoqueen::active = false;
    CHECK_EQ(turn(m, body, rep(N, 3), policy::QUEEN).steps, std::vector<int>{N});
}

// Only the bubble changes: a pseudo queen still stops before a portal whose exit is not in view.
PT_TEST(queen_bubble__pseudo_queen_still_stops_before_a_portal)
{
    mapping::Map m = open_board();
    portal_pair(m, {5, 7});                        // the first step is the crossing
    unsee_far_end(m);
    const std::vector<int> body = column(m, 9);    // head (5, 7)
    pseudoqueen::active = true;
    CHECK_EQ(turn(m, body, {E, N}, policy::QUEEN).steps, std::vector<int>{});
    pseudoqueen::active = false;
}

// --- §2 no portals for the queen ---------------------------------------------

PT_TEST(queen_bubble__test_policy_cross_portals)
{
    CHECK(policy::NORMAL.cross_portals == true);
    CHECK(policy::QUEEN.cross_portals == false);
}

PT_TEST(queen_bubble__test_queen_why_not_refuses_linked_and_unknown_portals)
{
    mapping::Map m = open_board();
    const int head = m.idx(5, 5);
    const int exit_ = portal_pair(m);
    unsee_far_end(m);
    CHECK_EQ(m.nbr.at(static_cast<std::size_t>(head * 4 + E)), exit_);
    CHECK_EQ(movement::why_not(m, head, E, NOW, policy::NORMAL), "");
    CHECK_EQ(movement::why_not(m, head, E, NOW, policy::QUEEN), "portal");
    CHECK_EQ(movement::why_not(m, head, N, NOW, policy::QUEEN), "");   // standing next to it is fine
    m.set_edge(head, W, 3, 8);                                         // exit unknown
    CHECK_EQ(movement::why_not(m, head, W, NOW, policy::NORMAL), "");
    CHECK_EQ(movement::why_not(m, head, W, NOW, policy::QUEEN), "portal");
    CHECK_EQ(movement::first_safe(m, head, E, NOW, policy::QUEEN), S);   // E and W refused; right of E is S
}

PT_TEST(queen_bubble__test_queen_sprint_stops_before_a_portal)
{
    mapping::Map m = open_board();
    portal_pair(m, {5, 6});                        // east of (5, 6), the 1st step's tile
    const std::vector<int> body = column(m, 9);    // head (5, 7)
    CHECK_EQ(turn(m, body, {N, E}, policy::NORMAL).steps, (std::vector<int>{N, E}));
    unsee_far_end(m);                              // the exit not in view this round: a wall to the queen
    // #41: the portal-side rule is the enemy level E4 (spec 2026-10-06-sprint-checks-41 §3). The queen without it is
    // E3 (every head, sonar reports), no friendly or room check: she still can't cross, so the sprint is cut to the
    // first step. E3 and E4 differ on the end tile itself
    const checks::Spec no_side{checks::Enemy::E3, checks::Friendly::F0, checks::Room::R0, false};
    CHECK_EQ(movement::plan_turn(m, body, body.back(), {N, E}, NOW, {}, no_side, policy::QUEEN).steps,
             std::vector<int>{N});
    CHECK(!safety::enemy_check(m, m.idx(5, 6), NOW, body, checks::Enemy::E3));
    CHECK(safety::enemy_check(m, m.idx(5, 6), NOW, body, checks::Enemy::E4));
    // (5, 6) has the portal edge: the queen won't end there either (queen-survival spec §1)
    CHECK_EQ(turn(m, body, {N, E}, policy::QUEEN).steps, std::vector<int>{});
    m = open_board();
    portal_pair(m, {5, 7});                        // the first step is the crossing
    CHECK_EQ(turn(m, body, {E, N}, policy::NORMAL).steps, (std::vector<int>{E, N}));
    unsee_far_end(m);
    CHECK_EQ(turn(m, body, {E, N}, policy::QUEEN).steps, std::vector<int>{});
}

// C++ only (spec 2026-10-09-queen-seen-portals): a Stripes-style gate, both ends side by side. East from (5, 7) lands
// on (6, 6), inside her 3x3 bubble and in view: why_not lets the queen through and plan_turn walks it; with the
// exit last seen a round ago it is "portal" again, and a dragon seen on the exit is "dragon" as on any tile.
PT_TEST(queen_bubble__test_queen_crosses_a_portal_whose_exit_is_seen_now)
{
    mapping::Map m = open_board();
    const std::vector<int> body = column(m, 9);    // head (5, 7), facing north
    const int head = body.back();
    stamp_self(m, body);
    const int exit_ = portal_pair(m, {5, 7}, {5, 6});
    CHECK_EQ(exit_, m.idx(6, 6));
    CHECK_EQ(movement::why_not(m, head, E, NOW, policy::QUEEN), "");
    CHECK_EQ(movement::why_not(m, head, E, NOW, policy::NORMAL), "");
    CHECK_EQ(movement::first_safe(m, head, E, NOW, policy::QUEEN), E);
    // stage A alone (no checks): the crossing, then N to (6, 5) leaves the bubble (2 rows from (5, 7))
    CHECK_EQ(movement::plan_turn(m, body, head, {E, N}, NOW, {}, checks::none(), policy::QUEEN).steps,
             std::vector<int>{E});
    CHECK_EQ(movement::plan_turn(m, body, head, {N, E}, NOW, {}, checks::none(), policy::QUEEN).steps,
             (std::vector<int>{N, E}));   // a later step: east from (5, 6) lands on (6, 7), also in view
    // her own levels (E4: no portal side counts while every exit of the tile is in view) take it too
    CHECK_EQ(turn(m, body, {E, N}, policy::QUEEN).steps, std::vector<int>{E});
    CHECK(!safety::portal_side(m, exit_, NOW));
    m.last_seen.at(static_cast<std::size_t>(exit_)) = NOW - 1;
    CHECK_EQ(movement::why_not(m, head, E, NOW, policy::QUEEN), "portal");
    CHECK_EQ(movement::why_not(m, head, E, NOW, policy::NORMAL), "");
    CHECK(movement::plan_turn(m, body, head, {E, N}, NOW, {}, checks::none(), policy::QUEEN).steps.empty());
    m.last_seen.at(static_cast<std::size_t>(exit_)) = NOW;
    m.occ.at(static_cast<std::size_t>(exit_)) = static_cast<int>(mapping::pack_occ(1, 0, 0, 9));
    CHECK_EQ(movement::why_not(m, head, E, NOW, policy::QUEEN), "dragon");
    CHECK(movement::plan_turn(m, body, head, {E, N}, NOW, {}, checks::none(), policy::QUEEN).steps.empty());
}

PT_TEST(queen_bubble__test_bfs_without_portals_does_not_cross_and_is_cached_apart)
{
    mapping::Map m = open_board();
    const int head = m.idx(5, 5);
    const int exit_ = portal_pair(m);
    unsee_far_end(m);
    CHECK_EQ(pathfinding::bfs(m, head, NOW)->dist_to(exit_), 1);
    CHECK_EQ(pathfinding::bfs(m, head, NOW, {}, -1, 0, nullptr, false, {}, nullptr, false)->dist_to(exit_), 20);
    CHECK_EQ(pathfinding::bfs(m, head, NOW)->dist_to(exit_), 1);   // the normal search is still its own
    const auto p = pathfinding::bfs(m, head, NOW, {}, -1, 0, nullptr, false, {}, nullptr, false)->path(exit_);
    CHECK(p.has_value() && !p->empty() && (*p)[0] != E);
    // the avoid_first (fresh) search too
    const std::set<int> avoid{m.idx(5, 4)};
    const auto s = pathfinding::bfs(m, head, NOW, {}, -1, 0, nullptr, false, {}, &avoid, false);
    CHECK_EQ(s->dist_to(exit_), 20);
}

// C++ only (spec 2026-10-09-queen-seen-portals): without portals, Search follows a linked portal whose exit is seen
// this round, from the start (_expand_start, the avoid_first search) and from later tiles (run), known_only too.
PT_TEST(queen_bubble__test_search_without_portals_crosses_a_portal_whose_exit_is_seen_now)
{
    mapping::Map m = open_board();
    const int head = m.idx(5, 5);
    const int exit_ = portal_pair(m);   // every tile seen this round: both exits in view
    pathfinding::clear_cache();
    CHECK_EQ(pathfinding::bfs(m, head, NOW, {}, -1, 0, nullptr, false, {}, nullptr, false)->dist_to(exit_), 1);
    const auto p = pathfinding::bfs(m, head, NOW, {}, -1, 0, nullptr, false, {}, nullptr, false)->path(exit_);
    CHECK(p == std::optional<std::vector<int>>(std::vector<int>{E}));
    const std::set<int> avoid{m.idx(5, 4)};
    CHECK_EQ(pathfinding::bfs(m, head, NOW, {}, -1, 0, nullptr, false, {}, &avoid, false)->dist_to(exit_), 1);
    pathfinding::Search s1(m, m.idx(5, 6), NOW, 0, nullptr, false, nullptr, false);   // the portal one step in
    CHECK_EQ(s1.dist_to(exit_), 2);
    const pathfinding::VirtualBody vb({head});
    pathfinding::Search s2(m, head, NOW, 0, &vb, true, nullptr, false);
    CHECK_EQ(s2.dist_to(exit_), 1);
    s2.run();
    CHECK(!s2.unseen_skipped);
    // exit seen last round: a wall again, the long way round (20 steps; the reverse slot's exit (14, 15) unseen too)
    mapping::Map m2 = open_board();
    portal_pair(m2);
    unsee_far_end(m2);
    pathfinding::clear_cache();
    CHECK_EQ(pathfinding::bfs(m2, head, NOW, {}, -1, 0, nullptr, false, {}, nullptr, false)->dist_to(exit_), 20);
    CHECK_EQ(pathfinding::bfs(m2, head, NOW, {}, -1, 0, nullptr, false, {}, &avoid, false)->dist_to(exit_), 20);
    // only (15, 15) unseen: the slot east of (5, 5) is a wall, but west from (6, 5) lands on (14, 15), in view
    mapping::Map m3 = open_board();
    portal_pair(m3);
    m3.last_seen.at(static_cast<std::size_t>(exit_)) = NOW - 1;
    pathfinding::clear_cache();
    const auto s3 = pathfinding::bfs(m3, head, NOW, {}, -1, 0, nullptr, false, {}, nullptr, false);
    CHECK_EQ(s3->dist_to(m3.idx(14, 15)), 4);   // N, E, S to (6, 5), then W through the portal
    CHECK_EQ(s3->dist_to(exit_), 7);            // E from (14, 15) is the portal (exit (6, 5)): N, E, S round it
    // a dragon seen on the exit blocks it as on any tile
    mapping::Map m4 = open_board();
    portal_pair(m4);
    m4.occ.at(static_cast<std::size_t>(exit_)) = static_cast<int>(mapping::pack_occ(1, 1, 0, 9));
    pathfinding::clear_cache();
    CHECK(!pathfinding::Search(m4, head, NOW, 0, nullptr, false, nullptr, false).run({}, 1).reached(exit_));
    pathfinding::clear_cache();
}

PT_TEST(queen_bubble__test_known_only_search_without_portals_skips_an_unlinked_portal_quietly)
{
    mapping::Map m = open_board();
    const int head = m.idx(5, 5);
    m.set_edge(head, E, 3, 8);   // exit unknown
    const pathfinding::VirtualBody vb({head});
    pathfinding::Search s1(m, head, NOW, 0, &vb, true);
    s1.run();
    CHECK(s1.unseen_skipped);    // it leads somewhere unseen
    pathfinding::Search s2(m, head, NOW, 0, &vb, true, nullptr, false);
    s2.run();
    CHECK(!s2.unseen_skipped);   // the queen never crosses it: kelp to her
}

PT_TEST(queen_bubble__test_queen_pearl_search_ignores_a_pearl_behind_a_portal)
{
    const PearlBoard b = pearl_board();
    const int head = b.body.back();
    CHECK_EQ(pearls::find_nearest_pearl(b.m, head, NOW, b.body, policy::NORMAL),
             (std::make_tuple(b.exit_, 1, std::vector<int>{E})));
    CHECK_EQ(pearls::find_nearest_pearl(b.m, head, NOW, b.body, policy::QUEEN), std::nullopt);
    CHECK_EQ(pearls::find_remembered_pearl(b.m, head, NOW, b.body, policy::QUEEN), std::nullopt);
}

PT_TEST(queen_bubble__test_queen_route_ignores_a_pearl_behind_a_portal)
{
    const PearlBoard b = pearl_board();
    const int head = b.body.back();
    const auto r = routes::plan(b.m, head, NOW, b.body, false, false, policy::NORMAL);
    CHECK(r.has_value() && r->path == std::vector<int>{E});
    CHECK(!routes::plan(b.m, head, NOW, b.body, false, false, policy::QUEEN).has_value());
}

PT_TEST(queen_bubble__test_queen_explorer_does_not_plan_through_a_linked_portal)
{
    PearlBoard b = pearl_board();
    const int head = b.body.back();
    b.m.last_seen.at(static_cast<std::size_t>(b.exit_)) = -1;   // never seen: the explorer's target
    CHECK_EQ(explorer::explore_dir(b.m, b.body, head, NOW, N, policy::NORMAL), std::vector<int>{E});
    const auto p = explorer::explore_dir(b.m, b.body, head, NOW, N, policy::QUEEN);
    CHECK(p.has_value() && p->size() == 20u && (*p)[0] != E);   // the long way round, never the crossing
}

PT_TEST(queen_bubble__test_queen_room_search_does_not_count_tiles_behind_a_portal)
{
    mapping::Map m = blank(30, 30, NOW);
    std::vector<XY> corridor, room;
    for (int x = 0; x < 8; ++x) corridor.push_back({x, 1});
    for (int x = 10; x < 30; ++x)
        for (int y = 2; y < 30; ++y) room.push_back({x, y});
    carve(m, corridor);   // a dead-end corridor ...
    carve(m, room);       // ... and a big room, apart
    const std::vector<int> body = tiles(m, std::vector<XY>{{0, 1}, {1, 1}, {2, 1}});
    const checks::Room R1 = checks::Room::R1, R2 = checks::Room::R2;   // NORMAL's and the queen's levels
    CHECK_EQ(safety::safe_check(m, body, {}, NOW, true, R1, policy::NORMAL), safety::DEAD_END);
    safety::clear_cache();
    m.set_edge(m.idx(7, 1), E, 3, 9);   // the corridor's end: a portal ...
    // exit unseen
    CHECK_EQ(safety::safe_check(m, body, {}, NOW, true, R1, policy::NORMAL), safety::UNCERTAIN_DEAD_END);
    CHECK_EQ(safety::safe_check(m, body, {}, NOW, true, R2, policy::QUEEN), safety::DEAD_END);   // kelp to her
    safety::clear_cache();
    m.set_edge(m.idx(20, 20), E, 3, 9);   // ... into the big room
    m.last_seen.at(static_cast<std::size_t>(m.idx(21, 20))) = NOW - 1;   // its exit not in view this round
    CHECK_EQ(safety::safe_check(m, body, {}, NOW, true, R1, policy::NORMAL), safety::ROOM);
    CHECK_EQ(safety::safe_check(m, body, {}, NOW, true, R2, policy::QUEEN), safety::DEAD_END);
    // the cache keeps the two apart: the NORMAL answer is still ROOM after the queen's
    CHECK_EQ(safety::safe_check(m, body, {}, NOW, true, R1, policy::NORMAL), safety::ROOM);
}

PT_TEST(queen_bubble__test_queen_room_cache_is_per_cross_portals)
{
    const mapping::Map m = open_board();
    const std::vector<int> body = tiles(m, std::vector<XY>{{5, 7}, {5, 6}, {5, 5}});
    safety::safe_check(m, body, {}, NOW, true, checks::Room::R2, policy::QUEEN);
    std::size_t keys = 0;
    bool all_false = true;
    for (const auto& kv : safety::_safety_cache) {
        ++keys;
        all_false = all_false && kv.first.cross_portals == false;
    }
    CHECK(all_false);
    // #41: NORMAL's portal rule with the queen's room goal: level R2 (was NORMAL._replace room_tiles = QUEEN's)
    safety::safe_check(m, body, {}, NOW, true, checks::Room::R2, policy::NORMAL);
    CHECK_EQ(safety::_safety_cache.size(), keys + 1);   // same body and room, other portal rule
}

PT_TEST(queen_bubble__test_defense_end_tiles_skip_portals)
{
    mapping::Map m = open_board();
    const int exit_ = portal_pair(m);
    unsee_far_end(m);   // spec 2026-10-09-queen-seen-portals: exits not in view this round
    const std::vector<int> body = tiles(m, std::vector<XY>{{5, 7}, {5, 6}, {5, 5}});
    const int head = body.back();
    auto ends = defense::end_tiles(m, body, head, NOW, 3);
    CHECK(!ends.contains(exit_));
    std::set<int> keys;
    for (const auto& kv : ends) keys.insert(kv.first);
    CHECK_EQ(keys, (std::set<int>{m.idx(5, 4), m.idx(4, 5)}));   // N and W; E is the portal, S our neck
    const std::vector<int> long_body = column(m, 9, {5, 6});      // 3 free steps, head (5, 6)
    ends = defense::end_tiles(m, long_body, long_body.back(), NOW, 9);
    CHECK(!ends.contains(exit_) && ends.contains(m.idx(5, 5)));    // walks onto (5, 5), never across its east edge
}

// C++ only (spec 2026-10-09-queen-seen-portals): end_tiles follows a portal whose exit is seen this round, and ends
// past it (the exit tile and its neighbours) are ends like any other; an exit seen last round is still skipped.
PT_TEST(queen_bubble__test_defense_end_tiles_cross_a_portal_whose_exit_is_seen_now)
{
    mapping::Map m = open_board();
    const int exit_ = portal_pair(m);   // east of (5, 5) lands on (15, 15), in view
    const std::vector<int> body = tiles(m, std::vector<XY>{{5, 7}, {5, 6}, {5, 5}});
    const int head = body.back();
    auto ends = defense::end_tiles(m, body, head, NOW, 3);
    std::set<int> keys;
    for (const auto& kv : ends) keys.insert(kv.first);
    CHECK_EQ(keys, (std::set<int>{m.idx(5, 4), exit_, m.idx(4, 5)}));   // N, E through the portal, W; S our neck
    CHECK(ends.contains(exit_) && std::get<0>(ends.get(exit_)) == std::vector<int>{E});
    const std::vector<int> long_body = column(m, 9, {5, 6});   // 3 free steps, head (5, 6)
    ends = defense::end_tiles(m, long_body, long_body.back(), NOW, 9);
    CHECK(ends.contains(exit_) && std::get<0>(ends.get(exit_)) == (std::vector<int>{N, E}));
    const int past = m.idx(16, 15);   // a step beyond the exit
    CHECK(ends.contains(past) && std::get<0>(ends.get(past)) == (std::vector<int>{N, E, E}));
    m.last_seen.at(static_cast<std::size_t>(exit_)) = NOW - 1;
    ends = defense::end_tiles(m, body, head, NOW, 3);
    CHECK(!ends.contains(exit_));
}
