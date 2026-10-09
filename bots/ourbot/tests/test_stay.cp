// Hand tests for the stay module and the stay's distress call (spec docs/specs/2026-10-09-queen-stay.md §S1):
// stay::can, stay::body, stay::allies_next_to, stay::room_without, stay::act and Intel::call_distress's side.
#include "actions.hpp"
#include "check.hh"
#include "config.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"
#include "stay.hpp"
#include <utility>
#include <vector>
using namespace pt;

namespace {
using Ints = std::vector<int>;
using Sides = std::vector<std::pair<int, int>>;
const int NOW = 1;   // blank()'s round

void occ_at(mapping::Map& m, int x, int y, int team, int is_head, int did, int seen = NOW)
{
    const int i = m.idx(x, y);
    m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(team, is_head, 0, did));
    m.last_seen[static_cast<std::size_t>(i)] = seen;
}

// 20 x 20, all open; the queen (id 0, team 0) 4 long, head (10, 10), body straight south.
struct Open {
    mapping::Map m;
    Ints body;
    int h;
};
Open open_board()
{
    mapping::Map m = see_all(blank(20, 20));
    m.my_team = 0;
    Ints b = tiles(m, {{10, 13}, {10, 12}, {10, 11}, {10, 10}});
    stamp_self(m, b);
    const int h = m.idx(10, 10);
    return {std::move(m), std::move(b), h};
}

// 30 x 20 carved out of kelp: the queen's 1-wide column (10, 10..13), head (10, 10) at its top; a 1-wide row
// (6..9, 10) west of her head into an open area (0..5, 5..15). Ally 7 lies on (9, 10) (head, next to hers) and
// (8, 10). ally8: ally 8 on (7, 10) (head) and (6, 10), behind 7. kelp_behind: kelp between (7, 10) and (6, 10).
struct Pocket {
    mapping::Map m;
    Ints body;
    int h;
};
Pocket pocket(bool ally8, bool kelp_behind)
{
    mapping::Map m = blank(30, 20);
    std::vector<XY> open_xy{{10, 10}, {10, 11}, {10, 12}, {10, 13}, {9, 10}, {8, 10}, {7, 10}, {6, 10}};
    for (int x = 0; x < 6; ++x)
        for (int y = 5; y < 16; ++y) open_xy.push_back({x, y});
    carve(m, open_xy);
    if (kelp_behind) m.set_edge(m.idx(7, 10), W, 2, -1);
    m.my_team = 0;
    Ints b = tiles(m, {{10, 13}, {10, 12}, {10, 11}, {10, 10}});
    stamp_self(m, b);
    occ_at(m, 9, 10, 0, 1, 7);
    occ_at(m, 8, 10, 0, 0, 7);
    if (ally8) {
        occ_at(m, 7, 10, 0, 1, 8);
        occ_at(m, 6, 10, 0, 0, 8);
    }
    const int h = m.idx(10, 10);
    return {std::move(m), std::move(b), h};
}
}  // namespace

// --- can / body ---

PT_TEST(stay__can_needs_length_4)
{
    FakeCt ct(20, 20, {10, 10}, 3);
    CHECK(!stay::can(ct, {1, 2, 3}));            // length 3: she would keep 1
    ct.length = 4;
    CHECK(stay::can(ct, {1, 2, 3, 4}));          // keeps 2
    ct.length = 5;
    CHECK(stay::can(ct, {1, 2, 3, 4, 5}));
    CHECK(!stay::can(ct, {}));                   // no body
}

PT_TEST(stay__can_refuses_an_unknown_tile)
{
    FakeCt ct(20, 20, {10, 10}, 4);
    CHECK(!stay::can(ct, {-1, 2, 3, 4}));        // an unsure tail (a pseudo queen's body)
    CHECK(!stay::can(ct, {1, 2, -1, 4}));
    CHECK(stay::can(ct, {1, 2, 3, 4}));
}

PT_TEST(stay__can_leaves_the_last_slot)
{
    FakeCt ct(20, 20, {10, 10}, 4);
    ct.unit_count = ct.unit_limit - 2;
    CHECK(stay::can(ct, {1, 2, 3, 4}));
    ct.unit_count = ct.unit_limit - 1;           // the last slot is the trapped / escape split's
    CHECK(!stay::can(ct, {1, 2, 3, 4}));
    ct.unit_count = ct.unit_limit;
    CHECK(!stay::can(ct, {1, 2, 3, 4}));
}

PT_TEST(stay__body_drops_the_two_tail_tiles)
{
    CHECK_EQ(stay::body({1, 2, 3, 4}), (Ints{3, 4}));
    CHECK_EQ(stay::body({1, 2, 3, 4, 5}), (Ints{3, 4, 5}));
    CHECK_EQ(stay::body({1, 2, 3}), (Ints{3}));
    CHECK_EQ(stay::body({1, 2}), (Ints{}));
    CHECK_EQ(stay::body({1}), (Ints{}));
    CHECK_EQ(stay::body({}), (Ints{}));
}

// --- allies_next_to ---

