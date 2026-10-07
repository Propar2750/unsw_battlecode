// Port of v22 tests/test_splitting.py (10 tests; 9 ported, 1 not ported: see NOT_PORTED).
#include "check.hh"
#include "pt_fake.hh"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
#include "splitting.hpp"
#include "childtask.hpp"
#include <algorithm>
#include <set>
#include <tuple>
#include <vector>

using namespace pt;

namespace {

struct Setup {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
};

// A normal dragon (head first body_xys), no spawn tiles, pearls placed before the first look.
Setup setup(const std::vector<XY>& body_xys, int now, const std::set<XY>& pearls = {}, int w = 20, int h = 20,
            int dragon_id = 5)
{
    Setup s{FakeCt(w, h, body_xys[0], 3, dragon_id, Team::A, D::NORTH, -1), mapping::Map(w, h),
            selfbody::SelfBody()};
    s.ct.set_body(body_xys);
    s.ct.pearls.insert(pearls.begin(), pearls.end());
    s.m.update(s.ct, now);
    s.body.update(s.ct, s.m);
    return s;
}

std::vector<XY> column(int n)
{
    std::vector<XY> out;
    for (int i = 0; i < n; ++i) out.push_back({10, 10 + i});
    return out;
}

const std::vector<XY> STRAIGHT4{{10, 10}, {10, 11}, {10, 12}, {10, 13}};
const std::vector<XY> STRAIGHT3{{10, 10}, {10, 11}, {10, 12}};   // STRAIGHT4[:3]
// length 5 coiled so the tail (12, 10) is in view, two east of the head
const std::vector<XY> COIL5{{10, 10}, {10, 11}, {11, 11}, {12, 11}, {12, 10}};

}  // namespace

PT_TEST(splitting__test_queen_splits_by_the_same_rules_as_a_normal_dragon)
{
    // spec docs/specs/2026-10-02-queen-split.md: decide() gives the queen the same k as NORMAL;
    // spec 2026-10-03-split-rule-v2.md: at any round (her round-75 cutoff lives in queen_turn)
    const std::vector<XY> long7 = column(7), long8 = column(8);
    const std::vector<std::tuple<std::vector<XY>, int, std::set<XY>>> cases{
        {STRAIGHT4, 10, {}},  {STRAIGHT3, 10, {}},  {long7, 100, {}},  {long7, 400, {}},
        {COIL5, 100, {}},     {COIL5, 100, {{13, 10}}}, {long8, 10, {{10, 9}, {10, 8}}},
        {STRAIGHT4, 75, {}},  {STRAIGHT4, 200, {}}, {STRAIGHT4, 399, {}}};
    for (const auto& [xys, now, pearls] : cases) {
        std::vector<int> got;
        for (const auto& [pol, dragon_id] : {std::pair<const policy::Policy*, int>{&policy::NORMAL, 5},
                                             std::pair<const policy::Policy*, int>{&policy::QUEEN, 0}}) {
            safety::clear_cache();
            pathfinding::clear_cache();
            auto [ct, m, body] = setup(xys, now, pearls, 20, 20, dragon_id);
            got.push_back(splitting::decide(ct, m, body, now, *pol));
        }
        CHECK_EQ(got[0], got[1]);
        if (got[0] != got[1]) std::fprintf(stderr, "  case now=%d length=%zu\n", now, xys.size());
    }
    auto [ct, m, body] = setup(STRAIGHT4, 10, {}, 20, 20, 0);
    CHECK_EQ(splitting::decide(ct, m, body, 10, policy::QUEEN), 2);   // rule 1 at length 4
}

PT_TEST(splitting__test_rule1_split_at_length_4_until_round_400)
{
    for (int now : {10, 124, 125, 200, 349, 399}) {   // no band at 125 any more (v2)
        safety::clear_cache();
        pathfinding::clear_cache();
        auto [ct, m, body] = setup(STRAIGHT4, now);
        CHECK_EQ(splitting::decide(ct, m, body, now, policy::NORMAL), 2);
    }
    {
        auto [ct, m, body] = setup(STRAIGHT4, 400);   // no splits from round 400
        CHECK_EQ(splitting::decide(ct, m, body, 400, policy::NORMAL), 0);
    }
    {
        auto [ct, m, body] = setup(STRAIGHT3, 10);    // length 3: nothing
        CHECK_EQ(splitting::decide(ct, m, body, 10, policy::NORMAL), 0);
    }
    auto [ct, m, body] = setup(STRAIGHT3, 200);
    CHECK_EQ(splitting::decide(ct, m, body, 200, policy::NORMAL), 0);
}

