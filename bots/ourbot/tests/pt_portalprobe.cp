// Port of v22 tests/test_portalprobe.py (35 tests; 35 ported, 0 not ported: see NOT_PORTED).
// #9: test_first_turn_prefers_non_portal_step_but_takes_it_if_only_one now runs the normal chain (execute_turn);
// _step_p no longer resets _first/_load_rest (gone).
#include "check.hh"
#include "actions.hpp"
#include "communication.hpp"
#include "config.hpp"
#include "enemy_length.hpp"
#include "explorer.hpp"
#include "fallback.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "movement.hpp"
#include "normal_turn.hpp"
#include "pathfinding.hpp"
#include "pearls.hpp"
#include "policy.hpp"
#include "portalprobe.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"
#include "selfbody.hpp"
#include "splitting.hpp"
#include <functional>
#include <set>
#include <string>
#include <vector>

using namespace pt;

namespace {
constexpr int NOW = 7;
using Is = std::set<int>;
using Peer = std::tuple<int, int, int, int>;
using Peers = std::vector<Peer>;

struct B {
    mapping::Map m;
    int h;
    int ex;
};

B board(bool kelp = true)
{
    mapping::Map m = see_all(blank(16, 16, NOW));
    m.my_team = 0;
    const int h = m.idx(5, 5);
    m.set_edge(h, N, 3, 9);
    m.set_edge(m.idx(10, 10), S, 3, 9);
    CHECK(m.nbr[static_cast<std::size_t>(h * 4 + N)] >= 0);
    const int ex = m.nbr[static_cast<std::size_t>(h * 4 + N)];
    // the column past the exit is a ring that comes back through the portal onto our own head; kelp right past
    // the exit ends the ray
    if (kelp) m.set_edge(ex, N, 2, -1);
    return {std::move(m), h, ex};
}

selfbody::SelfBody body_of(const std::vector<int>& tiles)
{
    selfbody::SelfBody b;
    b.predicted = tiles;
    return b;
}
selfbody::SelfBody tiles_body(const std::vector<int>& tiles)
{
    selfbody::SelfBody b;
    b.tiles = tiles;
    b.predicted = tiles;
    return b;
}

std::vector<int> body3(const mapping::Map& m, int h) { return {m.idx(5, 7), m.idx(5, 6), h}; }

bool send(FakeCt& ct, const mapping::Map& m, const std::vector<int>& tiles, const policy::Policy& pol = policy::NORMAL)
{
    return portalprobe::probe.send(ct, m, body_of(tiles), NOW, pol);
}

communication::PortalProbeMsg decoded(const std::string& s)
{
    auto d = communication::decode(std::stoull(split(s).at(2)));
    CHECK(d.has_value());
    return std::get<communication::PortalProbeMsg>(d.value());   // throws (the test fails) instead of UB
}

FakeCt probed(const mapping::Map& m, int h, int length = 5)
{
    FakeCt ct(16, 16, {5, 5}, length, 5);
    send(ct, m, body3(m, h));
    return ct;
}

void fresh()
{
    pathfinding::clear_cache();
    safety::clear_cache();
}

struct StepP {
    std::string got;
    FakeCt ct;
};

// A non-first normal turn on board(): head (5, 5) facing N, neck S, portal N; peers as read sets them. edit(map)
// changes the board (dragons, kelp) before the turn.
StepP step_p(int our_len, const Peers& peers, const std::vector<int>& kelp_dirs = {},
             const std::function<void(mapping::Map&)>& edit = {})
{
    actions::take();
    safety::clear_cache();
    pathfinding::clear_cache();
    B b = board();
    for (int d : kelp_dirs) b.m.set_edge(b.h, d, 2, -1);
    if (edit) edit(b.m);
    std::vector<int> tiles;
    for (int i = our_len - 1; i >= 0; --i) tiles.push_back(b.m.idx(5, 5 + i));   // tail first, head last
    stamp_self(b.m, tiles);
    FakeCt ct(16, 16, {5, 5}, our_len, 5);
    portalprobe::probe.peers = peers;
    portalprobe::probe.wall_dirs.clear();
    for (const Peer& p : peers) portalprobe::probe.wall_dirs.insert(std::get<0>(p));
    std::string got = normal_turn::execute_turn(ct, b.m, tiles_body(tiles), NOW);
    return {got, std::move(ct)};
}
}  // namespace

