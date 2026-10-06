// Port of v22 tests/test_pearl_claims.py (12 tests; 12 ported, 0 not ported: see NOT_PORTED).
#include "check.hh"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "pearls.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "routes.hpp"
#include "safety.hpp"
using namespace pt;

namespace {

const std::vector<XY> SOUTH_TAIL{{5, 7}, {5, 6}, {5, 5}};   // head (5, 5) facing north (tail first)

std::vector<int> body_at(mapping::Map& m, const std::vector<XY>& xys_tail_first)
{
    std::vector<int> b = tiles(m, xys_tail_first);
    stamp_self(m, b);
    return b;
}

struct Big {
    mapping::Map m;
    std::vector<int> body;
};

// 30x30 open board, all seen in round now, head (5, 5) facing north (len 3).
Big big(int now = 10)
{
    mapping::Map m = blank(30, 30, now);
    see_all(m);
    std::vector<int> body = body_at(m, SOUTH_TAIL);
    return Big{std::move(m), std::move(body)};
}

pearls::PearlResult near(const mapping::Map& m, int now, const std::vector<int>& body, XY head = {5, 5})
{
    pathfinding::clear_cache();
    return pearls::find_nearest_pearl(m, m.idx(head.first, head.second), now, body, policy::NORMAL);
}

pearls::PearlResult remembered(const mapping::Map& m, int now, const std::vector<int>& body)
{
    pathfinding::clear_cache();
    return pearls::find_remembered_pearl(m, m.idx(5, 5), now, body, policy::NORMAL);
}

std::vector<int> cands(const mapping::Map& m, int now, const std::vector<int>& body, bool claims = true)
{
    pathfinding::clear_cache();
    return std::get<1>(routes::candidates(m, m.idx(5, 5), now, body, policy::NORMAL, true, claims));
}

int idx_of(const pearls::PearlResult& r)
{
    CHECK(r.has_value());
    return r ? std::get<0>(*r) : -999;
}

// Open rows 5-11 plus a 1-wide dead end north of (5,5): (5,4), (5,3), (5,2) (as test_routes).
struct Pocket {
    mapping::Map m;
    std::vector<int> body;
};
Pocket pocket(const std::vector<XY>& pearl_xys, const std::vector<XY>& body)
{
    mapping::Map m = blank(12, 12);
    std::vector<XY> open;
    for (int x = 0; x < 12; ++x)
        for (int y = 5; y < 12; ++y) open.push_back({x, y});
    open.push_back({5, 4});
    open.push_back({5, 3});
    open.push_back({5, 2});
    carve(m, open);
    std::vector<int> b = body_at(m, body);
    for (const auto& [x, y] : pearl_xys) put_pearl(m, x, y);
    return Pocket{std::move(m), std::move(b)};
}

}  // namespace

PT_TEST(pearl_claims__test_pearls_claimed_is_the_dict_intel_writes)
{
    CHECK(&pearls::claimed == &intel::claimed);
}

// --- find_nearest_pearl ---

PT_TEST(pearl_claims__test_near_skips_a_claimed_pearl_through_its_round_then_takes_it)
{
    auto [m, body] = big();
    const int a = put_pearl(m, 7, 5);   // 2 east
    const int b = put_pearl(m, 5, 2);   // 3 north
    CHECK_EQ(idx_of(near(m, 10, body)), a);
    pearls::claimed.set(a, 11);   // heard in round 10: rounds 10 and 11
    CHECK_EQ(idx_of(near(m, 10, body)), b);
    // #41: the board is seen again in each call's round. The pearl comes with this turn's plan now, which walks only
    // tiles seen this round (spec 2026-10-06-sprint-checks-41 §5, §6.2): seen in round 10, a round-11 call has no step.
    m.last_seen.assign(static_cast<std::size_t>(m.n), 11);
    CHECK_EQ(idx_of(near(m, 11, body)), b);
    m.last_seen.assign(static_cast<std::size_t>(m.n), 12);
    CHECK_EQ(idx_of(near(m, 12, body)), a);   // the window is over
}

PT_TEST(pearl_claims__test_near_with_every_pearl_claimed_is_none)
{
    auto [m, body] = big();
    const int a = put_pearl(m, 7, 5);
    pearls::claimed.set(a, 10);
    CHECK(near(m, 10, body) == std::nullopt);
}

PT_TEST(pearl_claims__test_near_path_still_crosses_a_claimed_pearl)
{
    // The map is unchanged: the walk to the next pearl eats the claimed one on the way.
    auto [m, body] = big();
    const int a = put_pearl(m, 7, 5);   // 2 east, claimed
    const int b = put_pearl(m, 9, 5);   // 4 east, straight through a
    pearls::claimed.set(a, 10);
    CHECK_EQ(near(m, 10, body), pearls::PearlResult(std::make_tuple(b, 4, std::vector<int>{E, E, E, E})));
    CHECK(m.pearl[static_cast<std::size_t>(a)] != 0);   // still a pearl on the map
}

