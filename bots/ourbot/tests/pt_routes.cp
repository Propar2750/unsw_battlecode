// Port of v22 tests/test_routes.py (19 tests; 18 ported, 1 not ported: see NOT_PORTED).
// routes__41_*: not in v22, issue #41 (spec 2026-10-06-sprint-checks-41 §6.1, §12).
#include "check.hh"
#include "checks.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include "pearls.hpp"
#include "policy.hpp"
#include "portalprobe.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "routes.hpp"
#include "safety.hpp"
#include <algorithm>
#include <set>
#include <string>
#include <vector>

using namespace pt;

namespace {
using XYs = std::vector<std::pair<int, int>>;

const XYs NORTH3{{5, 7}, {5, 6}, {5, 5}};   // length 3, head (5,5) facing N (tail first)

mapping::Map make() { return see_all(blank(12, 12)); }

std::vector<int> body_at(mapping::Map& m, const XYs& xys_tail_first)
{
    std::vector<int> b = tiles(m, xys_tail_first);
    stamp_self(m, b);
    return b;
}

// Open rows 5-11 plus a 1-wide dead end north of (5,5): (5,4), (5,3), (5,2).
struct Pocket {
    mapping::Map m;
    std::vector<int> body;
};
// fog: (x, y, d) edges of open tiles left unseen, e.g. {{5, 2, N}} fogs the dead end's far side.
Pocket pocket(const XYs& pearl_xys = {{5, 4}, {5, 3}, {5, 2}}, const XYs& body_xys = {{5, 6}, {5, 5}},
              const std::vector<std::tuple<int, int, int>>& fog = {})
{
    mapping::Map m = blank(12, 12);
    XYs open;
    for (int x = 0; x < 12; ++x)
        for (int y = 5; y < 12; ++y) open.push_back({x, y});
    open.push_back({5, 4});
    open.push_back({5, 3});
    open.push_back({5, 2});
    carve(m, open, fog);
    std::vector<int> b = body_at(m, body_xys);
    for (const auto& [x, y] : pearl_xys) put_pearl(m, x, y);
    return Pocket{std::move(m), std::move(b)};
}

bool approx(double a, double b) { return std::abs(a - b) <= 1e-6 * std::max(std::abs(a), std::abs(b)) + 1e-12; }

void clear_caches()
{
    pathfinding::clear_cache();
    safety::clear_cache();
}
}  // namespace

// --- candidates and ranking ---

PT_TEST(routes__test_candidates_in_bfs_order_up_to_the_cap)
{
    mapping::Map m = make();
    auto body = body_at(m, NORTH3);
    for (auto [x, y] : XYs{{5, 3}, {7, 5}, {8, 5}}) put_pearl(m, x, y);
    CHECK_EQ(std::get<1>(routes::candidates(m, m.idx(5, 5), 1, body, policy::NORMAL)),
             tiles(m, XYs{{5, 3}, {7, 5}, {8, 5}}));
    hp::ROUTE_CANDIDATES = 2;
    pathfinding::clear_cache();
    CHECK_EQ(std::get<1>(routes::candidates(m, m.idx(5, 5), 1, body, policy::NORMAL)), tiles(m, XYs{{5, 3}, {7, 5}}));
    // the default cap is 7: with 9 pearls in reach, the first 7 in BFS order
    for (auto [x, y] : XYs{{3, 5}, {2, 5}, {5, 2}, {6, 3}, {4, 3}, {8, 6}}) put_pearl(m, x, y);
    hp::ROUTE_CANDIDATES = 99;
    pathfinding::clear_cache();
    const std::vector<int> all = std::get<1>(routes::candidates(m, m.idx(5, 5), 1, body, policy::NORMAL));
    CHECK_EQ(all.size(), 9u);
    hp::ROUTE_CANDIDATES = 7;
    CHECK_EQ(hp_defaults.ROUTE_CANDIDATES, 7);
    pathfinding::clear_cache();
    CHECK_EQ(std::get<1>(routes::candidates(m, m.idx(5, 5), 1, body, policy::NORMAL)),
             std::vector<int>(all.begin(), all.begin() + std::min<std::ptrdiff_t>(7, static_cast<std::ptrdiff_t>(all.size()))));
}

PT_TEST(routes__test_ranked_scores_pearls_per_estimated_step)
{
    mapping::Map m = make();
    auto body = body_at(m, NORTH3);
    for (auto [x, y] : XYs{{5, 3}, {7, 5}, {8, 5}}) put_pearl(m, x, y);
    auto [s, cands] = routes::candidates(m, m.idx(5, 5), 1, body, policy::NORMAL);
    auto ranked = routes::ranked(m, *s, cands);
    CHECK(!ranked.empty());
    if (ranked.empty()) return;
    const auto& [est, k, rank, seq] = ranked[0];
    (void)rank;
    CHECK_EQ(seq, tiles(m, XYs{{7, 5}, {8, 5}}));
    CHECK_EQ(k, 2);
    CHECK(approx(est, 2.0 / 3));
    CHECK_EQ(ranked.size(), 3u + 6u + 6u);   // every ordering of 1, 2 and 3 of the 3
}

// --- the body walk ---

PT_TEST(routes__test_walk_tail_stays_on_each_eat)
{
    mapping::Map m = make();
    auto body = body_at(m, NORTH3);
    put_pearl(m, 7, 5);
    put_pearl(m, 8, 5);
    auto [s, cands] = routes::candidates(m, m.idx(5, 5), 1, body, policy::NORMAL);
    (void)cands;
    routes::Legs legs;
    auto w = routes::walk(m, *s, tiles(m, XYs{{7, 5}, {8, 5}}), body, 1, legs);
    CHECK(w.has_value());
    if (!w) return;
    CHECK_EQ(std::get<0>(*w), 2);
    CHECK_EQ(std::get<1>(*w), 3);
    CHECK_EQ(std::get<2>(*w), tiles(m, XYs{{5, 6}, {5, 5}, {6, 5}, {7, 5}, {8, 5}}));
}

PT_TEST(routes__test_walk_counts_a_pearl_passed_over)
{
    mapping::Map m = make();
    auto body = body_at(m, NORTH3);
    put_pearl(m, 6, 5);
    put_pearl(m, 7, 5);
    auto [s, cands] = routes::candidates(m, m.idx(5, 5), 1, body, policy::NORMAL);
    (void)cands;
    routes::Legs legs;
    auto w = routes::walk(m, *s, {m.idx(7, 5)}, body, 1, legs);
    CHECK(w.has_value());
    if (!w) return;
    CHECK_EQ(std::get<0>(*w), 2);
    CHECK_EQ(std::get<1>(*w), 2);
    XYs want = NORTH3;
    want.push_back({6, 5});
    want.push_back({7, 5});
    CHECK_EQ(std::get<2>(*w), tiles(m, want));
}