// --- send
PT_TEST(portalprobe__test_send_without_portal_is_false_and_silent)
{
    mapping::Map m = see_all(blank(16, 16, NOW));
    const int h = m.idx(5, 5);
    FakeCt ct(16, 16, {5, 5}, 3, 5);
    CHECK(!send(ct, m, {m.idx(5, 7), m.idx(5, 6), h}));
    CHECK_EQ(ct.sent, Strs{});
}

PT_TEST(portalprobe__test_send_probes_portal_edge_only)
{
    B b = board();
    FakeCt ct(16, 16, {5, 5}, 3, 5);
    CHECK(send(ct, b.m, body3(b.m, b.h)));
    CHECK_EQ(ct.sent.size(), 1u);
    if (ct.sent.empty()) return;
    CHECK(startswith(ct.sent[0], "SONAR N "));
    const auto d = decoded(ct.sent[0]);
    CHECK_EQ(d.x, 5);
    CHECK_EQ(d.y, 5);
    CHECK_EQ(d.length, 3);
    CHECK_EQ(d.stuck, 0);
    CHECK_EQ(d.intent, 0);
}

PT_TEST(portalprobe__test_send_skips_the_edge_behind_the_head)
{
    B b = board();
    FakeCt ct(16, 16, {5, 5}, 2, 5);
    CHECK(!send(ct, b.m, {b.ex, b.h}));   // neck across the portal
}

PT_TEST(portalprobe__test_send_sets_intent_on_next_dir_only)
{
    B b = board();
    b.m.set_edge(b.h, E, 3, 11);
    b.m.set_edge(b.m.idx(12, 2), W, 3, 11);
    portalprobe::probe.next_dir = N;
    FakeCt ct(16, 16, {5, 5}, 3, 5);
    send(ct, b.m, body3(b.m, b.h));
    std::map<std::string, communication::PortalProbeMsg> got;
    for (const auto& s : ct.sent) got[split(s)[1]] = decoded(s);
    CHECK_EQ(got.at("N").intent, 1);
    CHECK_EQ(got.at("E").intent, 0);
}

PT_TEST(portalprobe__test_send_stuck_bit)
{
    B b = board();
    for (int d : {E, W}) b.m.set_edge(b.h, d, 2, -1);   // kelp; S is the neck
    FakeCt ct(16, 16, {5, 5}, 3, 5);
    send(ct, b.m, body3(b.m, b.h));
    CHECK(!ct.sent.empty());
    if (ct.sent.empty()) return;
    CHECK_EQ(decoded(ct.sent[0]).stuck, 1);
}

PT_TEST(portalprobe__test_send_queen_and_switch_off)
{
    B b = board();
    FakeCt ct(16, 16, {5, 5}, 3, 0);
    CHECK(!send(ct, b.m, body3(b.m, b.h), policy::QUEEN));
    hp::PORTAL_PROBE = false;
    FakeCt ct2(16, 16, {5, 5}, 3, 5);
    CHECK(!send(ct2, b.m, body3(b.m, b.h)));
    CHECK_EQ(ct2.sent, Strs{});
}

// --- read
PT_TEST(portalprobe__test_read_level0_kelp_echo)
{
    B b = board();
    FakeCt ct = probed(b.m, b.h);
    ct.echoes = unswbc::SonarEchoes{.kelp = 1};
    portalprobe::probe.read(ct, b.m, NOW + 1, policy::NORMAL);
    CHECK_EQ(portalprobe::probe.wall_dirs, Is{});
    CHECK_EQ(portalprobe::probe.avoid_dirs, Is{});
}

PT_TEST(portalprobe__test_read_level1_dragon_echo_long_avoids)
{
    for (const std::string kind : {"ally", "ally_head", "enemy", "enemy_head"}) {
        pt::reset();
        B b = board();
        FakeCt ct = probed(b.m, b.h, 5);
        unswbc::SonarEchoes e{};
        if (kind == "ally") e.ally = 1;
        else if (kind == "ally_head") e.ally_head = 1;
        else if (kind == "enemy") e.enemy = 1;
        else e.enemy_head = 1;
        ct.echoes = e;
        portalprobe::probe.read(ct, b.m, NOW + 1, policy::NORMAL);
        CHECK_EQ(portalprobe::probe.avoid_dirs, Is{N});
        CHECK_EQ(portalprobe::probe.wall_dirs, Is{});
    }
}

