// Port of v22 tests/test_queen_survival.py (43 tests; 43 ported, 0 not ported: see NOT_PORTED).
// Local helpers stand in for the Python imports from test_defense (setup, see_rest), test_queen_turn (setup) and
// test_intel (update). Four tests change for issue #9 (no special first turn) and two use the safety turn cache
// as the seam for the monkeypatched trap_class; see the comments on those tests.
#include "check.hh"
#include "communication.hpp"
#include "defense.hpp"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "movement.hpp"
#include "normal_turn.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "queen_turn.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
#include <set>
#include <string>
#include <utility>
#include <vector>

using namespace pt;

namespace {
constexpr int NOW = 5;
constexpr int DNOW = 50;
constexpr int RNOW = 20;
using Tiles = std::vector<std::pair<int, int>>;
const policy::Policy& NORMAL = policy::NORMAL;
const policy::Policy& QUEEN = policy::QUEEN;
const Tiles QUEEN3{{10, 10}, {10, 11}, {10, 12}};   // head (10, 10) facing north
const Tiles QUEEN_BODY{{10, 10}, {10, 11}, {10, 12}};

mapping::Map open_board(int w = 20, int h = 20)
{
    mapping::Map m = see_all(blank(w, h, NOW));
    m.my_team = 0;
    return m;
}

int pack(int team, int head, int d, int id) { return static_cast<int>(mapping::pack_occ(team, head, d, id)); }

// test_defense.setup: the queen (id 0, team A); enemies: [(xys head first, id)]; lengths: {id: (sure, n)}.
struct DefenseSetup {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
    DefenseSetup(const Tiles& body_xys, const std::vector<std::pair<Tiles, int>>& enemies = {},
                 const std::set<XYD>& kelp = {}, const std::vector<std::pair<int, std::pair<bool, int>>>& lengths = {})
        : ct(20, 20, body_xys[0], 3, 0, Team::A, D::NORTH, -1), m(20, 20)
    {
        ct.set_body(body_xys);
        for (const auto& [xys, did] : enemies) ct.place(xys, did, Team::B);
        ct.kelp.insert(kelp.begin(), kelp.end());
        m.update(ct, DNOW);
        body.update(ct, m);
        enemy_length::enemies.update(ct, m);
        for (const auto& [did, sn] : lengths) enemy_length::enemies.table.set(did, {DNOW, sn.first, sn.second});
    }
};

// test_queen_turn.setup: a queen (id 0) with body_xys (head first), no spawn tiles, seen in round NOW.
struct QueenSetup {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
    QueenSetup(int w, int h, const Tiles& body_xys, const std::set<XYD>& kelp = {})
        : ct(w, h, body_xys[0], 3, 0, Team::A, D::NORTH, -1), m(w, h)
    {
        ct.set_body(body_xys);
        ct.kelp.insert(kelp.begin(), kelp.end());
        m.update(ct, NOW);
        body.update(ct, m);
        enemy_length::enemies.update(ct, m);
    }
};

// test_intel.setup + update: a dragon of team A on a 30x30 board; allies / enemies: [(xys head first, id)].
struct IntelSetup {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
    IntelSetup(int now, const policy::Policy& pol, const std::vector<std::uint64_t>& sonar = {},
               const std::vector<std::pair<Tiles, int>>& allies = {},
               const std::vector<std::pair<Tiles, int>>& enemies = {})
        : ct(30, 30, {10, 10}, 3, &pol == &QUEEN ? 0 : 5, Team::A, D::NORTH, -1), m(30, 30)
    {
        ct.set_body({{10, 10}, {10, 11}, {10, 12}});
        for (const auto& [xys, did] : allies) ct.place(xys, did, Team::A);
        for (const auto& [xys, did] : enemies) ct.place(xys, did, Team::B);
        ct.sonar_in = sonar;
        m.update(ct, now);
        body.update(ct, m);
        intel::board.update(ct, m, now, pol);
    }
};

// defense.fake_choose seam: trap_class reads the safety turn cache first, so the classes are seeded there
// (as tests/test_defense.cp does). cands: (tile, dist, steps, class, reached) in path order.
// Python also returns the list of tiles trap_class was asked about; that list is not recorded here, only its
// length (choose's `checked`).
std::tuple<int, int, int, int> fake_choose(const mapping::Map& m,
                                           const std::vector<std::tuple<int, int, int, int, int>>& cands,
                                           const std::set<int>& flagged = {})
{
    safety::clear_cache();
    auto& cache = safety::_turn_cache(m, NOW);
    defense::Ends ends;
    defense::Dist dist;
    for (const auto& [t, d, steps, code, reached] : cands) {
        safety::SafetyKey key;
        key.body = {t};
        key.room_tiles = checks::room_tiles(checks::Room::R3);   // #41: the level defense reads trap classes at
        key.cross_portals = defense::POL.cross_portals;
        // allies_open stays false: _raw's key for the queen's default room tier (1)
        cache.set(key, safety::SafetyVal(std::make_tuple(code, reached)));
        ends.set(t, defense::End{std::vector<int>(static_cast<std::size_t>(steps), N), {}, {t}});
        dist.set(t, d);
    }
    return defense::choose(m, ends, flagged, dist, NOW);
}
using C = std::tuple<int, int, int, int>;

// Queen head (5, 5) on a seen 10x10 board: kelp E and S, an unknown-exit portal N, a linked portal W
// (partner on the east edge of (2, 2)).
struct PortalBox {
    mapping::Map m;
    int h;
    int exit_w;
};
PortalBox portal_box()
{
    mapping::Map m = see_all(blank(10, 10, NOW));
    m.my_team = 0;
    const int h = m.idx(5, 5);
    m.set_edge(h, E, 2, -1);
    m.set_edge(h, S, 2, -1);
    m.set_edge(h, N, 3, 8);   // exit unknown
    m.set_edge(h, W, 3, 7);
    m.set_edge(m.idx(2, 2), E, 3, 7);
    const int exit_w = m.nbr[static_cast<std::size_t>(h * 4 + W)];
    CHECK(exit_w >= 0 && m.nbr[static_cast<std::size_t>(h * 4 + N)] == -2);
    // spec 2026-10-09-queen-seen-portals: the W exit last seen a round ago, so W is still a portal she won't cross
    m.last_seen[static_cast<std::size_t>(exit_w)] = NOW - 1;
    return PortalBox{std::move(m), h, exit_w};
}

mapping::Map ring_board(const Tiles& ring_xys)
{
    mapping::Map m = open_board();
    for (const auto& [x, y] : ring_xys) m.reserved.insert(m.idx(x, y));
    return m;
}

// A normal dragon (id 5) at (5, 5): kelp E, S, W; north (5, 4) is a ring tile. on_ring: "friend" or "enemy"
// puts that dragon's head (seen this round) on the ring tile.
struct RingBoxed {
    mapping::Map m;
    int h;
    FakeCt ct;
};
RingBoxed ring_boxed(int length, const std::string& on_ring = "")
{
    mapping::Map m = ring_board({{5, 4}});
    const int h = m.idx(5, 5);
    for (int d : {E, S, W}) m.set_edge(h, d, 2, -1);
    if (on_ring == "friend") m.occ[static_cast<std::size_t>(m.idx(5, 4))] = pack(0, 1, 0, 0);
    else if (on_ring == "enemy") m.occ[static_cast<std::size_t>(m.idx(5, 4))] = pack(1, 1, 0, 9);
    return RingBoxed{std::move(m), h, FakeCt(20, 20, {5, 5}, length, 5)};
}
}  // namespace

