// Hand tests for normal_turn (Task 25) on what the committed golden cases don't print or reach:
// - _portal_yield's DEBUG lines: legal as a list, crossing as a list of 4-tuples (two peers), and a short
//   peer with its intent bit that crosses while we are longer (aside);
// - execute_turn prints explorer::ally_log under DEBUG (lines left from before included) and empties it,
//   and leaves it as it is without DEBUG;
// - _send_route's "ROUTE pocket" line with a negative score (%.3f), the tag from the kind, the claim with
//   PEARL_CLAIMS on and off, and None;
// - _send_route claims every target of a POCKET route, only targets[0] of others (issue #43; not in v22);
// - _send_route sends the route's turn plan, not its path (#41; spec 2026-10-06-sprint-checks-41 §7). routes::plan
//   checks that plan (§6.1's table: the FOG gate and the queen's ROOM routes get a room check, a normal dragon's ROOM
//   route none; tested in pt_routes), so the hand-built routes here carry the plan plan() would give them.
//   2026-10-07: S5's room check reverted (user: "Change the Room routes check to the pre change era.")
// Expected values were printed by the Python reference (normal_turn.py at v22) on the same boards
// (trapboard see_all(blank(16, 16, now=300)), tests/conftest.py's FakeCt at (5, 5), length 3, id 5; FakeCt
// keeps logs and sends in two lists, the C++ helper prints them in call order as "LOG ..." / "MOVE ...").
#include "actions.hpp"
#include "check.hh"
#include "checks.hpp"
#include "config.hpp"
#include "explorer.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "movement.hpp"
#include "normal_turn.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "portalprobe.hpp"
#include "routes.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
#include "pt_fake.hh"
#include <iostream>
#include <optional>
#include <sstream>
#include <string>
#include <tuple>
#include <vector>