PT_TEST(portalprobe__test_read_level1_short_crosses)
{
    B b = board();
    FakeCt ct = probed(b.m, b.h, 3);
    ct.echoes = unswbc::SonarEchoes{.ally_head = 1};
    portalprobe::probe.read(ct, b.m, NOW + 1, policy::NORMAL);
    CHECK_EQ(portalprobe::probe.avoid_dirs, Is{});
}

PT_TEST(portalprobe__test_read_ignores_echoes_after_a_moved_head)
{
    B b = board();
    FakeCt ct = probed(b.m, b.h, 5);
    ct.head_xy = {6, 5};
    ct.echoes = unswbc::SonarEchoes{.ally_head = 1};
    portalprobe::probe.read(ct, b.m, NOW + 1, policy::NORMAL);
    CHECK_EQ(portalprobe::probe.avoid_dirs, Is{});
}

PT_TEST(portalprobe__test_read_level2_peer_is_wall_and_reserved)
{
    B b = board();
    FakeCt ct(16, 16, {5, 5}, 5, 5);
    const auto [ex_x, ex_y] = b.m.xy(b.ex);
    intel::board.probes = {{ex_x, ex_y, 3, 0, 1}};
    portalprobe::probe.read(ct, b.m, NOW, policy::NORMAL);
    CHECK_EQ(portalprobe::probe.wall_dirs, Is{N});
    CHECK_EQ(portalprobe::probe.peers, (Peers{{N, 3, 0, 1}}));
    CHECK(b.m.reserved.count(b.ex) == 1);
}

PT_TEST(portalprobe__test_read_drops_packet_not_from_an_exit)
{
    B b = board();
    FakeCt ct(16, 16, {5, 5}, 5, 5);
    intel::board.probes = {{1, 1, 3, 0, 1}};
    portalprobe::probe.read(ct, b.m, NOW, policy::NORMAL);
    CHECK_EQ(portalprobe::probe.wall_dirs, Is{});
    CHECK_EQ(portalprobe::probe.peers, Peers{});
}

PT_TEST(portalprobe__test_read_unknown_exit_match_is_wall_only)
{
    mapping::Map m = see_all(blank(16, 16, NOW));
    m.my_team = 0;
    const int h = m.idx(5, 5);
    m.set_edge(h, N, 3, 9);   // exit unknown
    FakeCt ct(16, 16, {5, 5}, 5, 5);
    intel::board.probes = {{1, 1, 3, 0, 1}};
    portalprobe::probe.read(ct, m, NOW, policy::NORMAL);
    CHECK_EQ(portalprobe::probe.wall_dirs, Is{N});
    CHECK_EQ(portalprobe::probe.peers, Peers{});
}

PT_TEST(portalprobe__test_read_ignores_our_own_probe_heard_on_our_head)
{
    mapping::Map m = see_all(blank(16, 16, NOW));
    m.my_team = 0;
    const int h = m.idx(5, 5);
    m.set_edge(h, N, 3, 9);   // one unknown exit next to us
    FakeCt ct(16, 16, {5, 5}, 5, 5);
    intel::board.probes = {{5, 5, 5, 0, 0}};   // our own packet, delivered to our own head
    portalprobe::probe.read(ct, m, NOW, policy::NORMAL);
    CHECK_EQ(portalprobe::probe.wall_dirs, Is{});
    CHECK_EQ(portalprobe::probe.peers, Peers{});
}

PT_TEST(portalprobe__test_read_queen_on_exit_is_wall)
{
    B b = board();
    FakeCt ct(16, 16, {5, 5}, 3, 5);
    intel::board.probes = {};
    const auto [ex_x, ex_y] = b.m.xy(b.ex);
    intel::board.queen = std::make_tuple(ex_x, ex_y, NOW);   // stored (x, y, round) as intel keeps it
    portalprobe::probe.sent = {N};
    portalprobe::probe.sent_from = b.h;
    portalprobe::probe.read(ct, b.m, NOW, policy::NORMAL);
    CHECK_EQ(portalprobe::probe.wall_dirs, Is{N});
}

