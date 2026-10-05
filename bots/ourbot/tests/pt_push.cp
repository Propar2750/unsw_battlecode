// Tests for push.cpp (the early push), spec docs/specs/2026-10-05-early-push.md.
#include "check.hh"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "actions.hpp"
#include "config.hpp"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "normal_turn.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "portalprobe.hpp"
#include "push.hpp"
#include "queen_turn.hpp"
#include "selfbody.hpp"
#include "symmetry.hpp"
#include <algorithm>
#include <set>
#include <string>
#include <vector>

using namespace pt;

namespace {

const int NOW = 10;   // R = PUSH_UNTIL_ROUND - NOW = 50

struct Board {
    FakeCt ct;            // only collects what act() sends
    mapping::Map m;
    std::vector<int> body;   // tail first
    int head;
};

// w x h board, every edge seen and open, all seen in round now; our length-3 dragon with its head on (10, 10)
// facing north (neck (10, 11), tail (10, 12)); born there in round 0. With the default 30 x 30: ROT180's M is
// (14, 14) (8 steps), E (19, 19) (18 steps); FLIP_LR's M (14, 10), E (19, 10); FLIP_TB's M (10, 14), E (10, 19).
Board board(int w = 30, int h = 30, int now = NOW)
{
    Board b{FakeCt(w, h, {10, 10}, 3, 5), see_all(blank(w, h, now)), {}, 0};
    b.m.my_id = 5;
    b.m.my_team = 0;
    b.body = tiles(b.m, {{10, 12}, {10, 11}, {10, 10}});
    stamp_self(b.m, b.body);
    b.head = b.m.idx(10, 10);
    push::note_birth(b.head, 0);
    return b;
}

// Kelp on side d of (x, y); box: on all four sides.
void kelp(mapping::Map& m, int x, int y, int d) { m.set_edge(m.idx(x, y), d, 2, -1); }
void box(mapping::Map& m, int x, int y)
{
    for (int d = 0; d < 4; ++d) kelp(m, x, y, d);
}

// An unlinked portal (exit unknown) on side d of (x, y).
void portal(mapping::Map& m, int x, int y, int d, int pid = 7) { m.set_edge(m.idx(x, y), d, 3, pid); }

// An enemy body segment on (x, y), seen this round.
void dragon(mapping::Map& m, int x, int y, int seen = NOW)
{
    const int i = m.idx(x, y);
    m.occ.at(static_cast<std::size_t>(i)) = static_cast<int>(mapping::pack_occ(1, 0, 0, 9));
    m.last_seen.at(static_cast<std::size_t>(i)) = seen;
}

bool act(Board& b, int now = NOW, const policy::Policy& pol = policy::NORMAL)
{
    return push::act(b.ct, b.m, b.body, b.head, now, pol);
}

bool has_log(const Board& b, const std::string& prefix)
{
    return std::any_of(b.ct.logs.begin(), b.ct.logs.end(), [&](const std::string& s) { return startswith(s, prefix); });
}

std::string I(int i) { return std::to_string(i); }

}  // namespace

// --- goals ---

PT_TEST(push__mid_and_end_per_candidate_odd_and_even_sizes)
{
    for (auto [w, h] : std::vector<std::pair<int, int>>{{31, 21}, {30, 20}, {31, 20}}) {
        mapping::Map m(w, h);
        const int b = m.idx(3, 4);
        // ROT180: E the point mirror, M the centre ((w-1)/2, (h-1)/2)
        CHECK_EQ(push::end_tile(m, symmetry::ROT180, b), m.idx(w - 4, h - 5));
        CHECK_EQ(push::mid_tile(m, symmetry::ROT180, b), m.idx((w - 1) / 2, (h - 1) / 2));
        // FLIP_LR: x mirrored, M ((w-1)/2, by)
        CHECK_EQ(push::end_tile(m, symmetry::FLIP_LR, b), m.idx(w - 4, 4));
        CHECK_EQ(push::mid_tile(m, symmetry::FLIP_LR, b), m.idx((w - 1) / 2, 4));
        // FLIP_TB: y mirrored, M (bx, (h-1)/2)
        CHECK_EQ(push::end_tile(m, symmetry::FLIP_TB, b), m.idx(3, h - 5));
        CHECK_EQ(push::mid_tile(m, symmetry::FLIP_TB, b), m.idx(3, (h - 1) / 2));
        CHECK_EQ(push::goal_tile(m, symmetry::FLIP_TB, b, push::MID), push::mid_tile(m, symmetry::FLIP_TB, b));
        CHECK_EQ(push::goal_tile(m, symmetry::FLIP_TB, b, push::END), push::end_tile(m, symmetry::FLIP_TB, b));
    }
    // on the mirror axis E == B == M
    mapping::Map m(31, 21);
    const int c = m.idx(15, 10);
    for (int s = 0; s < 3; ++s) {
        CHECK_EQ(push::end_tile(m, s, c), c);
        CHECK_EQ(push::mid_tile(m, s, c), c);
    }
}