PT_TEST(routes__test_walk_eats_a_spawn_only_if_due_by_then)
{
    for (auto [due, eaten] : std::vector<std::pair<int, int>>{{5, 2}, {6, 1}}) {
        pt::reset();
        mapping::Map m = make();   // every tile last seen in round 1
        auto body = body_at(m, NORTH3);
        put_spawn(m, 6, 5, due);   // passed over on step 1, in round 5
        put_pearl(m, 7, 5);
        auto [s, cands] = routes::candidates(m, m.idx(5, 5), 5, body, policy::NORMAL);
        (void)cands;
        routes::Legs legs;
        auto w = routes::walk(m, *s, {m.idx(7, 5)}, body, 5, legs);
        CHECK(w.has_value());
        if (!w) continue;
        CHECK_EQ(std::get<0>(*w), eaten);
    }
}

PT_TEST(routes__test_walk_rejects_hitting_our_grown_body)
{
    mapping::Map m = make();
    auto body = body_at(m, {{5, 6}, {5, 5}});   // length 2: the tail is right behind the head
    for (auto [x, y] : XYs{{6, 5}, {6, 6}, {5, 6}}) put_pearl(m, x, y);
    auto [s, cands] = routes::candidates(m, m.idx(5, 5), 1, body, policy::NORMAL);
    (void)cands;
    // E, S, W round onto the old tail: two pearls on the way grow us, so the tail hasn't left
    CHECK_EQ(s->path_tiles(m.idx(5, 6)), std::make_optional(tiles(m, XYs{{6, 5}, {6, 6}, {5, 6}})));
    routes::Legs legs;
    CHECK(!routes::walk(m, *s, {m.idx(5, 6)}, body, 1, legs).has_value());
}

PT_TEST(routes__test_walk_goes_round_our_body_when_the_direct_leg_hits_it)
{
    mapping::Map m = make();
    auto body = body_at(m, NORTH3);
    put_pearl(m, 6, 6);
    put_pearl(m, 4, 6);
    auto [s, cands] = routes::candidates(m, m.idx(5, 5), 1, body, policy::NORMAL);
    (void)cands;
    routes::Legs legs;
    auto w = routes::walk(m, *s, tiles(m, XYs{{6, 6}, {4, 6}}), body, 1, legs);
    CHECK(w.has_value());
    if (!w) return;
    // the straight leg (6,6)->(5,6)->(4,6) crosses our old neck; round the south side is 4 steps
    CHECK_EQ(std::get<0>(*w), 2);
    CHECK_EQ(std::get<1>(*w), 6);
    const auto& final = std::get<2>(*w);
    CHECK(!final.empty() && final.back() == m.idx(4, 6));
    CHECK_EQ(final.size(), 5u);
}

// --- plan: kinds and scores ---

PT_TEST(routes__test_plan_bad_head_or_no_body_or_no_pearls)
{
    auto [m, body] = pocket();
    CHECK(!routes::plan(m, -1, 1, body, false, true, policy::NORMAL).has_value());
    CHECK(!routes::plan(m, m.idx(5, 5), 1, {}, false, true, policy::NORMAL).has_value());
    auto [m2, body2] = pocket({});
    CHECK(!routes::plan(m2, m2.idx(5, 5), 1, body2, false, true, policy::NORMAL).has_value());
}

PT_TEST(routes__test_plan_takes_a_pocket_worth_three_pearls)
{
    auto [m, body] = pocket();
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->kind, routes::POCKET);
    CHECK_EQ(r->pearls, 3);
    CHECK_EQ(r->steps, 3);
    CHECK_EQ(r->first_dir, N);
    CHECK(approx(r->score, 1.0 / 4));   // (3 - 2) / (3 + 1)
    CHECK_EQ(r->final, tiles(m, XYs{{5, 6}, {5, 5}, {5, 4}, {5, 3}, {5, 2}}));
}

PT_TEST(routes__test_plan_skips_a_pocket_of_two_unless_already_in_one)
{
    auto [m, body] = pocket({{5, 4}, {5, 3}});
    CHECK(!routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL).has_value());
    auto r = routes::plan(m, m.idx(5, 5), 1, body, true, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->kind, routes::POCKET);
    CHECK_EQ(r->pearls, 2);
}

PT_TEST(routes__test_plan_in_a_pocket_takes_the_last_pearl)
{
    auto [m, body] = pocket({{5, 2}}, {{5, 6}, {5, 5}, {5, 4}, {5, 3}});
    auto r = routes::plan(m, m.idx(5, 3), 1, body, true, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->kind, routes::POCKET);
    CHECK_EQ(r->pearls, 1);
    CHECK_EQ(r->steps, 1);
    CHECK(approx(r->score, -0.5));   // still beats splitting now
}

PT_TEST(routes__test_plan_no_pocket_at_the_unit_limit)
{
    auto [m, body] = pocket();
    CHECK(!routes::plan(m, m.idx(5, 5), 1, body, false, false, policy::NORMAL).has_value());
    CHECK_EQ(routes::escape_fails, 0);
}

PT_TEST(routes__test_plan_counts_a_pocket_lost_only_to_the_escape_check)
{
    auto [m, body] = pocket();
    for (int d : {E, S, W}) m.set_edge(m.idx(5, 6), d, 2, -1);   // kelp round our old tail (5,6): the child has no first step
    CHECK(!routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL).has_value());
    CHECK_EQ(routes::escape_fails, 1);
}

PT_TEST(routes__test_plan_room_route_beats_a_poorer_pocket)
{
    // spec 2026-10-08-ally-closer-pearl §3: pearls this turn rank first. Length 2 sprints 1 step: the pocket eats
    // (5,4) this turn, the room pair (7,5), (8,5) eats none, so the pocket wins despite its poorer score.
    auto [m, body] = pocket();
    put_pearl(m, 7, 5);
    put_pearl(m, 8, 5);
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->kind, routes::POCKET);
    CHECK_EQ(r->now_pearls, 1);
    CHECK_EQ(r->first_dir, N);
    // with a pearl on (6,5) the room route eats one this turn too: room 3/3 per step beats the pocket's
    // (3-2)/(3+1); the pocket's orderings don't use up the checks
    pt::fresh_board();
    put_pearl(m, 6, 5);
    r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->kind, routes::ROOM);
    CHECK_EQ(r->now_pearls, 1);
    CHECK_EQ(r->pearls, 3);
    CHECK_EQ(r->first_dir, E);
    CHECK(routes::checks <= hp::ROUTE_CHECKS);
}