PT_TEST(portalprobe__test_read_own_body_echo_subtracted)
{
    B b = board(false);
    const int t = b.m.nbr[static_cast<std::size_t>(b.ex * 4 + N)];   // next tile on the ray past the exit
    CHECK(t >= 0);
    FakeCt ct(16, 16, {5, 5}, 5, 5);
    CHECK(send(ct, b.m, {t, b.m.idx(5, 6), b.h}));
    CHECK_EQ(portalprobe::probe.self_expected, 1);
    ct.echoes = unswbc::SonarEchoes{.ally = 1};   // that is our own body
    portalprobe::probe.read(ct, b.m, NOW + 1, policy::NORMAL);
    CHECK_EQ(portalprobe::probe.avoid_dirs, Is{});
}

PT_TEST(portalprobe__test_read_resets_next_dir_and_returns_early)
{
    B b = board();
    portalprobe::probe.next_dir = 2;
    FakeCt ct(16, 16, {5, 5}, 5, 5);
    portalprobe::probe.read(ct, b.m, NOW, policy::NORMAL);
    CHECK_EQ(portalprobe::probe.next_dir, -1);
    CHECK_EQ(portalprobe::probe.wall_dirs, Is{});
}

PT_TEST(portalprobe__test_read_switch_off)
{
    hp::PORTAL_PROBE = false;
    B b = board();
    FakeCt ct(16, 16, {5, 5}, 5, 5);
    const auto [ex_x, ex_y] = b.m.xy(b.ex);
    intel::board.probes = {{ex_x, ex_y, 3, 0, 1}};
    portalprobe::probe.read(ct, b.m, NOW, policy::NORMAL);
    CHECK_EQ(portalprobe::probe.wall_dirs, Is{});
    CHECK(b.m.reserved.count(b.ex) == 0);
}

// --- movement hooks
PT_TEST(portalprobe__test_why_not_wall_dir)
{
    B b = board();
    CHECK(movement::can_move(b.m, b.h, N, NOW, policy::NORMAL));
    portalprobe::probe.wall_dirs = {N};
    CHECK_EQ(movement::why_not(b.m, b.h, N, NOW, policy::NORMAL), std::string("portal"));
    CHECK(!movement::can_move(b.m, b.h, N, NOW, policy::NORMAL));
    CHECK(movement::can_move(b.m, b.h, E, NOW, policy::NORMAL));
    portalprobe::probe.wall_dirs = {};
}

PT_TEST(portalprobe__test_sprint_sets_next_dir_to_first_unsent_step)
{
    mapping::Map m = see_all(blank(16, 16, NOW));
    m.my_team = 0;
    const int h = m.idx(5, 5);
    stamp_self(m, {m.idx(5, 7), m.idx(5, 6), h});
    FakeCt ct(16, 16, {5, 5}, 3, 5);
    const std::vector<int> tiles{m.idx(5, 7), m.idx(5, 6), h};
    const std::vector<int> path{N, N, N, E};
    const auto sent = movement::sprint(
        ct, movement::plan_turn(m, tiles, h, path, NOW, {}, checks::no_room(policy::NORMAL), policy::NORMAL), NOW);
    CHECK_EQ(portalprobe::probe.next_dir, sent.size() < 4 ? path[sent.size()] : -1);
    CHECK(sent.size() < 4u && portalprobe::probe.next_dir != -1);
}

PT_TEST(portalprobe__test_sprint_whole_path_sent_next_dir_none)
{
    mapping::Map m = see_all(blank(16, 16, NOW));
    m.my_team = 0;
    const int h = m.idx(5, 5);
    stamp_self(m, {m.idx(5, 7), m.idx(5, 6), h});
    FakeCt ct(16, 16, {5, 5}, 3, 5);
    portalprobe::probe.next_dir = 2;
    movement::sprint(ct,
                     movement::plan_turn(m, {m.idx(5, 7), m.idx(5, 6), h}, h, {N}, NOW, {},
                                         checks::no_room(policy::NORMAL), policy::NORMAL),
                     NOW);
    CHECK_EQ(portalprobe::probe.next_dir, -1);
}

// --- safety.portal_check at the first-step filters (spec §5.2)
PT_TEST(portalprobe__test_portal_check_empty_is_false)
{
    CHECK(!safety::portal_check(N));
    portalprobe::probe.avoid_dirs = {N};
    CHECK(safety::portal_check(N));
    CHECK(!safety::portal_check(E));
}

