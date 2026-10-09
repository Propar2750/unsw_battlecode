// Spec docs/specs/2026-10-09-pseudo-queen.md §7: pseudoqueen::is_pseudo boundaries and the pseudo queen's turn order.
// C++ only (not in v22).
#include "check.hh"
#include "hyperparameters.hpp"
#include "pseudoqueen.hpp"
#include "pt_fake.hh"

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
