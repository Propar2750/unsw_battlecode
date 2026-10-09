// Spec docs/specs/2026-10-09-pseudo-queen.md §7: pseudoqueen::is_pseudo boundaries and the pseudo queen's turn order.
// C++ only (not in v22).
#include "check.hh"
#include "communication.hpp"
#include "config.hpp"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "normal_turn.hpp"
#include "policy.hpp"
#include "pseudoqueen.hpp"
#include "pt_fake.hh"
#include "queen_turn.hpp"
#include "selfbody.hpp"
#include "stay.hpp"
#include <algorithm>
#include <optional>
#include <set>
#include <string>
#include <vector>

using namespace pt;

// --- is_pseudo (spec §1, §6): id > 1, round > 440, length > 30, all strict; the knob switches it off ---

PT_TEST(pseudoqueen__is_pseudo_round_boundary)
{
    CHECK(!pseudoqueen::is_pseudo(5, 440, 40));   // r440 exactly: not yet
    CHECK(pseudoqueen::is_pseudo(5, 441, 40));
    CHECK(!pseudoqueen::is_pseudo(5, 100, 40));
}

PT_TEST(pseudoqueen__is_pseudo_length_boundary)
{
    CHECK(!pseudoqueen::is_pseudo(5, 460, 30));   // length 30 exactly: not one
    CHECK(pseudoqueen::is_pseudo(5, 460, 31));
    CHECK(pseudoqueen::is_pseudo(5, 460, 300));   // no upper bound
}

PT_TEST(pseudoqueen__is_pseudo_never_the_real_queen)
{
    CHECK(!pseudoqueen::is_pseudo(0, 460, 60));
    CHECK(!pseudoqueen::is_pseudo(1, 460, 60));
    CHECK(pseudoqueen::is_pseudo(2, 460, 60));
}

PT_TEST(pseudoqueen__is_pseudo_knob_off)
{
    hp::PSEUDO_QUEEN = false;
    CHECK(!pseudoqueen::is_pseudo(5, 460, 60));
}

PT_TEST(pseudoqueen__is_pseudo_follows_the_knobs)
{
    hp::PSEUDO_QUEEN_ROUND = 100;
    hp::PSEUDO_QUEEN_LENGTH = 5;
    CHECK(pseudoqueen::is_pseudo(5, 101, 6));
    CHECK(!pseudoqueen::is_pseudo(5, 100, 6));
    CHECK(!pseudoqueen::is_pseudo(5, 101, 5));
}

// --- the turn (spec §2): distress -> merge suicide -> queen chain (defense, pocket, merge walk, route, pearl ...) ---

namespace {
const int NOW = 460;   // after PSEUDO_QUEEN_ROUND, inside the merge window (r450+)

struct Setup {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
};

// Our dragon (id 5, team A) with body_xys (head first) seen in round NOW; pearls, kelp; words heard (intel updated).
// The ground south of the head was seen last round from (10, 13) as well (pt_normal_turn's pocket_setup), so a
// pocket child's way out is not fog. pseudoqueen::active is set, unit_limit 10 (main's pocket-route limit).
Setup setup(const std::vector<XY>& body_xys, const std::set<XY>& pearls = {}, const std::set<XYD>& kelp = {},
            const std::vector<std::uint64_t>& words = {})
{
    pseudoqueen::active = true;
    normal_turn::unit_limit = 10;
    Setup s{FakeCt(20, 20, body_xys[0], 3, 5, Team::A, D::NORTH, -1), mapping::Map(20, 20), selfbody::SelfBody()};
    s.ct.set_body(body_xys);
    s.ct.pearls.insert(pearls.begin(), pearls.end());
    s.ct.kelp.insert(kelp.begin(), kelp.end());
    s.ct.head_xy = {10, 13};
    s.m.update(s.ct, NOW - 1);
    s.ct.head_xy = body_xys[0];
    s.ct.sonar_in = words;
    s.m.update(s.ct, NOW);
    s.body.update(s.ct, s.m);
    enemy_length::enemies.update(s.ct, s.m);
    intel::board.update(s.ct, s.m, NOW, policy::NORMAL);   // a pseudo queen keeps NORMAL's sonar identity (§4)
    return s;
}

// pt_normal_turn's dead end: a 1-wide corridor north of the mouth (10, 10): (10, 9), (10, 8), (10, 7).
const std::set<XY> DEAD_END{{10, 9}, {10, 8}, {10, 7}};
std::set<XYD> dead_end_kelp()
{
    std::set<XYD> k;
    for (const auto& [x, y] : DEAD_END)
        for (int d : {1, 3}) k.insert({x, y, d});
    k.insert({10, 7, 0});
    return k;
}
const std::vector<XY> AT_MOUTH{{10, 10}, {10, 11}};
const std::vector<XY> IN_4{{10, 8}, {10, 9}, {10, 10}, {10, 11}};
const std::vector<XY> BODY3{{10, 10}, {10, 11}, {10, 12}};

// A longer ally heard lately far away: merge::walk has a target.
void far_merge_target() { communication::merge_target.best = std::make_tuple(10, 18, 50, NOW); }
}  // namespace

