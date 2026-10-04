// Port of v22 tests/test_routes.py (19 tests; 18 ported, 1 not ported: see NOT_PORTED).
#include "check.hh"
#include "hyperparameters.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "portalprobe.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "routes.hpp"
#include "safety.hpp"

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
    auto [m, body] = pocket();
    put_pearl(m, 7, 5);
    put_pearl(m, 8, 5);
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    // room 2/3 per step beats the pocket's (3-2)/(3+1); the pocket's orderings don't use up the checks
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->kind, routes::ROOM);
    CHECK_EQ(r->pearls, 2);
    CHECK_EQ(r->first_dir, E);
    CHECK(routes::checks <= hp::ROUTE_CHECKS);
}

PT_TEST(routes__test_plan_pocket_orderings_do_not_crowd_out_a_farther_room_route)
{
    // final review #1: the room pair one tile further out ranks below many orderings of the pocket's pearls
    auto [m, body] = pocket();
    put_pearl(m, 8, 5);
    put_pearl(m, 9, 5);
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->kind, routes::ROOM);
    CHECK_EQ(r->pearls, 2);
    CHECK_EQ(r->first_dir, E);   // 2 in 4 steps: 0.5 beats the pocket's 0.25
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

// --- first-pearl vetoes (spec 2026-10-04-routes-absorb-nearest §3) ---

PT_TEST(routes__test_plan_vetoes_a_first_pearl_with_no_way_back_after_its_leg)
{
    auto [m, body] = pocket();
    const int a = m.idx(5, 4), b = m.idx(5, 3), c = m.idx(5, 2);
    // one walk: only the top ordering (5,4),(5,3),(5,2) is walked, so (5,4) starts only a 3-pearl sequence
    hp::ROUTE_WALKS = 1;
    auto [s, cands] = routes::candidates(m, m.idx(5, 5), 1, body, policy::NORMAL);
    const auto rk = routes::ranked(m, *s, cands);
    CHECK(!rk.empty() && std::get<3>(rk[0]) == (std::vector<int>{a, b, c}));
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value() && r->kind == routes::POCKET);   // vetoed, and still taken as the pocket route
    CHECK_EQ(items(pearls::veto), (std::vector<std::pair<int, int>>{{a, 1 + hp::PEARL_VETO_ROUNDS}}));
    // the full budget walks [(5,3)] and [(5,2)] too: every pearl in the dead end has no way back
    pt::reset();
    auto [m2, body2] = pocket();
    r = routes::plan(m2, m2.idx(5, 5), 1, body2, false, true, policy::NORMAL);
    CHECK(r.has_value() && r->kind == routes::POCKET && r->pearls == 3);
    CHECK(pearls::veto.contains(a) && pearls::veto.contains(b) && pearls::veto.contains(c));
}

PT_TEST(routes__test_plan_does_not_veto_the_end_pearl_of_a_failing_route)
{
    // a 2x2 dead-end chamber (8,4) (9,4) (8,5) (9,5), entered only from (7,5) into (8,5); c = (9,5) at its back.
    // Length 3 at c turns round the chamber and follows its trail out; length 4 can't.
    mapping::Map m = make();
    m.set_edge(m.idx(8, 5), S, 2, -1);
    m.set_edge(m.idx(9, 5), E, 2, -1);
    m.set_edge(m.idx(9, 5), S, 2, -1);
    m.set_edge(m.idx(9, 4), N, 2, -1);
    m.set_edge(m.idx(9, 4), E, 2, -1);
    m.set_edge(m.idx(8, 4), N, 2, -1);
    m.set_edge(m.idx(8, 4), W, 2, -1);
    auto body = body_at(m, {{4, 5}, {5, 5}});   // length 2, head (5,5)
    // a's leg passes (7,5): the leg a -> c goes round our body via (6,6), (6,5), past the default leg tile cap
    hp::ROUTE_LEG_MAX_TILES = 200;
    const int a = put_pearl(m, 7, 6), c = put_pearl(m, 9, 5);
    auto [s, cands] = routes::candidates(m, m.idx(5, 5), 1, body, policy::NORMAL);
    const auto rk = routes::ranked(m, *s, cands);
    CHECK(!rk.empty() && std::get<3>(rk[0]) == (std::vector<int>{a, c}));   // walked first
    routes::Legs legs;
    auto one = routes::walk(m, *s, {c}, body, 1, legs);
    auto two = routes::walk(m, *s, {a, c}, body, 1, legs);
    CHECK(one.has_value() && two.has_value());
    if (!one || !two) return;
    CHECK_EQ(safety::safe_check(m, std::get<2>(*one), {}, 1, false, policy::NORMAL), safety::ROOM);
    CHECK_EQ(safety::safe_check(m, std::get<2>(*two), {}, 1, false, policy::NORMAL), safety::NO_WAY_BACK);
    clear_caches();
    routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(!pearls::veto.contains(c));
    CHECK(!pearls::veto.contains(a));   // a's own leg ends in the open
}

