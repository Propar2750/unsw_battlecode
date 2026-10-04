// Hand test for selfbody with DEBUG on (the golden cases run with DEBUG off, so BODY log lines have none).
// Expected text produced by CPython running v22's bots/ourbot/selfbody.py on the same scenario.
#include "check.hh"
#include "config.hpp"
#include "helper.hpp"
#include "mapping.hpp"
#include "selfbody.hpp"
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <vector>

TEST(selfbody_debug_logs_and_edges_match_python)
{
    const bool old_debug = config::DEBUG;
    config::DEBUG = true;
    unswbc::Controller ct(1, unswbc::Team('A'), unswbc::Direction('N'), unswbc::Vision(), 10);
    ct.head.position = unswbc::Position(4, 2);
    ct.length = 5;
    mapping::Map m(7, 7);
    selfbody::SelfBody b;
    b.tiles = {m.idx(3, 5), m.idx(3, 4), m.idx(3, 3)};
    b.length = 3;
    b.head_seq = 10;
    for (int t : b.tiles) m.self_seq[static_cast<std::size_t>(t)] = 10;

    std::ostringstream out;
    std::streambuf* old = std::cout.rdbuf(out.rdbuf());
    actions::move(ct, unswbc::Direction('N'));
    b.predict(ct, m);
    CHECK(b.predicted.has_value());
    CHECK((*b.predicted == std::vector<int>{31, 24, 17}));
    CHECK_EQ(b.predicted_seq, 11);
    CHECK((b._dropped == std::vector<int>{38}));
    m.last_seen[static_cast<std::size_t>(m.idx(4, 2))] = 9;
    b.update(ct, m);                        // length 3 -> 5 (restored from dropped), head 17 -> 18
    CHECK((b.tiles == std::vector<int>{-1, 38, 31, 24, 18}));
    CHECK_EQ(b.head_seq, 11);
    CHECK(!b.predicted.has_value());
    actions::split(ct, 2);
    b.predict(ct, m);
    CHECK((*b.predicted == std::vector<int>{31, 24, 18}));
    ct.length = 0;                          // [-1]*(length-1) is empty; the del leaves no head: IndexError
    bool threw = false;
    try { b.update(ct, m); } catch (const std::out_of_range&) { threw = true; }
    CHECK(threw);
    CHECK((b.tiles == std::vector<int>{-1, 38, 31, 24, 18}));
    CHECK(!b.predicted.has_value());
    selfbody::SelfBody fresh;               // fresh process, length 3
    ct.length = 3;
    fresh.update(ct, m);
    CHECK((fresh.tiles == std::vector<int>{-1, -1, 18}));
    CHECK_EQ(fresh.head_seq, 2);
    std::cout.rdbuf(old);
    config::DEBUG = old_debug;

    CHECK_EQ(out.str(),
             std::string("MOVE N\n"
                         "LOG BODY len 9 ('move', [<Direction.NORTH: 'N'>]) predicted 3 got 5 eaten []\n"
                         "LOG BODY head 9 ('move', [<Direction.NORTH: 'N'>]) predicted 17 got 18\n"
                         "SPLIT 2\n"
                         "LOG BODY len 9 ('split', 2) predicted 3 got 0 eaten []\n"
                         "LOG BODY start 9 3\n"));
}

TEST(selfbody_step6_guard_is_len_view_gt_1)
{
    // Python (selfbody.py:226): after enumerate, i == n - 1, so a one-entry view skips step 6.
    // Python result for this scenario: occ[20] == 0, tiles [-1, -1, 0], head_seq 2.
    unswbc::Controller ct(7, unswbc::Team('A'), unswbc::Direction('N'), unswbc::Vision(), 10);
    ct.head.position = unswbc::Position(0, 0);
    ct.length = 3;
    mapping::Map m(8, 8);
    m.my_id = 7;
    m.my_team = 0;
    m.last_seen[0] = 10;
    m.self_view.set(20, 1);
    selfbody::SelfBody b;
    b.update(ct, m);
    CHECK_EQ(m.occ[20], 0);
    CHECK((b.tiles == std::vector<int>{-1, -1, 0}));
    CHECK_EQ(b.head_seq, 2);
}
