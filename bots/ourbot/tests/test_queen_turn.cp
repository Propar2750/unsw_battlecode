// Hand tests for queen_turn (Task 26) on what the golden cases don't reach:
// - _idle's `(heading + k) & 3` order with every heading (the recorded cases face N),
//   _idle's spare/first-pass rule with every heading, and the DEBUG IDLE line;
// - _least_risky's tie order (first legal of N, E, S, W), no tiles -> legal[0], head -1 -> -1;
// - _split_safe's tiles[k:-1] slice with k at and past the end;
// - the queen's room tiers (spec 2026-10-07-queen-room-tiers-distress) in _idle and fallback::_pick (C++ only).
// Expected values were printed by the Python reference (queen_turn.py at v22) on the same boards
// (trapboard.see_all(blank(16, 16, now=7)), no body on the board) with tests/conftest.py's FakeCt (length 3).
#include "actions.hpp"
#include "check.hh"
#include "config.hpp"
#include "fallback.hpp"
#include "helper.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "portalprobe.hpp"
#include "queen_turn.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
#include "pt_fake.hh"
#include <iostream>
#include <set>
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

// Spec 2026-10-07-queen-room-tiers-distress B3.6-7: _idle and fallback::_pick try the queen's room tiers 1, 2, 3.
// Plug board: open_board(), head H (5,5) facing N, tail (5,6). North of H a 2-tile corridor (5,4), (5,3), kelp W
// and E of it, plugged at (5,2) by a body tile of ours (team 0) or the enemy's; beyond it the open board. Kelp W of
// H; E of H (6,5) is open unless east_kelp. Step N: tier 1 walls the ally (DEAD_END, 1 tile), tier 2 runs through
// it (ROOM). Step E: ROOM at tier 1.
namespace {
mapping::Map plug_board(int team, bool east_kelp)
{
    mapping::Map m = open_board();
    for (int y = 3; y <= 4; ++y) {
        m.set_edge(m.idx(5, y), mapping::W, 2, -1);
        m.set_edge(m.idx(5, y), mapping::E, 2, -1);
    }
    m.occ[static_cast<std::size_t>(m.idx(5, 2))] = static_cast<int>(mapping::pack_occ(team, 0, mapping::N, 30));
    m.set_edge(m.idx(5, 5), mapping::W, 2, -1);
    if (east_kelp) m.set_edge(m.idx(5, 5), mapping::E, 2, -1);
    return m;
}
// every edge from a region tile to a tile outside it becomes kelp
void seal(mapping::Map& m, const std::set<int>& region)
{
    for (int t : region)
        for (int d = 0; d < 4; ++d) {
            const int n = m.nbr[static_cast<std::size_t>(t * 4 + d)];
            if (n >= 0 && region.count(n) == 0) m.set_edge(t, d, 2, -1);
        }
}
}  // namespace

TEST(queen_turn_idle_tier1_spare_beats_a_tier2_dir)
{
    const bool debug = config::DEBUG;
    config::DEBUG = true;
    unswbc::Controller ct = fake_ct();
    fresh();
    mapping::Map m = plug_board(0, false);
    const int H = m.idx(5, 5);
    const std::vector<int> tiles = {m.idx(5, 6), H};
    // E is an unspawned-pearl tile: the tier-1 spare beats N, which passes only at tier 2
    m.pearl_tiles.insert(m.idx(6, 5));
    CHECK_EQ(captured([&] { CHECK(queen_turn::_idle(ct, m, tiles, H, NOW, 0)); }), idle_out(1));
    // E kelped: nothing at tier 1, N at tier 2
    fresh();
    m = plug_board(0, true);
    CHECK_EQ(captured([&] { CHECK(queen_turn::_idle(ct, m, tiles, H, NOW, 0)); }), idle_out(0));
    // the plug is an enemy body: N passes only at tier 3, back through her own head tile and tail to the board
    fresh();
    m = plug_board(1, true);
    CHECK_EQ(captured([&] { CHECK(queen_turn::_idle(ct, m, tiles, H, NOW, 0)); }), idle_out(0));
    CHECK_EQ(std::get<0>(safety::_safety(m, tiles, {m.idx(5, 4)}, NOW, false, checks::Room::R2, policy::QUEEN, 2)),
             safety::DEAD_END);
    // and her tail sealed off too: no tier passes, nothing sent
    fresh();
    for (int d : {mapping::E, mapping::S, mapping::W}) m.set_edge(m.idx(5, 6), d, 2, -1);
    CHECK_EQ(captured([&] { CHECK(!queen_turn::_idle(ct, m, tiles, H, NOW, 0)); }), std::string());
    config::DEBUG = debug;
    fresh();
}