PT_TEST(push__candidate_order_and_possible_mask)
{
    CHECK_EQ(push::first_possible(push::possible(0b111, 0)), symmetry::ROT180);
    CHECK_EQ(push::first_possible(push::possible(0b111, 1 << symmetry::ROT180)), symmetry::FLIP_LR);
    CHECK_EQ(push::first_possible(push::possible(0b111, 0b101)), symmetry::FLIP_TB);
    CHECK_EQ(push::first_possible(push::possible(0b011, 0)), symmetry::FLIP_LR);   // ROT180 ruled out
    CHECK_EQ(push::possible(0, 0), 0b111);                                         // a contradiction: all three
    CHECK_EQ(push::possible(0b010, 0), 0b010);                                     // resolved: only it
    CHECK_EQ(push::possible(0b010, 0b010), 0);                                     // resolved and failed: none
    CHECK_EQ(push::first_possible(0), -1);
}

PT_TEST(push__note_birth_is_set_once)
{
    push::note_birth(-1, 1);   // no head yet: nothing
    CHECK_EQ(push::birth, -1);
    push::note_birth(42, 2);
    push::note_birth(77, 3);
    CHECK_EQ(push::birth, 42);
    CHECK_EQ(push::birth_round, 2);
}

// --- act: the basics ---

PT_TEST(push__act_off_done_no_head_no_body_or_no_birth_touches_nothing)
{
    auto b = board();
    hp::PUSH = false;
    CHECK(!act(b));
    hp::PUSH = true;
    CHECK(!push::act(b.ct, b.m, b.body, -1, NOW, policy::NORMAL));
    CHECK(!push::act(b.ct, b.m, {}, b.head, NOW, policy::NORMAL));
    push::done = true;
    CHECK(!act(b));
    push::done = false;
    push::birth = -1;
    CHECK(!act(b));
    CHECK_EQ(push::cand, -1);
    CHECK(!push::done);
    CHECK(actions::take() == std::nullopt);
}

PT_TEST(push__act_picks_rot180_and_walks_to_its_mid)
{
    auto b = board();
    config::DEBUG = true;
    CHECK(act(b));
    CHECK_EQ(push::cand, symmetry::ROT180);
    CHECK_EQ(push::leg, push::MID);
    CHECK_EQ(push::blocked, 0);
    CHECK_EQ(actions::take(), move_action({D::EAST}));   // (14, 14) is south-east; south is our neck
    CHECK_EQ(b.ct.logs.at(0), "PUSH target ROT180 mid " + I(b.m.idx(14, 14)) + " 8");
}

PT_TEST(push__a_ruled_out_candidate_is_skipped)
{
    auto b = board();
    symmetry::sym.candidates = 0b011;   // ROT180 ruled out
    CHECK(act(b));
    CHECK_EQ(push::cand, symmetry::FLIP_LR);
    CHECK_EQ(actions::take(), move_action({D::EAST}));   // M (14, 10): straight east
}

PT_TEST(push__resolution_switch_goes_to_mid_unless_a_mid_was_reached)
{
    for (const bool mid : {false, true}) {
        pt::reset();
        auto b = board();
        push::cand = symmetry::ROT180;
        push::mid_done = mid;
        push::leg = mid ? push::END : push::MID;
        push::blocked = 3;
        symmetry::sym.candidates = 1 << symmetry::FLIP_TB;   // resolved to another mapping
        config::DEBUG = true;
        CHECK(act(b));
        CHECK_EQ(push::cand, symmetry::FLIP_TB);
        CHECK_EQ(push::leg, mid ? push::END : push::MID);
        CHECK_EQ(push::blocked, 0);
        CHECK_EQ(b.ct.logs.at(0), "PUSH switch ROT180 FLIP_TB");
        CHECK_EQ(b.ct.logs.at(1), std::string("PUSH target FLIP_TB ") + (mid ? "end " + I(b.m.idx(10, 19)) + " 9"
                                                                              : "mid " + I(b.m.idx(10, 14)) + " 4"));
    }
}