PT_TEST(routes__test_plan_pocket_orderings_do_not_crowd_out_a_farther_room_route)
{
    // final review #1: the room pair one tile further out ranks below many orderings of the pocket's pearls
    // spec 2026-10-08-ally-closer-pearl §3: pearls this turn rank first, so the room route eats one this turn too: a
    // claimed pearl on (6,5) (not a candidate) is passed over on its first step
    auto [m, body] = pocket();
    put_pearl(m, 8, 5);
    put_pearl(m, 9, 5);
    pearls::claimed.set(put_pearl(m, 6, 5), 99);
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->kind, routes::ROOM);
    CHECK_EQ(r->now_pearls, 1);
    CHECK_EQ(r->pearls, 3);
    CHECK_EQ(r->first_dir, E);   // 3 in 4 steps: 0.75 beats the pocket's 0.25
}

// monkeypatches routes._leg to spy on calls: not ported (NOT_PORTED): test_walk_does_not_search_round_our_body_when_the_pearl_is_out_of_reach

PT_TEST(routes__test_leg_search_stops_after_its_tile_cap)
{
    // CPU fix B: (7,5) -> (9,5) is 2 steps; its BFS reaches 7 tiles before (9,5)
    for (auto [cap, reachable] : std::vector<std::pair<int, bool>>{{5, false}, {40, true}}) {
        pt::reset();
        clear_caches();
        hp::ROUTE_LEG_MAX_TILES = cap;
        mapping::Map m = make();
        routes::Legs legs;
        CHECK_EQ(routes::_leg(m, m.idx(7, 5), m.idx(9, 5), 1, legs).has_value(), reachable);
    }
}

PT_TEST(routes__test_route_carries_the_whole_path_and_its_pearls)
{
    mapping::Map m = make();
    auto body = body_at(m, NORTH3);
    put_pearl(m, 7, 5);
    put_pearl(m, 9, 5);
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->targets, (std::vector<int>{m.idx(7, 5), m.idx(9, 5)}));
    CHECK_EQ(r->path.size(), static_cast<std::size_t>(r->steps));
    if (!r->path.empty()) CHECK_EQ(r->path[0], r->first_dir);
    int t = m.idx(5, 5);
    for (int d : r->path) t = m.nbr[static_cast<std::size_t>(t * 4 + d)];
    CHECK_EQ(t, m.idx(9, 5));   // the walk ends on the last pearl
}

// --- portal probe avoid (spec 2026-10-03-portal-probe §5.2) ---

PT_TEST(routes__test_plan_in_pocket_ignores_avoid_but_friendly_plan_skips_it)
{
    mapping::Map m = see_all(blank(12, 12));
    m.my_team = 0;
    auto b = body_at(m, {{5, 7}, {5, 6}, {5, 5}});
    const int h = m.idx(5, 5);
    m.set_edge(h, N, 3, 9);
    m.set_edge(m.idx(9, 9), S, 3, 9);
    const int ex = m.nbr[static_cast<std::size_t>(h * 4 + N)];
    const auto [ex_x, ex_y] = m.xy(ex);
    put_pearl(m, ex_x, ex_y);
    portalprobe::probe.avoid_dirs = {N};
    auto r = routes::plan(m, h, 1, b, true, true, policy::NORMAL);   // in a pocket: ignores avoid
    CHECK(r.has_value() && r->first_dir == N);
    clear_caches();
    r = routes::plan(m, h, 1, b, false, true, policy::NORMAL);   // friendly: skips the portal first step
    CHECK(!r.has_value() || r->first_dir != N);
    portalprobe::probe.avoid_dirs = {};
}

// --- FOG routes (spec 2026-10-04-routes-absorb-nearest §2) ---

PT_TEST(routes__test_plan_takes_a_fogged_one_pearl_end_state_as_a_fog_route)
{
    // the dead end's far side is unseen: after (5,4) the room search finds no room, only fog
    auto [m, body] = pocket({{5, 4}}, {{5, 6}, {5, 5}}, {{5, 2, N}});
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->kind, routes::FOG);
    CHECK_EQ(r->pearls, 1);
    CHECK_EQ(r->steps, 1);
    CHECK_EQ(r->first_dir, N);
    CHECK(approx(r->score, 1.0));   // k / steps, as a ROOM route
    // without the fog the same end state has no way back: no route at all
    pt::reset();
    auto [m2, body2] = pocket({{5, 4}});
    CHECK(!routes::plan(m2, m2.idx(5, 5), 1, body2, false, true, policy::NORMAL).has_value());
}

PT_TEST(routes__test_plan_room_route_beats_a_better_scoring_fog_route)
{
    // fog (5,4): 1 pearl in 1 step; room (7,5): 1 in 2. A FOG best doesn't stop the search early.
    // spec 2026-10-08-ally-closer-pearl §3: pearls this turn rank first. Length 2 sprints 1 step: the FOG route eats
    // (5,4) this turn, the ROOM route none, so the FOG route wins.
    auto [m, body] = pocket({{5, 4}, {7, 5}}, {{5, 6}, {5, 5}}, {{5, 2, N}});
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->kind, routes::FOG);
    CHECK_EQ(r->now_pearls, 1);
    CHECK_EQ(r->first_dir, N);
    // room (8,5) passes over a claimed pearl on (6,5) (not a candidate) on its first step: 1 this turn each, and
    // ROOM (2 in 3) beats the better-scoring FOG (1 in 1)
    pt::reset();
    auto [m2, body2] = pocket({{5, 4}, {8, 5}}, {{5, 6}, {5, 5}}, {{5, 2, N}});
    pearls::claimed.set(put_pearl(m2, 6, 5), 99);
    r = routes::plan(m2, m2.idx(5, 5), 1, body2, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->kind, routes::ROOM);
    CHECK_EQ(r->now_pearls, 1);
    CHECK_EQ(r->first_dir, E);
    CHECK_EQ(r->targets, (std::vector<int>{m2.idx(8, 5)}));
    CHECK(approx(r->score, 2.0 / 3));
}

PT_TEST(routes__test_plan_rejects_a_fog_route_whose_one_step_sprint_has_no_way_back)
{
    // open: (3,3) (4,3) / (3,4) (4,4) / (3,5) (4,5) / (4,6) (5,6), (4,6)'s south side unseen. Length 4 sprints
    // 1 step. The route N, N, E to (4,3) ends fogged: its room search goes round by (4,4), (4,5) once our
    // body has left them and reaches (4,6). After the 1 step to (3,4) the search reaches (4,5) too early.
    mapping::Map m = blank(12, 12);
    carve(m, XYs{{3, 3}, {4, 3}, {3, 4}, {4, 4}, {3, 5}, {4, 5}, {4, 6}, {5, 6}}, {{4, 6, S}});
    auto body = body_at(m, {{5, 6}, {4, 6}, {4, 5}, {3, 5}});
    const int c = put_pearl(m, 4, 3);
    const int head = m.idx(3, 5);
    auto [s, cands] = routes::candidates(m, head, 1, body, policy::NORMAL);
    CHECK_EQ(cands, (std::vector<int>{c}));
    routes::Legs legs;
    auto w = routes::walk(m, *s, {c}, body, 1, legs);
    CHECK(w.has_value());
    if (!w) return;
    CHECK_EQ(std::get<3>(*w), tiles(m, XYs{{3, 4}, {3, 3}, {4, 3}}));
    CHECK_EQ(safety::safe_check(m, std::get<2>(*w), {}, 1, false, checks::Room::R1, policy::NORMAL),
             safety::UNCERTAIN_DEAD_END);
    const std::vector<int> dirs{N, N, E};
    // without the room check the sprint takes its 1 step; with it, (3,4) has no way back
    CHECK_EQ(movement::plan_turn(m, body, head, dirs, 1, {c}, checks::no_room(policy::NORMAL), policy::NORMAL).steps,
             (std::vector<int>{N}));
    CHECK(movement::plan_turn(m, body, head, dirs, 1, {c}, checks::fog_ok(policy::NORMAL), policy::NORMAL)
              .steps.empty());
    clear_caches();
    CHECK(!routes::plan(m, head, 1, body, false, true, policy::NORMAL).has_value());
}