PT_TEST(pseudoqueen__turn_distress_order_comes_first)
{
    // a pseudo caller (id 9, length 60) names us: its W side (11, 12) - 1 = our tail (10, 12). A longer ally's STATUS in
    // view would make it merge-suicide; the order goes first.
    const std::uint64_t order = communication::encode_distress(5, 11, 12, 3, true, 60, 9);
    const std::uint64_t status = communication::encode_status(12, 10, 100);
    {
        auto s = setup(BODY3, {}, {}, {order, status});
        s.ct.place({{11, 12}, {12, 12}, {13, 12}}, 9, Team::A);
        CHECK(intel::board.distress_order.has_value());
        CHECK_EQ(pseudoqueen::execute_turn(s.ct, s.m, s.body, NOW), "distress-clear");
        CHECK_EQ(s.ct.sent, (Strs{"MOVE N"}));
    }
    pt::reset();
    auto s = setup(BODY3, {}, {}, {status});
    CHECK_EQ(pseudoqueen::execute_turn(s.ct, s.m, s.body, NOW), "merge-suicide");
    CHECK(s.ct.sent.empty());
}

PT_TEST(pseudoqueen__turn_takes_a_pocket_route_the_queen_does_not)
{
    {
        auto s = setup(AT_MOUTH, DEAD_END, dead_end_kelp());
        CHECK_EQ(pseudoqueen::execute_turn(s.ct, s.m, s.body, NOW), "route");
        CHECK_EQ(s.ct.sent, (Strs{"MOVE N"}));
        CHECK_EQ(normal_turn::pocket_left, 4);   // 3 steps + the split turn (normal_turn::_send_route)
        std::vector<int> claims = intel::board.claims, want{s.m.idx(10, 9), s.m.idx(10, 8), s.m.idx(10, 7)};
        std::sort(claims.begin(), claims.end());
        std::sort(want.begin(), want.end());
        CHECK_EQ(claims, want);                  // a POCKET route claims all its targets
    }
    pt::reset();
    auto s = setup(AT_MOUTH, DEAD_END, dead_end_kelp());
    pseudoqueen::active = false;                 // the real queen's chain on the same board: no pocket route
    const std::string did = queen_turn::execute_turn(s.ct, s.m, s.body, NOW);
    CHECK(did != "route");
    CHECK_EQ(normal_turn::pocket_left, 0);
}

PT_TEST(pseudoqueen__turn_pocket_continuation_beats_the_merge_walk)
{
    normal_turn::pocket_left = 2;
    auto s = setup(IN_4, {{10, 7}}, dead_end_kelp());
    far_merge_target();
    CHECK_EQ(pseudoqueen::execute_turn(s.ct, s.m, s.body, NOW), "route");
    CHECK_EQ(s.ct.sent, (Strs{"MOVE N"}));
    CHECK_EQ(normal_turn::pocket_left, 2);   // decremented, then refreshed: 1 step + 1
}

PT_TEST(pseudoqueen__turn_merge_walk_beats_the_route)
{
    auto s = setup(AT_MOUTH, DEAD_END, dead_end_kelp());
    far_merge_target();
    CHECK_EQ(pseudoqueen::execute_turn(s.ct, s.m, s.body, NOW), "merge-walk");
    CHECK_EQ(normal_turn::pocket_left, 0);
}

PT_TEST(pseudoqueen__turn_pearl_sprint_claims_its_pearl)
{
    hp::ROUTES = false;
    {
        auto s = setup(BODY3, {{10, 8}});
        CHECK_EQ(pseudoqueen::execute_turn(s.ct, s.m, s.body, NOW), "pearl");
        CHECK_EQ(intel::board.claims, (std::vector<int>{s.m.idx(10, 8)}));
    }
    pt::reset();
    hp::ROUTES = false;
    auto s = setup(BODY3, {{10, 8}});
    pseudoqueen::active = false;
    CHECK_EQ(queen_turn::execute_turn(s.ct, s.m, s.body, NOW), "pearl");   // the real queen claims nothing
    CHECK(intel::board.claims.empty());
}

