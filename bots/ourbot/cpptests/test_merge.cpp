// Hand tests for merge (Task 23) on what the golden cases don't reach (walk and walk_dir have one case each,
// suicide_now three, none with DEBUG on):
// - walk_dir's early returns (head < 0, no body, already within 1), the vision / adjacent goal, and the
//   wrapped Chebyshev distance across both map edges;
// - suicide_now's hear-then-check order and its DEBUG "MERGE suicide" line;
// - walk's None / too-old / not-longer targets, and its DEBUG "MERGE walk" line before the MOVE.
// Expected values were printed by the Python reference (merge.py at v22) on the same boards (trapboard
// see_all(blank(16, 16, now=450)), tests/conftest.py's FakeCt; FakeCt keeps logs in ct.logs, the C++
// helper prints them as "LOG ...").
#include "check.hpp"
#include "communication.hpp"
#include "config.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "merge.hpp"
#include "pathfinding.hpp"
#include "safety.hpp"
#include <iostream>
#include <optional>
#include <sstream>
#include <string>
#include <tuple>
#include <vector>

namespace {
constexpr int NOW = 450;
mapping::Map board()
{
    safety::clear_cache();
    pathfinding::clear_cache();
    mapping::Map m(16, 16);
    m.last_seen.assign(static_cast<std::size_t>(m.n), NOW);
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    for (int i = 0; i < m.n; ++i)
        for (int d = 0; d < 4; ++d) m.set_edge(i, d, 1, -1);
    return m;
}
unswbc::Controller fake_ct()
{
    unswbc::Controller ct(5, unswbc::Team('A'), unswbc::Direction('N'), unswbc::Vision(), 10);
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
std::vector<int> body_of(const mapping::Map& m) { return {m.idx(5, 7), m.idx(5, 6), m.idx(5, 5)}; }
}  // namespace

TEST(merge_walk_dir_edges_and_wrap)
{
    mapping::Map m = board();
    const std::vector<int> body = body_of(m);
    const int head = m.idx(5, 5);
    CHECK_EQ(merge::walk_dir(m, body, -1, NOW, 9, 9), -1);
    CHECK_EQ(merge::walk_dir(m, {}, head, NOW, 9, 9), -1);
    CHECK_EQ(merge::walk_dir(m, body, head, NOW, 6, 6), -1);      // already within 1
    CHECK_EQ(merge::walk_dir(m, body, head, NOW, 7, 5), 1);       // in vision: walk next to it
    m = board();
    CHECK_EQ(merge::walk_dir(m, body, head, NOW, 5, 14), 0);      // 9 south = 7 north on 16 rows: go N
    m = board();
    CHECK_EQ(merge::walk_dir(m, body, m.idx(1, 5), NOW, 14, 5), 3);   // across the west edge
    m = board();
    CHECK_EQ(merge::walk_dir(m, {m.idx(5, 7), m.idx(5, 8), m.idx(5, 9)}, m.idx(5, 9), NOW, 5, 0), 2);
}

TEST(merge_suicide_now_hears_then_checks)
{
    const bool debug = config::DEBUG;
    config::DEBUG = true;
    using Msgs = std::vector<std::tuple<int, int, int>>;
    using Best = std::optional<std::tuple<int, int, int, int>>;
    const std::vector<std::tuple<Msgs, bool, std::string, Best>> rows = {
        {{{7, 5, 9}}, true, "LOG MERGE suicide 450 3\n", std::make_tuple(7, 5, 9, NOW)},
        {{{9, 5, 9}}, false, "", std::make_tuple(9, 5, 9, NOW)},
        {{{7, 5, 3}}, false, "", std::nullopt},
        {{}, false, "", std::nullopt}};
    for (const auto& [msgs, want, text, best] : rows) {
        const mapping::Map m = board();
        communication::merge_target.best.reset();
        intel::board.merge_msgs = msgs;
        unswbc::Controller ct = fake_ct();
        bool r = false;
        const std::string out = captured([&] { r = merge::suicide_now(ct, m, NOW); });
        CHECK_EQ(r, want);
        CHECK_EQ(out, text);
        CHECK(communication::merge_target.best == best);
    }
    intel::board.merge_msgs.clear();
    communication::merge_target.best.reset();
    config::DEBUG = debug;
}

TEST(merge_walk_targets_and_debug_line)
{
    const bool debug = config::DEBUG;
    config::DEBUG = true;
    using Best = std::optional<std::tuple<int, int, int, int>>;
    const std::vector<std::tuple<Best, bool, std::string>> rows = {
        {std::nullopt, false, ""},
        {std::make_tuple(5, 14, 9, NOW), true, "LOG MERGE walk 450 5 14 0\nMOVE N\n"},
        {std::make_tuple(6, 6, 9, NOW), false, ""},          // within 1: walk_dir -1
        {std::make_tuple(5, 14, 9, NOW - 8), false, ""},     // older than MERGE_TARGET_MAX_AGE
        {std::make_tuple(5, 14, 3, NOW), false, ""}};        // not longer than us
    for (const auto& [best, want, text] : rows) {
        const mapping::Map m = board();
        communication::merge_target.best = best;
        unswbc::Controller ct = fake_ct();
        bool r = false;
        const std::string out = captured([&] { r = merge::walk(ct, m, body_of(m), m.idx(5, 5), NOW); });
        CHECK_EQ(r, want);
        CHECK_EQ(out, text);
    }
    communication::merge_target.best.reset();
    config::DEBUG = debug;
}