PT_TEST(routes__test_plan_gives_the_queen_no_fog_route)
{
    // her policy turns fog into DEAD_END below QUEEN_FOG_TILES tiles reached (2 here)
    // #41 P2: her route end needs ROOM (R3), so a fogged end is dropped at any tile count (routes__41_queen_*)
    auto [m, body] = pocket({{5, 4}}, {{5, 6}, {5, 5}}, {{5, 2, N}});
    CHECK(!routes::plan(m, m.idx(5, 5), 1, body, false, false, policy::QUEEN).has_value());
    // with a room route beside it she takes that one
    clear_caches();
    put_pearl(m, 7, 5);
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, false, policy::QUEEN);
    CHECK(r.has_value() && r->kind == routes::ROOM);
}

// --- allow_pocket: a pseudo queen's pocket routes (spec 2026-10-09-pseudo-queen §5, §7; C++ only) ---

PT_TEST(routes__pseudo_allow_pocket_gives_the_queen_policy_a_pocket_route)
{
    auto [m, body] = pocket();
    const int head = m.idx(5, 5);
    CHECK(!routes::plan(m, head, 1, body, false, true, policy::QUEEN).has_value());   // the queen: none
    clear_caches();
    auto r = routes::plan(m, head, 1, body, false, true, policy::QUEEN, true);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->kind, routes::POCKET);
    CHECK_EQ(r->pearls, 3);
    CHECK(approx(r->score, 1.0 / 4));   // today's POCKET score (3 - 2) / (3 + 1)
    CHECK_EQ(r->turn.steps, (std::vector<int>{N}));
    // its sprint had no_room(QUEEN) (E4 F0): the full queen check (R3) refuses that end
    const std::set<int> targets(r->targets.begin(), r->targets.end());
    CHECK(movement::plan_turn(m, body, head, r->path, 1, targets, checks::full(policy::QUEEN), policy::QUEEN)
              .steps.empty());
}

PT_TEST(routes__pseudo_allow_pocket_needs_the_pocket_test)
{
    auto [m, body] = pocket();
    CHECK(!routes::plan(m, m.idx(5, 5), 1, body, false, false, policy::QUEEN, true).has_value());   // no split later
    clear_caches();
    auto [m2, body2] = pocket({{5, 4}, {5, 3}});   // 2 pearls < POCKET_MIN_PEARLS outside a pocket
    CHECK(!routes::plan(m2, m2.idx(5, 5), 1, body2, false, true, policy::QUEEN, true).has_value());
    clear_caches();
    auto r = routes::plan(m2, m2.idx(5, 5), 1, body2, true, true, policy::QUEEN, true);   // in a pocket: need 1
    CHECK(r.has_value() && r->kind == routes::POCKET);
}

PT_TEST(routes__pseudo_allow_pocket_never_gives_a_fog_route)
{
    // routes__test_plan_takes_a_fogged_one_pearl_end_state_as_a_fog_route's board: a normal dragon takes FOG
    auto [m, body] = pocket({{5, 4}}, {{5, 6}, {5, 5}}, {{5, 2, N}});
    CHECK(!routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::QUEEN, true).has_value());
    clear_caches();
    CHECK(!routes::plan(m, m.idx(5, 5), 1, body, true, true, policy::QUEEN, true).has_value());   // k 1 >= need, fog
    // with a room route beside it the queen policy takes that one, as without allow_pocket
    clear_caches();
    put_pearl(m, 7, 5);
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::QUEEN, true);
    CHECK(r.has_value() && r->kind == routes::ROOM);
}

PT_TEST(routes__pseudo_allow_pocket_changes_nothing_for_a_normal_dragon)
{
    auto [m, body] = pocket({{5, 4}}, {{5, 6}, {5, 5}}, {{5, 2, N}});
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL, true);
    CHECK(r.has_value() && r->kind == routes::FOG);
}

// --- #41: routes re-rank on this turn's sprint plan (spec 2026-10-06-sprint-checks-41 §6.1) ---

namespace {
// A segment of an ally (our team 0, id 4) on (x, y), seen in round 1, as Map.update writes it.
void ally(mapping::Map& m, int x, int y, bool head)
{
    const int i = m.idx(x, y);
    m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(0, head ? 1 : 0, 0, 4));
    m.last_seen[static_cast<std::size_t>(i)] = 1;
    if (head) m.ally_heads.push_back(i);
}
}  // namespace