PT_TEST(routes__test_first_pearl_check_leaves_the_budget_and_the_route_alone)
{
    // pocket + a room pair: the room route needs exactly 7 walks and 4 checks, as before the first-pearl
    // check, which vetoes (5,4) and (5,3) on the way. (walks, checks) -> kind, checks used, pearls vetoed
    for (auto [walks, checks, kind, used, vetoed] : std::vector<std::tuple<int, int, int, int, std::size_t>>{
             {7, 4, routes::ROOM, 4, 2}, {6, 4, routes::POCKET, 3, 2}, {7, 3, routes::POCKET, 3, 1}}) {
        pt::reset();
        hp::ROUTE_WALKS = walks;
        hp::ROUTE_CHECKS = checks;
        auto [m, body] = pocket();
        put_pearl(m, 7, 5);
        put_pearl(m, 8, 5);
        auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
        CHECK(r.has_value());
        if (!r) continue;
        CHECK_EQ(r->kind, kind);
        CHECK_EQ(r->pearls, kind == routes::ROOM ? 2 : 3);
        CHECK_EQ(routes::checks, used);
        CHECK_EQ(pearls::veto.size(), vetoed);
        CHECK(pearls::veto.contains(m.idx(5, 4)));
        if (vetoed == 2) CHECK(pearls::veto.contains(m.idx(5, 3)));
    }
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
    CHECK_EQ(pearls::veto.size(), 0u);   // fog is not NO_WAY_BACK
    // without the fog the same end state has no way back: no route at all
    pt::reset();
    auto [m2, body2] = pocket({{5, 4}});
    CHECK(!routes::plan(m2, m2.idx(5, 5), 1, body2, false, true, policy::NORMAL).has_value());
}

PT_TEST(routes__test_plan_room_route_beats_a_better_scoring_fog_route)
{
    // fog (5,4): 1 pearl in 1 step; room (7,5): 1 in 2. A FOG best doesn't stop the search early.
    auto [m, body] = pocket({{5, 4}, {7, 5}}, {{5, 6}, {5, 5}}, {{5, 2, N}});
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    if (!r) return;
    CHECK_EQ(r->kind, routes::ROOM);
    CHECK_EQ(r->first_dir, E);
    CHECK_EQ(r->targets, (std::vector<int>{m.idx(7, 5)}));
    CHECK(approx(r->score, 0.5));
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
    CHECK_EQ(safety::safe_check(m, std::get<2>(*w), {}, 1, false, policy::NORMAL), safety::UNKNOWN_NO_PATH);
    const std::vector<int> dirs{N, N, E};
    // without the room check the sprint takes its 1 step; with it, (3,4) has no way back
    CHECK_EQ(movement::sprint_steps(m, body, head, dirs, 1, {c}, false, policy::NORMAL), (std::vector<int>{N}));
    CHECK(movement::sprint_steps(m, body, head, dirs, 1, {c}, true, policy::NORMAL).empty());
    clear_caches();
    CHECK(!routes::plan(m, head, 1, body, false, true, policy::NORMAL).has_value());
}

PT_TEST(routes__test_plan_gives_the_queen_no_fog_route)
{
    // her policy turns fog into NO_WAY_BACK below QUEEN_FOG_TILES tiles reached (2 here)
    auto [m, body] = pocket({{5, 4}}, {{5, 6}, {5, 5}}, {{5, 2, N}});
    CHECK(!routes::plan(m, m.idx(5, 5), 1, body, false, false, policy::QUEEN).has_value());
    // with a room route beside it she takes that one
    clear_caches();
    put_pearl(m, 7, 5);
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, false, policy::QUEEN);
    CHECK(r.has_value() && r->kind == routes::ROOM);
}