TEST(queen_turn_fallback_pick_tier_ladder)
{
    fresh();
    const int ROOM = safety::ROOM, TRAPPED = safety::DEAD_END;
    using P = std::tuple<int, int>;
    {
        // tier 1 first: E is ROOM at tier 1 and wins over N (first in dirs, ROOM only at tier 2)
        const mapping::Map m = plug_board(0, false);
        const int H = m.idx(5, 5);
        const std::vector<int> tiles = {m.idx(5, 6), H};
        CHECK(fallback::_pick(m, tiles, H, NOW, {0, 1, 3}, policy::QUEEN) == (P{1, ROOM}));
    }
    {
        // nothing at tier 1: N at tier 2; a normal dragon (no tiers) gets N as its roomiest dead end
        fresh();
        const mapping::Map m = plug_board(0, true);
        const int H = m.idx(5, 5);
        const std::vector<int> tiles = {m.idx(5, 6), H};
        CHECK(fallback::_pick(m, tiles, H, NOW, {0, 1, 3}, policy::QUEEN) == (P{0, ROOM}));
        CHECK(fallback::_pick(m, tiles, H, NOW, {0, 1, 3}, policy::NORMAL) == (P{0, TRAPPED}));
    }
    {
        // tier 3 only: a queen of length 10 in a sealed corridor (1,2)-(10,2), tail (1,2), stepping E into a 5x7
        // pocket x 11..15, y 0..6: 34 pocket tiles at tiers 1-2 (< 40), + her 9 other tiles at tier 3: ROOM
        fresh();
        mapping::Map m = open_board();
        std::set<int> region;
        std::vector<int> tiles;
        for (int x = 1; x <= 10; ++x) {
            region.insert(m.idx(x, 2));
            tiles.push_back(m.idx(x, 2));
        }
        for (int x = 11; x <= 15; ++x)
            for (int y = 0; y <= 6; ++y) region.insert(m.idx(x, y));
        seal(m, region);
        const int H = tiles.back();
        CHECK(fallback::_pick(m, tiles, H, NOW, {1}, policy::QUEEN) == (P{1, ROOM}));
        CHECK(fallback::_pick(m, tiles, H, NOW, {1}, policy::NORMAL) == (P{1, TRAPPED}));
    }
    {
        // no tier passes: the most tiles counted at tier 3. A sealed 8-tile region: H (5,5), tail (5,6), a north
        // pocket (5,4), (5,3) and a west one (4,5)..(1,5). Tiers 1-2: N reaches 1 tile, W 3; tier 3 opens H, so
        // both reach the other 7: a tie, the first dir (N) wins. A normal dragon takes W (3 > 1).
        fresh();
        mapping::Map m = open_board();
        const std::set<int> region = {m.idx(5, 5), m.idx(5, 6), m.idx(5, 4), m.idx(5, 3),
                                      m.idx(4, 5), m.idx(3, 5), m.idx(2, 5), m.idx(1, 5)};
        seal(m, region);
        const int H = m.idx(5, 5);
        const std::vector<int> tiles = {m.idx(5, 6), H};
        CHECK(fallback::_pick(m, tiles, H, NOW, {0, 3}, policy::QUEEN) == (P{0, TRAPPED}));
        CHECK(fallback::_pick(m, tiles, H, NOW, {0, 3}, policy::NORMAL) == (P{3, TRAPPED}));
        CHECK((safety::_safety(m, tiles, {m.idx(5, 4)}, NOW, false, checks::Room::R2, policy::QUEEN, 3)
               == std::make_tuple(TRAPPED, 7)));
        CHECK((safety::_safety(m, tiles, {m.idx(4, 5)}, NOW, false, checks::Room::R2, policy::QUEEN, 1)
               == std::make_tuple(TRAPPED, 3)));
    }
    fresh();
}
