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

// Spec 2026-10-07-queen-room-allies (v39) and its tiers (spec 2026-10-07-queen-room-tiers-distress B1): the queen's
// room search looks through our own dragons at tier 2 and 3 only; her default (tier 0) is tier 1, allies wall.
// Board: open_board() with a 1-wide corridor (2,5)-(6,5), kelp N and S of it and W of (2,5); its only way out is
// east from (6,5) through (7,5), where a vertical dragon (7,4) head, (7,5), (7,6) stands, our team or the enemy's. Our body (2,5)-(4,5) steps east to (5,5) (no pearl): final (3,5), (4,5), (5,5). Beyond (7,5) the
// open board is far more than the R2 goal (max(40, 3 + 10)).
namespace {
struct AllyPlug {
    mapping::Map m;
    std::vector<int> body;                   // tail first, head (4,5)
    std::vector<int> path;                   // the step to (5,5)
    std::vector<int> final;                  // final_body(body, path, false)
};
AllyPlug ally_plug(int team)
{
    AllyPlug b{open_board(), {}, {}, {}};
    mapping::Map& m = b.m;
    m.my_team = 0;
    for (int x = 2; x <= 6; ++x) {
        m.set_edge(m.idx(x, 5), mapping::N, 2, -1);
        m.set_edge(m.idx(x, 5), mapping::S, 2, -1);
    }
    m.set_edge(m.idx(2, 5), mapping::W, 2, -1);
    m.occ[static_cast<std::size_t>(m.idx(7, 4))] = occ_of(team, 1, mapping::N, 30);
    m.occ[static_cast<std::size_t>(m.idx(7, 5))] = occ_of(team, 0, mapping::N, 30);
    m.occ[static_cast<std::size_t>(m.idx(7, 6))] = occ_of(team, 0, mapping::N, 30);
    b.body = {m.idx(2, 5), m.idx(3, 5), m.idx(4, 5)};
    b.path = {m.idx(5, 5)};
    b.final = {m.idx(3, 5), m.idx(4, 5), m.idx(5, 5)};
    return b;
}
constexpr checks::Room R2 = checks::Room::R2;
}  // namespace

// Tiers on the ally plug: the queen's default and tier 1 wall the ally (DEAD_END, one tile (6,5) reached); tier 2
// and tier 3 run through it (ROOM). A normal dragon ignores the tier.
TEST(safety_queen_room_tiers_on_an_ally_plug)
{
    safety::clear_cache();
    AllyPlug b = ally_plug(0);
    CHECK(safety::final_body(b.body, b.path, false) == b.final);
    const policy::Policy& Q = policy::QUEEN;
    CHECK_EQ(safety::safe_check(b.m, b.body, b.path, NOW, false, R2, Q), safety::DEAD_END);
    CHECK_EQ(safety::safe_check(b.m, b.body, b.path, NOW, false, R2, Q, 1), safety::DEAD_END);
    CHECK_EQ(safety::safe_check(b.m, b.body, b.path, NOW, false, R2, Q, 2), safety::ROOM);
    CHECK_EQ(safety::safe_check(b.m, b.body, b.path, NOW, false, R2, Q, 3), safety::ROOM);
    CHECK((safety::trap_class(b.m, b.final, NOW, R2, Q) == std::make_tuple(safety::DEAD_END, 1)));
    CHECK((safety::trap_class(b.m, b.final, NOW, R2, Q, 1) == std::make_tuple(safety::DEAD_END, 1)));
    CHECK((safety::trap_class(b.m, b.final, NOW, R2, Q, 2) == std::make_tuple(safety::ROOM, 40)));
    CHECK((safety::trap_class(b.m, b.final, NOW, R2, Q, 3) == std::make_tuple(safety::ROOM, 40)));
    for (int tier = 0; tier <= 3; ++tier) {
        CHECK_EQ(safety::safe_check(b.m, b.body, b.path, NOW, false, R2, policy::NORMAL, tier), safety::DEAD_END);
        CHECK_EQ(std::get<1>(safety::trap_class(b.m, b.final, NOW, R2, policy::NORMAL, tier)), 1);
    }
    // _room_search itself: the flag alone decides
    const pathfinding::VirtualBody vb(b.final);
    const int head = b.final.back();
    CHECK_EQ(std::get<0>(safety::_room_search(b.m, vb, head, NOW, 0, 40)), safety::DEAD_END);
    CHECK_EQ(std::get<0>(safety::_room_search(b.m, vb, head, NOW, 0, 40, true, true)), safety::ROOM);
    CHECK_EQ(std::get<0>(safety::_room_search(b.m, vb, head, NOW, 0, 40, true, false, true)), safety::DEAD_END);
}

