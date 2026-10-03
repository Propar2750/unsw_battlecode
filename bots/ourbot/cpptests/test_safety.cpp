// Hand tests for safety (Task 19) on what the golden cases barely reach: _ally_heads' team test (Python's
// `(v >> 1) & 1 != team` precedence, which only shows with my_team 1), the queen's ring, the DEBUG
// friendly_log (written only on a cache miss with a True result; one recorded case grows it), the
// _friendly_heads snapshot per turn, and final_body's clamp. Expected values were printed by the Python
// reference (safety.py at v22) on the same boards.
#include "check.hpp"
#include "config.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "safety.hpp"
#include <string>
#include <tuple>
#include <variant>
#include <vector>

namespace {
constexpr int NOW = 7;

// a 16x16 board, every edge open, every tile seen at NOW
mapping::Map open_board()
{
    mapping::Map m(16, 16);
    m.last_seen.assign(static_cast<std::size_t>(m.n), NOW);
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    for (int i = 0; i < m.n; ++i)
        for (int d = 0; d < 4; ++d) m.set_edge(i, d, 1, -1);
    return m;
}
int occ_of(int team, int is_head, int d, int id) { return static_cast<int>(mapping::pack_occ(team, is_head, d, id)); }
}  // namespace

TEST(safety_ally_heads_team_bit_and_queen_ring)
{
    safety::clear_cache();
    mapping::Map m = open_board();
    m.my_team = 1;
    const int A = m.idx(3, 3), B = m.idx(8, 8), Q = m.idx(12, 3);
    m.occ[static_cast<std::size_t>(A)] = occ_of(1, 1, 0, 5);
    m.occ[static_cast<std::size_t>(B)] = occ_of(0, 1, 0, 6);    // team 0: not our team, left out
    m.occ[static_cast<std::size_t>(Q)] = occ_of(1, 1, 0, 1);    // our queen: the ring is no wall to her
    m.occ[static_cast<std::size_t>(A - 16)] = occ_of(1, 0, 0, 5);
    m.ally_heads = {A, B, Q, A};
    m.reserved = {A + 1, Q + 1};
    using Heads = std::vector<std::tuple<int, std::vector<int>>>;
    // Python: [(51, [67, 50]), (60, [44, 61, 76, 59])]
    CHECK(safety::_ally_heads(m, NOW) == (Heads{{51, {67, 50}}, {60, {44, 61, 76, 59}}}));
}

TEST(safety_friendly_check_log_only_on_a_true_miss)
{
    const bool debug = config::DEBUG;
    config::DEBUG = true;
    safety::clear_cache();
    safety::friendly_log.clear();
    mapping::Map m = open_board();
    m.my_team = 0;
    const int H = m.idx(5, 5);
    m.occ[static_cast<std::size_t>(H)] = occ_of(0, 1, 0, 7);
    for (int d = 0; d < 3; ++d) m.set_edge(H, d, 2, -1);       // kelp N, E, S: west is its last free neighbour
    m.ally_heads = {H};
    const std::vector<int> body = {m.idx(2, 5), m.idx(3, 5)};
    const auto& N = policy::NORMAL;
    std::vector<int> r;
    r.push_back(safety::friendly_check(m, m.idx(4, 5), NOW, body, N));
    r.push_back(static_cast<int>(safety::friendly_log.size()));
    r.push_back(safety::friendly_check(m, m.idx(4, 5), NOW, body, N));   // cache hit: no new line
    r.push_back(static_cast<int>(safety::friendly_log.size()));
    r.push_back(safety::friendly_check(m, m.idx(3, 4), NOW, body, N));   // False: no line
    r.push_back(static_cast<int>(safety::friendly_log.size()));
    m.last_seen.assign(static_cast<std::size_t>(m.n), NOW + 1);
    r.push_back(safety::friendly_check(m, m.idx(4, 5), NOW + 1, body, N));   // new turn: new snapshot, a miss
    r.push_back(static_cast<int>(safety::friendly_log.size()));
    r.push_back(safety::friendly_check(m, m.idx(4, 5), NOW + 1, body, policy::QUEEN));   // the queen never asks
    r.push_back(static_cast<int>(safety::friendly_log.size()));
    // Python: [True, 1, True, 1, False, 1, True, 2, False, 2]
    CHECK(r == (std::vector<int>{1, 1, 1, 1, 0, 1, 1, 2, 0, 2}));
    // Python: [('FRIENDLY', 7, 84, '5,5'), ('FRIENDLY', 8, 84, '5,5')]
    CHECK(safety::friendly_log == (std::vector<PyLogLine>{{std::string("FRIENDLY"), 7, 84, std::string("5,5")},
                                                          {std::string("FRIENDLY"), 8, 84, std::string("5,5")}}));
    // Python: _friendly_cache [((84, (82, 83)), True)], _friendly_heads [(85, [84])]
    CHECK(safety::_friendly_cache.size() == 1);
    CHECK(safety::_friendly_cache.contains(safety::FriendlyKey{84, {82, 83}}));
    CHECK(safety::_friendly_cache.get(safety::FriendlyKey{84, {82, 83}}));
    CHECK(safety::_friendly_heads == (std::vector<std::tuple<int, std::vector<int>>>{{85, {84}}}));
    safety::friendly_log.clear();
    safety::clear_cache();
    config::DEBUG = debug;
}

TEST(safety_final_body_clamps_like_a_python_slice)
{
    using V = std::vector<int>;
    CHECK(safety::final_body({1, 2, 3}, {}, true) == (V{1, 2, 3}));   // keep 4 > 3 tiles: the whole list
    CHECK(safety::final_body({}, {}, false) == V{});                  // keep 0
    CHECK(safety::final_body({}, {5}, true) == (V{5}));
    CHECK(safety::final_body({1, 2}, {3, 4, 5}, false) == (V{4, 5}));
    CHECK(safety::final_body({1, 2}, {3, 4, 5}, true) == (V{3, 4, 5}));
}