PT_TEST(pearl_claims__test_a_claimed_candidate_is_never_vetoed)
{
    auto [m, body] = big();
    const int a = put_pearl(m, 7, 5);
    pearls::claimed.set(a, 10);
    near(m, 10, body);
    CHECK_EQ(pearls::veto.size(), 0u);
}

// --- find_remembered_pearl ---

PT_TEST(pearl_claims__test_remembered_skips_a_claimed_pearl_through_its_round)
{
    auto [m, body] = big();
    const int i = put_pearl(m, 16, 5);   // 11 east (PEARL_RADIUS 8)
    pearls::claimed.set(i, 11);
    // #41: the board is seen again in each call's round. The pearl comes with this turn's plan now, which walks only
    // tiles seen this round (spec 2026-10-06-sprint-checks-41 §5, §6.2): seen in round 10, a round-12 call has no step.
    m.last_seen.assign(static_cast<std::size_t>(m.n), 11);
    CHECK(remembered(m, 11, body) == std::nullopt);
    m.last_seen.assign(static_cast<std::size_t>(m.n), 12);
    auto got = remembered(m, 12, body);
    CHECK(got.has_value() && std::get<0>(*got) == i && std::get<1>(*got) == 11);
}

PT_TEST(pearl_claims__test_remembered_takes_the_next_pearl_past_a_claimed_one)
{
    auto [m, body] = big();
    const int claimed = put_pearl(m, 15, 5);   // 10 east (PEARL_RADIUS 8)
    const int farther = put_pearl(m, 17, 5);   // 12 east, path through the claimed one
    pearls::claimed.set(claimed, 10);
    auto got = remembered(m, 10, body);
    CHECK(got.has_value() && std::get<0>(*got) == farther && std::get<1>(*got) == 12
          && std::get<2>(*got) == std::vector<int>(12, E));
}

// --- routes ---

PT_TEST(pearl_claims__test_candidates_skip_a_claimed_pearl_through_its_round)
{
    auto [m, body] = big();
    const int a = put_pearl(m, 5, 3), b = put_pearl(m, 7, 5), c = put_pearl(m, 8, 5);
    CHECK_EQ(cands(m, 10, body), (std::vector<int>{a, b, c}));
    pearls::claimed.set(b, 11);
    CHECK_EQ(cands(m, 10, body), (std::vector<int>{a, c}));
    CHECK_EQ(cands(m, 11, body), (std::vector<int>{a, c}));
    CHECK_EQ(cands(m, 12, body), (std::vector<int>{a, b, c}));
}

PT_TEST(pearl_claims__test_candidates_claims_false_ignores_the_claims)
{
    auto [m, body] = big();
    const int a = put_pearl(m, 5, 3), b = put_pearl(m, 7, 5);
    pearls::claimed.set(b, 10);
    CHECK_EQ(cands(m, 10, body, false), (std::vector<int>{a, b}));
}

PT_TEST(pearl_claims__test_a_claimed_pearl_does_not_use_up_a_candidate_slot)
{
    hp::ROUTE_CANDIDATES = 2;
    auto [m, body] = big();
    const int a = put_pearl(m, 5, 3), b = put_pearl(m, 7, 5), c = put_pearl(m, 8, 5);
    pearls::claimed.set(a, 10);
    CHECK_EQ(cands(m, 10, body), (std::vector<int>{b, c}));
}

PT_TEST(pearl_claims__test_in_pocket_replan_ignores_the_claims)
{
    auto [m, body] = pocket({{5, 2}}, {{5, 6}, {5, 5}, {5, 4}, {5, 3}});
    const int last = m.idx(5, 2);
    pearls::claimed.set(last, 1);
    pathfinding::clear_cache();
    CHECK_EQ(std::get<1>(routes::candidates(m, m.idx(5, 3), 1, body, policy::NORMAL)), (std::vector<int>{}));
    pathfinding::clear_cache();
    auto r = routes::plan(m, m.idx(5, 3), 1, body, true, true, policy::NORMAL);   // tagged: claims don't count
    CHECK(r.has_value());
    CHECK(r && r->targets == std::vector<int>{last} && r->kind == routes::POCKET);
}

PT_TEST(pearl_claims__test_plan_untagged_leaves_a_claimed_pearl_out_but_eats_it_on_the_way)
{
    auto [m, body] = pocket({{5, 4}, {5, 3}, {5, 2}}, {{5, 6}, {5, 5}});
    const int first = m.idx(5, 4);
    pearls::claimed.set(first, 1);
    auto r = routes::plan(m, m.idx(5, 5), 1, body, false, true, policy::NORMAL);
    CHECK(r.has_value());
    CHECK(r && std::find(r->targets.begin(), r->targets.end(), first) == r->targets.end());
    CHECK(r && r->pearls == 3 && r->first_dir == N);   // the claimed pearl is passed over, and eaten
}
