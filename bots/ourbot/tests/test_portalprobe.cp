// Hand tests for portalprobe (Task 18) where the golden cases can't reach: Probe.__init__ (import only) and
// Probe.send (every pytest call passes test_portalprobe's Body stand-in, so it has no recorded cases), and Probe.read's
// DEBUG lines (every recorded read case has DEBUG off).
// The scenarios are tests/test_portalprobe.py's send tests plus the early returns; the expected SONAR lines,
// return values and Probe state were printed by the Python reference (portalprobe.py at v22) on the same boards; the
// words are re-packed for the 4-bit type (spec 2026-10-06-child-task §1: same fields, payload one bit lower).
#include "check.hh"
#include "config.hpp"
#include "intel.hpp"
#include "helper.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "portalprobe.hpp"
#include "selfbody.hpp"
#include <iostream>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

namespace {
constexpr int NOW = 7;
constexpr int N = 0, E = 1, W = 3;

// trapboard.see_all(blank(16, 16, now=NOW)), my_team 0.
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

// test_portalprobe.board(kelp): a portal north of (5, 5) to the south side of (10, 10); kelp past the exit.
mapping::Map portal_board(bool kelp = true)
{
    mapping::Map m = open_board();
    const int h = m.idx(5, 5);
    m.set_edge(h, N, 3, 9);
    m.set_edge(m.idx(10, 10), 2, 3, 9);
    if (kelp) m.set_edge(m.nbr[static_cast<std::size_t>(h * 4 + N)], N, 2, -1);
    return m;
}

unswbc::Controller fake_ct(int length, int id)
{
    unswbc::Controller ct(id, unswbc::Team('A'), unswbc::Direction('N'), unswbc::Vision(), 10);
    ct.head.position = unswbc::Position(5, 5);
    ct.length = length;
    return ct;
}

selfbody::SelfBody body_of(std::optional<std::vector<int>> predicted)
{
    selfbody::SelfBody b;
    b.predicted = std::move(predicted);
    return b;
}

struct Sent { bool r; std::string out; };
// probe.reset(); next_dir = nd; send(...) with std::cout captured.
Sent run(const mapping::Map& m, std::optional<std::vector<int>> predicted, const policy::Policy& pol, int length = 3,
         int id = 5, int nd = -1)
{
    portalprobe::probe.reset();
    portalprobe::probe.next_dir = nd;
    auto ct = fake_ct(length, id);
    const auto body = body_of(std::move(predicted));
    std::ostringstream buf;
    std::streambuf* old = std::cout.rdbuf(buf.rdbuf());
    const bool r = portalprobe::probe.send(ct, m, body, NOW, pol);
    std::cout.rdbuf(old);
    return {r, buf.str()};
}

void check_state(const std::vector<int>& sent, int sent_from, int self_expected)
{
    CHECK(portalprobe::probe.sent == sent);
    CHECK_EQ(portalprobe::probe.sent_from, sent_from);
    CHECK_EQ(portalprobe::probe.self_expected, self_expected);
}
}  // namespace

// portalprobe.py:51: __init__ is reset(). A fresh Probe equals a used one after reset(), field by field.
TEST(portalprobe_init_equals_reset) {
    portalprobe::Probe used;
    used.sent = {0, 2};
    used.sent_from = 17;
    used.self_expected = 1;
    used.wall_dirs = {1};
    used.avoid_dirs = {3};
    used.peers = {{0, 3, 0, 1}};
    used.next_dir = 2;
    used.log = {{std::string("PORTAL"), 7, 0, std::string("L1")}};
    used.reset();
    const portalprobe::Probe fresh;
    CHECK(used.sent == fresh.sent);
    CHECK_EQ(used.sent_from, fresh.sent_from);
    CHECK_EQ(used.self_expected, fresh.self_expected);
    CHECK(used.wall_dirs == fresh.wall_dirs);
    CHECK(used.avoid_dirs == fresh.avoid_dirs);
    CHECK(used.peers == fresh.peers);
    CHECK_EQ(used.next_dir, fresh.next_dir);
    CHECK(used.log == fresh.log);
}