PT_TEST(routes__41_queen_never_takes_a_fogged_end)
{
    hp::ROOM_TILES = 40;         // spec 2026-10-08-room20-queen-sprint2: this board is built for the old 40-tile
    hp::QUEEN_ROOM_TILES = 40;   // goal (both 20 now); pinned so the test still checks the same mechanism
    // P2: a 6 x 6 chamber (2..7, 1..6) with one unseen side ((2,1) N), reached from the open rows 12-15 by the 1-wide
    // corridor (4,7)..(4,11). The queen (length 2, head (3,12)) routes E, then N up the corridor to the pearl on the
    // chamber's mouth (4,6): 7 steps, her body then fills the corridor, and the end state reaches the chamber's other
    // 35 tiles, then fog. Today's queen rule (R2: fog with QUEEN_FOG_TILES+ tiles) took it as ROOM; R3 drops it. Her
    // one-step turn ends on open ground with full room, so only the route end (P2) drops it, not the turn check (S1).
    mapping::Map m = blank(16, 16);
    XYs open{{4, 7}, {4, 8}, {4, 9}, {4, 10}, {4, 11}};
    for (int x = 2; x <= 7; ++x)
        for (int y = 1; y <= 6; ++y) open.push_back({x, y});
    for (int x = 0; x < 16; ++x)
        for (int y = 12; y < 16; ++y) open.push_back({x, y});
    carve(m, open, {{2, 1, N}});
    auto body = body_at(m, {{2, 12}, {3, 12}});
    put_pearl(m, 4, 6);
    const int head = m.idx(3, 12);
    const auto end =
        safety::_safety(m, tiles(m, XYs{{4, 8}, {4, 7}, {4, 6}}), {}, 1, false, checks::Room::R3, policy::QUEEN);
    CHECK_EQ(end, std::make_tuple(safety::UNCERTAIN_DEAD_END, 35));
    CHECK(checks::room_ok(checks::Room::R2, std::get<0>(end), std::get<1>(end)));    // today's rule: taken
    CHECK(!checks::room_ok(checks::Room::R3, std::get<0>(end), std::get<1>(end)));
    CHECK_EQ(safety::safe_check(m, tiles(m, XYs{{3, 12}, {4, 12}}), {}, 1, false, checks::Room::R3, policy::QUEEN),
             safety::ROOM);                                                           // the turn end
    config::DEBUG = true;
    CHECK(!routes::plan(m, head, 1, body, false, false, policy::QUEEN).has_value());
    // DEBUG: the drop logs "RERANK route <now> <first target x,y> r3 <raw room code>" (spec §11): 1 = the fog
    const std::vector<PyLogLine> r3{
        {std::string("RERANK route"), 1, std::string("4,6"), std::string("r3"), safety::UNCERTAIN_DEAD_END}};
    CHECK(checks::log == r3);
    checks::log.clear();
    // a normal dragon (R1) takes the same end state as a FOG route (and logs no r3 line)
    clear_caches();
    auto r = routes::plan(m, head, 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value() && r->kind == routes::FOG && r->first_dir == E && r->steps == 7);
    CHECK(checks::log.empty());
}

namespace {
// The board of the S5 and S1 turn-end tests. Open: the 2 x 3 block (3..4, 3..5), (4,6) and (2,5), (2,6) down to the
// open rows 7-11. Length 4, head (3,5), tail (4,7). N, N, E to the pearl (4,3) turns round the block; its end state
// has room (out by (4,5) and (4,6) once our body has left them). This turn's 1 step ends on (3,4): its room search
// meets (4,5) and (3,5) before our body has left them, a dead end of 3 tiles (the board of
// routes__test_plan_rejects_a_fog_route_whose_one_step_sprint_has_no_way_back, with room past (4,6)).
struct TurnEndBoard {
    mapping::Map m;
    std::vector<int> body;
    int head;
    int pearl;   // (4,3)
};
TurnEndBoard turn_end_board()
{
    mapping::Map m = blank(12, 12);
    XYs open{{3, 3}, {4, 3}, {3, 4}, {4, 4}, {3, 5}, {4, 5}, {4, 6}, {2, 5}, {2, 6}};
    for (int x = 0; x < 12; ++x)
        for (int y = 7; y < 12; ++y) open.push_back({x, y});
    carve(m, open);
    std::vector<int> body = body_at(m, {{4, 7}, {4, 6}, {4, 5}, {3, 5}});
    const int pearl = put_pearl(m, 4, 3);
    const int head = m.idx(3, 5);
    return TurnEndBoard{std::move(m), std::move(body), head, pearl};
}
}  // namespace

// 2026-10-07: S5's room check reverted (user: "Change the Room routes check to the pre change era.")
PT_TEST(routes__41_room_route_turn_end_has_no_room_check)
{
    // S5: a normal dragon's ROOM route has no room check at its turn end, enemy + friendly + pacing only, as before #41
    // (spec 2026-10-06-sprint-checks-41 §6.1's table). On this board the route's end state has room but this turn's
    // 1-step end has none: the room check (the reverted rule) skipped the route, the dragon now takes it.
    config::DEBUG = true;
    auto [m, body, head, c] = turn_end_board();
    {
        auto [s, cands] = routes::candidates(m, head, 1, body, policy::NORMAL);
        CHECK_EQ(cands, (std::vector<int>{c}));
        routes::Legs legs;
        auto w = routes::walk(m, *s, {c}, body, 1, legs);
        CHECK(w.has_value());
        if (!w) return;
        CHECK_EQ(std::get<3>(*w), tiles(m, XYs{{3, 4}, {3, 3}, {4, 3}}));
        CHECK_EQ(safety::safe_check(m, std::get<2>(*w), {}, 1, false, checks::Room::R1, policy::NORMAL), safety::ROOM);
        CHECK_EQ(safety::safe_check(m, tiles(m, XYs{{4, 6}, {4, 5}, {3, 5}, {3, 4}}), {}, 1, false, checks::Room::R1,
                                    policy::NORMAL),
                 safety::DEAD_END);
    }
    // the only route is taken with its 1-step turn: nothing is skipped or logged, its end state is counted once
    clear_caches();
    auto r = routes::plan(m, head, 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value() && r->kind == routes::ROOM && r->targets == std::vector<int>{c});
    if (!r) return;
    CHECK_EQ(r->first_dir, N);
    CHECK_EQ(r->turn.steps, (std::vector<int>{N}));   // this turn's 1 step: the route's first
    CHECK_EQ(routes::checks, 1);
    CHECK(checks::log.empty());
    // the turn is plan_turn's at no_room(pol); at full(pol), the reverted rule, the same end fails on room
    const std::set<int> targets(r->targets.begin(), r->targets.end());
    const movement::TurnPlan want =
        movement::plan_turn(m, body, head, r->path, 1, targets, checks::no_room(policy::NORMAL), policy::NORMAL);
    CHECK(r->turn.steps == want.steps && r->turn.next_dir == want.next_dir);
    const movement::TurnPlan reverted =
        movement::plan_turn(m, body, head, r->path, 1, targets, checks::full(policy::NORMAL), policy::NORMAL);
    CHECK(reverted.steps.empty());
    CHECK_EQ(reverted.failed, checks::FAIL_ROOM);
    // S6: in a pocket the same route is taken with the same turn (unchanged)
    clear_caches();
    auto in = routes::plan(m, head, 1, body, true, true, policy::NORMAL);
    CHECK(in.has_value() && in->kind == routes::ROOM && in->targets == std::vector<int>{c});
    CHECK(in && in->turn.steps == std::vector<int>{N});
    CHECK(checks::log.empty());
    // with a poorer route beside it (W, S, S, S: 1 pearl in 4 steps against 1 in 3) the better one still wins: it is
    // not skipped any more (the skip used to let the poorer route win)
    // spec 2026-10-08-ally-closer-pearl §3: no early stop, so the poorer route and the pair are walked too (3 end states)
    clear_caches();
    put_pearl(m, 2, 8);
    auto both = routes::plan(m, head, 1, body, false, true, policy::NORMAL);
    CHECK(both.has_value() && both->kind == routes::ROOM && both->first_dir == N);
    CHECK(both && both->targets == std::vector<int>{c});
    CHECK_EQ(routes::checks, 3);
    CHECK(checks::log.empty());
}

