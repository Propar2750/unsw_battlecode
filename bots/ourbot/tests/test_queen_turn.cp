// Hand tests for queen_turn (Task 26) on what the golden cases don't reach:
// - _idle's `(heading + k) & 3` order with every heading (the recorded cases face N),
//   _idle's spare/first-pass rule with every heading, and the DEBUG IDLE line;
// - _least_risky's tie order (first legal of N, E, S, W), no tiles -> legal[0], head -1 -> -1;
// - _split_safe's tiles[k:-1] slice with k at and past the end.
// Expected values were printed by the Python reference (queen_turn.py at v22) on the same boards
// (trapboard.see_all(blank(16, 16, now=7)), no body on the board) with tests/conftest.py's FakeCt (length 3).
#include "actions.hpp"
#include "check.hh"
#include "config.hpp"
#include "helper.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "portalprobe.hpp"
#include "queen_turn.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
#include "pt_fake.hh"
#include <iostream>
#include <sstream>
#include <string>
#include <tuple>
#include <vector>

namespace {
constexpr int NOW = 7;

mapping::Map open_board()
{
    mapping::Map m(16, 16);
    m.last_seen.assign(static_cast<std::size_t>(m.n), NOW);
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    for (int i = 0; i < m.n; ++i)
        for (int d = 0; d < 4; ++d) m.set_edge(i, d, 1, -1);
    m.my_team = 0;
    return m;
}
void fresh()
{
    safety::clear_cache();
    pathfinding::clear_cache();
    portalprobe::probe.reset();
    actions::take();
}
unswbc::Controller fake_ct()
{
    unswbc::Controller ct(0, unswbc::Team('A'), unswbc::Direction('N'), unswbc::Vision(), 10);
    ct.head.position = unswbc::Position(5, 5);
    ct.length = 3;
    return ct;
}
template <class F> std::string captured(F f)
{
    std::ostringstream buf;
    std::streambuf* old = std::cout.rdbuf(buf.rdbuf());
    try {
        f();
    } catch (...) {
        std::cout.rdbuf(old);
        throw;
    }
    std::cout.rdbuf(old);
    return buf.str();
}
const char* const DIR_TEXT[4] = {"N", "E", "S", "W"};
std::string idle_out(int d) { return "LOG IDLE 7 " + std::to_string(d) + "\nMOVE " + DIR_TEXT[d] + "\n"; }
}  // namespace

TEST(queen_turn_idle_orders_with_every_heading)
{
    const bool debug = config::DEBUG;
    config::DEBUG = true;
    // (heading, kelped dirs, Python's step)
    const std::vector<std::tuple<int, std::vector<int>, int>> rows = {
        {0, {}, 0}, {0, {0}, 1}, {0, {0, 1}, 3}, {1, {}, 1}, {1, {1}, 2}, {1, {1, 2}, 0},
        {2, {}, 2}, {2, {2}, 3}, {2, {2, 3}, 1}, {3, {}, 3}, {3, {3}, 0}, {3, {3, 0}, 2}};
    for (const auto& [heading, kelp, want] : rows) {
        fresh();
        mapping::Map m = open_board();
        const int H = m.idx(5, 5);
        for (int d : kelp) m.set_edge(H, d, 2, -1);
        unswbc::Controller ct = fake_ct();
        bool r = false;
        const std::string out =
            captured([&] { r = queen_turn::_idle(ct, m, {m.idx(5, 6), H}, H, NOW, heading); });
        CHECK(r);
        CHECK_EQ(out, idle_out(want));
    }
    config::DEBUG = debug;
}