PT_TEST(portalprobe__test_pearl_search_skips_avoided_portal_first_step)
{
    B b = board();
    const auto tiles = body3(b.m, b.h);
    stamp_self(b.m, tiles);
    const auto [ex_x, ex_y] = b.m.xy(b.ex);
    put_pearl(b.m, ex_x, ex_y);   // the pearl is right through the portal
    auto t = pearls::find_nearest_pearl(b.m, b.h, NOW, tiles, policy::NORMAL);
    CHECK(t.has_value() && !std::get<2>(*t).empty() && std::get<2>(*t)[0] == N);   // today: through the portal
    fresh();
    portalprobe::probe.avoid_dirs = {N};
    t = pearls::find_nearest_pearl(b.m, b.h, NOW, tiles, policy::NORMAL);
    CHECK(!t.has_value() || std::get<2>(*t).empty() || std::get<2>(*t)[0] != N);
}

PT_TEST(portalprobe__test_fallback_prefers_non_portal_but_takes_it_if_only_one)
{
    B b = board();
    const auto tiles = body3(b.m, b.h);
    stamp_self(b.m, tiles);
    // ENOPTL (spec 2026-10-09-enoptl-fallback), was N (heading, open ground): T6. N crosses the portal: T6 = 0.093 * 3
    // = 0.279; E and W score 0, and the room order over that tie takes E.
    CHECK_EQ(fallback::fallback_dir(b.m, tiles, b.h, NOW, N, true, policy::NORMAL), E);
    fresh();
    portalprobe::probe.avoid_dirs = {N};
    CHECK(fallback::fallback_dir(b.m, tiles, b.h, NOW, N, true, policy::NORMAL) != N);
    for (int dd : {E, W}) b.m.set_edge(b.h, dd, 2, -1);
    fresh();
    CHECK_EQ(fallback::fallback_dir(b.m, tiles, b.h, NOW, N, true, policy::NORMAL), N);   // the only way: still taken
}

PT_TEST(portalprobe__test_explorer_rejects_avoided_portal_direction)
{
    B b = board();
    const auto tiles = body3(b.m, b.h);
    stamp_self(b.m, tiles);
    for (int x = 0; x < 16; ++x)
        for (int y = 0; y < 16; ++y)
            if (x >= 8 && y >= 8) b.m.last_seen[static_cast<std::size_t>(b.m.idx(x, y))] = -1;   // only the far corner (behind the portal) is unseen
    auto path = explorer::explore_dir(b.m, tiles, b.h, NOW, N, policy::NORMAL);
    CHECK(path.has_value() && !path->empty() && (*path)[0] == N);   // today: through the portal to the unseen corner
    fresh();
    portalprobe::probe.avoid_dirs = {N};
    path = explorer::explore_dir(b.m, tiles, b.h, NOW, N, policy::NORMAL);
    CHECK(!path.has_value() || path->empty() || (*path)[0] != N);
}

// #9: the first turn is a normal turn now, so this runs execute_turn (Python called first_turn).
PT_TEST(portalprobe__test_first_turn_prefers_non_portal_step_but_takes_it_if_only_one)
{
    B b = board();
    const auto tiles = body3(b.m, b.h);
    stamp_self(b.m, tiles);
    FakeCt ct(16, 16, {5, 5}, 3, 5);
    normal_turn::execute_turn(ct, b.m, tiles_body(tiles), NOW);
    // ENOPTL, was MOVE N: T6. The fallback's N step crosses the portal (T6 = 0.093 * 3), E scores 0: MOVE E.
    CHECK(!ct.sent.empty() && startswith(ct.sent.back(), "MOVE E"));
    fresh();
    portalprobe::probe.avoid_dirs = {N};
    FakeCt ct2(16, 16, {5, 5}, 3, 5);
    normal_turn::execute_turn(ct2, b.m, tiles_body(tiles), NOW);
    CHECK(!ct2.sent.empty() && !startswith(ct2.sent.back(), "MOVE N"));
    for (int dd : {E, W}) b.m.set_edge(b.h, dd, 2, -1);
    fresh();
    FakeCt ct3(16, 16, {5, 5}, 3, 5);
    normal_turn::execute_turn(ct3, b.m, tiles_body(tiles), NOW);
    CHECK(!ct3.sent.empty() && startswith(ct3.sent.back(), "MOVE N"));
}