PT_TEST(splitting__test_long_dragon_splits_off_only_2)
{
    // rule 2 (>= 7) is gone; a long dragon gets rule 1's child of 2 (no tail pearl needed)
    {
        auto [ct, m, body] = setup(column(7), 200);
        CHECK_EQ(splitting::decide(ct, m, body, 200, policy::NORMAL), 2);
    }
    auto [ct, m, body] = setup(COIL5, 150);   // length 5, no pearl: splits now
    CHECK_EQ(splitting::decide(ct, m, body, 150, policy::NORMAL), 2);
}

PT_TEST(splitting__test_rule_e_eat_first_blocks_the_split)
{
    const std::vector<XY> long8 = column(8);   // length 8: 2 free steps
    {
        auto [ct, m, body] = setup(long8, 10, {{10, 9}, {10, 8}});   // head eats 2, the child 0
        CHECK_EQ(splitting::decide(ct, m, body, 10, policy::NORMAL), 0);
    }
    auto [ct, m, body] = setup(long8, 10, {{10, 9}});   // head eats 1: split
    CHECK_EQ(splitting::decide(ct, m, body, 10, policy::NORMAL), 2);
}

PT_TEST(splitting__test_illegal_split_is_not_sent)
{
    auto [ct, m, body] = setup(STRAIGHT4, 10);
    ct.unit_count = ct.unit_limit;   // the team is full
    CHECK_EQ(splitting::decide(ct, m, body, 10, policy::NORMAL), 0);
}

PT_TEST(splitting__test_unknown_tail_still_splits_by_rule1)
{
    // rule 1 needs no tail; rule E's T is 0 with an unknown tail
    auto [ct, m, body] = setup(COIL5, 100, {{13, 10}});
    std::vector<int> tiles = body.tiles;
    tiles[0] = -1;
    CHECK_EQ(splitting::tail_pearls(m, tiles, 100, 2), 0);
    body.tiles = tiles;
    CHECK_EQ(splitting::decide(ct, m, body, 100, policy::NORMAL), 2);
}

PT_TEST(splitting__test_candidate_sources)
{
    mapping::Map m(20, 20);
    const int i = m.idx(3, 3);
    const std::size_t u = static_cast<std::size_t>(i);
    m.pearl[u] = 1;
    m.last_seen[u] = 97;                                // seen 3 rounds ago: counts
    CHECK(splitting::is_candidate(m, i, 100, 100));
    m.last_seen[u] = 96;                                // 4 rounds ago: too old
    CHECK(!splitting::is_candidate(m, i, 100, 100));
    m.pearl[u] = 0;
    m.next_spawn[u] = 102;                              // spawns by arrival round 102
    CHECK(splitting::is_candidate(m, i, 100, 102));
    CHECK(!splitting::is_candidate(m, i, 100, 101));
    m.next_spawn[u] = 99;                               // came due while out of view
    m.last_seen[u] = 90;
    CHECK(splitting::is_candidate(m, i, 100, 100));
}

PT_TEST(splitting__test_tail_pearls_blocked_by_the_parent)
{
    // the pearl sits on the parent's own body tile: the child can't count it
    auto [ct, m, body] = setup(COIL5, 100);
    const int i = m.idx(11, 11);
    m.pearl[static_cast<std::size_t>(i)] = 1;
    m.last_seen[static_cast<std::size_t>(i)] = 100;
    CHECK_EQ(splitting::tail_pearls(m, body.tiles, 100, 2), 0);
}

PT_TEST(splitting__test_head_pearls_counts_a_free_step_sprint)
{
    // 3 free steps
    auto [ct, m, body] = setup(column(9), 10, {{10, 9}, {10, 7}});
    CHECK_EQ(splitting::head_pearls(m, body.tiles, m.idx(10, 10), 10, 9), 2);
}

// ---- rule 1 is unconditional: no child-task ray gate (spec 2026-10-06-child-task revision 5) ----

PT_TEST(splitting__rule1_splits_when_no_sure_ray_hits_the_child)
{
    // the edge between the parent's tail (10, 11) and the child (10, 12) made unknown, and the head's N ray cut by
    // kelp: no sure ray, but the split still happens (the TASK word just isn't sent); no "SPLIT noray" log
    auto [ct, m, body] = setup(STRAIGHT4, 10);
    m.edge[static_cast<std::size_t>(m.idx(10, 11) * 4 + mapping::S)] = 0;
    m.set_edge(m.idx(10, 10), mapping::N, 2, -1);
    CHECK_EQ(childtask::ray_hits_child(m, body.tiles, 2, 10), 0);
    config::DEBUG = true;
    CHECK_EQ(splitting::decide(ct, m, body, 10, policy::NORMAL), 2);
    for (const auto& l : ct.logs) CHECK(l.rfind("SPLIT noray", 0) != 0);
}