PT_TEST(pseudoqueen__turn_trapped_by_an_ally_splits_and_sends_the_tagged_distress_word)
{
    // queen_turn__test_trapped_by_a_friendly_splits_and_calls_distress_on_it's box at r460: kelp N and W, neck S,
    // ally 7's body east. Step 1b is off after r75, so the fallback's trapped split (2) calls distress on 7.
    auto s = setup({{10, 10}, {10, 11}, {10, 12}, {10, 13}}, {}, {{10, 10, 0}, {10, 10, 3}});
    s.ct.place({{11, 9}, {11, 10}, {12, 10}}, 7, Team::A);
    s.m.update(s.ct, NOW);
    intel::board.update(s.ct, s.m, NOW, policy::NORMAL);
    CHECK_EQ(pseudoqueen::execute_turn(s.ct, s.m, s.body, NOW), "split");
    CHECK_EQ(s.ct.sent, (Strs{"SPLIT 2"}));
    CHECK(intel::board.distress.has_value() && intel::board.distress->id == 7 && intel::board.distress->pseudo);
    s.body.predict(s.ct, s.m);
    s.ct.sent.clear();
    intel::board.send(s.ct, s.m, s.body, NOW, policy::NORMAL);
    CHECK_EQ(s.ct.sent.size(), 4u);
    if (s.ct.sent.empty()) return;
    const auto dec = communication::decode(std::stoull(split(s.ct.sent[0]).at(2)));
    CHECK(dec.has_value());
    if (!dec) return;
    const auto* msg = std::get_if<communication::DistressMsg>(&*dec);
    CHECK(msg != nullptr);
    if (!msg) return;
    CHECK_EQ(std::make_tuple(msg->id, msg->qx, msg->qy, msg->side), std::make_tuple(7, 10, 10, 1));
    CHECK(msg->pseudo);
    CHECK_EQ(msg->sender, 5);
    const int predicted = s.body.predicted ? static_cast<int>(s.body.predicted->size()) : s.ct.length;
    CHECK_EQ(msg->length, predicted);
}

// --- the stay (spec docs/specs/2026-10-09-queen-stay.md, edge cases: pseudo queens stay through the same chain) ---

namespace {
// pt_queen_turn's stay_corner (1508108 r385's shape) as kelp: the column (10, 9..13) apart from a walled area
// (7..9, 7..13) but for (9, 10), next to the head; N (10, 9) a 1-tile dead end.
std::set<XYD> stay_corner_kelp()
{
    std::set<XY> box{{10, 9}, {10, 10}, {10, 11}, {10, 12}, {10, 13}};
    for (int x = 7; x < 10; ++x)
        for (int y = 7; y < 14; ++y) box.insert({x, y});
    std::set<XYD> kelp = {{10, 9, 3}, {10, 11, 3}, {10, 12, 3}, {10, 13, 3}};
    for (const auto& [x, y] : box)
        for (int d = 0; d < 4; ++d)
            if (!box.count({x + OFF[d].first, y + OFF[d].second})) kelp.insert({x, y, d});
    return kelp;
}
}  // namespace

// A pseudo queen (id 5) stays as the queen does: SPLIT 2, and the distress call on ally 7's side (W) is tagged, so the
// word carries pseudo, its length and its id.
PT_TEST(pseudoqueen__fallback_stay_sends_the_tagged_distress_word)
{
    auto s = setup({{10, 10}, {10, 11}, {10, 12}, {10, 13}}, {}, stay_corner_kelp());
    s.ct.place({{9, 10}, {8, 10}}, 7, Team::A);
    s.m.update(s.ct, NOW);
    CHECK_EQ(queen_turn::_fallback(s.ct, s.m, s.body.tiles, s.m.idx(10, 10), NOW, 0), "stay");
    CHECK_EQ(s.ct.sent, (Strs{"SPLIT 2"}));
    CHECK(intel::board.distress.has_value() && intel::board.distress->id == 7 && intel::board.distress->side == 3 &&
          intel::board.distress->pseudo && intel::board.distress->length == 4 && intel::board.distress->sender == 5);
    s.body.predict(s.ct, s.m);
    s.ct.sent.clear();
    intel::board.send(s.ct, s.m, s.body, NOW, policy::NORMAL);
    CHECK_EQ(s.ct.sent.size(), 4u);
    if (s.ct.sent.empty()) return;
    const auto dec = communication::decode(std::stoull(split(s.ct.sent[0]).at(2)));
    CHECK(dec.has_value());
    if (!dec) return;
    const auto* msg = std::get_if<communication::DistressMsg>(&*dec);
    CHECK(msg != nullptr);
    if (!msg) return;
    CHECK_EQ(std::make_tuple(msg->id, msg->qx, msg->qy, msg->side), std::make_tuple(7, 10, 10, 3));
    CHECK(msg->pseudo);
    CHECK_EQ(msg->sender, 5);
    const int predicted = s.body.predicted ? static_cast<int>(s.body.predicted->size()) : s.ct.length;
    CHECK_EQ(msg->length, predicted);
}

// An unsure body (a -1 tile) never stays: stay::can is false and the fallback steps as before.
PT_TEST(pseudoqueen__fallback_unsure_body_never_stays)
{
    auto s = setup({{10, 10}, {10, 11}, {10, 12}, {10, 13}}, {}, stay_corner_kelp());
    s.ct.place({{9, 10}, {8, 10}}, 7, Team::A);
    s.m.update(s.ct, NOW);
    const std::vector<int> unsure{-1, s.m.idx(10, 12), s.m.idx(10, 11), s.m.idx(10, 10)};
    CHECK(!stay::can(s.ct, unsure));
    CHECK_EQ(queen_turn::_fallback(s.ct, s.m, unsure, s.m.idx(10, 10), NOW, 0), "fallback");
    CHECK_EQ(s.ct.sent, (Strs{"MOVE N"}));
    CHECK(!intel::board.distress.has_value());
}
