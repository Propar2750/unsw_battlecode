// Port of v22 tests/test_actions.py (5 tests; 5 ported, 0 not ported).
#include "actions.hpp"
#include "check.hh"
#include "pt_fake.hh"

using namespace pt;

PT_TEST(actions__test_move_records_and_forwards)
{
    FakeCt ct(10, 10, {5, 5});
    actions::move(ct, D::EAST);
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
    CHECK(actions::take() == move_action({D::EAST}));
}

PT_TEST(actions__test_moves_records_a_copy_of_the_list)
{
    FakeCt ct(10, 10, {5, 5});
    std::vector<D> dirs{D::NORTH, D::NORTH, D::EAST};
    actions::moves(ct, dirs);
    dirs.push_back(D::WEST);
    CHECK_EQ(ct.sent, (Strs{"MOVE NNE"}));
    CHECK(actions::take() == move_action({D::NORTH, D::NORTH, D::EAST}));
}

PT_TEST(actions__test_split_records_and_forwards)
{
    FakeCt ct(10, 10, {5, 5});
    actions::split(ct, 2);
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK(actions::take() == split_action(2));
}

PT_TEST(actions__test_last_action_wins)
{
    FakeCt ct(10, 10, {5, 5});
    actions::move(ct, D::NORTH);
    actions::split(ct, 2);
    actions::move(ct, D::SOUTH);
    CHECK(actions::take() == move_action({D::SOUTH}));
}

PT_TEST(actions__test_take_clears)
{
    FakeCt ct(10, 10, {5, 5});
    actions::move(ct, D::NORTH);
    CHECK(actions::take() != std::nullopt);
    CHECK(actions::take() == std::nullopt);
}

// docs/specs/2026-10-04-queen-slot.md: may_split keeps the last unit slot for the queen's emergency split.
PT_TEST(actions__test_may_split_below_the_reserve)
{
    FakeCt ct(10, 10, {5, 5}, 4);
    ct.unit_count = ct.unit_limit - 2;
    CHECK(actions::may_split(ct, 2, false));
    CHECK(actions::may_split(ct, 2, true));
}

PT_TEST(actions__test_may_split_last_slot_only_for_the_queen)
{
    FakeCt ct(10, 10, {5, 5}, 4);
    ct.unit_count = ct.unit_limit - 1;
    CHECK(!actions::may_split(ct, 2, false));
    CHECK(actions::may_split(ct, 2, true));
}

PT_TEST(actions__test_may_split_refused_at_the_limit)
{
    FakeCt ct(10, 10, {5, 5}, 4);
    ct.unit_count = ct.unit_limit;
    CHECK(!actions::may_split(ct, 2, false));
    CHECK(!actions::may_split(ct, 2, true));
}

PT_TEST(actions__test_may_split_refused_for_a_short_parent)
{
    FakeCt ct(10, 10, {5, 5}, 3);   // 3 - 2 < MIN_SIZE
    ct.unit_count = 1;
    CHECK(!actions::may_split(ct, 2, false));
    CHECK(!actions::may_split(ct, 2, true));
}
