// Hand tests for explorer._sort's DEBUG log and ally penalty (golden cases may not cover DEBUG on).
#include "check.hpp"
#include "config.hpp"
#include "explorer.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "policy.hpp"

using mapping::Map;
using explorer::Cand;

TEST(explorer_sort_ally_penalty_logs_in_debug_only)
{
    Map m(10, 10);
    const int head = m.idx(5, 5), ally = m.idx(8, 5);
    m.occ[static_cast<std::size_t>(ally)] = static_cast<int>(mapping::pack_occ(0, 1, 0, 2));
    m.ally_heads = {ally};
    const std::vector<Cand> start{{2, 1, m.idx(7, 5), -1}, {3, 0, m.idx(5, 2), -1}, {3, 2, m.idx(5, 8), -1}};
    const bool old = config::DEBUG;
    for (bool dbg : {false, true}) {
        config::DEBUG = dbg;
        explorer::ally_log.clear();
        std::vector<Cand> c = start;
        explorer::_sort(m, c, head, 7, 0, policy::NORMAL);
        // (7,5) is 2 from us, 1 from the ally: +3 -> key (5, True). (5,2): tie 3 vs 3, not penalised.
        // (5,8): ally is 3 away, we are 3: not penalised. heading 0: (5,2) first, then (5,8), then (7,5).
        CHECK(c == (std::vector<Cand>{{3, 0, m.idx(5, 2), -1}, {3, 2, m.idx(5, 8), -1}, {2, 1, m.idx(7, 5), -1}}));
        if (dbg) {
            CHECK_EQ(explorer::ally_log.size(), 1u);
            CHECK_EQ(std::get<std::string>(explorer::ally_log[0].at(2)), std::string("7,5"));
            CHECK_EQ(std::get<std::string>(explorer::ally_log[0].at(4)), std::string("5,2"));
            CHECK_EQ(std::get<int>(explorer::ally_log[0].at(1)), 7);
        } else {
            CHECK(explorer::ally_log.empty());
        }
    }
    // the queen (penalty 0) and a queen-id ally head: today's order, no log
    config::DEBUG = true;
    explorer::ally_log.clear();
    std::vector<Cand> c = start;
    explorer::_sort(m, c, head, 7, 0, policy::QUEEN);
    CHECK(c == (std::vector<Cand>{{2, 1, m.idx(7, 5), -1}, {3, 0, m.idx(5, 2), -1}, {3, 2, m.idx(5, 8), -1}}));
    m.occ[static_cast<std::size_t>(ally)] = static_cast<int>(mapping::pack_occ(0, 1, 0, 1));   // id 1 = our queen
    c = start;
    explorer::_sort(m, c, head, 7, 0, policy::NORMAL);
    CHECK(c == (std::vector<Cand>{{2, 1, m.idx(7, 5), -1}, {3, 0, m.idx(5, 2), -1}, {3, 2, m.idx(5, 8), -1}}));
    CHECK(explorer::ally_log.empty());
    config::DEBUG = old;
}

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
