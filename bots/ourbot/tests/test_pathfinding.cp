// Hand tests for pathfinding (Task 14): astar_toward takes a callable goal, so it has no golden case
// (no_cases.txt). The tests of tests/test_pathfinding.py, then a table of Python's own answers on seeded
// random boards (astar_toward_table.inc, from tools/cppport/gen_astar_toward_table.py).
#include "check.hh"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <memory>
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
    Map z;                                                 // 0x0 (Map(0, 0) raises, FOUND.md mapping #3)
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

// Search.run's call order (spec §6.2) against Python's on 300 seeded random boards: 3 queries in a row on
// one Search, each with a goal and a cross that turn True on their k-th call (or never, or None) and a
// max_dist. The log of every goal call (1, idx, t) and cross call (2, cur, nxt), each found, the final
// order, queue, unseen_skipped and every reached tile's dist / first / parent is hashed (FNV-1a) in both
// languages (search_run_table.inc, from tools/cppport/gen_search_run_table.py).
// Spec 2026-10-08-spawn-tiebreak: 53 rows' hashes are the C++ run's, not Python's. All are weighted searches (no
// VirtualBody, not known_only) whose goal is found mid-layer: the C++ run finishes that layer before returning, so
// the order / queue snapshot after it holds tiles Python adds on its next call, and a later query's cross is not asked
// about edges out of them (9 rows). Checked when re-baselined: with the layer finish off all 300 rows match Python;
// with it on, every search run to completion has the same order / dist / first / parent / unseen_skipped. The
// boards have no spawn timers, so the tiebreak itself changes no parent here.
namespace {
struct RunRow {
    int w, h;
    std::vector<int> kelp;
    int open_pct, open_seed;
    std::vector<int> portals, occ, body;
    int start;
    std::vector<int> reserved;
    bool has_vb;
    std::vector<int> vb;
    bool known_only, portals_flag;
    std::vector<int> avoid;
    int max_age;
    bool has_avoid;
    std::vector<int> queries;
    std::uint64_t want;
};
const std::vector<RunRow> run_rows = {
#include "search_run_table.inc"
};
bool opens(int slot, int pct, int seed)
{
    const std::uint32_t v = static_cast<std::uint32_t>(slot) * 2654435761u + static_cast<std::uint32_t>(seed);
    return static_cast<int>(v % 100u) < pct;
}
std::uint64_t fnv(const std::vector<int>& seq)
{
    std::uint64_t h = 1469598103934665603ull;
    for (int x : seq) h = (h ^ static_cast<std::uint32_t>(x)) * 1099511628211ull;
    return h;
}
pathfinding::Goal nth_true(int k, std::vector<int>& log, int tag)
{
    auto calls = std::make_shared<int>(0);
    return [k, &log, tag, calls](int a, int b) {
        log.insert(log.end(), {tag, a, b});
        return ++*calls == k;
    };
}
}  // namespace

