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