// 2026-10-07: S5's room check reverted (user: "Change the Room routes check to the pre change era."), and S1 stays:
// the user chose the queen's ROOM routes to keep the room check at the turn end (R3).
PT_TEST(routes__41_queen_room_route_turn_end_needs_room)
{
    // S1, on the board of routes__41_room_route_turn_end_has_no_room_check. Her bubble (radius 1) allows the same 1
    // step N onto (3,4): at her route levels (full: E4 F0 R3) that end fails on room, without the room check it passes.
    config::DEBUG = true;
    auto [m, body, head, c] = turn_end_board();
    const std::vector<int> dirs{N, N, E};
    const movement::TurnPlan refused =
        movement::plan_turn(m, body, head, dirs, 1, {c}, checks::full(policy::QUEEN), policy::QUEEN);
    CHECK(refused.steps.empty());
    CHECK_EQ(refused.failed, checks::FAIL_ROOM);
    CHECK_EQ(movement::plan_turn(m, body, head, dirs, 1, {c}, checks::no_room(policy::QUEEN), policy::QUEEN).steps,
             (std::vector<int>{N}));
    // the only route: its end state has room (a ROOM route reaches the turn check), the turn check skips it and logs;
    // the counter counts its end state once, the turn check adds nothing
    const std::vector<PyLogLine> rerank{
        {std::string("RERANK route"), 1, std::string("4,3"), std::string("ROOM"), std::string("room")}};
    clear_caches();
    CHECK(!routes::plan(m, head, 1, body, false, false, policy::QUEEN).has_value());
    CHECK_EQ(routes::checks, 1);
    CHECK(checks::log == rerank);
    // with a poorer route beside it (W, S, S, S: 1 pearl in 4 steps against 1 in 3) she takes that one
    checks::log.clear();
    clear_caches();
    const int far = put_pearl(m, 2, 8);
    auto r = routes::plan(m, head, 1, body, false, false, policy::QUEEN);
    CHECK(r.has_value() && r->kind == routes::ROOM && r->first_dir == W);
    CHECK(r && r->targets == std::vector<int>{far});
    CHECK_EQ(routes::checks, 3);   // both end states and the pair's (no early stop, spec 2026-10-08-ally-closer-pearl §3)
    CHECK(checks::log == rerank);
}

PT_TEST(routes__41_friendly_checked_inside_a_pocket)
{
    // P1. An ally head on (5,5) (body (5,4), kelp E and W): (5,6) is its last way out. Our head (5,7) has kelp E and
    // W, so N onto (5,6), the pearl, is our only first step. Friendly is checked in a pocket too (today it was not).
    mapping::Map m = make();
    m.my_team = 0;
    ally(m, 5, 5, true);
    ally(m, 5, 4, false);
    for (int d : {E, W}) {
        m.set_edge(m.idx(5, 5), d, 2, -1);
        m.set_edge(m.idx(5, 7), d, 2, -1);
    }
    auto body = body_at(m, {{5, 10}, {5, 9}, {5, 8}, {5, 7}});
    put_pearl(m, 5, 6);
    const int head = m.idx(5, 7);
    CHECK(!routes::plan(m, head, 1, body, true, true, policy::NORMAL).has_value());    // today: N
    CHECK(routes::no_pearl);
    clear_caches();
    CHECK(!routes::plan(m, head, 1, body, false, true, policy::NORMAL).has_value());   // outside a pocket, as today
    // control: without the friendly check the step is taken
    hp::FRIENDLY_CHECK = false;
    clear_caches();
    auto r = routes::plan(m, head, 1, body, true, true, policy::NORMAL);
    CHECK(r.has_value() && r->first_dir == N);
}

PT_TEST(routes__41_pocket_route_turn_has_no_room_check)
{
    // S5: a POCKET route's turn has no room check. Its 1 step ends on (5,4), inside the dead end, where a turn with
    // the room check (R1) finds none.
    auto [m, body] = pocket();
    const int head = m.idx(5, 5);
    auto r = routes::plan(m, head, 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value() && r->kind == routes::POCKET);
    if (!r) return;
    CHECK_EQ(r->turn.steps, (std::vector<int>{N}));
    const std::set<int> targets(r->targets.begin(), r->targets.end());
    const movement::TurnPlan checked =
        movement::plan_turn(m, body, head, r->path, 1, targets, checks::full(policy::NORMAL), policy::NORMAL);
    CHECK(checked.steps.empty());
    CHECK_EQ(checked.failed, checks::FAIL_ROOM);
    // S6: a FOG route keeps the room check in a pocket too. The board of
    // routes__test_plan_rejects_a_fog_route_whose_one_step_sprint_has_no_way_back (no split later, so no pocket):
    // its 1-step turn has no way back
    pt::fresh_board();
    mapping::Map f = blank(12, 12);
    carve(f, XYs{{3, 3}, {4, 3}, {3, 4}, {4, 4}, {3, 5}, {4, 5}, {4, 6}, {5, 6}}, {{4, 6, S}});
    auto fbody = body_at(f, {{5, 6}, {4, 6}, {4, 5}, {3, 5}});
    put_pearl(f, 4, 3);
    CHECK(!routes::plan(f, f.idx(3, 5), 1, fbody, true, false, policy::NORMAL).has_value());
}

PT_TEST(routes__41_returned_route_carries_its_plan)
{
    // Open board, length 5 (2 free steps), pearls 2 and 4 east: the route eats both, this turn's plan is its first 2
    // steps, as plan_turn gives them for a ROOM route (no_room levels).
    // 2026-10-07: S5's room check reverted (user: "Change the Room routes check to the pre change era."); the ROOM
    // route's levels were full before
    mapping::Map m = make();
    auto body = body_at(m, {{5, 9}, {5, 8}, {5, 7}, {5, 6}, {5, 5}});
    put_pearl(m, 7, 5);
    put_pearl(m, 9, 5);
    const int head = m.idx(5, 5);
    auto r = routes::plan(m, head, 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->path, (std::vector<int>{E, E, E, E}));
    CHECK(!r->turn.steps.empty() && r->turn.steps.size() <= r->path.size() &&
          std::equal(r->turn.steps.begin(), r->turn.steps.end(), r->path.begin()));
    CHECK_EQ(r->turn.steps, (std::vector<int>{E, E}));
    CHECK_EQ(r->turn.next_dir, E);
    CHECK_EQ(r->turn.failed, 0u);
    const movement::TurnPlan want = movement::plan_turn(m, body, head, r->path, 1,
                                                        std::set<int>(r->targets.begin(), r->targets.end()),
                                                        checks::no_room(policy::NORMAL), policy::NORMAL);
    CHECK(r->turn.steps == want.steps && r->turn.next_dir == want.next_dir);
}

// --- pearls this turn rank first (spec 2026-10-08-ally-closer-pearl §3) ---