// --- step P (normal_turn._portal_yield)
PT_TEST(portalprobe__test_step_p)
{
    struct Row {
        int our_len;
        Peer peer;
        std::string expect;
    };
    for (const Row& r : std::vector<Row>{
             {5, {N, 3, 0, 1}, "portal-aside"},     // B short + intent: will cross; we are longer -> aside
             {3, {N, 5, 1, 0}, "portal-suicide"},   // B stuck: will cross; we are shorter -> suicide
             {3, {N, 3, 0, 1}, "portal-aside"},     // equal length -> aside
             {5, {N, 3, 0, 0}, "portal-aside"},     // B short, no intent: won't cross -> still aside (never split)
             {5, {N, 5, 0, 1}, "portal-aside"},     // B long, not stuck: won't cross -> aside
         }) {
        pt::reset();
        StepP s = step_p(r.our_len, {r.peer});
        CHECK_EQ(s.got, r.expect);
        if (r.expect == "portal-suicide") {
            CHECK_EQ(s.ct.sent, Strs{});
        } else {
            CHECK_EQ(s.ct.sent.size(), 1u);
            CHECK(!s.ct.sent.empty() && startswith(s.ct.sent[0], "MOVE ") && s.ct.sent[0] != "MOVE N");
            CHECK(!s.ct.sent.empty() && s.ct.sent[0].find("SPLIT") == std::string::npos);
        }
    }
}

PT_TEST(portalprobe__test_step_p_no_legal_step_and_crossing_peer_suicides)
{
    StepP s = step_p(5, {{N, 3, 0, 1}}, {E, W});   // S is the neck
    CHECK_EQ(s.got, std::string("portal-suicide"));
    CHECK_EQ(s.ct.sent, Strs{});
}

PT_TEST(portalprobe__test_step_p_no_legal_step_no_crossing_peer_goes_on)
{
    StepP s = step_p(5, {{N, 5, 0, 1}}, {E, W});
    CHECK(s.got != "portal-suicide" && s.got != "portal-aside");
}

PT_TEST(portalprobe__test_step_p_never_splits)
{
    B b = board();
    std::vector<int> tiles;
    for (int i = 7; i >= 0; --i) tiles.push_back(b.m.idx(5, 5 + i));
    stamp_self(b.m, tiles);
    FakeCt ct(16, 16, {5, 5}, 8, 5);
    portalprobe::probe.peers = {};
    CHECK(splitting::decide(ct, b.m, tiles_body(tiles), NOW, policy::NORMAL) > 0);   // splits without peers
    StepP s = step_p(8, {{N, 3, 0, 1}});
    CHECK_EQ(s.got, std::string("portal-aside"));
    CHECK_EQ(s.ct.sent.size(), 1u);
    CHECK(!s.ct.sent.empty() && startswith(s.ct.sent[0], "MOVE ") && s.ct.sent[0].find("SPLIT") == std::string::npos);
}

PT_TEST(portalprobe__test_step_p_longest_crossing_peer_decides)
{
    StepP s = step_p(5, {{N, 3, 0, 1}, {E, 6, 1, 0}});
    CHECK_EQ(s.got, std::string("portal-suicide"));
    CHECK_EQ(s.ct.sent, Strs{});
}

PT_TEST(portalprobe__test_no_peers_no_effect)
{
    StepP s = step_p(5, {});
    CHECK(s.got != "portal-suicide" && s.got != "portal-aside");
}

PT_TEST(portalprobe__test_step_p_aside_prefers_a_step_that_is_not_an_avoided_portal)
{
    actions::take();
    safety::clear_cache();
    pathfinding::clear_cache();
    B b = board();
    b.m.set_edge(b.h, E, 3, 11);
    b.m.set_edge(b.m.idx(12, 2), W, 3, 11);   // a second portal, E; W stays plain
    std::vector<int> tiles;
    for (int i = 4; i >= 0; --i) tiles.push_back(b.m.idx(5, 5 + i));
    stamp_self(b.m, tiles);
    FakeCt ct(16, 16, {5, 5}, 5, 5);
    portalprobe::probe.peers = {{N, 3, 0, 1}};
    portalprobe::probe.wall_dirs = {N};
    portalprobe::probe.avoid_dirs = {E};   // E is first in heading order after N
    CHECK_EQ(normal_turn::execute_turn(ct, b.m, tiles_body(tiles), NOW), std::string("portal-aside"));
    CHECK_EQ(ct.sent, (Strs{"MOVE W"}));
}

