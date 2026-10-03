// Hand tests for normal_turn (Task 25) on what the committed golden cases don't print or reach:
// - _portal_yield's DEBUG lines: legal as a list, crossing as a list of 4-tuples (two peers), and a short
//   peer with its intent bit that crosses while we are longer (aside);
// - execute_turn prints explorer::ally_log under DEBUG (lines left from before included) and empties it,
//   and leaves it as it is without DEBUG;
// - _send_route's "ROUTE pocket" line with a negative score (%.3f), the tag from the kind, the claim with
//   PEARL_CLAIMS on and off, and None;
// - the first-turn flag is used up by a distress turn, and _load_rest runs only on the turns after it.
// Expected values were printed by the Python reference (normal_turn.py at v22) on the same boards
// (trapboard see_all(blank(16, 16, now=300)), tests/conftest.py's FakeCt at (5, 5), length 3, id 5; FakeCt
// keeps logs and sends in two lists, the C++ helper prints them in call order as "LOG ..." / "MOVE ...").
#include "actions.hpp"
#include "check.hpp"
#include "config.hpp"
#include "explorer.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "normal_turn.hpp"
#include "pathfinding.hpp"
#include "portalprobe.hpp"
#include "routes.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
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
selfbody::SelfBody self_of(const mapping::Map& m)
{
    selfbody::SelfBody b;
    b.tiles = body_of(m);
    b.length = 3;
    return b;
}
// Saves and restores the globals these tests change.
struct Saved {
    bool debug = config::DEBUG, claims = hp::PEARL_CLAIMS, first = normal_turn::_first, rest = normal_turn::_rest;
    int pocket = normal_turn::pocket_left, checks = routes::checks, fails = routes::escape_fails;
    bool no_pearl = routes::no_pearl;
    int claim = intel::board.claim;
    bool doomed = intel::board.doomed;
    ~Saved()
    {
        config::DEBUG = debug;
        hp::PEARL_CLAIMS = claims;
        normal_turn::_first = first;
        normal_turn::_rest = rest;
        normal_turn::pocket_left = pocket;
        routes::checks = checks;
        routes::escape_fails = fails;
        routes::no_pearl = no_pearl;
        intel::board.claim = claim;
        intel::board.doomed = doomed;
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
    for (bool debug : {true, false}) {
        config::DEBUG = debug;
        mapping::Map m = board();
        m.last_seen[static_cast<std::size_t>(m.idx(5, 0))] = -1;   // fog north: the turn explores
        const selfbody::SelfBody body = self_of(m);
        unswbc::Controller ct = fake_ct();
        const PyLogLine left{std::string("EXPLORE ally"), 1, std::string("2,3"), std::string("->"), std::string("4,5")};
        explorer::ally_log = {left};
        normal_turn::_first = false;
        normal_turn::_rest = false;
        std::string r;
        const std::string out = captured([&] { r = normal_turn::execute_turn(ct, m, body, NOW); });
        CHECK_EQ(r, std::string("explore"));
        CHECK_EQ(out, std::string(debug ? "LOG EXPLORE ally 1 2,3 -> 4,5\nMOVE N\n" : "MOVE N\n"));
        CHECK(explorer::ally_log == (debug ? std::vector<PyLogLine>{} : std::vector<PyLogLine>{left}));
        CHECK(normal_turn::_rest);
    }
}

TEST(normal_turn_send_route_tag_claim_and_pocket_line)
{
    Saved saved;
    config::DEBUG = true;
    for (bool claims : {true, false}) {
        hp::PEARL_CLAIMS = claims;
        intel::board.claim = -1;
        routes::checks = 7;
        mapping::Map m = board();
        const int pearl = m.idx(5, 4);
        const std::vector<int> final{m.idx(5, 6), m.idx(5, 5), pearl};
        unswbc::Controller ct = fake_ct();
        normal_turn::pocket_left = 0;
        bool r = false;
        std::string out = captured([&] {
            r = normal_turn::_send_route(ct, m, body_of(m), m.idx(5, 5), NOW,
                                         routes::Route({0}, {pearl}, routes::POCKET, 1, 1, final, -0.5));
        });
        CHECK(r);
        CHECK_EQ(out, std::string("MOVE N\nLOG ROUTE pocket 300 1 1 -0.500 7\n"));
        CHECK_EQ(normal_turn::pocket_left, 2);
        CHECK_EQ(intel::board.claim, claims ? pearl : -1);
        m = board();
        out = captured([&] {
            r = normal_turn::_send_route(ct, m, body_of(m), m.idx(5, 5), NOW,
                                         routes::Route({0}, {pearl}, routes::ROOM, 1, 1, final, 1.0));
        });
        CHECK(r);
        CHECK_EQ(out, std::string("MOVE N\n"));
        CHECK_EQ(normal_turn::pocket_left, 0);
    }
    const mapping::Map m = board();
    unswbc::Controller ct = fake_ct();
    normal_turn::pocket_left = 3;
    bool r = true;
    const std::string out = captured([&] { r = normal_turn::_send_route(ct, m, body_of(m), m.idx(5, 5), NOW, std::nullopt); });
    CHECK(!r);
    CHECK_EQ(out, std::string(""));
    CHECK_EQ(normal_turn::pocket_left, 3);   // None: the tag is left as it is
}

TEST(normal_turn_first_flag_used_up_by_a_distress_turn)
{
    Saved saved;
    config::DEBUG = true;
    normal_turn::_first = true;
    normal_turn::_rest = false;
    intel::board.doomed = true;
    const mapping::Map m = board();
    const selfbody::SelfBody body = self_of(m);
    unswbc::Controller ct = fake_ct();
    std::string r;
    std::string out = captured([&] { r = normal_turn::execute_turn(ct, m, body, NOW); });
    CHECK_EQ(r, std::string("distress-die"));
    CHECK_EQ(out, std::string("LOG DISTRESS die 300 5\n"));
    CHECK(!normal_turn::_first);
    CHECK(!normal_turn::_rest);   // a first turn never loads the planning modules
    out = captured([&] { r = normal_turn::execute_turn(ct, m, body, NOW); });
    CHECK_EQ(r, std::string("distress-die"));
    CHECK(normal_turn::_rest);
}

TEST(normal_turn_below_limit_and_load_rest)
{
    Saved saved;
    const int limit = normal_turn::unit_limit;
    unswbc::Controller ct = fake_ct();   // unit_count 1
    normal_turn::unit_limit = 0;
    CHECK(!normal_turn::_below_limit(ct));   // main hasn't set it: no pocket routes
    normal_turn::unit_limit = 1;
    CHECK(!normal_turn::_below_limit(ct));
    normal_turn::unit_limit = 2;
    CHECK(normal_turn::_below_limit(ct));
    normal_turn::unit_limit = limit;
    normal_turn::_rest = false;
    normal_turn::_load_rest();
    CHECK(normal_turn::_rest);
    normal_turn::_load_rest();
    CHECK(normal_turn::_rest);
}