// --- §1 portal_side -------------------------------------------------------------

PT_TEST(queen_survival__test_portal_side_any_side_linked_or_not)
{
    mapping::Map m = open_board();
    const int t = m.idx(5, 5);
    CHECK(!safety::portal_side(m, t, NOW));
    m.set_edge(t, S, 3, 4);   // exit unknown
    CHECK(safety::portal_side(m, t, NOW));
    CHECK(safety::portal_side(m, m.idx(5, 6), NOW));   // the tile across that edge has it too
    CHECK(!safety::portal_side(m, m.idx(5, 4), NOW));
    mapping::Map m2 = open_board();
    m2.set_edge(m2.idx(5, 5), E, 3, 7);
    m2.set_edge(m2.idx(14, 15), E, 3, 7);   // linked
    // spec 2026-10-09-queen-seen-portals: both exits ((15, 15) and (6, 5)) last seen a round ago
    m2.last_seen[static_cast<std::size_t>(m2.idx(15, 15))] = NOW - 1;
    m2.last_seen[static_cast<std::size_t>(m2.idx(6, 5))] = NOW - 1;
    CHECK(safety::portal_side(m2, m2.idx(5, 5), NOW) && safety::portal_side(m2, m2.idx(14, 15), NOW));
}

// C++ only (spec 2026-10-09-queen-seen-portals): a linked portal whose exit is seen this round is no portal side;
// one whose exit was seen last round is. A tile with two portal sides, one exit seen and one not, still is.
PT_TEST(queen_survival__test_portal_side_skips_a_portal_whose_exit_is_seen_now)
{
    mapping::Map m = open_board();
    const int a = m.idx(5, 5), b = m.idx(14, 15);
    m.set_edge(a, E, 3, 7);
    m.set_edge(b, E, 3, 7);   // linked: east of a lands on (15, 15), east of b on (6, 5), both in view
    CHECK(!safety::portal_side(m, a, NOW) && !safety::portal_side(m, b, NOW));
    CHECK(!safety::portal_side(m, m.idx(6, 5), NOW));   // the tile across a's edge: its exit (14, 15) is in view
    m.last_seen[static_cast<std::size_t>(m.idx(15, 15))] = NOW - 1;
    CHECK(safety::portal_side(m, a, NOW));
    CHECK(!safety::portal_side(m, b, NOW));             // b's exit (6, 5) is still in view
    CHECK(!safety::portal_side(m, a, NOW - 1));         // "this round" is the now passed in
    m.last_seen[static_cast<std::size_t>(m.idx(15, 15))] = NOW;
    m.set_edge(a, N, 3, 8);   // a second portal side, exit unknown
    CHECK(safety::portal_side(m, a, NOW));
    // enemy_check's E4 follows it: the seen-exit tile b is not flagged, a is
    const std::vector<int> body = tiles(m, std::vector<XY>{{5, 7}, {5, 6}});
    CHECK(!safety::enemy_check(m, b, NOW, body, checks::Enemy::E4));
    CHECK(safety::enemy_check(m, a, NOW, body, checks::Enemy::E4));
    const auto reaches = safety::enemy_reaches(m, NOW, {}, checks::Enemy::E4);
    CHECK(!safety::enemy_check_pre(m, b, NOW, body, reaches, checks::Enemy::E4));
    CHECK(safety::enemy_check_pre(m, a, NOW, body, reaches, checks::Enemy::E4));
}