TEST(portalprobe_send_matches_python) {
    const mapping::Map plain = open_board();
    const int h = plain.idx(5, 5);
    const std::vector<int> body3 = {plain.idx(5, 7), plain.idx(5, 6), h};

    // no portal next to the head: False, nothing printed, state untouched
    Sent s = run(plain, body3, policy::NORMAL);
    CHECK(!s.r); CHECK_EQ(s.out, std::string(""));
    check_state({}, -1, 0);

    const mapping::Map m = portal_board();
    const int ex = m.nbr[static_cast<std::size_t>(h * 4 + N)];
    CHECK_EQ(ex, 170);

    // the portal edge only, with intent 0
    s = run(m, body3, policy::NORMAL);
    CHECK(s.r); CHECK_EQ(s.out, std::string("SONAR N 8161930724312612873\n"));
    check_state({0}, 85, 0);

    // the edge behind the head (the neck across the portal) is never probed
    s = run(m, std::vector<int>{ex, h}, policy::NORMAL, 2);
    CHECK(!s.r); CHECK_EQ(s.out, std::string(""));
    check_state({}, -1, 0);

    // two portal edges: one word each in d order, intent only on next_dir
    mapping::Map m2 = portal_board();
    m2.set_edge(h, E, 3, 11);
    m2.set_edge(m2.idx(12, 2), W, 3, 11);
    s = run(m2, body3, policy::NORMAL, 3, 5, N);
    CHECK(s.r);
    CHECK_EQ(s.out, std::string("SONAR N 8161930793032089610\nSONAR E 8161930724312612873\n"));
    check_state({0, 1}, 85, 1);

    // kelp E and W, S the neck: stuck bit set
    mapping::Map m3 = portal_board();
    m3.set_edge(h, E, 2, -1);
    m3.set_edge(h, W, 2, -1);
    s = run(m3, body3, policy::NORMAL);
    CHECK(s.r); CHECK_EQ(s.out, std::string("SONAR N 8161930861751566346\n"));
    check_state({0}, 85, 0);

    // the queen never probes; a _replace copy of QUEEN is not her
    s = run(m, body3, policy::QUEEN, 3, 0);
    CHECK(!s.r); CHECK_EQ(s.out, std::string(""));
    const policy::Policy copy = policy::QUEEN._replace({});
    s = run(m, body3, copy, 3, 0);
    CHECK(s.r); CHECK_EQ(s.out, std::string("SONAR N 8161930724312612873\n"));

    // the ray through the exit comes back onto our tail: self_expected 1
    const mapping::Map m4 = portal_board(false);
    const int t = m4.nbr[static_cast<std::size_t>(ex * 4 + N)];
    CHECK_EQ(t, 154);
    s = run(m4, std::vector<int>{t, m4.idx(5, 6), h}, policy::NORMAL, 5);
    CHECK(s.r); CHECK_EQ(s.out, std::string("SONAR N 8161930724312612873\n"));
    check_state({0}, 85, 1);

    // no prediction, an empty one, an unknown head: False
    for (const std::optional<std::vector<int>>& p :
         {std::optional<std::vector<int>>(), std::optional<std::vector<int>>(std::vector<int>{}),
          std::optional<std::vector<int>>(std::vector<int>{3, -1})}) {
        s = run(m, p, policy::NORMAL);
        CHECK(!s.r); CHECK_EQ(s.out, std::string(""));
        check_state({}, -1, 0);
    }

    // a 1-tile body has no neck (-3): its portal edge is probed
    s = run(m, std::vector<int>{h}, policy::NORMAL);
    CHECK(s.r); CHECK_EQ(s.out, std::string("SONAR N 8161930174556798984\n"));
    check_state({0}, 85, 0);

    // switched off: False and silent
    const bool was = hp::PORTAL_PROBE;
    hp::PORTAL_PROBE = false;
    s = run(m, body3, policy::NORMAL);
    hp::PORTAL_PROBE = was;
    CHECK(!s.r); CHECK_EQ(s.out, std::string(""));
    portalprobe::probe.reset();
}

// Probe.read's DEBUG lines (no golden case runs read with DEBUG on). Expected values printed by the Python
// reference on the same board: a peer through the N exit (level 2), a packet from elsewhere that walls the one
// unknown exit E by elimination (logged with d = -1), our own head's packet and an off-map one dropped unlogged.
TEST(portalprobe_read_debug_log_matches_python) {
    const bool was_debug = config::DEBUG;
    config::DEBUG = true;
    mapping::Map m = portal_board(false);
    const int h = m.idx(5, 5);
    m.set_edge(h, E, 3, 11);                          // an unknown exit (nbr -2)
    CHECK_EQ(m.nbr[static_cast<std::size_t>(h * 4 + E)], -2);
    intel::board.reset();
    intel::board.probes = {{10, 10, 4, 1, 0}, {1, 1, 2, 0, 1}, {5, 5, 3, 0, 0}, {20, 1, 3, 0, 0}};
    m.reserved = {200};
    portalprobe::Probe& p = portalprobe::probe;
    p.reset();
    p.sent = {N, E};
    p.sent_from = h;
    p.self_expected = 1;
    auto ct = fake_ct(5, 5);
    ct.sonar_echoes = {2, 1, 1, 0, 1};
    p.read(ct, m, NOW, policy::NORMAL);
    const std::vector<PyLogLine> want = {
        {std::string("PORTAL peer"), 7, 0, std::string("10,10"), std::string("len=4"), std::string("stuck=1"),
         std::string("intent=0")},
        {std::string("PORTAL peer"), 7, -1, std::string("1,1"), std::string("len=2"), std::string("stuck=0"),
         std::string("intent=1")},
        {std::string("PORTAL"), 7, 0, std::string("L2"), std::string("echo=2,1,1,0,1"), std::string("self=1")},
        {std::string("PORTAL"), 7, 1, std::string("L2"), std::string("echo=2,1,1,0,1"), std::string("self=1")}};
    CHECK(p.log == want);
    CHECK(p.wall_dirs == (std::set<int>{0, 1}));
    CHECK(p.avoid_dirs.empty());
    CHECK(p.peers == (std::vector<std::tuple<int, int, int, int>>{{0, 4, 1, 0}}));
    CHECK(m.reserved == (std::set<int>{170, 200}));
    CHECK(p.sent.empty());
    CHECK_EQ(p.self_expected, 0);
    CHECK_EQ(p.next_dir, -1);

    // level 1: two dragon echoes, one of them our own body; longer than PORTAL_SMALL_LENGTH: avoid N
    intel::board.reset();
    p.reset();
    p.sent = {N};
    p.sent_from = h;
    p.self_expected = 1;
    ct.sonar_echoes = {0, 2, 0, 0, 0};
    p.read(ct, m, NOW, policy::NORMAL);
    CHECK(p.log == (std::vector<PyLogLine>{{std::string("PORTAL"), 7, 0, std::string("L1"),
                                            std::string("echo=0,2,0,0,0"), std::string("self=1")}}));
    CHECK(p.avoid_dirs == (std::set<int>{0}));
    CHECK(p.wall_dirs.empty());

    p.reset();
    intel::board.reset();
    config::DEBUG = was_debug;
}