TEST(pathfinding_search_run_call_order_matches_python_on_random_boards) {
    int bad = 0;
    for (const RunRow& r : run_rows) {
        Map m = make(r.w, r.h);
        const int n = m.n;
        for (int s = 0; s < 4 * n; ++s)
            if (opens(s, r.open_pct, r.open_seed)) m.set_edge(s / 4, s % 4, 1, -1);
        for (int s : r.kelp) m.set_edge(s / 4, s % 4, 2, -1);
        for (std::size_t i = 0; i + 2 < r.portals.size(); i += 3) {
            m.set_edge(r.portals[i] / 4, r.portals[i] % 4, 3, r.portals[i + 2]);
            if (r.portals[i + 1] >= 0) m.set_edge(r.portals[i + 1] / 4, r.portals[i + 1] % 4, 3, r.portals[i + 2]);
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
        // spec 2026-10-09-queen-seen-portals: without portals, Search now follows a linked portal whose exit is seen
        // this round (round 1, every tile here). Python's table predates that rule, so each such exit with no dragon
        // on it is made last seen in round 0 (Search reads last_seen only for dragons and, now, portal exits). An
        // exit holding a dragon keeps its own last_seen: seen now, the dragon blocks the step either way.
        if (!r.portals_flag)
            for (int sl = 0; sl < 4 * n; ++sl) {
                const int x = m.nbr[static_cast<std::size_t>(sl)];
                if (m.edge[static_cast<std::size_t>(sl)] == 3 && x >= 0 && m.occ[static_cast<std::size_t>(x)] == 0)
                    m.last_seen[static_cast<std::size_t>(x)] = 0;
            }
        const pathfinding::VirtualBody vb(r.vb);
        const std::set<int> avoid(r.avoid.begin(), r.avoid.end());
        pathfinding::Search s(m, r.start, 1, r.max_age, r.has_vb ? &vb : nullptr, r.known_only,
                              r.has_avoid ? &avoid : nullptr, r.portals_flag);
        std::vector<int> seq;
        for (std::size_t q = 0; q + 2 < r.queries.size(); q += 3) {
            std::vector<int> log;
            const int gk = r.queries[q], ck = r.queries[q + 1], md = r.queries[q + 2];
            s.run(gk >= 0 ? nth_true(gk, log, 1) : pathfinding::Goal{}, md,
                  ck >= 0 ? nth_true(ck, log, 2) : pathfinding::Cross{});
            seq.insert(seq.end(), log.begin(), log.end());
            seq.push_back(-7);
            seq.push_back(s.found);
        }
        seq.insert(seq.end(), s.order.begin(), s.order.end());
        seq.push_back(-10);
        seq.insert(seq.end(), s.queue.begin(), s.queue.end());
        seq.push_back(-11);
        seq.push_back(s.unseen_skipped ? 1 : 0);
        for (int idx : s.order) {
            const auto [p, d] = s.parent.get(idx);
            seq.insert(seq.end(), {s.dist.get(idx), s.first.get(idx), p, d});
        }
        if (fnv(seq) != r.want) ++bad;
    }
    CHECK_EQ(bad, 0);
    CHECK_EQ(run_rows.size(), static_cast<std::size_t>(300));
}

// pathfinding.py:57-74 with idx -1 (Python list indexing wraps to the last tile). Expected values printed by
// CPython on the same Map: (-1,t=1) False, (-1,t=3) True, (24,t=1) False; occ[24] set -> False; out of range raises.
TEST(pathfinding_can_enter_negative_idx_wraps_like_python) {
    Map m(5, 5);
    m.self_seq[24] = 3;
    m.head_seq = 5;
    m.my_length = 4;
    CHECK(!pathfinding::can_enter(m, -1, 1, 10));
    CHECK(pathfinding::can_enter(m, -1, 3, 10));
    CHECK(!pathfinding::can_enter(m, 24, 1, 10));
    m.occ[24] = 7;
    m.last_seen[24] = 10;
    CHECK(!pathfinding::can_enter(m, -1, 3, 10));
    for (int bad : {-26, 25}) {
        bool threw = false;
        try { pathfinding::can_enter(m, bad, 3, 10); } catch (const std::out_of_range&) { threw = true; }
        CHECK(threw);
    }
    m.occ[24] = 0;
    m.reserved = {-1};                       // m.reserved sees the raw idx
    CHECK(!pathfinding::can_enter(m, -1, 3, 10));
}

// Spec 2026-10-07-queen-room-allies: can_enter's allies_open. A tile of our team seen within max_age blocks
// without it and not with it; an enemy tile blocks either way; a stale sighting never blocked; m.reserved and our
// own body still block with it.
TEST(pathfinding_can_enter_allies_open_lets_only_allies_through) {
    Map m = make();
    m.my_team = 0;
    const int ally = m.idx(3, 3), enemy = m.idx(6, 6), stale = m.idx(1, 8);
    m.occ[static_cast<std::size_t>(ally)] = static_cast<int>(mapping::pack_occ(0, 0, 0, 7));
    m.occ[static_cast<std::size_t>(enemy)] = static_cast<int>(mapping::pack_occ(1, 0, 0, 9));
    m.occ[static_cast<std::size_t>(stale)] = static_cast<int>(mapping::pack_occ(0, 1, 2, 8));
    m.last_seen[static_cast<std::size_t>(stale)] = 0;          // seen last round; now = 1, max_age 0
    CHECK(!pathfinding::can_enter(m, ally, 1, 1));
    CHECK(pathfinding::can_enter(m, ally, 1, 1, 0, nullptr, true));
    CHECK(!pathfinding::can_enter(m, enemy, 1, 1));
    CHECK(!pathfinding::can_enter(m, enemy, 1, 1, 0, nullptr, true));
    CHECK(pathfinding::can_enter(m, stale, 1, 1));
    CHECK(pathfinding::can_enter(m, stale, 1, 1, 0, nullptr, true));
    CHECK(!pathfinding::can_enter(m, stale, 1, 1, 1));         // max_age 1: the stale ally blocks again
    CHECK(pathfinding::can_enter(m, stale, 1, 1, 1, nullptr, true));
    m.my_team = 1;                                             // the team bit decides, not the id
    CHECK(!pathfinding::can_enter(m, ally, 1, 1, 0, nullptr, true));
    CHECK(pathfinding::can_enter(m, enemy, 1, 1, 0, nullptr, true));
    m.my_team = 0;
    m.reserved = {ally};
    CHECK(!pathfinding::can_enter(m, ally, 1, 1, 0, nullptr, true));
    m.reserved.clear();
    const pathfinding::VirtualBody vb(std::vector<int>{m.idx(3, 2), ally});   // our own body on the ally tile
    CHECK(!pathfinding::can_enter(m, ally, 1, 1, 0, &vb, true));
}

// Search's allies_open: run() (inlined occupancy test) and _expand_start (through can_enter) both pass through a
// ring of allies round the start; without it, or with enemies in the ring, the start is boxed.
TEST(pathfinding_search_allies_open_runs_through_allies) {
    for (int team : {0, 1}) {
        Map m = make();
        m.my_team = 0;
        const int s = m.idx(5, 5);
        for (int d = 0; d < 4; ++d)
            m.occ[static_cast<std::size_t>(nb(m, s, d))] = static_cast<int>(mapping::pack_occ(team, 0, d, 20 + d));
        const bool through = team == 0;
        pathfinding::Search plain(m, s, 1);
        plain.run();
        CHECK_EQ(plain.dist.size(), static_cast<std::size_t>(1));
        CHECK(!plain.allies_open);
        pathfinding::Search open(m, s, 1, 0, nullptr, false, nullptr, true, true);
        open.run();
        CHECK_EQ(open.dist.size(), static_cast<std::size_t>(through ? m.n : 1));
        const std::set<int> far{m.idx(0, 0)};                   // a truthy avoid_first: _expand_start runs
        pathfinding::Search first(m, s, 1, 0, nullptr, false, &far, true, true);
        CHECK_EQ(first.dist.size(), static_cast<std::size_t>(through ? 5 : 1));
        for (int d = 0; d < 4; ++d) CHECK_EQ(first.dist.contains(nb(m, s, d)), through);
        pathfinding::Search first_plain(m, s, 1, 0, nullptr, false, &far, true);
        CHECK_EQ(first_plain.dist.size(), static_cast<std::size_t>(1));
    }
}