PT_TEST(queen_survival__test_portal_side_unknown_tile_and_unseen_edges)
{
    mapping::Map m(20, 20);   // nothing seen: every edge 0
    CHECK(!safety::portal_side(m, m.idx(5, 5), NOW));
    CHECK(!safety::portal_side(m, -1, NOW));
}

PT_TEST(queen_survival__test_queen_enemy_check_flags_a_portal_side_tile_with_no_enemy_in_view)
{
    mapping::Map m = open_board();
    const int idx = m.idx(5, 5);
    m.set_edge(idx, W, 3, 4);
    const std::vector<int> body{m.idx(5, 7), m.idx(5, 6)};
    CHECK(m.enemy_view.empty());
    CHECK(safety::enemy_check(m, idx, NOW, body, checks::Enemy::E4) == true);
    CHECK(safety::enemy_check(m, idx, NOW, body, checks::Enemy::E1) == false);
    CHECK(safety::enemy_check(m, m.idx(6, 6), NOW, body, checks::Enemy::E4) == false);
}

PT_TEST(queen_survival__test_enemy_check_pre_matches_enemy_check_on_portal_sides)
{
    mapping::Map m = open_board();
    const int idx = m.idx(5, 5);
    m.set_edge(idx, W, 3, 4);
    const std::vector<int> body{m.idx(5, 7), m.idx(5, 6)};
    for (const checks::Enemy level : {checks::Enemy::E4, checks::Enemy::E1})
        CHECK(safety::enemy_check_pre(m, idx, NOW, body, {}, level) == safety::enemy_check(m, idx, NOW, body, level));
    CHECK(safety::enemy_check_pre(m, idx, NOW, body, {}, checks::Enemy::E4, false) == false);
}

PT_TEST(queen_survival__test_portal_side_flag_leaves_the_enemy_cache_alone)
{
    mapping::Map m = open_board();
    m.enemy_view = {m.idx(0, 0)};   // something in view, so the cache is used
    const int idx = m.idx(5, 5);
    m.set_edge(idx, W, 3, 4);
    CHECK(safety::enemy_check(m, idx, NOW, {}, checks::Enemy::E4) == true);
    CHECK_EQ(safety::_enemy_cache.size(), 0u);
}

// --- §1 defense -----------------------------------------------------------------

PT_TEST(queen_survival__test_portal_sides_alone_do_not_trigger_defense)
{
    DefenseSetup s(QUEEN3);
    for (int t : {s.m.idx(9, 10), s.m.idx(10, 9), s.m.idx(11, 10)}) s.m.set_edge(t, N, 3, 4);
    CHECK(defense::defend(s.ct, s.m, s.body, DNOW) == false);
    CHECK_EQ(s.ct.sent, (Strs{}));
}

PT_TEST(queen_survival__test_defense_avoids_a_portal_side_tile)
{
    // as test_defense.test_hides_on_a_safe_tile (N chosen over W), but N (10, 9) has a portal on its north
    // side: W now. defense-r05: was the portal on W's west side moving her to N, which BFS order now picks anyway.
    DefenseSetup s(QUEEN3, {{{{12, 10}, {13, 10}}, 9}}, {}, {{9, {true, 2}}});
    s.m.set_edge(s.m.idx(10, 9), N, 3, 4);
    CHECK(defense::defend(s.ct, s.m, s.body, DNOW) == true);
    CHECK_EQ(s.ct.sent, (Strs{"MOVE W"}));
}

// --- §1 idle and fallback -------------------------------------------------------

PT_TEST(queen_survival__test_idle_keeps_off_a_portal_side_tile)
{
    hp::EXPLORE = false;
    QueenSetup s(20, 20, QUEEN_BODY);
    s.m.set_edge(s.m.idx(10, 9), N, 3, 4);   // the heading step's tile is portal-side
    CHECK_EQ(queen_turn::execute_turn(s.ct, s.m, s.body, NOW), std::string("idle"));
    CHECK_EQ(s.ct.sent, (Strs{"MOVE E"}));
}