// --- reached ---

PT_TEST(push__mid_reached_moves_on_to_end_the_same_run)
{
    // 25 x 25, born on (5, 5): ROT180's M is the centre (12, 12), in view of the head (10, 10); E (19, 19) is not
    Board b{FakeCt(25, 25, {10, 10}, 3, 5), see_all(blank(25, 25, NOW)), {}, 0};
    b.body = tiles(b.m, {{10, 12}, {10, 11}, {10, 10}});
    stamp_self(b.m, b.body);
    b.head = b.m.idx(10, 10);
    push::note_birth(b.m.idx(5, 5), 0);
    config::DEBUG = true;
    CHECK(act(b));
    CHECK(push::mid_done);
    CHECK_EQ(push::leg, push::END);
    CHECK(!push::done);
    CHECK_EQ(b.ct.logs.at(1), "PUSH reached mid");
    CHECK_EQ(b.ct.logs.at(2), "PUSH target ROT180 end " + I(b.m.idx(19, 19)) + " 18");
    CHECK(actions::take().has_value());
}

PT_TEST(push__end_reached_ends_the_push)
{
    // 25 x 25, born on (11, 11): M (12, 12) and E (13, 13) both in view of the head (10, 10)
    Board b{FakeCt(25, 25, {10, 10}, 3, 5), see_all(blank(25, 25, NOW)), {}, 0};
    b.body = tiles(b.m, {{10, 12}, {10, 11}, {10, 10}});
    stamp_self(b.m, b.body);
    b.head = b.m.idx(10, 10);
    push::note_birth(b.m.idx(11, 11), 0);
    config::DEBUG = true;
    CHECK(!act(b));
    CHECK(push::done);
    CHECK(push::mid_done);
    CHECK_EQ(b.ct.logs.back(), "PUSH end reached");
    CHECK(actions::take() == std::nullopt);
    CHECK(!act(b));   // done for good
}

PT_TEST(push__queen_ends_at_mid)
{
    Board b{FakeCt(25, 25, {10, 10}, 3, 0), see_all(blank(25, 25, NOW)), {}, 0};
    b.body = tiles(b.m, {{10, 12}, {10, 11}, {10, 10}});
    stamp_self(b.m, b.body);
    b.head = b.m.idx(10, 10);
    push::note_birth(b.m.idx(5, 5), 0);   // M (12, 12) in view, E (19, 19) not
    CHECK(!act(b, NOW, policy::QUEEN));
    CHECK(push::done);
    CHECK(push::mid_done);
    CHECK_EQ(push::leg, push::MID);
    CHECK(actions::take() == std::nullopt);
}

// --- can't get there ---

PT_TEST(push__mid_walled_goes_to_end)
{
    auto b = board();
    box(b.m, 14, 14);
    config::DEBUG = true;
    CHECK(act(b));
    CHECK_EQ(push::cand, symmetry::ROT180);
    CHECK_EQ(push::leg, push::END);
    CHECK(!push::mid_done);
    CHECK_EQ(b.ct.logs.at(1), "PUSH wall mid " + I(b.m.idx(14, 14)));
    CHECK_EQ(b.ct.logs.at(2), "PUSH target ROT180 end " + I(b.m.idx(19, 19)) + " 18");
}

PT_TEST(push__end_walled_goes_to_the_next_candidate)
{
    auto b = board();
    box(b.m, 14, 14);
    box(b.m, 19, 19);
    config::DEBUG = true;
    CHECK(act(b));
    CHECK_EQ(push::failed, 1 << symmetry::ROT180);
    CHECK_EQ(push::cand, symmetry::FLIP_LR);
    CHECK_EQ(push::leg, push::MID);   // no M reached yet
    CHECK(has_log(b, "PUSH switch ROT180 FLIP_LR"));
    CHECK_EQ(actions::take(), move_action({D::EAST}));
}

PT_TEST(push__all_walled_ends_and_returns_false)
{
    auto b = board();
    for (auto [x, y] : std::vector<std::pair<int, int>>{{14, 14}, {19, 19}, {14, 10}, {19, 10}, {10, 14}, {10, 19}})
        box(b.m, x, y);
    config::DEBUG = true;
    CHECK(!act(b));
    CHECK(push::done);
    CHECK_EQ(push::failed, 0b111);
    CHECK_EQ(b.ct.logs.back(), "PUSH end unreachable");
    CHECK(actions::take() == std::nullopt);
}

