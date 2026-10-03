// Hand tests for pathfinding (Task 14): astar_toward takes a callable goal, so it has no golden case
// (no_cases.txt). The tests of tests/test_pathfinding.py, then a table of Python's own answers on seeded
// random boards (astar_toward_table.inc, from tools/cppport/gen_astar_toward_table.py).
#include "check.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include <algorithm>
#include <cstdlib>
#include <stdexcept>
#include <set>
#include <vector>

using mapping::Map;
using pathfinding::astar_toward;
using pathfinding::torus_dist;

namespace {
constexpr int N = 0, E = 1, S = 2;

Map make(int w = 10, int h = 10)
{
    Map m(w, h);
    m.last_seen.assign(static_cast<std::size_t>(m.n), 1);
    return m;
}
int nb(const Map& m, int idx, int d) { return m.nbr[static_cast<std::size_t>(idx * 4 + d)]; }
}  // namespace

// test_astar_toward_reaches_goal_on_open_board
TEST(pathfinding_astar_toward_reaches_goal_on_open_board) {
    Map m = make(20, 20);
    const int s = m.idx(2, 5), t = m.idx(10, 5);           // 8 east, 12 west
    CHECK_EQ(astar_toward(m, s, t, 1, [t](int i) { return i == t; }, 1000), E);
    CHECK_EQ(astar_toward(m, -1, t, 1, [t](int i) { return i == t; }, 1000), -1);
    CHECK_EQ(astar_toward(m, s, -1, 1, [](int) { return false; }, 1000), -1);
}

// test_astar_toward_tiny_cap_still_steps_closer
TEST(pathfinding_astar_toward_tiny_cap_still_steps_closer) {
    Map m = make(20, 20);
    const int s = m.idx(2, 2), t = m.idx(12, 9);
    for (int cap : {2, 3, 5}) {
        const int d = astar_toward(m, s, t, 1, [t](int i) { return i == t; }, cap);
        CHECK(d >= 0 && torus_dist(m, nb(m, s, d), t) < torus_dist(m, s, t));
    }
    CHECK_EQ(astar_toward(m, s, t, 1, [t](int i) { return i == t; }, 1), -1);     // only the start expanded
}

// test_astar_toward_respects_avoid_first
TEST(pathfinding_astar_toward_respects_avoid_first) {
    Map m = make(20, 20);
    const int s = m.idx(2, 5), t = m.idx(10, 5);
    const std::set<int> avoid{nb(m, s, E)};
    const int d = astar_toward(m, s, t, 1, [t](int i) { return i == t; }, 1000, &avoid);
    CHECK(d == N || d == S);
    const std::set<int> none;                              // an empty set is falsy: no avoid
    CHECK_EQ(astar_toward(m, s, t, 1, [t](int i) { return i == t; }, 1000, &none), E);
}

// test_astar_toward_walled_off_target_gives_partial_step
TEST(pathfinding_astar_toward_walled_off_target_gives_partial_step) {
    Map m = make(20, 20);
    const int t = m.idx(10, 5);
    for (int d = 0; d < 4; ++d) m.set_edge(t, d, 2, -1);
    const int s = m.idx(2, 5);
    CHECK_EQ(astar_toward(m, s, t, 1, [t](int i) { return i == t; }, 50), E);          // cap hit: closest so far
    CHECK_EQ(astar_toward(m, s, t, 1, [t](int i) { return i == t; }, 1000000), E);     // open set empties: same
}

// test_astar_toward_boxed_in_start_is_minus_one
TEST(pathfinding_astar_toward_boxed_in_start_is_minus_one) {
    Map m = make();
    const int s = m.idx(0, 0), t = m.idx(5, 5);
    for (int d = 0; d < 4; ++d) m.set_edge(s, d, 2, -1);
    CHECK_EQ(astar_toward(m, s, t, 1, [t](int i) { return i == t; }, 100), -1);
}