// N5 (spec 2026-10-06-sprint-checks-41 §8): the aside step is the first legal one, in heading order, that
// checks(with_portal(no_room(NORMAL))) passes: no avoided portal, no enemy head reaching it (E1), no ally closed in
// (F1). Here: head (5, 5) facing N, the peer walls N, our neck is S: the legal steps are E (6, 5), then W (4, 5).
PT_TEST(portalprobe__41_step_p_aside_skips_a_step_an_enemy_reaches_or_that_boxes_an_ally)
{
    const Peers peers = {{N, 3, 0, 1}};
    // an enemy head of length 1 (ours is 5): it reaches the tiles next to it
    auto enemy = [](mapping::Map& m, int x, int y) {
        const int i = m.idx(x, y);
        m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(1, 1, 0, 9));
        m.enemy_view.push_back(i);
        enemy_length::enemies.table.set(9, {NOW, true, 1});
    };
    // an ally head (7, 5), body (8, 5), kelp N and S: (6, 5), E's tile, is its last open side
    auto boxing_ally = [](mapping::Map& m) {
        const int h = m.idx(7, 5);
        m.occ[static_cast<std::size_t>(h)] = static_cast<int>(mapping::pack_occ(0, 1, 0, 6));
        m.occ[static_cast<std::size_t>(m.idx(8, 5))] = static_cast<int>(mapping::pack_occ(0, 0, 0, 6));
        m.ally_heads.push_back(h);
        m.set_edge(h, N, 2, -1);
        m.set_edge(h, S, 2, -1);
    };
    CHECK_EQ(step_p(5, peers).ct.sent, (Strs{"MOVE E"}));   // nothing in the way
    CHECK_EQ(step_p(5, peers, {}, [&](mapping::Map& m) { enemy(m, 7, 5); }).ct.sent, (Strs{"MOVE W"}));
    CHECK_EQ(step_p(5, peers, {}, boxing_ally).ct.sent, (Strs{"MOVE W"}));
    // every legal step flagged (E closes the ally in, W is next to an enemy head): the first legal one, E
    CHECK_EQ(step_p(5, peers, {}, [&](mapping::Map& m) {
                 boxing_ally(m);
                 enemy(m, 3, 5);
             }).ct.sent,
             (Strs{"MOVE E"}));
}

PT_TEST(portalprobe__test_step_p_debug_logs_run)
{
    config::DEBUG = true;
    struct Row {
        int our_len;
        Peer peer;
        std::string expect;
    };
    for (const Row& r : std::vector<Row>{{5, {N, 3, 0, 1}, "portal-aside"}, {3, {N, 5, 1, 0}, "portal-suicide"}}) {
        StepP s = step_p(r.our_len, {r.peer});
        CHECK_EQ(s.got, r.expect);
        const std::string prefix = "PORTAL " + r.expect.substr(7) + " " + std::to_string(NOW) + " " +
                                   std::to_string(r.our_len) + " ";
        bool any = false;
        for (const auto& l : s.ct.logs) any = any || startswith(l, prefix);
        CHECK(any);
    }
}

PT_TEST(portalprobe__test_sprint_unknown_exit_first_step_respects_wall)
{
    mapping::Map m = see_all(blank(16, 16, NOW));
    m.my_team = 0;
    const int h = m.idx(5, 5);
    const std::vector<int> tiles{m.idx(5, 7), m.idx(5, 6), h};
    stamp_self(m, tiles);
    m.set_edge(h, N, 3, 9);   // unknown exit
    const checks::Spec spec = checks::no_room(policy::NORMAL);   // the levels the sprint tests ran with before #41
    CHECK_EQ(movement::plan_turn(m, tiles, h, {N}, NOW, {}, spec, policy::NORMAL).steps, (std::vector<int>{N}));
    portalprobe::probe.wall_dirs = {N};
    CHECK_EQ(movement::plan_turn(m, tiles, h, {N}, NOW, {}, spec, policy::NORMAL).steps, std::vector<int>{});
}