PT_TEST(push__dragon_blocked_waits_four_runs_then_gives_the_goal_up)
{
    auto b = board();
    kelp(b.m, 14, 14, pt::N);
    kelp(b.m, 14, 14, pt::E);
    kelp(b.m, 14, 14, pt::S);
    dragon(b.m, 13, 14);   // the only way in
    for (int run = 1; run <= 4; ++run) {
        CHECK(!act(b));
        CHECK_EQ(push::leg, push::MID);
        CHECK_EQ(push::blocked, run);
    }
    CHECK(actions::take() == std::nullopt);
    CHECK(act(b));   // 5th: can't get there, on to E
    CHECK_EQ(push::leg, push::END);
    CHECK_EQ(push::blocked, 0);
    CHECK(actions::take().has_value());
}

PT_TEST(push__time_is_up_after_round_60)
{
    auto b = board(30, 30, 61);
    config::DEBUG = true;
    CHECK(!act(b, 61));
    CHECK(push::done);
    CHECK_EQ(b.ct.logs, (Strs{"PUSH end time"}));
    CHECK(actions::take() == std::nullopt);
}

PT_TEST(push__born_after_round_60_never_pushes)
{
    auto b = board(30, 30, 70);
    push::reset();
    push::note_birth(b.head, 70);
    CHECK(!act(b, 70));
    CHECK(push::done);
    CHECK_EQ(push::cand, -1);
    // a birth noted after 60 ends the push even on a run inside the window (a test going back in time)
    pt::reset();
    auto c = board();
    push::reset();
    push::note_birth(c.head, 61);
    CHECK(!act(c));
    CHECK(push::done);
}

PT_TEST(push__sprint_refused_returns_false_and_keeps_the_state)
{
    auto b = board();
    push::cand = symmetry::ROT180;
    push::leg = push::MID;
    portalprobe::probe.wall_dirs = {0, 1, 2, 3};   // every step refused; A* does not know about it
    CHECK(!act(b));
    CHECK(actions::take() == std::nullopt);
    CHECK_EQ(push::cand, symmetry::ROT180);
    CHECK_EQ(push::leg, push::MID);
    CHECK(!push::mid_done);
    CHECK_EQ(push::failed, 0);
    CHECK(!push::done);
}

// --- in-time rule ---

PT_TEST(push__in_time_walks_when_ceil_w_over_f_equals_r)
{
    auto b = board(30, 30, 52);   // R = 8, W = 8 to (14, 14), 1 free step
    CHECK(act(b, 52));
    CHECK_EQ(push::cand, symmetry::ROT180);
    CHECK_EQ(push::leg, push::MID);
}

PT_TEST(push__late_mid_goes_to_end_and_late_end_to_the_next_candidate)
{
    auto b = board(30, 30, 53);   // R = 7: ROT180 M (8) and E (18) late; FLIP_LR M (14, 10) is 4
    config::DEBUG = true;
    CHECK(act(b, 53));
    CHECK_EQ(push::cand, symmetry::FLIP_LR);
    CHECK_EQ(push::leg, push::MID);
    CHECK_EQ(push::failed, 1 << symmetry::ROT180);
    CHECK(has_log(b, "PUSH late mid 8"));
    CHECK(has_log(b, "PUSH late end 18"));
    CHECK_EQ(actions::take(), move_action({D::EAST}));
}

// --- portal rule ---

PT_TEST(push__portal_rule_crosses_when_2d_below_w)
{
    auto b = board();
    portal(b.m, 10, 8, pt::W);   // BFS 2, d = 3: 6 < 8
    config::DEBUG = true;
    CHECK(act(b));
    CHECK(has_log(b, "PUSH portal " + I(b.m.idx(10, 8)) + " 3 3 8"));
    CHECK_EQ(actions::take(), move_action({D::NORTH}));
    CHECK_EQ(push::leg, push::MID);   // nothing stored about the portal
    CHECK_EQ(push::blocked, 0);
}

PT_TEST(push__portal_rule_walks_when_2d_equals_w)
{
    auto b = board();
    portal(b.m, 7, 10, pt::W);   // BFS 3, d = 4: 8 == 8, a tie walks
    config::DEBUG = true;
    CHECK(act(b));
    CHECK(!has_log(b, "PUSH portal"));
    CHECK_EQ(actions::take(), move_action({D::EAST}));
}