// checks::checks passes Spec::tier to the room search: R2 on the ally plug fails at the default, passes at tier 2.
TEST(safety_queen_room_tier_through_checks)
{
    safety::clear_cache();
    AllyPlug b = ally_plug(0);
    checks::Spec spec;
    spec.room = R2;
    CHECK((checks::checks(b.m, spec, b.final.back(), b.body, b.final, -1, NOW, policy::QUEEN).failed
           == checks::FAIL_ROOM));
    spec.tier = 2;
    CHECK(checks::checks(b.m, spec, b.final.back(), b.body, b.final, -1, NOW, policy::QUEEN).ok());
    CHECK((checks::checks(b.m, spec, b.final.back(), b.body, b.final, -1, NOW, policy::NORMAL).failed
           == checks::FAIL_ROOM));
}

TEST(safety_queen_room_still_blocked_by_an_enemy_body)
{
    safety::clear_cache();
    AllyPlug b = ally_plug(1);
    for (int tier = 0; tier <= 3; ++tier) {
        CHECK_EQ(safety::safe_check(b.m, b.body, b.path, NOW, false, R2, policy::QUEEN, tier), safety::DEAD_END);
        CHECK_EQ(safety::safe_check(b.m, b.body, b.path, NOW, false, R2, policy::NORMAL, tier), safety::DEAD_END);
    }
    const pathfinding::VirtualBody vb(b.final);
    CHECK_EQ(std::get<0>(safety::_room_search(b.m, vb, b.final.back(), NOW, 0, 40, true, true)), safety::DEAD_END);
}

// An ally seen in an earlier round never blocked the room search (max_age 0): both policies get ROOM.
TEST(safety_queen_room_stale_ally_open_for_both)
{
    safety::clear_cache();
    AllyPlug b = ally_plug(0);
    for (int y = 4; y <= 6; ++y) b.m.last_seen[static_cast<std::size_t>(b.m.idx(7, y))] = NOW - 1;
    CHECK_EQ(safety::safe_check(b.m, b.body, b.path, NOW, false, R2, policy::QUEEN), safety::ROOM);
    CHECK_EQ(safety::safe_check(b.m, b.body, b.path, NOW, false, R2, policy::NORMAL), safety::ROOM);
}

// The turn cache keys the tiers apart (SafetyKey::allies_open / own_open): the queen's default and tier 1 share
// one entry, which is also a normal dragon's key when cross_portals match (a NORMAL copy with QUEEN's
// cross_portals); tier 2 and tier 3 get their own entries; repeats are hits.
TEST(safety_queen_room_cache_keeps_the_tiers_apart)
{
    AllyPlug b = ally_plug(0);
    policy::Policy normal_q_portals = policy::NORMAL;
    normal_q_portals.cross_portals = policy::QUEEN.cross_portals;
    const policy::Policy& Q = policy::QUEEN;
    safety::clear_cache();
    CHECK_EQ(std::get<0>(safety::_raw(b.m, b.final, NOW, R2, Q, 2)), safety::ROOM);
    CHECK_EQ(std::get<0>(safety::_raw(b.m, b.final, NOW, R2, Q)), safety::DEAD_END);
    CHECK_EQ(std::get<0>(safety::_raw(b.m, b.final, NOW, R2, Q, 1)), safety::DEAD_END);
    CHECK_EQ(std::get<0>(safety::_raw(b.m, b.final, NOW, R2, normal_q_portals, 2)), safety::DEAD_END);
    CHECK_EQ(safety::_safety_cache.size(), static_cast<std::size_t>(2));
    CHECK_EQ(std::get<0>(safety::_raw(b.m, b.final, NOW, R2, Q, 3)), safety::ROOM);
    CHECK_EQ(std::get<0>(safety::_raw(b.m, b.final, NOW, R2, Q, 2)), safety::ROOM);
    CHECK_EQ(std::get<0>(safety::_raw(b.m, b.final, NOW, R2, Q, 1)), safety::DEAD_END);
    CHECK_EQ(safety::_safety_cache.size(), static_cast<std::size_t>(3));
    safety::SafetyKey key;
    key.body = b.final;
    key.room_tiles = checks::room_tiles(R2);
    key.cross_portals = Q.cross_portals;
    CHECK((std::get<std::tuple<int, int>>(safety::_safety_cache.get(key)) == std::make_tuple(safety::DEAD_END, 1)));
    key.allies_open = true;
    CHECK((std::get<std::tuple<int, int>>(safety::_safety_cache.get(key)) == std::make_tuple(safety::ROOM, 40)));
    key.own_open = true;
    CHECK(safety::_safety_cache.contains(key));
    key.allies_open = false;
    CHECK(!safety::_safety_cache.contains(key));
    safety::clear_cache();
}

