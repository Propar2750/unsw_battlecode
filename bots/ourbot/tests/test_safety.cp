// Hand tests for safety (Task 19) on what the golden cases barely reach: _ally_heads' team test (Python's
// `(v >> 1) & 1 != team` precedence, which only shows with my_team 1), the queen's ring, the DEBUG
// friendly_log (written only on a cache miss with a True result; one recorded case grows it), the
// _friendly_heads snapshot per turn, and final_body's clamp. Expected values were printed by the Python
// reference (safety.py at v22) on the same boards.
#include "check.hh"
#include "config.hpp"
#include "enemy_length.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "safety.hpp"
#include <set>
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
    const checks::Friendly normal = checks::Friendly::F1, queen = checks::Friendly::F0;
    std::vector<int> r;
    r.push_back(safety::friendly_check(m, m.idx(4, 5), NOW, body, normal));
    r.push_back(static_cast<int>(safety::friendly_log.size()));
    r.push_back(safety::friendly_check(m, m.idx(4, 5), NOW, body, normal));   // cache hit: no new line
    r.push_back(static_cast<int>(safety::friendly_log.size()));
    r.push_back(safety::friendly_check(m, m.idx(3, 4), NOW, body, normal));   // False: no line
    r.push_back(static_cast<int>(safety::friendly_log.size()));
    m.last_seen.assign(static_cast<std::size_t>(m.n), NOW + 1);
    r.push_back(safety::friendly_check(m, m.idx(4, 5), NOW + 1, body, normal));   // new turn: new snapshot, a miss
    r.push_back(static_cast<int>(safety::friendly_log.size()));
    r.push_back(safety::friendly_check(m, m.idx(4, 5), NOW + 1, body, queen));   // the queen never asks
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

// enemy_check's length rule (#26, docs/specs/2026-10-04-enemy-check-current-length.md): a head flags idx only
// if our turn-start length m.my_length is greater than its length and it can reach idx; a pearl on idx never
// counts. Not v22 behaviour: v22 compared the tiles of our post-move body inside the head's 7x7 window, so
// (a) and (d) are the cases where the two rules differ. Enemy id 9 (team 1) is sure at length 3.
namespace {
struct EnemyBoard {
    mapping::Map m = open_board();
    int idx = 0;
    std::vector<int> body;                       // tail first
};
// Our head at (5,5), idx = (6,5) east of it, the enemy head at (7,5) next to idx. Our body runs (4,5+L-2)
// .. (4,5), then the head: all of it in the enemy's window, so v22 saw L (+1 with a pearl).
EnemyBoard enemy_board(int my_length, bool pearl)
{
    EnemyBoard b;
    mapping::Map& m = b.m;
    m.my_team = 0;
    m.my_length = my_length;
    for (int k = my_length - 2; k >= 0; --k) b.body.push_back(m.idx(4, 5 + k));
    b.body.push_back(m.idx(5, 5));
    b.idx = m.idx(6, 5);
    if (pearl) {
        m.pearl[static_cast<std::size_t>(b.idx)] = 1;
        m.pearl_tiles.insert(b.idx);
    }
    const int e = m.idx(7, 5);
    m.occ[static_cast<std::size_t>(e)] = occ_of(1, 1, 3, 9);
    m.enemy_view = {e};
    return b;
}
void set_enemy_length(int length)
{
    enemy_length::enemies.table = {};
    enemy_length::enemies.table.set(9, std::tuple<int, bool, int>(NOW, true, length));
}
bool flags(const EnemyBoard& b, checks::Enemy level)
{
    safety::clear_cache();
    return safety::enemy_check(b.m, b.idx, NOW, b.body, level);
}
bool flags_pre(const EnemyBoard& b, checks::Enemy level)
{
    safety::clear_cache();
    const std::set<int> blocked(b.body.begin(), b.body.end());
    const std::vector<safety::Reach> reaches = safety::enemy_reaches(b.m, NOW, blocked, level);
    return safety::enemy_check_pre(b.m, b.idx, NOW, b.body, reaches, level);
}
}  // namespace

// (a) the #23 shape: L = E = 3, idx has a pearl. v22 saw 4 > 3 and flagged it; now we eat.
TEST(safety_enemy_check_equal_length_eats_the_pearl)
{
    set_enemy_length(3);
    const EnemyBoard b = enemy_board(3, true);
    CHECK(!flags(b, checks::Enemy::E1));
    enemy_length::enemies.table = {};
    safety::clear_cache();
}

// (b) L = 4 > E = 3, idx has a pearl: flagged.
TEST(safety_enemy_check_longer_than_enemy_is_flagged)
{
    set_enemy_length(3);
    const EnemyBoard b = enemy_board(4, true);
    CHECK(flags(b, checks::Enemy::E1));
    enemy_length::enemies.table = {};
    safety::clear_cache();
}

// (c) L = E = 3, no pearl: a tie is no threat.
TEST(safety_enemy_check_equal_length_no_pearl_not_flagged)
{
    set_enemy_length(3);
    const EnemyBoard b = enemy_board(3, false);
    CHECK(!flags(b, checks::Enemy::E1));
    enemy_length::enemies.table = {};
    safety::clear_cache();
}

// (d) L = 10 > E = 3 with only our head (and idx) in the enemy's window: flagged (v22 saw 2 <= 3). Our head at
// (6,5), idx = (7,5), the enemy head at (9,5) two steps from idx; the body runs west from (5,5) out of its view.
TEST(safety_enemy_check_long_dragon_out_of_view_is_flagged)
{
    set_enemy_length(3);
    EnemyBoard b;
    mapping::Map& m = b.m;
    m.my_team = 0;
    m.my_length = 10;
    b.body = {m.idx(0, 8), m.idx(0, 7), m.idx(0, 6), m.idx(0, 5), m.idx(1, 5),
              m.idx(2, 5), m.idx(3, 5), m.idx(4, 5), m.idx(5, 5), m.idx(6, 5)};
    b.idx = m.idx(7, 5);
    const int e = m.idx(9, 5);
    m.occ[static_cast<std::size_t>(e)] = occ_of(1, 1, 3, 9);
    m.enemy_view = {e};
    CHECK(flags(b, checks::Enemy::E1));
    m.my_length = 3;                             // a tie: not flagged
    CHECK(!flags(b, checks::Enemy::E1));
    enemy_length::enemies.table = {};
    safety::clear_cache();
}

// (e) the queen fears every head (E2+; she is E4): (a)'s board is flagged for her, at any length.
TEST(safety_enemy_check_queen_fears_all_heads)
{
    set_enemy_length(3);
    CHECK(flags(enemy_board(3, true), checks::Enemy::E4));
    CHECK(flags(enemy_board(2, false), checks::Enemy::E4));
    enemy_length::enemies.table = {};
    safety::clear_cache();
}

// (f) enemy_check_pre agrees with enemy_check on (a) and (b).
TEST(safety_enemy_check_pre_agrees_with_enemy_check)
{
    set_enemy_length(3);
    const EnemyBoard a = enemy_board(3, true), b = enemy_board(4, true);
    CHECK(!flags_pre(a, checks::Enemy::E1));
    CHECK(flags_pre(b, checks::Enemy::E1));
    CHECK(flags_pre(a, checks::Enemy::E1) == flags(a, checks::Enemy::E1));
    CHECK(flags_pre(b, checks::Enemy::E1) == flags(b, checks::Enemy::E1));
    enemy_length::enemies.table = {};
    safety::clear_cache();
}