PT_TEST(push__portal_rule_walled_goal_crosses_any_reachable_crossing)
{
    auto b = board();
    box(b.m, 14, 14);
    portal(b.m, 5, 10, pt::W);   // BFS 5, d = 6
    config::DEBUG = true;
    CHECK(act(b));
    CHECK(has_log(b, "PUSH portal " + I(b.m.idx(5, 10)) + " 3 6 -1"));
    CHECK_EQ(actions::take(), move_action({D::WEST}));
    CHECK_EQ(push::leg, push::MID);
}

PT_TEST(push__portal_rule_skips_a_crossing_out_of_time)
{
    for (const auto& [now, crosses] : std::vector<std::pair<int, bool>>{{54, true}, {55, false}}) {
        pt::reset();
        auto b = board(30, 30, now);   // R = 6 (d 6 in time) / 5 (not)
        box(b.m, 14, 14);
        portal(b.m, 5, 10, pt::W);
        config::DEBUG = true;
        act(b, now);
        CHECK_EQ(has_log(b, "PUSH portal"), crosses);
        CHECK_EQ(has_log(b, "PUSH wall mid"), !crosses);
    }
}

PT_TEST(push__portal_rule_skips_a_head_crossing_the_probe_refuses)
{
    for (int which = 0; which < 3; ++which) {
        pt::reset();
        auto b = board();
        portal(b.m, 10, 10, pt::E);   // on the head tile: d = 1; W = 10 (E is the portal, S our neck)
        if (which == 1) portalprobe::probe.avoid_dirs = {pt::E};
        if (which == 2) portalprobe::probe.wall_dirs = {pt::E};
        config::DEBUG = true;
        CHECK(act(b));
        CHECK_EQ(has_log(b, "PUSH portal " + I(b.head) + " 1 1 10"), which == 0);
        if (which == 0) CHECK_EQ(actions::take(), move_action({D::EAST}));
        // refused from the head; the same portal entered from its other side, (11, 10), may still qualify
        if (which != 0) CHECK(!has_log(b, "PUSH portal " + I(b.head) + " "));
    }
}

PT_TEST(push__nearest_crossing_and_bound)
{
    auto b = board();
    portal(b.m, 10, 8, pt::W);   // d = 3
    portal(b.m, 10, 5, pt::E, 8);   // d = 6 (another portal id: the same id would link the two)
    const auto c = push::nearest_crossing(b.m, b.head, NOW, policy::NORMAL, 10);
    CHECK_EQ(c.tile, b.m.idx(10, 8));
    CHECK_EQ(c.dir, pt::W);
    CHECK_EQ(c.d, 3);
    CHECK_EQ(c.path, (std::vector<int>{pt::N, pt::N, pt::W}));
    CHECK_EQ(push::nearest_crossing(b.m, b.head, NOW, policy::NORMAL, 2).tile, -1);
    CHECK_EQ(push::nearest_crossing(b.m, b.head, NOW, policy::NORMAL, 0).tile, -1);
    CHECK_EQ(push::crossing_bound(8, 2, 50, 1), 3);    // 2d < 8
    CHECK_EQ(push::crossing_bound(9, 2, 50, 1), 4);
    CHECK_EQ(push::crossing_bound(-1, 2, 6, 1), 6);    // walled: the time bound only
    CHECK_EQ(push::crossing_bound(-1, 2, 6, 2), 12);
    CHECK_EQ(push::crossing_bound(8, 0, 50, 1), 0);    // factor 0: off
    CHECK_EQ(push::crossing_bound(8, 2, 0, 1), 0);
}

PT_TEST(push__portal_factor_zero_turns_the_rule_off)
{
    auto b = board();
    hp::PUSH_PORTAL_FACTOR = 0;
    portal(b.m, 10, 8, pt::W);
    config::DEBUG = true;
    CHECK(act(b));
    CHECK(!has_log(b, "PUSH portal"));
}

// --- the queen ---

PT_TEST(push__queen_never_takes_the_portal_rule)
{
    Board b{FakeCt(30, 30, {10, 10}, 3, 0), see_all(blank(30, 30, NOW)), {}, 0};
    b.body = tiles(b.m, {{10, 12}, {10, 11}, {10, 10}});
    stamp_self(b.m, b.body);
    b.head = b.m.idx(10, 10);
    push::note_birth(b.head, 0);
    portal(b.m, 10, 10, pt::E);   // d = 1 on her head tile
    config::DEBUG = true;
    CHECK(act(b, NOW, policy::QUEEN));
    CHECK(!has_log(b, "PUSH portal"));
    const auto a = actions::take();
    CHECK(a == move_action({D::NORTH}) || a == move_action({D::WEST}));   // round the portal and her neck
}