// Tier 3 (own body open): a queen of length 10 in a kelp-sealed corridor (1,2)-(10,2), tail (1,2), head (10,2),
// whose only free room is a 5x7 pocket x 11..15, y 0..6 off her head: 35 tiles < max(40, 10 + 10). Her neck is
// blocked at step 1 and never reached again, so tiers 1 and 2 count the pocket only (DEAD_END, 35); tier 3 opens
// her 9 other tiles too: 44 >= 40, ROOM. No tier helps a normal dragon.
namespace {
mapping::Map corridor_pocket(std::vector<int>& body)
{
    mapping::Map m = open_board();
    m.my_team = 0;
    std::set<int> region;
    body.clear();
    for (int x = 1; x <= 10; ++x) {
        region.insert(m.idx(x, 2));
        body.push_back(m.idx(x, 2));
    }
    for (int x = 11; x <= 15; ++x)
        for (int y = 0; y <= 6; ++y) region.insert(m.idx(x, y));
    for (int t : region)
        for (int d = 0; d < 4; ++d) {
            const int n = m.nbr[static_cast<std::size_t>(t * 4 + d)];
            if (n >= 0 && region.count(n) == 0) m.set_edge(t, d, 2, -1);   // every way out of the region: kelp
        }
    return m;
}
}  // namespace

TEST(safety_queen_room_tier3_opens_her_own_body)
{
    safety::clear_cache();
    std::vector<int> body;
    const mapping::Map m = corridor_pocket(body);
    const checks::Room R3 = checks::Room::R3;
    const policy::Policy& Q = policy::QUEEN;
    CHECK((safety::trap_class(m, body, NOW, R3, Q) == std::make_tuple(safety::DEAD_END, 35)));
    CHECK((safety::trap_class(m, body, NOW, R3, Q, 1) == std::make_tuple(safety::DEAD_END, 35)));
    CHECK((safety::trap_class(m, body, NOW, R3, Q, 2) == std::make_tuple(safety::DEAD_END, 35)));
    CHECK((safety::trap_class(m, body, NOW, R3, Q, 3) == std::make_tuple(safety::ROOM, 40)));
    CHECK((safety::trap_class(m, body, NOW, R3, policy::NORMAL, 3) == std::make_tuple(safety::DEAD_END, 35)));
    CHECK_EQ(safety::_safety_cache.size(), static_cast<std::size_t>(4));   // tier 1, 2, 3, NORMAL's cross_portals
    // need reads the kept length: at length 40 the goal is max(40, 40 + 10) = 50 > the 44 tiles she can reach
    pathfinding::VirtualBody vb(body);
    CHECK_EQ(std::get<0>(safety::_room_search(m, vb, body.back(), NOW, 0, 40, true, false, true)), safety::ROOM);
    vb.length = 40;
    CHECK((safety::_room_search(m, vb, body.back(), NOW, 0, 40, true, false, true)
           == std::make_tuple(safety::DEAD_END, 44)));
    CHECK_EQ(vb.seg.size(), static_cast<std::size_t>(10));   // the caller's VirtualBody is untouched
    safety::clear_cache();
}