TEST(queen_turn_idle_spare_first_pass_with_every_heading)
{
    const bool debug = config::DEBUG;
    config::DEBUG = true;
    // pearl tiles (no pearl) on heading and right: left wins; on all three: the first spare (heading)
    const int spare_want[4] = {3, 0, 1, 2};
    for (int heading = 0; heading < 4; ++heading) {
        fresh();
        mapping::Map m = open_board();
        const int H = m.idx(5, 5);
        m.pearl_tiles.insert(m.nbr[static_cast<std::size_t>(H * 4 + heading)]);
        m.pearl_tiles.insert(m.nbr[static_cast<std::size_t>(H * 4 + ((heading + 1) & 3))]);
        unswbc::Controller ct = fake_ct();
        std::string out = captured([&] { CHECK(queen_turn::_idle(ct, m, {H}, H, NOW, heading)); });
        CHECK_EQ(out, idle_out(spare_want[heading]));
        m.pearl_tiles.insert(m.nbr[static_cast<std::size_t>(H * 4 + ((heading + 3) & 3))]);
        fresh();
        out = captured([&] { CHECK(queen_turn::_idle(ct, m, {H}, H, NOW, heading)); });
        CHECK_EQ(out, idle_out(heading));
    }
    config::DEBUG = debug;
}

TEST(queen_turn_least_risky_ties_and_edges)
{
    // (kelped dirs, with tiles, without tiles, head -1). Python: () 0 0 -1, (0,) 1 1 -1, (0,1) 2 2 -1, all -1 -1 -1
    const std::vector<std::tuple<std::vector<int>, int>> rows = {
        {std::vector<int>{}, 0}, {std::vector<int>{0}, 1}, {std::vector<int>{0, 1}, 2},
        {std::vector<int>{0, 1, 2, 3}, -1}};
    for (const auto& [kelp, want] : rows) {
        fresh();
        mapping::Map m = open_board();
        const int H = m.idx(5, 5);
        for (int d : kelp) m.set_edge(H, d, 2, -1);
        CHECK_EQ(queen_turn::_least_risky(m, {H}, H, NOW), want);
        CHECK_EQ(queen_turn::_least_risky(m, {}, H, NOW), want);
        CHECK_EQ(queen_turn::_least_risky(m, {H}, -1, NOW), -1);
    }
}

TEST(queen_turn_split_safe_slice_past_the_end)
{
    fresh();
    const mapping::Map m = open_board();
    const int H = m.idx(5, 5);
    const std::vector<int> tiles = {m.idx(5, 8), m.idx(5, 7), m.idx(5, 6), H};
    for (int k : {1, 2, 3, 9}) CHECK(queen_turn::_split_safe(m, tiles, H, k, NOW));   // Python: True for all
    CHECK(!queen_turn::_split_safe(m, {}, H, 1, NOW));
    CHECK(!queen_turn::_split_safe(m, {H}, -1, 1, NOW));
}

// Issue #9: the queen's first turn runs the planner too. A new process's world (pt::reset(): every global at its
// import-time value), a pearl two steps east, the queen facing north: v22's first_turn moved N ("first"); now
// the first call routes E.
TEST(queen_turn_first_call_of_a_fresh_process_plans_to_a_pearl)
{
    pt::reset();
    fresh();
    mapping::Map m = open_board();
    // #41: seen in this turn's round (open_board() is round 7, the call round 0): a sprint only walks tiles seen this
    // round, so the route planned no step and only moved by the step(dirs[0]) override #41 removes (spec
    // 2026-10-06-sprint-checks-41 §1-2). The assertions below are unchanged.
    m.last_seen.assign(static_cast<std::size_t>(m.n), 0);
    const int pearl = m.idx(7, 5);
    m.pearl[static_cast<std::size_t>(pearl)] = 1;
    m.pearl_tiles.insert(pearl);
    selfbody::SelfBody body;
    body.tiles = {m.idx(5, 7), m.idx(5, 6), m.idx(5, 5)};
    body.length = 3;
    unswbc::Controller ct = fake_ct();   // id 0 at (5, 5), facing N, length 3
    std::string r;
    const std::string out = captured([&] { r = queen_turn::execute_turn(ct, m, body, 0); });
    CHECK_EQ(r, std::string("route"));
    CHECK_EQ(out, std::string("MOVE E\n"));
    pt::reset();
    fresh();
}