namespace {
constexpr int NOW = 300;
mapping::Map board()
{
    safety::clear_cache();
    pathfinding::clear_cache();
    actions::take();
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
// #41: route r with this turn's plan, as routes::plan hands it back (_send_route sends r.turn)
routes::Route with_turn(routes::Route r, std::vector<int> steps)
{
    r.turn.steps = std::move(steps);
    return r;
}
selfbody::SelfBody self_of(const mapping::Map& m)
{
    selfbody::SelfBody b;
    b.tiles = body_of(m);
    b.length = 3;
    return b;
}
// Saves and restores the globals these tests change.
struct Saved {
    bool debug = config::DEBUG, claims = hp::PEARL_CLAIMS, claim_all = hp::POCKET_CLAIM_ALL, hexplore = hp::HEXPLORE;
    int pocket = normal_turn::pocket_left, checks = routes::checks, fails = routes::escape_fails;
    bool no_pearl = routes::no_pearl;
    std::vector<int> claims_v = intel::board.claims;
    std::optional<intel::DistressOrder> order = intel::board.distress_order;
    ~Saved()
    {
        config::DEBUG = debug;
        hp::PEARL_CLAIMS = claims;
        hp::POCKET_CLAIM_ALL = claim_all;
        hp::HEXPLORE = hexplore;
        normal_turn::pocket_left = pocket;
        routes::checks = checks;
        routes::escape_fails = fails;
        routes::no_pearl = no_pearl;
        intel::board.claims = claims_v;
        intel::board.distress_order = order;
        portalprobe::probe.peers.clear();
        explorer::ally_log.clear();
        actions::take();
        safety::clear_cache();
        pathfinding::clear_cache();
    }
};
}  // namespace

TEST(normal_turn_portal_yield_debug_lines)
{
    Saved saved;
    config::DEBUG = true;
    using Peers = std::vector<std::tuple<int, int, int, int>>;
    const std::vector<std::tuple<Peers, std::string, std::string>> rows = {
        {{{1, 5, 1, 0}, {3, 2, 0, 1}}, "portal-suicide",
         "LOG PORTAL suicide 300 3 [0, 1, 3, 2] [(1, 5, 1, 0), (3, 2, 0, 1)]\n"},
        {{{1, 2, 0, 0}}, "portal-aside", "MOVE N\nLOG PORTAL aside 300 3 0 []\n"},
        {{{2, 2, 0, 1}}, "portal-aside", "MOVE N\nLOG PORTAL aside 300 3 0 [(2, 2, 0, 1)]\n"}};
    for (const auto& [peers, want, text] : rows) {
        const mapping::Map m = board();
        unswbc::Controller ct = fake_ct();
        portalprobe::probe.peers = peers;
        std::string r;
        const std::string out = captured([&] { r = normal_turn::_portal_yield(ct, m, body_of(m), m.idx(5, 5), NOW, 0); });
        CHECK_EQ(r, want);
        CHECK_EQ(out, text);
    }
}

TEST(normal_turn_execute_turn_prints_and_empties_the_explore_ally_log)
{
    Saved saved;
    hp::HEXPLORE = false;   // explorer::ally_log is the old explore's (spec 2026-10-09-heuristic-explore: the A/B switch)
    for (bool debug : {true, false}) {
        config::DEBUG = debug;
        mapping::Map m = board();
        m.last_seen[static_cast<std::size_t>(m.idx(5, 0))] = -1;   // fog north: the turn explores
        const selfbody::SelfBody body = self_of(m);
        unswbc::Controller ct = fake_ct();
        const PyLogLine left{std::string("EXPLORE ally"), 1, std::string("2,3"), std::string("->"), std::string("4,5")};
        explorer::ally_log = {left};
        std::string r;
        const std::string out = captured([&] { r = normal_turn::execute_turn(ct, m, body, NOW); });
        CHECK_EQ(r, std::string("explore"));
        CHECK_EQ(out, std::string(debug ? "LOG EXPLORE ally 1 2,3 -> 4,5\nMOVE N\n" : "MOVE N\n"));
        CHECK(explorer::ally_log == (debug ? std::vector<PyLogLine>{} : std::vector<PyLogLine>{left}));
    }
}

TEST(normal_turn_send_route_tag_claim_and_pocket_line)
{
    Saved saved;
    config::DEBUG = true;
    for (bool claims : {true, false}) {
        hp::PEARL_CLAIMS = claims;
        intel::board.claims.clear();
        routes::checks = 7;
        mapping::Map m = board();
        const int pearl = m.idx(5, 4);
        const std::vector<int> final{m.idx(5, 6), m.idx(5, 5), pearl};
        unswbc::Controller ct = fake_ct();
        normal_turn::pocket_left = 0;
        bool r = false;
        std::string out = captured([&] {
            r = normal_turn::_send_route(
                ct, NOW, with_turn(routes::Route({0}, {pearl}, routes::POCKET, 1, 1, final, -0.5), {0}));
        });
        CHECK(r);
        CHECK_EQ(out, std::string("MOVE N\nLOG ROUTE pocket 300 1 1 -0.500 7\n"));
        CHECK_EQ(normal_turn::pocket_left, 2);
        CHECK(intel::board.claims == (claims ? std::vector<int>{pearl} : std::vector<int>{}));
        m = board();
        out = captured([&] {
            r = normal_turn::_send_route(ct, NOW,
                                         with_turn(routes::Route({0}, {pearl}, routes::ROOM, 1, 1, final, 1.0), {0}));
        });
        CHECK(r);
        CHECK_EQ(out, std::string("MOVE N\n"));
        CHECK_EQ(normal_turn::pocket_left, 0);
    }
    const mapping::Map m = board();
    unswbc::Controller ct = fake_ct();
    normal_turn::pocket_left = 3;
    bool r = true;
    const std::string out = captured([&] { r = normal_turn::_send_route(ct, NOW, std::nullopt); });
    CHECK(!r);
    CHECK_EQ(out, std::string(""));
    CHECK_EQ(normal_turn::pocket_left, 3);   // None: the tag is left as it is
}

// Issue #43: a POCKET route claims all its targets in route order (POCKET_CLAIM_ALL); off, or for a ROOM / FOG
// route, only targets[0]; PEARL_CLAIMS off: nothing.
TEST(normal_turn_send_route_claims_every_target_of_a_pocket_route)
{
    Saved saved;
    config::DEBUG = false;
    const std::vector<std::tuple<int, bool, bool, int>> rows = {   // kind, PEARL_CLAIMS, POCKET_CLAIM_ALL, claims
        {routes::POCKET, true, true, 3}, {routes::POCKET, true, false, 1}, {routes::ROOM, true, true, 1},
        {routes::FOG, true, true, 1}, {routes::POCKET, false, true, 0}};
    for (const auto& [kind, on, all, n] : rows) {
        hp::PEARL_CLAIMS = on;
        hp::POCKET_CLAIM_ALL = all;
        intel::board.claims.clear();
        mapping::Map m = board();
        const std::vector<int> targets{m.idx(5, 4), m.idx(5, 3), m.idx(6, 3)};
        const std::vector<int> final{m.idx(5, 6), m.idx(5, 5), m.idx(5, 4)};
        unswbc::Controller ct = fake_ct();
        bool r = false;
        captured([&] {
            r = normal_turn::_send_route(ct, NOW, with_turn(routes::Route({0}, targets, kind, 3, 1, final, 1.0), {0}));
        });
        CHECK(r);
        CHECK(intel::board.claims == std::vector<int>(targets.begin(), targets.begin() + n));
    }
}

// #41 (spec 2026-10-06-sprint-checks-41 §7): _send_route sends route.turn as it is, not the route's path. Length 5 on
// this board would sprint 2 steps (path N, N), and N, N ends in the dead end (5,3); the plan (here plan_turn with the
// FOG route's levels, as routes::plan gives it) is cut to N, so the move is N, not NN. The kind only decides the tag:
// a FOG route leaves the pocket tag 0, as a ROOM one. (That routes::plan builds the right plan per kind, S5, is
// pt_routes's; this test is only that the plan is what gets sent.)
TEST(normal_turn_send_route_sends_the_turn_plan_not_the_path)
{
    Saved saved;
    config::DEBUG = false;
    mapping::Map m = board();
    const int pearl = m.idx(5, 3);
    for (int d : {0, 1, 3}) m.set_edge(pearl, d, 2, -1);
    m.pearl[static_cast<std::size_t>(pearl)] = 1;
    m.pearl_tiles.insert(pearl);
    const std::vector<int> body{m.idx(5, 9), m.idx(5, 8), m.idx(5, 7), m.idx(5, 6), m.idx(5, 5)};
    const std::vector<int> final{m.idx(5, 8), m.idx(5, 7), m.idx(5, 6), m.idx(5, 5), m.idx(5, 4), pearl};
    unswbc::Controller ct = fake_ct();
    ct.length = 5;
    normal_turn::pocket_left = 0;
    routes::Route route({0, 0}, {pearl}, routes::FOG, 1, 2, final, 0.5);
    route.turn = movement::plan_turn(m, body, m.idx(5, 5), route.path, NOW, {pearl}, checks::full(policy::NORMAL),
                                     policy::NORMAL);
    CHECK_EQ(route.turn.steps, (std::vector<int>{0}));   // the plan is the cut one
    bool r = false;
    const std::string out = captured([&] { r = normal_turn::_send_route(ct, NOW, route); });
    CHECK(r);
    CHECK_EQ(out, std::string("MOVE N\n"));   // the plan's N, not the path's NN
    CHECK_EQ(normal_turn::pocket_left, 0);   // FOG: no pocket tag, as ROOM
}

TEST(normal_turn_below_limit)
{
    Saved saved;
    const int limit = normal_turn::unit_limit;
    unswbc::Controller ct = fake_ct();   // unit_count 1
    normal_turn::unit_limit = 0;
    CHECK(!normal_turn::_below_limit(ct));   // main hasn't set it: no pocket routes
    normal_turn::unit_limit = 1;
    CHECK(!normal_turn::_below_limit(ct));
    normal_turn::unit_limit = 2;
    CHECK(!normal_turn::_below_limit(ct));   // the last slot is the queen's (2026-10-04-queen-slot.md)
    normal_turn::unit_limit = 3;
    CHECK(normal_turn::_below_limit(ct));
    normal_turn::unit_limit = limit;
}

// Issue #9 (docs/specs/2026-10-04-first-turn-normal.md §4.1): a fresh process's first turn runs the planner.
// The world is a new process's (pt::reset(): every global at its import-time value), the pearl is two steps
// east and the dragon faces north on an open board. v22's first_turn took the first legal step in heading
// order, so it moved N ("first"); now the very first execute_turn plans to the pearl.
TEST(normal_turn_first_call_of_a_fresh_process_plans_to_a_pearl)
{
    pt::reset();
    mapping::Map m = board();
    // #41: seen in this turn's round. board() is seen in round 300; a sprint only walks tiles seen this round, so a
    // round-1 turn on it plans no step (RERANK route ... no_step) and the route only moved by the step(dirs[0])
    // override #41 removes (spec 2026-10-06-sprint-checks-41 §1-2). The assertions below are unchanged.
    m.last_seen.assign(static_cast<std::size_t>(m.n), 1);
    const int pearl = m.idx(7, 5);
    m.pearl[static_cast<std::size_t>(pearl)] = 1;
    m.pearl_tiles.insert(pearl);
    const selfbody::SelfBody body = self_of(m);
    unswbc::Controller ct = fake_ct();   // at (5, 5), facing N, length 3
    std::string r;
    const std::string out = captured([&] { r = normal_turn::execute_turn(ct, m, body, 1); });
    CHECK_EQ(r, std::string("route"));      // routes::plan found the pearl (v22's first turn: "first")
    CHECK_EQ(out, std::string("MOVE E\n"));  // toward it (v22's first turn: MOVE N)
    CHECK(intel::board.claims == std::vector<int>{pearl});   // PEARL_CLAIMS: the target is claimed, as on any turn
    pt::reset();
}