PT_TEST(stay__allies_next_to_lists_seen_allies_only)
{
    auto o = open_board();
    FakeCt ct(20, 20, {10, 10}, 4);
    occ_at(o.m, 11, 10, 0, 1, 7);               // E: ally 7's head
    occ_at(o.m, 9, 10, 1, 1, 9);                // W: an enemy
    occ_at(o.m, 10, 11, 0, 0, 0);               // S: our own segment (id 0 = us)
    occ_at(o.m, 10, 9, 0, 0, 8, NOW - 1);       // N: ally 8 seen last round only
    CHECK_EQ(stay::allies_next_to(ct, o.m, o.h, NOW), (Sides{{E, 7}}));
    occ_at(o.m, 10, 9, 0, 0, 7);                // N: ally 7 again, seen now: listed on both sides, N first
    CHECK_EQ(stay::allies_next_to(ct, o.m, o.h, NOW), (Sides{{N, 7}, {E, 7}}));
    CHECK_EQ(stay::allies_next_to(ct, o.m, -1, NOW), (Sides{}));
}

// --- room_without ---

PT_TEST(stay__room_without_the_ally_opens_the_pocket)
{
    auto p = pocket(false, false);
    const mapping::Map before = p.m;
    // as it is (no id 5 on the board): her column and nothing else, 3 tiles
    CHECK_EQ(stay::room_without(p.m, p.body, p.h, 5, NOW, policy::QUEEN), safety::DEAD_END);
    // 7 assumed dead: the row and the open area behind it
    CHECK_EQ(stay::room_without(p.m, p.body, p.h, 7, NOW, policy::QUEEN), safety::ROOM);
    CHECK(p.m.occ == before.occ);                // the board is not changed
    CHECK(p.m.last_seen == before.last_seen);
}

PT_TEST(stay__room_without_the_ally_still_walled_is_a_dead_end)
{
    {
        auto p = pocket(true, false);            // ally 8 behind 7 still walls the row
        CHECK_EQ(stay::room_without(p.m, p.body, p.h, 7, NOW, policy::QUEEN), safety::DEAD_END);
        CHECK_EQ(stay::room_without(p.m, p.body, p.h, 8, NOW, policy::QUEEN), safety::DEAD_END);   // 7 still there
    }
    fresh_board();
    {
        auto p = pocket(false, true);            // kelp behind 7's tail
        CHECK_EQ(stay::room_without(p.m, p.body, p.h, 7, NOW, policy::QUEEN), safety::DEAD_END);
    }
}

PT_TEST(stay__room_without_ignores_a_stale_sighting)
{
    auto p = pocket(false, false);
    // 7's tail seen last round only: room_without leaves its occ (only tiles seen this round are cleared), and the
    // max_age 0 search walks through a stale sighting anyway: ROOM, the board unchanged
    p.m.last_seen[static_cast<std::size_t>(p.m.idx(8, 10))] = NOW - 1;
    const auto copy_occ = p.m.occ;
    CHECK_EQ(stay::room_without(p.m, p.body, p.h, 7, NOW, policy::QUEEN), safety::ROOM);
    CHECK(p.m.occ == copy_occ);
}

// --- act / call_distress's side ---

PT_TEST(stay__call_distress_names_the_ally_on_the_given_side)
{
    auto o = open_board();
    FakeCt ct(20, 20, {10, 10}, 4);
    occ_at(o.m, 10, 9, 0, 1, 8);                // N: ally 8
    occ_at(o.m, 11, 10, 0, 1, 7);               // E: ally 7
    occ_at(o.m, 9, 10, 1, 1, 9);                // W: an enemy
    intel::board.call_distress(ct, o.m, o.h, NOW);   // -1: candidate now % 2 = 1, E
    CHECK(intel::board.distress.has_value() && intel::board.distress->id == 7 && intel::board.distress->side == E);
    intel::board.call_distress(ct, o.m, o.h, NOW, N);
    CHECK(intel::board.distress.has_value() && intel::board.distress->id == 8 && intel::board.distress->side == N);
    CHECK_EQ(std::make_pair(intel::board.distress->qx, intel::board.distress->qy), std::make_pair(10, 10));
    intel::board.call_distress(ct, o.m, o.h, NOW, W);   // an enemy there: no call
    CHECK(!intel::board.distress.has_value());
    intel::board.call_distress(ct, o.m, o.h, NOW, S);   // nobody there: no call
    CHECK(!intel::board.distress.has_value());
}

PT_TEST(stay__act_splits_2_and_calls_distress_on_the_side)
{
    config::DEBUG = true;
    auto o = open_board();
    FakeCt ct(20, 20, {10, 10}, 4);
    occ_at(o.m, 11, 10, 0, 1, 7);
    stay::act(ct, o.m, o.h, NOW, "fallback", E);
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK(intel::board.distress.has_value() && intel::board.distress->id == 7);
    CHECK(!ct.logs.empty() && ct.logs.back() == "QUEEN stay 1 fallback 4 1");
    CHECK(actions::take() == split_action(2));
}

PT_TEST(stay__act_without_a_side_sends_no_distress)
{
    config::DEBUG = true;
    auto o = open_board();
    FakeCt ct(20, 20, {10, 10}, 4);
    occ_at(o.m, 11, 10, 0, 1, 7);
    stay::act(ct, o.m, o.h, NOW, "defense", -1);
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK(!intel::board.distress.has_value());
    CHECK(!ct.logs.empty() && ct.logs.back() == "QUEEN stay 1 defense 4 -");
}