PT_TEST(queen_survival__test_fallback_takes_a_portal_side_step_when_it_is_the_only_one)
{
    hp::EXPLORE = false;
    QueenSetup s(20, 20, QUEEN_BODY, {{10, 10, E}, {10, 10, W}});   // only north is legal
    s.m.set_edge(s.m.idx(10, 9), N, 3, 4);
    CHECK_EQ(queen_turn::execute_turn(s.ct, s.m, s.body, NOW), std::string("risky"));
    CHECK_EQ(s.ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(queen_survival__test_first_turn_keeps_off_a_portal_side_tile)
{
    // #9: there is no special first turn any more; the same board on the normal chain (default hp) must
    // still keep off the portal-side tile (10, 9) the heading step would take (it explores east).
    {
        // control: the same board without the portal side, she takes the heading step N
        QueenSetup c(20, 20, QUEEN_BODY);
        CHECK_EQ(queen_turn::execute_turn(c.ct, c.m, c.body, NOW), std::string("explore"));
        CHECK_EQ(c.ct.sent, (Strs{"MOVE N"}));
    }
    actions::take();
    fresh_board();
    QueenSetup s(20, 20, QUEEN_BODY);
    s.m.set_edge(s.m.idx(10, 9), N, 3, 4);
    const std::string what = queen_turn::execute_turn(s.ct, s.m, s.body, NOW);
    CHECK_EQ(what, std::string("explore"));
    CHECK_EQ(s.ct.sent, (Strs{"MOVE E"}));
}

PT_TEST(queen_survival__test_no_strategic_split_while_her_head_tile_is_portal_side)
{
    QueenSetup s(20, 20, {{10, 10}, {10, 11}, {10, 12}, {10, 13}});
    const int head = s.m.idx(10, 10);
    CHECK(queen_turn::_split_safe(s.m, s.body.tiles, head, 2, NOW) == true);
    s.m.set_edge(head, W, 3, 4);
    safety::clear_cache();
    CHECK(queen_turn::_split_safe(s.m, s.body.tiles, head, 2, NOW) == false);
}

// --- §2 portals as the queen's last resort --------------------------------------

PT_TEST(queen_survival__test_trapped_queen_splits_before_taking_a_portal)
{
    auto [m, h, exit_w] = portal_box();
    FakeCt ct(10, 10, {5, 5}, 6, 0);
    CHECK_EQ(movement::trapped(ct, m, h, NOW, QUEEN), std::string("split"));
    // #34 (spec 2026-10-04-queen-death-34.md §3): was SPLIT 2. Portals she won't cross and kelp box her in for
    // sure (no dragon side), so she splits off all but 2.
    CHECK_EQ(ct.sent, (Strs{"SPLIT 4"}));
}

PT_TEST(queen_survival__test_trapped_queen_takes_a_linked_portal_before_an_unknown_one)
{
    config::DEBUG = true;
    auto [m, h, exit_w] = portal_box();
    FakeCt ct(10, 10, {5, 5}, 3, 0);   // can't split 2
    CHECK_EQ(movement::trapped(ct, m, h, NOW, QUEEN), std::string("portal"));
    CHECK_EQ(ct.sent, (Strs{"MOVE W"}));
    CHECK(!ct.logs.empty());
    if (ct.logs.empty()) return;
    CHECK_EQ(ct.logs.back(), "QUEEN portal " + std::to_string(NOW) + " " + std::to_string(W));
}

PT_TEST(queen_survival__test_trapped_queen_skips_a_linked_portal_whose_exit_holds_a_dragon)
{
    auto [m, h, exit_w] = portal_box();
    m.occ[static_cast<std::size_t>(exit_w)] = pack(1, 0, 0, 9);   // seen this round (last_seen == NOW)
    m.last_seen[static_cast<std::size_t>(exit_w)] = NOW;           // (portal_box leaves the exit a round old)
    {
        FakeCt ct(10, 10, {5, 5}, 3, 0);
        CHECK_EQ(movement::trapped(ct, m, h, NOW, QUEEN), std::string("portal"));
        CHECK_EQ(ct.sent, (Strs{"MOVE N"}));   // the unknown exit
    }
    m.last_seen[static_cast<std::size_t>(exit_w)] = NOW - 1;   // an old sighting doesn't block
    FakeCt ct(10, 10, {5, 5}, 3, 0);
    CHECK_EQ(movement::trapped(ct, m, h, NOW, QUEEN), std::string("portal"));
    CHECK_EQ(ct.sent, (Strs{"MOVE W"}));
}

PT_TEST(queen_survival__test_trapped_queen_with_no_portal_sends_nothing)
{
    mapping::Map m = see_all(blank(10, 10, NOW));
    const int h = m.idx(5, 5);
    for (int d = 0; d < 4; ++d) m.set_edge(h, d, 2, -1);
    {
        FakeCt ct(10, 10, {5, 5}, 3, 0);
        CHECK_EQ(movement::trapped(ct, m, h, NOW, QUEEN), std::string("none"));
        CHECK_EQ(ct.sent, (Strs{}));
    }
    auto [m2, h2, exit_w] = portal_box();
    FakeCt ct(10, 10, {5, 5}, 3, 0);
    CHECK_EQ(movement::trapped(ct, m2, -1, NOW, QUEEN), std::string("none"));   // head unknown: no portal step
}

PT_TEST(queen_survival__test_normal_trapped_never_takes_the_portal_step)
{
    auto [m, h, exit_w] = portal_box();
    CHECK_EQ(movement::portal_step(m, h, NOW), W);
    FakeCt ct(10, 10, {5, 5}, 3, 5);
    CHECK_EQ(movement::trapped(ct, m, h, NOW, NORMAL), std::string("none"));
    CHECK_EQ(ct.sent, (Strs{}));
}

PT_TEST(queen_survival__test_queen_turn_returns_portal_from_her_fallback_and_first_turn)
{
    // #9: the first turn is the normal chain, so Python's loop over first in (False, True) is one pass.
    QueenSetup s(20, 20, QUEEN_BODY, {{10, 10, N}, {10, 10, E}});
    s.m.set_edge(s.m.idx(10, 10), W, 3, 8);   // unknown exit west: her only way out
    safety::clear_cache();
    pathfinding::clear_cache();
    CHECK_EQ(queen_turn::execute_turn(s.ct, s.m, s.body, NOW), std::string("portal"));
    CHECK_EQ(s.ct.sent, (Strs{"MOVE W"}));
}

// --- §3 the ring round the queen's head -------------------------------------------

PT_TEST(queen_survival__test_ring_from_sight)
{
    IntelSetup s(RNOW, NORMAL, {}, {{{{12, 8}, {12, 9}}, 0}});   // our queen in view
    CHECK_EQ(s.m.reserved, (std::set<int>{s.m.idx(12, 7), s.m.idx(13, 8), s.m.idx(12, 9), s.m.idx(11, 8)}));
}

PT_TEST(queen_survival__test_ring_from_age_0_sonar_but_not_age_1)
{
    {
        IntelSetup s(RNOW, NORMAL, {communication::encode_queen(20, 20, RNOW)});
        CHECK_EQ(s.m.reserved, (std::set<int>{s.m.idx(20, 19), s.m.idx(21, 20), s.m.idx(20, 21), s.m.idx(19, 20)}));
    }
    intel::board.reset();
    IntelSetup s(RNOW, NORMAL, {communication::encode_queen(20, 20, RNOW - 1)});
    CHECK_EQ(intel::board.queen_xy(RNOW), (std::optional<std::tuple<int, int>>(std::make_tuple(20, 20))));   // still her position for the relay ...
    CHECK_EQ(s.m.reserved, (std::set<int>{}));   // ... but too old for a ring
}

PT_TEST(queen_survival__test_no_ring_without_our_queen_this_round)
{
    {
        IntelSetup s(RNOW, NORMAL);
        CHECK_EQ(s.m.reserved, (std::set<int>{}));
    }
    intel::board.reset();
    {
        IntelSetup s(RNOW, NORMAL, {}, {{{{12, 8}, {12, 9}}, 7}});   // an ally, not the queen
        CHECK_EQ(s.m.reserved, (std::set<int>{}));
    }
    intel::board.reset();
    IntelSetup s(RNOW, NORMAL, {}, {}, {{{{12, 8}, {12, 9}}, 1}});   // the enemy queen
    CHECK_EQ(s.m.reserved, (std::set<int>{}));
}

PT_TEST(queen_survival__test_the_queens_process_never_fills_the_ring)
{
    IntelSetup s(RNOW, QUEEN, {communication::encode_queen(20, 20, RNOW)});
    CHECK_EQ(s.m.reserved, (std::set<int>{}));
    s.m.reserved = {s.m.idx(1, 1)};
    intel::board.update(s.ct, s.m, RNOW, QUEEN);
    CHECK_EQ(s.m.reserved, (std::set<int>{}));
}

PT_TEST(queen_survival__test_ring_is_rebuilt_every_turn)
{
    IntelSetup s(RNOW, NORMAL, {communication::encode_queen(20, 20, RNOW)});
    CHECK(!s.m.reserved.empty());
    s.ct.sonar_in = {};
    intel::board.update(s.ct, s.m, RNOW + 1, NORMAL);   // heard last round: age 1 now
    CHECK_EQ(s.m.reserved, (std::set<int>{}));
}

PT_TEST(queen_survival__test_can_enter_and_why_not_treat_the_ring_as_a_wall)
{
    mapping::Map m = ring_board({{5, 4}});
    const int head = m.idx(5, 5), ring = m.idx(5, 4);
    CHECK(!pathfinding::can_enter(m, ring, 1, NOW));
    const pathfinding::VirtualBody vb(std::vector<int>{m.idx(5, 6), head});
    CHECK(!pathfinding::can_enter(m, ring, 5, NOW, 0, &vb));
    CHECK(pathfinding::can_enter(m, m.idx(6, 5), 1, NOW));
    CHECK_EQ(movement::why_not(m, head, N, NOW, NORMAL), std::string("queen"));
    CHECK_EQ(movement::why_not(m, head, E, NOW, NORMAL), std::string(""));
    m.occ[static_cast<std::size_t>(ring)] = pack(0, 0, 0, 7);   // a dragon on the ring tile: "dragon" first
    CHECK_EQ(movement::why_not(m, head, N, NOW, NORMAL), std::string("dragon"));
}

PT_TEST(queen_survival__test_sprint_stops_before_a_ring_tile)
{
    mapping::Map m = ring_board({{5, 5}});
    std::vector<int> body;   
    for (int i = 0; i < 9; ++i) body.push_back(m.idx(5, 7 + 8 - i));   // 9 long, head (5, 7) facing north: 3 free steps
    const std::vector<int> n3{N, N, N};
    auto steps = [&] {   // the levels the sprint tests ran with before #41: no_room(NORMAL), E1 F1 and no room check
        return movement::plan_turn(m, body, body.back(), n3, NOW, {}, checks::no_room(NORMAL), NORMAL).steps;
    };
    CHECK_EQ(steps(), (std::vector<int>{N}));
    m.reserved = {m.idx(5, 6)};
    CHECK_EQ(steps(), (std::vector<int>{}));
    m.reserved = {};
    CHECK_EQ(steps(), n3);
}

PT_TEST(queen_survival__test_searches_go_round_the_ring)
{
    mapping::Map m = ring_board({{5, 4}});
    const int head = m.idx(5, 5), ring = m.idx(5, 4);
    auto s = pathfinding::bfs(m, head, NOW);
    CHECK_EQ(s->dist_to(ring), -1);
    CHECK_EQ(s->dist_to(m.idx(5, 3)), 4);   // round the ring tile, not through it
    const pathfinding::VirtualBody vb(std::vector<int>{m.idx(5, 6), head});
    auto vs = pathfinding::bfs(m, head, NOW, {}, -1, 0, &vb, true);
    CHECK_EQ(vs->dist_to(ring), -1);
    CHECK_EQ(std::get<0>(pathfinding::astar(m, head, ring, NOW)), pathfinding::UNREACHABLE);
    const int target = m.idx(5, 2);
    const int d = pathfinding::astar_toward(m, head, m.idx(5, 1), NOW, [&](int i) { return i == target; }, 200);
    CHECK(d == E || d == W);
}

PT_TEST(queen_survival__test_room_search_counts_the_ring_as_a_wall)
{
    mapping::Map m = blank(12, 12, NOW);
    Tiles corridor;
    for (int x = 2; x < 10; ++x) corridor.push_back({x, 5});   // a corridor y=5, x=2..9
    carve(m, corridor);
    const auto body = tiles(m, Tiles{{2, 5}, {3, 5}, {4, 5}});   // head (4, 5) facing east
    m.reserved = {};
    CHECK_EQ(std::get<1>(safety::_safety(m, body, {}, NOW, false, checks::Room::R1, NORMAL)), 5);
    safety::clear_cache();
    m.reserved = {m.idx(6, 5)};
    CHECK_EQ(std::get<1>(safety::_safety(m, body, {}, NOW, false, checks::Room::R1, NORMAL)), 1);
}

PT_TEST(queen_survival__test_trapped_normal_splits_rather_than_step_onto_the_ring)
{
    // §3 amendment (user: "an normal bot shd rather die then go to our queen adjacent tile")
    {
        auto [m, h, ct] = ring_boxed(6);
        CHECK_EQ(movement::trapped(ct, m, h, NOW, NORMAL), std::string("split"));
        CHECK_EQ(ct.sent, (Strs{"SPLIT 4"}));
    }
    auto [m, h, ct] = ring_boxed(6);
    CHECK_EQ(movement::step(ct, m, h, N, NOW, NORMAL), -1);   // step()'s safety net splits too
    CHECK_EQ(ct.sent, (Strs{"SPLIT 4"}));
}

PT_TEST(queen_survival__test_trapped_normal_that_cannot_split_dies_rather_than_step_onto_the_ring)
{
    {
        auto [m, h, ct] = ring_boxed(2);
        CHECK_EQ(movement::trapped(ct, m, h, NOW, NORMAL), std::string("none"));
        CHECK_EQ(ct.sent, (Strs{}));
    }
    auto [m, h, ct] = ring_boxed(2);
    CHECK_EQ(movement::step(ct, m, h, N, NOW, NORMAL), -1);
    CHECK_EQ(ct.sent, (Strs{}));
}

PT_TEST(queen_survival__test_trapped_normal_trades_into_an_enemy_head_on_the_ring)
{
    auto [m, h, ct] = ring_boxed(2, "enemy");
    CHECK_EQ(movement::trapped(ct, m, h, NOW, NORMAL), std::string("trapped"));
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(queen_survival__test_trapped_normal_never_steps_onto_a_ring_tile_holding_a_friend)
{
    {
        auto [m, h, ct] = ring_boxed(6, "friend");
        CHECK_EQ(movement::trapped(ct, m, h, NOW, NORMAL), std::string("split"));
        CHECK_EQ(ct.sent, (Strs{"SPLIT 4"}));
    }
    auto [m, h, ct] = ring_boxed(2, "friend");
    CHECK_EQ(movement::trapped(ct, m, h, NOW, NORMAL), std::string("none"));
    CHECK_EQ(ct.sent, (Strs{}));
}

PT_TEST(queen_survival__test_the_queen_never_takes_a_ring_step)
{
    auto [m, h, unused] = ring_boxed(3);
    FakeCt ct(20, 20, {5, 5}, 3, 0);
    CHECK_EQ(movement::trapped(ct, m, h, NOW, QUEEN), std::string("none"));
    CHECK_EQ(ct.sent, (Strs{}));
}

PT_TEST(queen_survival__test_normal_first_turn_keeps_off_the_ring)
{
    // #9: no special first turn; the normal chain on the same board (her head 2 north of ours). The old explore
    // (HEXPLORE off) steps E; the heuristic one W (below).
    hp::HEXPLORE = false;
    {
        // control: the same board without her (no ring), the heading step N is taken
        IntelSetup c(RNOW, NORMAL);
        CHECK(c.m.reserved.count(c.m.idx(10, 9)) == 0);
        CHECK_EQ(normal_turn::execute_turn(c.ct, c.m, c.body, RNOW), std::string("explore"));
        CHECK_EQ(c.ct.sent, (Strs{"MOVE N"}));
    }
    actions::take();
    fresh_board();
    IntelSetup s(RNOW, NORMAL, {}, {{{{10, 8}, {11, 8}}, 0}});
    CHECK(s.m.reserved.count(s.m.idx(10, 9)) == 1);
    {
        const std::string what = normal_turn::execute_turn(s.ct, s.m, s.body, RNOW);
        CHECK_EQ(what, std::string("explore"));
        CHECK_EQ(s.ct.sent, (Strs{"MOVE E"}));
    }
    // Spec 2026-10-09-heuristic-explore (HEXPLORE on): the ring tile (10, 9) is reserved, so the search never enters
    // it. The best end state is a window corner (33 new tiles, progress 3), and no path can start N: the step taken
    // is W, off the ring.
    actions::take();
    fresh_board();
    hp::HEXPLORE = true;
    IntelSetup h(RNOW, NORMAL, {}, {{{{10, 8}, {11, 8}}, 0}});
    CHECK_EQ(normal_turn::execute_turn(h.ct, h.m, h.body, RNOW), std::string("explore"));
    CHECK_EQ(h.ct.sent, (Strs{"MOVE W"}));
}

// --- §4 trap_class --------------------------------------------------------------

PT_TEST(queen_survival__test_trap_class_room_maybe_trapped)
{
    {
        mapping::Map m = see_all(blank(12, 12, NOW));
        const auto body = tiles(m, Tiles{{2, 5}, {3, 5}, {4, 5}});
        CHECK_EQ(std::get<0>(safety::trap_class(m, body, NOW, checks::Room::R3, QUEEN)), safety::ROOM);
    }
    // a dead end whose far edge is unseen: maybe trapped (raw fog; her level R2 reads it as DEAD_END, below)
    Tiles dead_end;
    for (int x = 2; x < 9; ++x) dead_end.push_back({x, 5});
    dead_end.push_back({8, 6});
    dead_end.push_back({8, 7});
    fresh_board();
    mapping::Map m = blank(12, 12, NOW);
    carve(m, dead_end, {{8, 7, S}});
    const auto body = tiles(m, Tiles{{5, 5}, {6, 5}, {7, 5}});
    const auto [code, reached] = safety::trap_class(m, body, NOW, checks::Room::R3, QUEEN);
    CHECK(code == safety::UNCERTAIN_DEAD_END && reached > 0);
    // #41: the queen's DEAD_END is the raw fog read through her level R2 (the old rewrite)
    const auto [raw, cnt] = safety::_safety(m, body, {}, NOW, false, checks::Room::R2, QUEEN);
    CHECK_EQ(checks::level_code(checks::Room::R2, raw, cnt), safety::DEAD_END);
    // the same dead end, every edge seen: definitely trapped
    mapping::Map m2 = blank(12, 12, NOW);
    carve(m2, dead_end);
    CHECK_EQ(std::get<0>(safety::trap_class(m2, body, NOW, checks::Room::R3, QUEEN)), safety::DEAD_END);
}

PT_TEST(queen_survival__test_trap_class_reached_ranks_pockets)
{
    // head (6, 5) facing west in a 1-wide corridor closed at both ends: 2 tiles ahead, then 5
    Tiles a, b;
    for (int x = 4; x < 9; ++x) a.push_back({x, 5});
    for (int x = 1; x < 9; ++x) b.push_back({x, 5});
    mapping::Map m = blank(12, 12, NOW);
    carve(m, a);
    const auto small = safety::trap_class(m, tiles(m, Tiles{{8, 5}, {7, 5}, {6, 5}}), NOW, checks::Room::R3, QUEEN);
    mapping::Map m2 = blank(12, 12, NOW);
    carve(m2, b);
    const auto big = safety::trap_class(m2, tiles(m2, Tiles{{8, 5}, {7, 5}, {6, 5}}), NOW, checks::Room::R3, QUEEN);
    CHECK(std::get<0>(small) == std::get<0>(big) && std::get<0>(big) == safety::DEAD_END);
    CHECK(std::get<1>(big) > std::get<1>(small));
}

PT_TEST(queen_survival__test_trap_class_empty_body_or_unknown_head)
{
    mapping::Map m = see_all(blank(12, 12, NOW));
    CHECK_EQ(safety::trap_class(m, {}, NOW, checks::Room::R3, QUEEN), (std::tuple<int, int>(safety::DEAD_END, 0)));
    CHECK_EQ(safety::trap_class(m, {m.idx(2, 2), -1}, NOW, checks::Room::R3, QUEEN),
             (std::tuple<int, int>(safety::DEAD_END, 0)));
}

// --- §4 defense.choose ------------------------------------------------------------

PT_TEST(queen_survival__test_an_unflagged_trapped_tile_beats_a_flagged_room_one)
{
    // defense-r05 (spec 2026-10-06-defense-r05 §4.3): the key leads with the flag (was test_a_flagged_room_tile_
    // beats_an_unflagged_trapped_one, #34). A tile R0.5 calls certain death never gets here (defend drops it).
    const mapping::Map m(16, 16);
    const int ROOM = safety::ROOM, TRAPPED = safety::DEAD_END;
    // Python also asserts the check order calls == [1, 2] (unflagged first); only the count (4th) is visible.
    CHECK(fake_choose(m, {{1, 9, 1, TRAPPED, 3}, {2, 2, 1, ROOM, 40}}, {2}) == (C{1, TRAPPED, 3, 2}));
}

PT_TEST(queen_survival__test_maybe_beats_trapped_and_trapped_ranks_by_reached)
{
    const mapping::Map m(16, 16);
    const int MAYBE = safety::UNCERTAIN_DEAD_END, TRAPPED = safety::DEAD_END;
    {
        const C r = fake_choose(m, {{1, 9, 1, TRAPPED, 30}, {2, 1, 1, MAYBE, 2}});
        CHECK(std::get<0>(r) == 2 && std::get<1>(r) == MAYBE);
    }
    const C r = fake_choose(m, {{1, 9, 1, TRAPPED, 3}, {2, 1, 1, TRAPPED, 7}, {3, 5, 1, TRAPPED, 5}});
    CHECK(std::get<0>(r) == 2 && std::get<2>(r) == 7);   // the biggest pocket, not the farthest
}

PT_TEST(queen_survival__test_unflagged_before_flagged_within_a_class)
{
    const mapping::Map m(16, 16);
    const int MAYBE = safety::UNCERTAIN_DEAD_END;
    CHECK_EQ(std::get<0>(fake_choose(m, {{1, 9, 1, MAYBE, 50}, {2, 1, 1, MAYBE, 4}}, {1})), 2);
}

PT_TEST(queen_survival__test_room_tiles_rank_by_distance_not_by_reached)
{
    // ROOM searches stop as soon as they find room: their counts say nothing, distance decides
    const mapping::Map m(16, 16);
    const int ROOM = safety::ROOM;
    CHECK_EQ(std::get<0>(fake_choose(m, {{1, 3, 1, ROOM, 75}, {2, 6, 1, ROOM, 10}}, {1, 2})), 2);
}

PT_TEST(queen_survival__test_all_flagged_takes_the_best_class)
{
    const mapping::Map m(16, 16);
    const int MAYBE = safety::UNCERTAIN_DEAD_END, TRAPPED = safety::DEAD_END;
    const C r = fake_choose(m, {{1, 9, 1, TRAPPED, 9}, {2, 5, 1, MAYBE, 3}, {3, 1, 1, MAYBE, 6}}, {1, 2, 3});
    CHECK(std::get<0>(r) == 3 && std::get<1>(r) == MAYBE);
}

PT_TEST(queen_survival__test_every_end_is_checked)
{
    // defense-r05 §4.3: no early stop at the first unflagged ROOM (was checked == 1) and no cap (was 8 of 11, the
    // nearest ROOM end never checked)
    const mapping::Map m(16, 16);
    const int ROOM = safety::ROOM, TRAPPED = safety::DEAD_END, MAYBE = safety::UNCERTAIN_DEAD_END;
    const C r = fake_choose(m, {{1, 2, 1, TRAPPED, 5}, {2, 8, 1, ROOM, 75}, {3, 9, 1, ROOM, 75}}, {3});
    CHECK(std::get<3>(r) == 3 && std::get<0>(r) == 2);
    std::vector<std::tuple<int, int, int, int, int>> cands;
    for (int t = 1; t < 11; ++t) cands.push_back({t, 20 - t, 1, MAYBE, 1});
    cands.push_back({11, 0, 1, ROOM, 75});
    const C r2 = fake_choose(m, cands);
    CHECK(std::get<3>(r2) == 11);
    CHECK(std::get<0>(r2) == 11 && std::get<1>(r2) == ROOM);
}

PT_TEST(queen_survival__test_defense_takes_a_flagged_room_tile_over_an_unflagged_dead_end)
{
    // W is a one-tile pocket (kelp all round): unflagged but definitely trapped. N has a portal on its
    // north side (flagged, portal-side) but room. E is next to the enemy's reach. Old order: W.
    // defense-r05: W is certain death (R0.5, 3 kelp sides) and dropped; of the flagged N and E, N is farther.
    const std::set<XYD> pocket{{9, 10, N}, {9, 10, W}, {9, 10, S}};
    DefenseSetup s(QUEEN3, {{{{12, 10}, {13, 10}}, 9}}, pocket, {{9, {true, 2}}});
    s.m.set_edge(s.m.idx(10, 9), N, 3, 4);
    CHECK(defense::defend(s.ct, s.m, s.body, DNOW) == true);
    CHECK_EQ(s.ct.sent, (Strs{"MOVE N"}));
}