PT_TEST(push__queens_astar_never_crosses_a_portal)
{
    // M (14, 14) boxed in by kelp but for its west side, a linked portal: east across (11, 9) lands on it
    for (const bool queen : {false, true}) {
        pt::reset();
        Board b{FakeCt(30, 30, {10, 10}, 3, queen ? 0 : 5), see_all(blank(30, 30, NOW)), {}, 0};
        b.body = tiles(b.m, {{10, 12}, {10, 11}, {10, 10}});
        stamp_self(b.m, b.body);
        b.head = b.m.idx(10, 10);
        push::note_birth(b.head, 0);
        for (int d : {pt::N, pt::E, pt::S}) kelp(b.m, 14, 14, d);
        b.m.set_edge(b.m.idx(11, 9), pt::E, 3, 4);
        b.m.set_edge(b.m.idx(13, 14), pt::E, 3, 4);
        config::DEBUG = true;
        const bool sent = act(b, NOW, queen ? policy::QUEEN : policy::NORMAL);
        if (queen) {
            CHECK(!sent);
            CHECK(push::done);
            CHECK(has_log(b, "PUSH wall mid " + I(b.m.idx(14, 14))));
            CHECK_EQ(b.ct.logs.back(), "PUSH end unreachable");
        } else {
            CHECK(sent);
            CHECK_EQ(push::leg, push::MID);
            CHECK(!has_log(b, "PUSH wall"));
        }
    }
}

// --- the turn chains ---

namespace {
struct Turn {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
};

// normal_turn / queen_turn's setup at round NOW on a 30 x 30 board: tiles beyond the 7x7 view unseen.
Turn turn_setup(int id, const std::set<XY>& pearls = {})
{
    Turn s{FakeCt(30, 30, {10, 10}, 3, id, Team::A, D::NORTH, -1), mapping::Map(30, 30), selfbody::SelfBody()};
    s.ct.set_body({{10, 10}, {10, 11}, {10, 12}});
    s.ct.pearls.insert(pearls.begin(), pearls.end());
    s.m.update(s.ct, NOW);
    s.body.update(s.ct, s.m);
    enemy_length::enemies.update(s.ct, s.m);
    push::note_birth(s.m.idx(10, 10), NOW);
    return s;
}
}  // namespace

PT_TEST(push__normal_turn_push_comes_before_explore)
{
    normal_turn::unit_limit = 10;
    auto [ct, m, body] = turn_setup(5);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "push");
    CHECK_EQ(push::cand, symmetry::ROT180);
    hp::PUSH = false;
    fresh_board();
    push::reset();
    auto [ct2, m2, body2] = turn_setup(5);
    CHECK_EQ(normal_turn::execute_turn(ct2, m2, body2, NOW), "explore");
    CHECK_EQ(push::cand, -1);
}

PT_TEST(push__normal_turn_a_pearl_first_leaves_the_push_state_alone)
{
    normal_turn::unit_limit = 10;
    auto [ct, m, body] = turn_setup(5, {{10, 8}});
    push::cand = symmetry::FLIP_LR;
    push::blocked = 2;
    const std::string did = normal_turn::execute_turn(ct, m, body, NOW);
    CHECK(did == "pearl" || did == "route");
    CHECK_EQ(push::cand, symmetry::FLIP_LR);
    CHECK_EQ(push::blocked, 2);
    CHECK_EQ(push::birth, m.idx(10, 10));   // noted on the first turn all the same
}

PT_TEST(push__queen_turn_push_comes_before_explore)
{
    auto [ct, m, body] = turn_setup(0);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "push");
    CHECK_EQ(push::cand, symmetry::ROT180);
    CHECK_EQ(push::leg, push::MID);
}

PT_TEST(push__queen_turn_a_pearl_first_leaves_the_push_state_alone)
{
    auto [ct, m, body] = turn_setup(0, {{10, 8}});
    push::cand = symmetry::FLIP_TB;
    push::blocked = 1;
    const std::string did = queen_turn::execute_turn(ct, m, body, NOW);
    CHECK(did == "pearl" || did == "route");
    CHECK_EQ(push::cand, symmetry::FLIP_TB);
    CHECK_EQ(push::blocked, 1);
}