PT_TEST(routes__now_pearls_counts_the_first_free_steps)
{
    mapping::Map m = make();   // every tile last seen in round 1
    const std::vector<int> walked = tiles(m, XYs{{6, 5}, {7, 5}, {8, 5}, {9, 5}});
    CHECK_EQ(routes::_now_pearls(m, walked, 5, 1), 0);   // no pearl on the way: 0
    CHECK_EQ(routes::_now_pearls(m, {}, 5, 1), 0);       // nothing walked
    put_pearl(m, 6, 5);
    put_pearl(m, 8, 5);
    // the free-step limit: length 3 sprints 1 step, 5 sprints 2, 9 sprints 3 (the pearl on step 3 counts from 9 on)
    CHECK_EQ(routes::_now_pearls(m, walked, 3, 1), 1);
    CHECK_EQ(routes::_now_pearls(m, walked, 5, 1), 1);
    CHECK_EQ(routes::_now_pearls(m, walked, 9, 1), 2);
    // a tile walked twice this turn is one pearl
    CHECK_EQ(routes::_now_pearls(m, tiles(m, XYs{{6, 5}, {6, 5}, {8, 5}}), 9, 1), 2);
    // _advance's timing: step i (from 0) is judged in round now + i. A spawn due in round 6 on step 1 (i = 1) is
    // eaten on a turn started in round 5, not on one started in round 4.
    put_spawn(m, 7, 5, 6);
    CHECK_EQ(routes::_now_pearls(m, walked, 5, 5), 2);
    CHECK_EQ(routes::_now_pearls(m, walked, 5, 4), 1);
}

PT_TEST(routes__now_pearls_on_the_route_counts_passed_over_pearls)
{
    // length 5 (2 free steps): the route to (7,5) passes over the pearl on (6,5), eating both this turn
    mapping::Map m = make();
    auto body = body_at(m, {{5, 9}, {5, 8}, {5, 7}, {5, 6}, {5, 5}});
    pearls::claimed.set(put_pearl(m, 6, 5), 99);   // claimed: not a candidate, still eaten on the way
    put_pearl(m, 7, 5);
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->targets, (std::vector<int>{m.idx(7, 5)}));
    CHECK_EQ(r->now_pearls, 2);
    // a route that eats nothing this turn: 0 (length 3, 1 free step, the pearl 2 steps north)
    pt::reset();
    mapping::Map m2 = make();
    auto body2 = body_at(m2, NORTH3);
    put_pearl(m2, 5, 3);
    r = routes::plan(m2, m2.idx(5, 5), 1, body2, false, true, policy::NORMAL);
    CHECK(r.has_value() && r->now_pearls == 0 && r->first_dir == N);
}

PT_TEST(routes__key_prefers_more_pearls_this_turn_over_a_better_score)
{
    // length 3 (1 free step). North: (5,3), (5,2), 2 pearls in 3 steps (0.67), none this turn. East: (9,5) past a
    // claimed pearl on (6,5), 2 pearls in 4 steps (0.5), 1 this turn. The old key (kind != FOG, score, pearls) took
    // the north pair; pearls this turn rank first now.
    mapping::Map m = make();
    auto body = body_at(m, NORTH3);
    put_pearl(m, 5, 3);
    put_pearl(m, 5, 2);
    pearls::claimed.set(put_pearl(m, 6, 5), 99);
    const int far = put_pearl(m, 9, 5);
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->kind, routes::ROOM);
    CHECK_EQ(r->targets, (std::vector<int>{far}));
    CHECK_EQ(r->now_pearls, 1);
    CHECK_EQ(r->first_dir, E);
    CHECK(approx(r->score, 0.5));
}

PT_TEST(routes__no_early_stop_on_the_ranked_estimate)
{
    // length 3 (1 free step). (5,3): est 1/2, walked first, score 0.5, none this turn. (8,5): est 1/3, below that
    // score (the old early stop broke here), but it passes over a claimed pearl on (6,5): 1 this turn, and wins.
    mapping::Map m = make();
    auto body = body_at(m, NORTH3);
    const int north = put_pearl(m, 5, 3);
    pearls::claimed.set(put_pearl(m, 6, 5), 99);
    const int east = put_pearl(m, 8, 5);
    {
        auto [s, cands] = routes::candidates(m, m.idx(5, 5), 1, body, policy::NORMAL);
        const auto order = routes::ranked(m, *s, cands);
        CHECK(order.size() >= 2u);
        if (order.size() < 2u) return;
        CHECK_EQ(std::get<3>(order[0]), (std::vector<int>{north}));
        CHECK_EQ(std::get<3>(order[1]), (std::vector<int>{east}));
        CHECK(std::get<0>(order[1]) < 0.5);
    }
    clear_caches();
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->targets, (std::vector<int>{east}));
    CHECK_EQ(r->now_pearls, 1);
    CHECK_EQ(r->pearls, 2);
}

// --- the ally rule (spec 2026-10-08-ally-closer-pearl §3) ---

namespace {
// A segment of an ally (our team 0) with id `id` on (x, y), seen in round 1: a head is listed in m.ally_heads.
void ally_id(mapping::Map& m, int x, int y, bool head, int id)
{
    const int i = m.idx(x, y);
    m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(0, head ? 1 : 0, 0, id));
    m.last_seen[static_cast<std::size_t>(i)] = 1;
    if (head) m.ally_heads.push_back(i);
}
}  // namespace

PT_TEST(routes__ally_rule_skips_a_route_whose_first_pearl_an_ally_is_closer_to)
{
    // length 3 (1 free step). (5,3) is 2 steps N, (8,5) 3 E. Alone we take (5,3); an ally head on (4,3) (1 step from
    // it) makes every route that starts at (5,3) go (none eats a pearl this turn): we take (8,5).
    for (bool with_ally : {false, true}) {
        pt::reset();
        mapping::Map m = make();
        m.my_team = 0;
        m.my_id = 7;
        auto body = body_at(m, NORTH3);
        const int north = put_pearl(m, 5, 3);
        const int east = put_pearl(m, 8, 5);
        if (with_ally) {
            ally_id(m, 4, 3, true, 9);
            ally_id(m, 3, 3, false, 9);
        }
        auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
        CHECK(r.has_value());
        if (!r) continue;
        CHECK_EQ(r->targets.at(0), with_ally ? east : north);
        CHECK_EQ(r->now_pearls, 0);
    }
}

