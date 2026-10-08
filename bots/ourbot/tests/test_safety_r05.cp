// Hand tests for the safety pieces of the queen defense rework (spec docs/specs/2026-10-06-defense-r05.md):
// - reach_steps (§3): the step an enemy sprint first enters a tile, 0 when it can't; _can_reach is reach_steps > 0,
//   checked against reach_set (an independent search) and a plain BFS on every tile of a few boards;
// - in_view_box (§3): the wrapped 7x7 box, now public.
// The certain_death (§2, R0.5) tests moved with the mask to tests/pt_certaintrap.cp (certaintrap::tiles).
#include "check.hh"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"
#include <set>
#include <vector>

using namespace pt;

namespace {
constexpr int NOW = 1;

int steps(const mapping::Map& m, XY h, XY idx, int length, const std::vector<XY>& post = {})
{
    const std::vector<int> t = tiles(m, post);
    return safety::reach_steps(m, m.idx(h.first, h.second), m.idx(idx.first, idx.second), length,
                               std::set<int>(t.begin(), t.end()), NOW);
}

// Fewest steps from h to idx (<= SPRINT_ATTACK_MAX_STEPS) never walking through blocked or a dragon seen this round
// (idx itself may be either), 0 if none: reach_steps for a dragon long enough that every step is free.
int plain_bfs(const mapping::Map& m, int h, int idx, const std::set<int>& blocked)
{
    if (h == idx) return 0;
    std::set<int> seen{h};
    std::vector<int> layer{h};
    for (int j = 1; j <= hp::SPRINT_ATTACK_MAX_STEPS; ++j) {
        std::vector<int> nxt;
        for (int t : layer) {
            for (int d = 0; d < 4; ++d) {
                const int n = m.nbr[static_cast<std::size_t>(t * 4 + d)];
                if (n < 0) continue;
                if (n == idx) return j;
                if (seen.count(n) || blocked.count(n) || (m.occ[static_cast<std::size_t>(n)] != 0
                                                          && m.last_seen[static_cast<std::size_t>(n)] == NOW))
                    continue;
                seen.insert(n);
                nxt.push_back(n);
            }
        }
        layer = std::move(nxt);
    }
    return 0;
}
}  // namespace

// --- reach_steps ------------------------------------------------------------------

PT_TEST(safety_r05__reach_steps_counts_the_step_that_enters_the_tile)
{
    mapping::Map m = see_all(blank(20, 20));
    CHECK_EQ(steps(m, {5, 4}, {5, 5}, 2), 1);
    CHECK_EQ(steps(m, {6, 4}, {5, 5}, 3), 2);      // round a corner
    CHECK_EQ(steps(m, {5, 0}, {5, 5}, 10), 5);     // the furthest step
    CHECK_EQ(steps(m, {5, 19}, {5, 1}, 3), 2);     // across the board edge: (5, 0) then (5, 1)
    // our body in the way: 3 straight, 5 round it
    CHECK_EQ(steps(m, {5, 2}, {5, 5}, 6), 3);
    CHECK_EQ(steps(m, {5, 2}, {5, 5}, 6, {{5, 3}}), 5);
    // idx itself in post_set is still entered
    CHECK_EQ(steps(m, {5, 2}, {5, 5}, 6, {{5, 5}}), 3);
}

PT_TEST(safety_r05__reach_steps_zero_when_it_cannot)
{
    mapping::Map m = see_all(blank(20, 20));
    CHECK_EQ(steps(m, {5, 5}, {5, 5}, 10), 0);     // its own tile is no sprint
    CHECK_EQ(steps(m, {5, 19}, {5, 5}, 10), 0);    // 6 steps
    CHECK_EQ(steps(m, {5, 3}, {5, 5}, 2), 0);      // can't pay for step 2
    CHECK_EQ(steps(m, {5, 2}, {5, 5}, 4, {{5, 3}}), 0);   // round the body costs 4
    hp::SPRINT_ATTACK_MAX_STEPS = 6;
    CHECK_EQ(steps(m, {5, 19}, {5, 5}, 10), 6);
    m.set_edge(m.idx(5, 4), S, 2, -1);              // kelp
    CHECK_EQ(steps(m, {5, 4}, {5, 5}, 2), 0);
}

PT_TEST(safety_r05__reach_steps_agrees_with_can_reach_and_reach_set)
{
    // a kelp wall, our body and a dragon seen this round; every tile, several lengths and heads
    mapping::Map m = see_all(blank(16, 16));
    m.my_team = 0;
    for (int y = 3; y < 9; ++y) m.set_edge(m.idx(7, y), E, 2, -1);
    m.occ[static_cast<std::size_t>(m.idx(4, 6))] = static_cast<int>(mapping::pack_occ(1, 0, 0, 3));
    m.pearl[static_cast<std::size_t>(m.idx(6, 4))] = 1;
    const std::vector<int> body = tiles(m, std::vector<XY>{{5, 7}, {5, 8}, {6, 8}});
    const std::set<int> post(body.begin(), body.end());
    int reached = 0, missed = 0;
    for (const XY& h : std::vector<XY>{{5, 5}, {8, 5}, {6, 9}}) {
        const int hi = m.idx(h.first, h.second);
        for (int length : {2, 3, 4, 5, 9, 40}) {
            const std::set<int> rs = safety::reach_set(m, hi, length, post, NOW);
            for (int idx = 0; idx < m.n; ++idx) {
                const int s = safety::reach_steps(m, hi, idx, length, post, NOW);
                CHECK(s >= 0 && s <= hp::SPRINT_ATTACK_MAX_STEPS);
                CHECK_EQ(s > 0, safety::_can_reach(m, hi, idx, length, post, NOW));
                CHECK_EQ(s > 0, rs.count(idx) != 0);
                if (length == 40) CHECK_EQ(s, plain_bfs(m, hi, idx, post));   // 10 free steps: every step free
                (s > 0 ? reached : missed) += 1;
            }
        }
    }
    CHECK(reached > 0 && missed > 0);
}

// --- in_view_box ------------------------------------------------------------------

PT_TEST(safety_r05__in_view_box_is_the_wrapped_7x7_box)
{
    const mapping::Map m(20, 20);
    const int c = m.idx(10, 10);
    CHECK(safety::in_view_box(m, c, c));
    CHECK(safety::in_view_box(m, c, m.idx(13, 13)));      // corner of the box
    CHECK(safety::in_view_box(m, c, m.idx(7, 13)));
    CHECK(!safety::in_view_box(m, c, m.idx(14, 10)));     // one past
    CHECK(!safety::in_view_box(m, c, m.idx(10, 6)));
    CHECK(safety::in_view_box(m, m.idx(1, 1), m.idx(18, 19)));   // across both board edges
    CHECK(!safety::in_view_box(m, m.idx(1, 1), m.idx(16, 1)));
    CHECK(safety::in_view_box(m, m.idx(18, 19), m.idx(1, 1)));   // symmetric
}
