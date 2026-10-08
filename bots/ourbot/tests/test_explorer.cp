// Hand tests for explorer (golden cases may not cover these).
#include "check.hh"
#include "explorer.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "policy.hpp"

using mapping::Map;

// explorer.py:122 cands[:tries] with a negative tries counts from the end. Two portal candidates (d=1, d=3), heading 3,
// so d=3 sorts first. Python: tries -1 -> [3] (first of 2 cands), -2 and -3 -> None (empty slice).
TEST(explorer_negative_tries_uses_python_slice_semantics)
{
    const int old = hp::EXPLORE_TRIES;
    const std::vector<std::pair<int, std::optional<std::vector<int>>>> want{
        {-1, std::vector<int>{3}}, {-2, std::nullopt}, {-3, std::nullopt}};
    for (const auto& [tries, expect] : want) {
        hp::EXPLORE_TRIES = tries;
        Map m(10, 10);
        const int head = m.idx(5, 5);
        m.nbr[static_cast<std::size_t>(head * 4 + 1)] = -2;
        m.nbr[static_cast<std::size_t>(head * 4 + 3)] = -2;
        m.last_seen[static_cast<std::size_t>(head)] = 5;
        const auto got = explorer::explore_dir(m, {head}, head, 5, 3, policy::NORMAL);
        CHECK(got == expect);
    }
    hp::EXPLORE_TRIES = old;
}