PT_TEST(routes__ally_rule_keeps_a_route_that_eats_three_this_turn)
{
    // length 9 (3 free steps), head (5,5), body straight south. An ally head on (4,4) (id 4, below our 7) is 1 step
    // from (5,4), as we are: on the tie its lower id keeps it, and it ties or beats us to (5,3) and (5,2) too.
    mapping::Map m = see_all(blank(16, 16));
    m.my_team = 0;
    m.my_id = 7;
    auto body = body_at(m, {{5, 13}, {5, 12}, {5, 11}, {5, 10}, {5, 9}, {5, 8}, {5, 7}, {5, 6}, {5, 5}});
    ally_id(m, 4, 4, true, 4);
    ally_id(m, 3, 4, false, 4);
    const int a = put_pearl(m, 5, 4), b = put_pearl(m, 5, 3), c = put_pearl(m, 5, 2);
    CHECK(pearls::ally_closer(m, m.idx(5, 5), a, 1));
    // 3 pearls this turn: kept
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->now_pearls, 3);
    CHECK_EQ(r->pearls, 3);
    CHECK_EQ(r->first_dir, N);
    (void)b;
    (void)c;
    // with only 2 pearls this turn every route starts at a pearl the ally is closer to: no route
    m.pearl[static_cast<std::size_t>(c)] = 0;
    m.pearl_tiles.erase(c);
    pt::fresh_board();
    CHECK(!routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL).has_value());
    CHECK(!routes::no_pearl);   // there were candidates
    // a higher-id ally (9) leaves the tie to us: the 2-pearl route is kept
    m.occ[static_cast<std::size_t>(m.idx(4, 4))] = static_cast<int>(mapping::pack_occ(0, 1, 0, 9));
    m.occ[static_cast<std::size_t>(m.idx(3, 4))] = static_cast<int>(mapping::pack_occ(0, 0, 0, 9));
    pt::fresh_board();
    r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value() && r->now_pearls == 2 && r->first_dir == N);
}

PT_TEST(routes__ally_rule_allows_an_ally_closer_pearl_later_in_the_route)
{
    // length 3 (1 free step). (5,3) is 2 steps N, (5,1) 4. An ally head on (6,1) (id 9) is 1 step from (5,1) and 3
    // from (5,3): (5,1) is the ally's, (5,3) ours. The route (5,1) alone is skipped; (5,3) then (5,1) is not (only the
    // first pearl counts) and beats (5,3) alone on pearls (2 in 4 against 1 in 2: 0.5 each).
    mapping::Map m = make();
    m.my_team = 0;
    m.my_id = 7;
    auto body = body_at(m, NORTH3);
    ally_id(m, 6, 1, true, 9);
    ally_id(m, 7, 1, false, 9);
    const int ours = put_pearl(m, 5, 3);
    const int theirs = put_pearl(m, 5, 1);
    CHECK(!pearls::ally_closer(m, m.idx(5, 5), ours, 1));
    CHECK(pearls::ally_closer(m, m.idx(5, 5), theirs, 1));
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->targets, (std::vector<int>{ours, theirs}));
    CHECK_EQ(r->pearls, 2);
    CHECK(approx(r->score, 0.5));
}

PT_TEST(routes__ally_rule_never_applies_in_a_pocket)
{
    // the board of routes__ally_rule_skips_a_route_whose_first_pearl_an_ally_is_closer_to: the ally on (4,3) is
    // closer to (5,3). Outside a pocket the route goes to (8,5); a tagged dragon (in a pocket) keeps (5,3) (spec
    // 2026-10-08-ally-closer-pearl amendment rule 2)
    for (bool in_pocket : {false, true}) {
        pt::reset();
        mapping::Map m = make();
        m.my_team = 0;
        m.my_id = 7;
        auto body = body_at(m, NORTH3);
        const int north = put_pearl(m, 5, 3);
        const int east = put_pearl(m, 8, 5);
        ally_id(m, 4, 3, true, 9);
        ally_id(m, 3, 3, false, 9);
        CHECK(pearls::ally_closer(m, m.idx(5, 5), north, 1));
        auto r = routes::plan(m, m.idx(5, 5), 1, body, in_pocket, true, policy::NORMAL);
        CHECK(r.has_value());
        if (!r) continue;
        CHECK_EQ(r->targets.at(0), in_pocket ? north : east);
    }
}

// --- ally-rejected memory (spec 2026-10-09-ally-rejected-memory §2, §5) ---

PT_TEST(routes__ally_rule_records_the_first_pearl_it_skips)
{
    // the board of routes__ally_rule_skips_a_route_whose_first_pearl_an_ally_is_closer_to: the skipped (5,3) is
    // recorded with this round, the taken (8,5) is not. In a pocket the rule never skips, so nothing is recorded.
    for (bool in_pocket : {false, true}) {
        pt::reset();
        mapping::Map m = make();
        m.my_team = 0;
        m.my_id = 7;
        auto body = body_at(m, NORTH3);
        const int north = put_pearl(m, 5, 3);
        const int east = put_pearl(m, 8, 5);
        ally_id(m, 4, 3, true, 9);
        ally_id(m, 3, 3, false, 9);
        auto r = routes::plan(m, m.idx(5, 5), 1, body, in_pocket, true, policy::NORMAL);
        CHECK(r.has_value());
        if (!r) continue;
        CHECK_EQ(r->targets.at(0), in_pocket ? north : east);
        CHECK_EQ(pearls::ally_rejected.contains(north), !in_pocket);
        if (!in_pocket) CHECK_EQ(pearls::ally_rejected.get(north), 1);
        CHECK(!pearls::ally_rejected.contains(east));
    }
}

PT_TEST(routes__ally_rule_records_nothing_for_a_route_that_eats_three_this_turn)
{
    // 16 x 16, head (5,5), body straight south; pearls a (5,4), b (5,3), c (5,2). An ally head on (5,0) (id 9) is 2
    // steps from c (we are 3) and farther from a and b: only routes that start at c meet the rule. Length 9 (3 free
    // steps): the route to c eats a, b and c this turn, so it is kept and c is not recorded. Length 5 (2 free steps):
    // it eats 2 this turn, the rule skips it, and c is recorded.
    for (int length : {9, 5}) {
        pt::reset();
        mapping::Map m = see_all(blank(16, 16));
        m.my_team = 0;
        m.my_id = 7;
        XYs xys;
        for (int k = length - 1; k >= 0; --k) xys.push_back({5, 5 + k});   // tail first
        auto body = body_at(m, xys);
        ally_id(m, 5, 0, true, 9);
        ally_id(m, 4, 0, false, 9);
        const int a = put_pearl(m, 5, 4), b = put_pearl(m, 5, 3), c = put_pearl(m, 5, 2);
        CHECK(pearls::ally_closer(m, m.idx(5, 5), c, 1));
        CHECK(!pearls::ally_closer(m, m.idx(5, 5), a, 1));
        CHECK(!pearls::ally_closer(m, m.idx(5, 5), b, 1));
        auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
        CHECK(r.has_value());
        if (length == 9 && r) CHECK_EQ(r->now_pearls, 3);
        CHECK_EQ(pearls::ally_rejected.contains(c), length == 5);
        CHECK(!pearls::ally_rejected.contains(a));
        CHECK(!pearls::ally_rejected.contains(b));
    }
}