// Edge cases from the docstring: the goal is never checked on the start; max_nodes <= 1 gives -1; the
// own-body test is `>= t` (the neck blocks the first step); a 0-wide map raises like Python's % / //.
TEST(pathfinding_astar_toward_edge_cases) {
    Map m = make();
    const int s = m.idx(4, 4), t = m.idx(8, 4);
    int calls_on_start = 0;
    astar_toward(m, s, t, 1, [&](int i) { calls_on_start += (i == s); return false; }, 30);
    CHECK_EQ(calls_on_start, 0);
    CHECK_EQ(astar_toward(m, s, t, 1, [](int) { return true; }, 0), -1);
    CHECK_EQ(astar_toward(m, s, t, 1, [](int) { return true; }, 1), -1);
    CHECK_EQ(astar_toward(m, s, t, 1, [](int) { return true; }, 2), E);   // first popped neighbour: deeper, f smallest
    // our neck east of the head: E is blocked at step 1, so the answer goes round
    m.self_seq[static_cast<std::size_t>(s)] = 1;
    m.self_seq[static_cast<std::size_t>(nb(m, s, E))] = 0;
    m.head_seq = 1;
    m.my_length = 2;
    const int d = astar_toward(m, s, t, 1, [t](int i) { return i == t; }, 1000);
    CHECK(d == N || d == S);
    Map z(0, 0, true);                                     // lazy: an eager 0-wide Map raises (FOUND.md mapping #3)
    bool threw = false;
    try { astar_toward(z, 0, 0, 1, [](int) { return false; }, 5); } catch (const std::domain_error&) { threw = true; }
    CHECK(threw);
}

// Python's answers on 400 seeded random boards (kelp, linked portals, dragons seen now or a round ago,
// our body, a reserved ring, avoid_first, caps 0..10^6), with the merge-walk goal cheb(idx, target) <= reach.
namespace {
struct Row {
    int w, h, start, target, reach, max_nodes;
    bool has_avoid;
    std::vector<int> avoid, kelp, portals, occ, body, reserved;
    int want;
};
const std::vector<Row> rows = {
#include "astar_toward_table.inc"
};
int cheb(int w, int h, int a, int b)
{
    const int dx = std::abs(a % w - b % w), dy = std::abs(a / w - b / w);
    return std::max(std::min(dx, w - dx), std::min(dy, h - dy));
}
}  // namespace

TEST(pathfinding_astar_toward_matches_python_on_random_boards) {
    int bad = 0;
    for (const Row& r : rows) {
        Map m = make(r.w, r.h);
        for (int slot : r.kelp) m.set_edge(slot / 4, slot % 4, 2, -1);
        for (std::size_t i = 0; i + 2 < r.portals.size(); i += 3) {
            m.set_edge(r.portals[i] / 4, r.portals[i] % 4, 3, r.portals[i + 2]);
            m.set_edge(r.portals[i + 1] / 4, r.portals[i + 1] % 4, 3, r.portals[i + 2]);
        }
        for (int o : r.occ) {
            m.occ[static_cast<std::size_t>(o / 2)] = static_cast<int>(mapping::pack_occ(1, 0, 0, 7));
            m.last_seen[static_cast<std::size_t>(o / 2)] = o % 2;
        }
        const int L = static_cast<int>(r.body.size());
        for (int k = 0; k < L; ++k) m.self_seq[static_cast<std::size_t>(r.body[static_cast<std::size_t>(k)])] = L - 1 - k;
        m.head_seq = L ? L - 1 : 0;
        m.my_length = L;
        m.reserved = std::set<int>(r.reserved.begin(), r.reserved.end());
        const std::set<int> avoid(r.avoid.begin(), r.avoid.end());
        const int w = r.w, h = r.h, target = r.target, reach = r.reach;
        const auto goal = [=](int i) { return target >= 0 && cheb(w, h, i, target) <= reach; };
        const int got = astar_toward(m, r.start, r.target, 1, goal, r.max_nodes, r.has_avoid ? &avoid : nullptr);
        if (got != r.want) ++bad;
        CHECK_EQ(got, r.want);
    }
    CHECK_EQ(bad, 0);
    CHECK_EQ(rows.size(), static_cast<std::size_t>(400));
}
