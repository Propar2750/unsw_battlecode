// Port of v22 tests/test_safety.py (88 tests; 85 ported, 0 not ported: see NOT_PORTED; the 3 _seen_length tests
// went with _seen_length in #26).
// Monkeypatch counters (pathfinding.Search, safety._can_reach) have no C++ seam; those tests count the
// per-turn cache misses instead (one _raw miss runs exactly one Search; see Misses below).
#include "check.hh"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"
#include <algorithm>
#include <cstdlib>
#include <optional>
#include <random>
#include <set>
#include <tuple>
#include <utility>
#include <vector>

using namespace pt;

namespace {
using V = std::vector<int>;
using XYs = std::vector<std::pair<int, int>>;
using checks::Room;
using safety::DEAD_END;
using safety::ROOM;
using safety::UNCERTAIN_DEAD_END;
const policy::Policy& NORMAL = policy::NORMAL;
const policy::Policy& QUEEN = policy::QUEEN;

int occ_of(int team, int is_head, int d, int id) { return static_cast<int>(mapping::pack_occ(team, is_head, d, id)); }

// Python's random.Random stand-in (the C++ draws differ; the property tested is the same).
struct Rng {
    std::mt19937 g;
    explicit Rng(unsigned seed) : g(seed) {}
    int randrange(int n) { return std::uniform_int_distribution<int>(0, n - 1)(g); }
    int randrange(int a, int b) { return std::uniform_int_distribution<int>(a, b - 1)(g); }
    double random() { return std::uniform_real_distribution<double>(0.0, 1.0)(g); }
    template <class T> void shuffle(std::vector<T>& v) { std::shuffle(v.begin(), v.end(), g); }
};

// Counts the misses of a per-turn cache across calls: the cache grew, or it was reset for a new Map/round
// (then it holds the new entry). Stand-in for Python's count_searches / count_reaches monkeypatches.
struct Misses {
    int count = 0;
    template <class F> void operator()(F&& f)
    {
        const auto size = safety::_safety_cache.size();
        const auto* m0 = safety::_safety_m;
        const auto now0 = safety::_safety_now;
        f();
        if (safety::_safety_m != m0 || safety::_safety_now != now0) count += safety::_safety_cache.size() > 0;
        else count += safety::_safety_cache.size() > size;
    }
};
struct EnemyMisses {
    int count = 0;
    template <class F> void operator()(F&& f)
    {
        const auto size = safety::_enemy_cache.size();
        const auto* m0 = safety::_enemy_m;
        const auto now0 = safety::_enemy_now;
        f();
        if (safety::_enemy_m != m0 || safety::_enemy_now != now0) count += safety::_enemy_cache.size() > 0;
        else count += safety::_enemy_cache.size() > size;
    }
};

// --- safe_check: kelp traps ---

// Corridor y=5 from x=2 to x=7, then a 3-deep dead end turning south at x=8.
mapping::Map dead_end_board()
{
    mapping::Map m = blank();
    XYs open;
    for (int x = 2; x < 9; ++x) open.push_back({x, 5});
    open.push_back({8, 6});
    open.push_back({8, 7});
    carve(m, open);
    return m;
}

// Tiles on the border of a size x size square, clockwise from the top left.
XYs ring(int x0, int y0, int size)
{
    XYs out;
    for (int i = 0; i < size; ++i) out.push_back({x0 + i, y0});
    for (int i = 1; i < size; ++i) out.push_back({x0 + size - 1, y0 + i});
    for (int i = size - 2; i >= 0; --i) out.push_back({x0 + i, y0 + size - 1});
    for (int i = size - 2; i > 0; --i) out.push_back({x0, y0 + i});
    return out;
}

// --- safe_check: traps made of other dragons ---

const XYs LINE{{1, 1}, {2, 1}, {3, 1}};
const XYs AROUND{{0, 1}, {4, 1}, {1, 0}, {2, 0}, {3, 0}, {1, 2}, {2, 2}, {3, 2}};
XYs slice(const XYs& v, std::size_t a, std::size_t b) { return XYs(v.begin() + a, v.begin() + std::min(b, v.size())); }

void dragon_box(mapping::Map& m, int now, const XYs& walls, int team = 1, std::optional<int> seen = std::nullopt)
{
    const int s = seen ? *seen : now;
    for (auto [x, y] : walls) {
        const int i = m.idx(x, y);
        m.occ[i] = occ_of(team, 0, 0, 9);
        m.last_seen[i] = s;
    }
}

// --- the ROOM_TILES rule ---

// Open, fully seen board with a snake laid in rows from (0, 0), tail first, head last.
std::pair<mapping::Map, V> snake_board(int length = 210, int w = 40, int h = 40)
{
    mapping::Map m = see_all(blank(w, h));
    XYs xys;
    for (int i = 0; i < length; ++i) {
        const int y = i / w, x = i % w;
        xys.push_back({y % 2 == 0 ? x : w - 1 - x, y});
    }
    V body = tiles(m, xys);
    return {std::move(m), body};
}

// 1-wide dead-end corridor on y=1 from x=0: a 3-tile body at x=0..2 (head at 2, facing east) then `free`
// tiles. Kelp on every side of the corridor. seen=false leaves the edges between the free tiles beyond x=5
// unseen. room-40: body_len sets the body's length (x=0..body_len-1, head at body_len-1).
std::pair<mapping::Map, V> corridor_board(int free, int w = 150, bool seen = true, int body_len = 3)
{
    mapping::Map m = blank(w, 3);
    std::set<int> open_idx;
    for (int x = 0; x < body_len + free; ++x) open_idx.insert(m.idx(x, 1));
    for (int x = 0; x < body_len + free; ++x) {
        const int idx = m.idx(x, 1);
        for (int d = 0; d < 4; ++d) {
            const int nb = m.geo(idx * 4 + d);
            if (open_idx.count(nb)) {
                const bool beyond = (d == E && x >= 5) || (d == W && x >= 6);   // one physical edge
                if (seen || !beyond) m.set_edge(idx, d, 1, -1);
            } else {
                m.set_edge(idx, d, 2, -1);
            }
        }
    }
    XYs xys;
    for (int x = 0; x < body_len; ++x) xys.push_back({x, 1});
    V body = tiles(m, xys);
    return {std::move(m), body};
}

// --- _can_reach ---

bool reach(const mapping::Map& m, std::pair<int, int> h_xy, std::pair<int, int> idx_xy, int length,
           const XYs& post = {}, int now = 1)
{
    const V t = tiles(m, post);
    return safety::_can_reach(m, m.idx(h_xy.first, h_xy.second), m.idx(idx_xy.first, idx_xy.second), length,
                              std::set<int>(t.begin(), t.end()), now);
}

const XYs CORRIDOR{{5, 1}, {5, 2}, {5, 3}, {5, 4}, {5, 5}, {5, 6}};   // 1-wide, north-south

// --- enemy_check ---

// Open w x h board seen this round, we are team 0. Tile (5, 5) is the one checked (m.idx(5, 5)).
mapping::Map head_board(int now = 5, int w = 16, int h = 16, const std::vector<std::tuple<int, int, int>>& unseen = {})
{
    mapping::Map m = blank(w, h, now);
    XYs all;
    for (int x = 0; x < w; ++x)
        for (int y = 0; y < h; ++y) all.push_back({x, y});
    carve(m, all, unseen);
    m.my_team = 0;
    return m;
}

// Our body, n long, straight south of (5, 5) with the head on (5, 6): tail first.
V south(const mapping::Map& m, int n = 7)
{
    XYs xys;
    for (int k = 0; k < n; ++k) xys.push_back({5, 5 + n - k});
    return tiles(m, xys);
}

const XYs ROW6{{0, 6}, {1, 6}, {2, 6}, {3, 6}, {4, 6}, {5, 6}};   // tail (0, 6), head (5, 6) below (5, 5)

// A dragon segment on (x, y), seen in round `seen`; an enemy's is listed in m.enemy_view.
int put_part(mapping::Map& m, int x, int y, int team = 1, int is_head = 1, int seen = 5, int did = 9)
{
    const int i = m.idx(x, y);
    m.occ[i] = occ_of(team, is_head, 0, did);
    m.last_seen[i] = seen;
    if (team != m.my_team) m.enemy_view.push_back(i);
    return i;
}

// Record an enemy length in the shared table, as enemy_length.update would (put_part uses id 9).
void known_length(int est_min, bool sure = false, int did = 9, int now = 5)
{
    enemy_length::enemies.table.set(did, {now, sure, est_min});
}

// enemy_check from a clean cache (tests edit the board between calls).
bool chk(const mapping::Map& m, int idx, const V& body, int now = 5)
{
    safety::clear_cache();
    return safety::enemy_check(m, idx, now, body, checks::Enemy::E1);
}

// --- escape_check ---

constexpr int EE = 1, ES = 2, EW = 3;   // Python EN = 0 is unused

mapping::Map _open_board() { return see_all(blank(12, 12)); }

// Final body (tail first) straight up from (5,5): the child's head is (5,5), facing S.
XYs _line() { return {{5, 5}, {5, 4}, {5, 3}, {5, 2}}; }

// _line() on an open board, with kelp E and W of the child's head (5,5): its only first step is S to (5,6).
mapping::Map _only_step_south()
{
    mapping::Map m = _open_board();
    for (int d : {EE, EW}) m.set_edge(m.idx(5, 5), d, 2, -1);
    return m;
}

// Dead end x=3, y 4..7 (the final body), then a 1-wide strip east along y=7 from x=4 to x=3+n whose far end
// leads somewhere unseen.
std::pair<mapping::Map, V> _fog_strip(int n)
{
    mapping::Map m = blank(16, 12);
    XYs open_xy{{3, 4}, {3, 5}, {3, 6}, {3, 7}};
    for (int x = 4; x < 4 + n; ++x) open_xy.push_back({x, 7});
    carve(m, open_xy, {{3 + n, 7, EE}});
    V f = tiles(m, {{3, 7}, {3, 6}, {3, 5}, {3, 4}});
    return {std::move(m), f};
}

// --- reported_danger ---

void _reported(const mapping::Map& m, const XYs& xys)
{
    intel::board.reported.clear();
    for (auto [x, y] : xys) intel::board.reported.push_back(m.idx(x, y));
}
}  // namespace

// --- final_body ---

PT_TEST(safety__test_final_body_plain_step_keeps_length)
{
    CHECK_EQ(safety::final_body({1, 2, 3}, {4}, false), (V{2, 3, 4}));
}

PT_TEST(safety__test_final_body_eat_grows_by_one)
{
    CHECK_EQ(safety::final_body({1, 2, 3}, {4, 5}), (V{2, 3, 4, 5}));
}

PT_TEST(safety__test_final_body_path_longer_than_body)
{
    CHECK_EQ(safety::final_body({1, 2}, {3, 4, 5, 6}), (V{4, 5, 6}));
}

PT_TEST(safety__test_final_body_path_through_tiles_body_has_left)
{
    // tail 1 has left by the time we return to it
    CHECK_EQ(safety::final_body({1, 2, 3}, {4, 5, 1}), (V{3, 4, 5, 1}));
    CHECK_EQ(safety::final_body({1, 2, 3}, {4, 5, 1}, false), (V{4, 5, 1}));
}

PT_TEST(safety__test_final_body_empty)
{
    CHECK(safety::final_body({}, {}) == V{} && safety::final_body({}, {}, false) == V{});
}

// --- safe_check: kelp traps ---

PT_TEST(safety__test_fully_seen_dead_end_is_no_way_back)
{
    mapping::Map m = dead_end_board();
    const V body = tiles(m, {{2, 5}, {3, 5}, {4, 5}});
    const V path = tiles(m, {{5, 5}, {6, 5}, {7, 5}});
    CHECK_EQ(m.nbr[m.idx(7, 5) * 4 + E], m.idx(8, 5));   // a free tile right after eating
    CHECK_EQ(safety::safe_check(m, body, path, 1, true, Room::R1, NORMAL), DEAD_END);
}

PT_TEST(safety__test_dead_end_ending_in_an_unlinked_portal_is_unknown)
{
    mapping::Map m = dead_end_board();
    m.set_edge(m.idx(8, 7), S, 3, 4);   // the far end: a portal we haven't seen the exit of
    const V body = tiles(m, {{2, 5}, {3, 5}, {4, 5}});
    const V path = tiles(m, {{5, 5}, {6, 5}, {7, 5}});
    CHECK_EQ(safety::safe_check(m, body, path, 1, true, Room::R1, NORMAL), UNCERTAIN_DEAD_END);
}

PT_TEST(safety__test_open_ground_is_room)
{
    mapping::Map m = see_all(blank());
    const V body = tiles(m, {{2, 5}, {3, 5}, {4, 5}});
    const V path = tiles(m, {{5, 5}, {6, 5}});
    CHECK_EQ(safety::safe_check(m, body, path, 1, true, Room::R1, NORMAL), ROOM);
}

PT_TEST(safety__test_tight_loop_is_room_by_following_the_trail)
{
    mapping::Map m = blank();
    const XYs r = ring(2, 2, 4);   // 12-tile 1-wide loop
    carve(m, r);
    const V body = tiles(m, slice(r, 0, 5));   // tail first, moving clockwise
    const V path = tiles(m, {r[5]});
    CHECK_EQ(safety::safe_check(m, body, path, 1, true, Room::R1, NORMAL), ROOM);
}

PT_TEST(safety__test_unknown_body_tile_blocks_trail_proof_beyond_it)
{
    mapping::Map m = blank();
    const XYs r = ring(2, 2, 4);
    carve(m, r);
    const V body = tiles(m, {r[0], r[1], r[2], r[3], std::nullopt});   // final segment 1 unknown
    const V path = tiles(m, {r[5]});
    CHECK_EQ(safety::safe_check(m, body, path, 1, true, Room::R1, NORMAL), DEAD_END);
}

PT_TEST(safety__test_dead_end_with_unseen_exit_is_unknown)
{
    mapping::Map m = blank();
    // dead-end board, but the edge out of the far end is unseen
    XYs open;
    for (int x = 2; x < 9; ++x) open.push_back({x, 5});
    open.push_back({8, 6});
    open.push_back({8, 7});
    carve(m, open, {{8, 7, S}});
    const V body = tiles(m, {{2, 5}, {3, 5}, {4, 5}});
    const V path = tiles(m, {{5, 5}, {6, 5}, {7, 5}});
    CHECK_EQ(safety::safe_check(m, body, path, 1, true, Room::R1, NORMAL), UNCERTAIN_DEAD_END);
}

PT_TEST(safety__test_room_wins_over_unseen_edges)
{
    // 6 x 12 seen room (72 tiles) with one unseen edge out of its corner: room is proved before the unseen
    // edge matters
    mapping::Map m = blank();
    XYs open;
    for (int x = 0; x < 6; ++x)
        for (int y = 0; y < 12; ++y) open.push_back({x, y});
    carve(m, open, {{5, 11, E}});
    const V body = tiles(m, {{0, 5}, {1, 5}, {2, 5}});
    safety::clear_cache();
    CHECK_EQ(safety::safe_check(m, body, {}, 1, false, Room::R1, NORMAL), ROOM);
}

PT_TEST(safety__test_empty_body_or_unknown_head_is_no_way_back)
{
    mapping::Map m = see_all(blank());
    CHECK_EQ(safety::safe_check(m, {}, tiles(m, {{1, 1}}), 1, true, Room::R1, NORMAL), DEAD_END);
    CHECK_EQ(safety::safe_check(m, tiles(m, {{1, 1}, std::nullopt}), {}, 1, true, Room::R1, NORMAL), DEAD_END);
}

// --- safe_check: traps made of other dragons ---

PT_TEST(safety__test_open_ground_closed_off_by_enemies_is_no_way_back)
{
    mapping::Map m = see_all(blank(12, 12, 5));
    dragon_box(m, 5, AROUND);
    const V body = tiles(m, slice(LINE, 0, 2));
    const V path = tiles(m, slice(LINE, 2, 3));
    CHECK_EQ(safety::safe_check(m, body, path, 5, true, Room::R1, NORMAL), DEAD_END);
}

PT_TEST(safety__test_enemies_seen_last_round_do_not_block)
{
    mapping::Map m = see_all(blank(12, 12, 5));
    dragon_box(m, 5, AROUND, 1, 4);
    const V body = tiles(m, slice(LINE, 0, 2));
    const V path = tiles(m, slice(LINE, 2, 3));
    CHECK_EQ(safety::safe_check(m, body, path, 5, true, Room::R1, NORMAL), ROOM);
}

PT_TEST(safety__test_pocket_of_kelp_and_friendly_body_is_no_way_back)
{
    mapping::Map m = see_all(blank(12, 12, 5));
    m.my_team = 0;
    dragon_box(m, 5, slice(AROUND, 0, 4), 0);   // friendly on the left and top
    std::set<int> line_idx;
    for (auto [x, y] : LINE) line_idx.insert(m.idx(x, y));
    for (auto [x, y] : slice(AROUND, 4, AROUND.size()))   // kelp between the line and the rest
        for (int d = 0; d < 4; ++d)
            if (line_idx.count(m.geo(m.idx(x, y) * 4 + d))) m.set_edge(m.idx(x, y), d, 2, -1);
    const V body = tiles(m, slice(LINE, 0, 2));
    const V path = tiles(m, slice(LINE, 2, 3));
    CHECK_EQ(safety::safe_check(m, body, path, 5, true, Room::R1, NORMAL), DEAD_END);
}

PT_TEST(safety__test_dead_end_under_room_tiles_is_no_way_back)
{
    hp::ROOM_TILES = 100;   // #41: the room goal is the level's hp knob now (was NORMAL._replace room_tiles)
    mapping::Map m = blank(20, 20);
    XYs open;
    for (int x = 2; x < 18; ++x) open.push_back({x, 5});   // 16-tile 1-wide dead end both ways
    carve(m, open);
    const V body = tiles(m, {{2, 5}, {3, 5}, {4, 5}});
    const V path = tiles(m, {{5, 5}});
    CHECK_EQ(safety::safe_check(m, body, path, 1, true, Room::R1, NORMAL), DEAD_END);
}

PT_TEST(safety__test_two_wide_pocket_is_room_by_trail)
{
    mapping::Map m = blank(20, 20);
    XYs pocket;
    for (int x = 2; x < 12; ++x)
        for (int y : {5, 6}) pocket.push_back({x, y});
    carve(m, pocket);
    const V body = tiles(m, {{2, 5}, {3, 5}, {4, 5}});
    const V path = tiles(m, {{5, 5}});
    CHECK_EQ(safety::safe_check(m, body, path, 1, true, Room::R1, NORMAL), ROOM);
}

PT_TEST(safety__test_small_loop_is_not_enough_for_a_long_snake)
{
    mapping::Map m = blank(20, 20);
    XYs box;   // 3 x 2: loop of 6
    for (int x = 2; x < 5; ++x)
        for (int y : {5, 6}) box.push_back({x, y});
    carve(m, box);
    const V body = tiles(m, {{2, 6}, {2, 5}, {3, 5}});   // eats -> 4: tail frees in time
    CHECK_EQ(safety::safe_check(m, body, tiles(m, {{4, 5}}), 1, true, Room::R1, NORMAL), ROOM);
    const V long_body = tiles(m, {{3, 6}, {2, 6}, {2, 5}, {3, 5}});   // eats -> 5: no spare step
    CHECK_EQ(safety::safe_check(m, long_body, tiles(m, {{4, 5}}), 1, true, Room::R1, NORMAL), DEAD_END);
}

// --- per-turn cache ---
// Python counts pathfinding.Search constructions with a monkeypatch; C++ has no seam, so these count
// _safety_cache misses: each _raw miss runs exactly one _room_search (one Search), each hit none.

PT_TEST(safety__test_same_state_twice_runs_one_search)
{
    mapping::Map m = see_all(blank());
    safety::clear_cache();
    Misses made;
    const V body = tiles(m, {{2, 5}, {3, 5}, {4, 5}});
    const V path = tiles(m, {{5, 5}, {6, 5}});
    std::tuple<int, int> first, second;
    int code = -1;
    made([&] { first = safety::_safety(m, body, path, 1, true, Room::R1, NORMAL); });
    made([&] { second = safety::_safety(m, body, path, 1, true, Room::R1, NORMAL); });
    CHECK(second == first);
    made([&] { code = safety::safe_check(m, body, path, 1, true, Room::R1, NORMAL); });
    CHECK_EQ(code, std::get<0>(first));
    CHECK_EQ(made.count, 1);
}

PT_TEST(safety__test_same_final_body_by_another_route_shares_the_result)
{
    // the key is the final body, not the arguments that led to it
    mapping::Map m = see_all(blank());
    safety::clear_cache();
    Misses made;
    const V body = tiles(m, {{2, 5}, {3, 5}, {4, 5}});
    const V step = tiles(m, {{5, 5}});
    std::tuple<int, int> a, b;
    made([&] { a = safety::_safety(m, body, step, 1, true, Room::R1, NORMAL); });   // grows to 4
    V longer = tiles(m, {{1, 5}});
    longer.insert(longer.end(), body.begin(), body.end());
    made([&] { b = safety::_safety(m, longer, step, 1, false, Room::R1, NORMAL); });
    CHECK(a == b && made.count == 1);
}

PT_TEST(safety__test_any_change_of_state_runs_a_new_search)
{
    mapping::Map m = see_all(blank());
    safety::clear_cache();
    Misses made;
    const V body = tiles(m, {{2, 5}, {3, 5}, {4, 5}});
    const V path = tiles(m, {{5, 5}});
    made([&] { safety::safe_check(m, body, path, 1, true, Room::R1, NORMAL); });
    made([&] { safety::safe_check(m, body, path, 1, false, Room::R1, NORMAL); });            // other final body
    made([&] { safety::safe_check(m, body, tiles(m, {{4, 4}}), 1, true, Room::R1, NORMAL); });   // other final body
    made([&] { safety::safe_check(m, body, path, 2, true, Room::R1, NORMAL); });             // now
    made([&] { safety::safe_check(m, body, path, 2, true, Room::R1, NORMAL); });             // (cached)
    mapping::Map other = see_all(blank());
    made([&] { safety::safe_check(other, body, path, 2, true, Room::R1, NORMAL); });         // Map
    CHECK_EQ(made.count, 5);
    safety::clear_cache();
    made([&] { safety::safe_check(m, body, path, 1, true, Room::R1, NORMAL); });
    CHECK_EQ(made.count, 6);
}

PT_TEST(safety__test_cached_results_match_uncached_on_random_states)
{
    Rng rng(2);   // Python's random.Random(2) draws differ; same property on 100 random states
    for (int rep = 0; rep < 100; ++rep) {
        const int w = rng.randrange(6, 14);
        const int h = rng.randrange(6, 14);
        mapping::Map m = blank(w, h);
        if (rng.random() < 0.5) see_all(m);
        for (int k = rng.randrange(m.n / 2); k > 0; --k) {
            const int i = rng.randrange(m.n);
            const int d = rng.randrange(4);
            m.set_edge(i, d, 2, -1);
        }
        for (int k = rng.randrange(m.n / 6); k > 0; --k) {
            const int i = rng.randrange(m.n);
            m.occ[i] = occ_of(1, 0, 0, 9);
            m.last_seen[i] = 1;
        }
        V body{rng.randrange(m.n)};
        for (int k = rng.randrange(1, 8); k > 0; --k) body.insert(body.begin(), m.geo(body[0] * 4 + rng.randrange(4)));
        std::vector<std::pair<V, bool>> queries;
        for (int k = 0; k < 12; ++k) {
            V path{m.geo(body.back() * 4 + rng.randrange(4))};
            const bool eat = rng.random() < 0.5;
            queries.push_back({path, eat});
        }
        const auto copy = queries;
        queries.insert(queries.end(), copy.begin(), copy.end());   // every state asked twice
        rng.shuffle(queries);
        safety::clear_cache();
        std::vector<std::tuple<int, int>> cached, fresh;
        for (const auto& [p, e] : queries) cached.push_back(safety::_safety(m, body, p, 1, e, Room::R1, NORMAL));
        for (const auto& [p, e] : queries) {
            safety::clear_cache();
            fresh.push_back(safety::_safety(m, body, p, 1, e, Room::R1, NORMAL));
        }
        CHECK_EQ(cached, fresh);
    }
}

// --- the ROOM_TILES rule ---

PT_TEST(safety__test_big_open_region_is_room_and_stops_at_room_tiles)
{
    auto [m, body] = snake_board();
    const int head = body.back();
    const int step = m.nbr[head * 4 + S];
    safety::clear_cache();
    auto [code, count] = safety::_safety(m, body, {step}, 1, false, Room::R1, NORMAL);
    // room-40: the 210-long body needs max(ROOM_TILES, 210 + ROOM_LENGTH_MARGIN) = 220 tiles
    CHECK(code == ROOM && count == std::max(hp::ROOM_TILES, 210 + hp::ROOM_LENGTH_MARGIN) && count == 220);
    // without the rule the same state needs many more tiles before the trail proves it
    hp::ROOM_TILES = 1000000000;   // #41: was NORMAL._replace room_tiles
    safety::clear_cache();
    auto [code2, count2] = safety::_safety(m, body, {step}, 1, false, Room::R1, NORMAL);
    CHECK(count2 > 200);
}

PT_TEST(safety__test_pocket_under_room_tiles_is_no_way_back)
{
    hp::ROOM_TILES = 100;   // #41: was NORMAL._replace room_tiles
    auto [m, body] = corridor_board(90);
    safety::clear_cache();
    auto [code, count] = safety::_safety(m, body, {}, 1, false, Room::R1, NORMAL);
    CHECK(code == DEAD_END && count == 90);
}

PT_TEST(safety__test_room_exactly_at_room_tiles)
{
    auto [m, body] = corridor_board(90);   // exactly 90 tiles reachable
    hp::ROOM_TILES = 90;   // #41: was NORMAL._replace room_tiles
    safety::clear_cache();
    CHECK_EQ(safety::_safety(m, body, {}, 1, false, Room::R1, NORMAL), std::make_tuple(ROOM, 90));
    hp::ROOM_TILES = 91;
    safety::clear_cache();
    CHECK_EQ(safety::_safety(m, body, {}, 1, false, Room::R1, NORMAL), std::make_tuple(DEAD_END, 90));
}

PT_TEST(safety__test_room_behind_unseen_edges_is_unknown)
{
    auto [m, body] = corridor_board(120, 150, false);
    safety::clear_cache();
    auto [code, count] = safety::_safety(m, body, {}, 1, false, Room::R1, NORMAL);
    CHECK(code == UNCERTAIN_DEAD_END && count < 10);   // only the seen stub counts
}

PT_TEST(safety__test_same_room_fully_seen_is_room)
{
    auto [m, body] = corridor_board(120);
    safety::clear_cache();
    CHECK_EQ(safety::safe_check(m, body, {}, 1, false, Room::R1, NORMAL), ROOM);   // known risk: a long dead end passes
}

// --- room-40 (spec docs/specs/2026-10-05-room-40.md): the check needs max(room_tiles, L + ROOM_LENGTH_MARGIN) ---
// The corridor's dead end is behind the body, so the trail rule never fires and count is the tiles reached.

PT_TEST(safety__room40_short_body_needs_40_tiles)
{
    auto [m, body] = corridor_board(90, 150, true, 4);   // L = 4: need max(40, 14) = 40
    safety::clear_cache();
    CHECK_EQ(safety::_safety(m, body, {}, 1, false, Room::R1, NORMAL), std::make_tuple(ROOM, 40));
    auto [m2, body2] = corridor_board(39, 150, true, 4);  // one tile short of the floor
    safety::clear_cache();
    CHECK_EQ(safety::_safety(m2, body2, {}, 1, false, Room::R1, NORMAL), std::make_tuple(DEAD_END, 39));
}

PT_TEST(safety__room40_long_body_needs_length_plus_10)
{
    auto [m, body] = corridor_board(90, 150, true, 35);   // L = 35: need 45
    safety::clear_cache();
    CHECK_EQ(safety::_safety(m, body, {}, 1, false, Room::R1, NORMAL), std::make_tuple(ROOM, 45));
    auto [m2, body2] = corridor_board(44, 150, true, 35);  // 44 reachable tiles, no trail
    safety::clear_cache();
    CHECK_EQ(safety::_safety(m2, body2, {}, 1, false, Room::R1, NORMAL), std::make_tuple(DEAD_END, 44));
    auto [m3, body3] = corridor_board(45, 150, true, 35);  // exactly 45
    safety::clear_cache();
    CHECK_EQ(safety::_safety(m3, body3, {}, 1, false, Room::R1, NORMAL), std::make_tuple(ROOM, 45));
}

PT_TEST(safety__room40_eating_path_checks_the_grown_body)
{
    auto [m, body] = corridor_board(90, 150, true, 35);
    const V step = tiles(m, {{35, 1}});
    safety::clear_cache();
    CHECK_EQ(safety::_safety(m, body, step, 1, true, Room::R1, NORMAL), std::make_tuple(ROOM, 46));   // grows to 36
    safety::clear_cache();
    CHECK_EQ(safety::_safety(m, body, step, 1, false, Room::R1, NORMAL), std::make_tuple(ROOM, 45));   // stays 35
}

PT_TEST(safety__room40_queen_and_normal_need_the_same)
{
    CHECK_EQ(checks::room_tiles(Room::R2), checks::room_tiles(Room::R1));   // #41: was QUEEN.room_tiles == NORMAL's
    for (int len : {4, 35}) {
        auto [m, body] = corridor_board(90, 150, true, len);
        safety::clear_cache();
        const auto normal = safety::_safety(m, body, {}, 1, false, Room::R1, NORMAL);
        safety::clear_cache();
        const auto queen = safety::_safety(m, body, {}, 1, false, Room::R2, QUEEN);
        CHECK(normal == queen && std::get<0>(queen) == ROOM && std::get<1>(queen) == std::max(40, len + 10));
    }
}

PT_TEST(safety__room40_policy_room_tiles_is_the_floor)
{
    auto [m, body] = corridor_board(90, 150, true, 35);
    hp::ROOM_TILES = 60;   // #41: was NORMAL._replace room_tiles
    safety::clear_cache();
    CHECK_EQ(safety::_safety(m, body, {}, 1, false, Room::R1, NORMAL), std::make_tuple(ROOM, 60));
    hp::ROOM_TILES = 9;
    safety::clear_cache();
    CHECK_EQ(safety::_safety(m, body, {}, 1, false, Room::R1, NORMAL), std::make_tuple(ROOM, 45));
}

PT_TEST(safety__room40_escape_check_uses_the_child_length)
{
    // a 40-tile body, head in the dead end at x=0, tail at x=39 facing the free tiles east. The child is
    // 38 tiles: need max(40, 48) = 48 (the parent's length would need 50).
    for (auto [free, expect] : {std::pair{49, true}, std::pair{48, false}}) {
        auto [m, body] = corridor_board(free, 150, true, 40);
        const V final_tiles(body.rbegin(), body.rend());   // tail first: tail at x=39, head at x=0
        safety::clear_cache();
        CHECK_EQ(safety::escape_check(m, final_tiles, 1, Room::R1, NORMAL), expect);
    }
}

// --- _can_reach: can an enemy head sprint to a tile ---

PT_TEST(safety__test_can_reach_one_step_is_always_affordable)
{
    mapping::Map m = see_all(blank());
    CHECK(reach(m, {5, 4}, {5, 5}, 0));   // even a nonsense length: never 0 free steps
    CHECK(reach(m, {5, 4}, {5, 5}, 1));
    CHECK(reach(m, {5, 4}, {5, 5}, 2));
}

PT_TEST(safety__test_can_reach_pays_for_each_step_after_the_first)
{
    // lengths 2-4 have ceil(L/4) = 1 free step, so every step after the first is paid
    mapping::Map m = see_all(blank());
    // 2 steps: pay once, at length 3 or more
    CHECK(!reach(m, {5, 3}, {5, 5}, 2));
    CHECK(reach(m, {5, 3}, {5, 5}, 3));
    CHECK(reach(m, {6, 4}, {5, 5}, 3));   // diagonal: round a corner
    // 3 steps: pay twice; at 3 the length is 2 before the last step
    CHECK(!reach(m, {5, 2}, {5, 5}, 3));
    CHECK(reach(m, {5, 2}, {5, 5}, 4));
}

PT_TEST(safety__test_can_reach_longer_dragons_get_more_free_steps)
{
    // unswbc 1.2.3: the first ceil(L/4) steps are free
    mapping::Map m = see_all(blank());
    CHECK(reach(m, {5, 0}, {5, 5}, 5));    // 2 free, 3 paid: 5 -> 4 -> 3, pays step 5
    CHECK(!reach(m, {5, 0}, {5, 5}, 4));   // 1 free: length 2 before step 4
    CHECK(reach(m, {5, 1}, {5, 5}, 9));    // 3 free, 1 paid
    CHECK(reach(m, {5, 2}, {5, 5}, 9));    // 3 steps, all free
}

PT_TEST(safety__test_can_reach_a_pearl_on_the_way_pays_for_a_step)
{
    for (auto [px, py] : XYs{{5, 3}, {5, 4}}) {
        mapping::Map m = see_all(blank());
        CHECK(!reach(m, {5, 2}, {5, 5}, 3));
        m.pearl[m.idx(px, py)] = 1;
        CHECK(reach(m, {5, 2}, {5, 5}, 3));
    }
}

PT_TEST(safety__test_can_reach_a_pearl_on_the_target_does_not_pay)
{
    mapping::Map m = see_all(blank());
    m.pearl[m.idx(5, 5)] = 1;
    CHECK(!reach(m, {5, 2}, {5, 5}, 3));
}

PT_TEST(safety__test_can_reach_at_most_sprint_attack_max_steps)
{
    mapping::Map m = see_all(blank(20, 20));
    CHECK(reach(m, {5, 0}, {5, 5}, 10));     // 5 steps
    CHECK(!reach(m, {5, 19}, {5, 5}, 10));   // 6 steps
    hp::SPRINT_ATTACK_MAX_STEPS = 6;
    CHECK(reach(m, {5, 19}, {5, 5}, 10));
    hp::SPRINT_ATTACK_MAX_STEPS = 2;
    CHECK(!reach(m, {5, 2}, {5, 5}, 10));
}

PT_TEST(safety__test_can_reach_blocked_by_our_body)
{
    mapping::Map m = carve(blank(), CORRIDOR);
    CHECK(reach(m, {5, 2}, {5, 5}, 5));
    CHECK(!reach(m, {5, 2}, {5, 5}, 5, {{5, 3}}));
    CHECK(!reach(m, {5, 2}, {5, 5}, 5, {{5, 4}}));
    CHECK(reach(m, {5, 2}, {5, 5}, 5, {{5, 6}, {5, 5}}));   // the target itself isn't tested
}

PT_TEST(safety__test_can_reach_blocked_by_dragons_seen_this_round_only)
{
    mapping::Map m = carve(blank(12, 12, 5), CORRIDOR);
    const int i = m.idx(5, 4);
    m.occ[i] = occ_of(1, 0, 0, 3);
    CHECK(!reach(m, {5, 2}, {5, 5}, 5, {}, 5));
    m.last_seen[i] = 4;
    CHECK(reach(m, {5, 2}, {5, 5}, 5, {}, 5));
}

PT_TEST(safety__test_can_reach_goes_round_a_blocked_tile_if_it_can_pay)
{
    mapping::Map m = see_all(blank());
    const XYs post{{5, 3}};
    CHECK(!reach(m, {5, 2}, {5, 5}, 4, post));   // 5 steps round: pays 4
    CHECK(reach(m, {5, 2}, {5, 5}, 6, post));
}

PT_TEST(safety__test_can_reach_kelp_and_unlinked_portals_are_not_usable)
{
    mapping::Map m = carve(blank(), CORRIDOR);
    m.set_edge(m.idx(5, 3), S, 2, -1);   // kelp between (5, 3) and (5, 4)
    CHECK(!reach(m, {5, 2}, {5, 5}, 5));
    m = carve(blank(), CORRIDOR);
    m.set_edge(m.idx(5, 3), S, 3, 4);    // a portal we haven't seen the exit of
    CHECK_EQ(m.nbr[m.idx(5, 3) * 4 + S], -2);
    CHECK(!reach(m, {5, 2}, {5, 5}, 5));
}

PT_TEST(safety__test_can_reach_unseen_edges_are_usable)
{
    // the enemy sees its own surroundings: an edge we haven't seen may well be open
    mapping::Map m = carve(blank(), CORRIDOR, {{5, 3, S}, {5, 4, N}});
    CHECK_EQ(m.edge[m.idx(5, 3) * 4 + S], 0);
    CHECK(reach(m, {5, 2}, {5, 5}, 5));
    CHECK(reach(blank(), {5, 2}, {5, 5}, 5));   // a board we know nothing of
}

PT_TEST(safety__test_can_reach_through_a_linked_portal)
{
    mapping::Map m = see_all(blank());
    m.set_edge(m.idx(5, 5), E, 3, 1);
    m.set_edge(m.idx(9, 9), E, 3, 1);
    const int far = m.nbr[m.idx(5, 5) * 4 + E];
    auto [fx, fy] = m.xy(far);
    CHECK_EQ(XY(fx, fy), XY(10, 9));
    CHECK(reach(m, {fx, fy}, {5, 5}, 1));
    CHECK(reach(m, {fx, fy + 1}, {5, 5}, 3));
}

PT_TEST(safety__test_can_reach_across_the_board_edge)
{
    mapping::Map m = see_all(blank());
    CHECK(reach(m, {5, 11}, {5, 1}, 3));   // (5, 0) then (5, 1)
    CHECK(!reach(m, {5, 11}, {5, 1}, 2));
}

PT_TEST(safety__test_can_reach_own_tile_is_not_a_sprint)
{
    mapping::Map m = see_all(blank());
    CHECK(!reach(m, {5, 5}, {5, 5}, 10));
}

// --- enemy_check ---
// adjacent enemy heads

// #26: our turn-start length 7 > enemy 2, from any side
PT_TEST(safety__test_adjacent_enemy_head_shorter_than_us_attacks)
{
    for (auto [x, y] : XYs{{5, 4}, {6, 5}, {4, 5}}) {
        mapping::Map m = head_board();
        const int idx = m.idx(5, 5);
        const V body = south(m);
        m.my_length = 7;
        put_part(m, x, y);
        known_length(2);
        CHECK(chk(m, idx, body));
    }
}

// #26: enemy 5 sees only 3-4 of us but our length 7 > 5 (v22: no threat); an enemy of 8 is no threat
PT_TEST(safety__test_adjacent_enemy_head_shorter_than_our_length_attacks_however_little_it_sees)
{
    for (auto [x, y] : XYs{{5, 4}, {6, 5}, {4, 5}}) {
        mapping::Map m = head_board();
        const int idx = m.idx(5, 5);
        const V body = south(m);
        m.my_length = 7;
        put_part(m, x, y);
        known_length(5);
        CHECK(chk(m, idx, body));
        known_length(8);
        CHECK(!chk(m, idx, body));
    }
}

// #26: a tie with our turn-start length 7 is no threat, one shorter is; what the head sees doesn't matter
PT_TEST(safety__test_adjacent_enemy_head_equal_to_our_length_is_no_threat)
{
    mapping::Map m = head_board();
    int idx = m.idx(5, 5);
    const V body = south(m);
    m.my_length = 7;
    put_part(m, 5, 4);   // sees (5, 5), (5, 6), (5, 7)
    known_length(7);
    CHECK(!chk(m, idx, body));
    known_length(6);
    CHECK(chk(m, idx, body));
    m = head_board();
    idx = m.idx(5, 5);
    m.my_length = 7;
    put_part(m, 6, 5);   // sees (5, 5) .. (5, 8)
    known_length(7);
    CHECK(!chk(m, idx, body));
    known_length(6);
    CHECK(chk(m, idx, body));
}

// #26: our turn-start length counts, not what the head sees (spec §4, v22 said no threat from the north)
PT_TEST(safety__test_most_of_our_body_out_of_its_window_still_counts)
{
    // 10 long; a head north of the tile sees only 3 of it, from the side 4: 10 > 3 either way
    mapping::Map m = head_board();
    int idx = m.idx(5, 5);
    const V body = south(m, 10);
    m.my_length = 10;
    put_part(m, 5, 4);
    known_length(3);
    CHECK(chk(m, idx, body));
    m = head_board();
    idx = m.idx(5, 5);
    m.my_length = 10;
    put_part(m, 4, 5);
    known_length(3);
    CHECK(chk(m, idx, body));
    known_length(10);   // a tie: no threat
    CHECK(!chk(m, idx, body));
}

// #26: our turn-start length 3 > enemy 2
PT_TEST(safety__test_short_dragon_is_checked_too)
{
    // no length gate: at length 3 a length-2 head next to the tile still attacks
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    const V body = south(m, 3);
    m.my_length = 3;
    put_part(m, 4, 5);
    known_length(2);
    CHECK(chk(m, idx, body));
}

PT_TEST(safety__test_teammate_head_does_not_count)
{
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    m.my_length = 7;   // #26: south(m) is 7 long, so only the reason below keeps the head out
    put_part(m, 5, 4, 0);
    known_length(1);
    CHECK(!chk(m, idx, south(m)));
}

PT_TEST(safety__test_enemy_body_segment_does_not_count)
{
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    m.my_length = 7;   // #26: south(m) is 7 long, so only the reason below keeps the head out
    put_part(m, 5, 4, 1, 0);
    known_length(1);
    CHECK(!chk(m, idx, south(m)));
}

PT_TEST(safety__test_enemy_head_seen_last_round_does_not_count)
{
    // (a stale enemy_view entry; Map.update only lists this round's)
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    m.my_length = 7;   // #26: south(m) is 7 long, so only the reason below keeps the head out
    put_part(m, 5, 4, 1, 1, 4);
    known_length(1);
    CHECK(!chk(m, idx, south(m)));
}

PT_TEST(safety__test_enemy_head_without_a_length_record_does_not_count)
{
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    m.my_length = 7;   // #26: south(m) is 7 long, so only the reason below keeps the head out
    const V body = south(m);
    put_part(m, 5, 4);
    CHECK(!chk(m, idx, body));
    known_length(1, false, 8);   // another dragon's record
    CHECK(!chk(m, idx, body));
}

PT_TEST(safety__test_enemy_head_on_the_tile_itself_does_not_count)
{
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    m.my_length = 7;   // #26: south(m) is 7 long, so only the reason below keeps the head out
    put_part(m, 5, 5);
    known_length(1);
    CHECK(!chk(m, idx, south(m)));
}

PT_TEST(safety__test_enemy_check_unknown_tile)
{
    mapping::Map m = head_board();
    m.my_length = 7;   // #26: longer than the head, so only the unknown tile keeps it out
    put_part(m, 5, 4);
    known_length(1);
    CHECK(!chk(m, -1, south(m)));
    CHECK(!chk(m, -2, south(m)));
}

// #26: with no body tiles we are just the new head, length 1
PT_TEST(safety__test_enemy_check_empty_body_is_just_the_new_head)
{
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    m.my_length = 1;
    put_part(m, 5, 4);
    known_length(1);
    CHECK(!chk(m, idx, {}));   // 1 is not longer than 1
    known_length(0);
    CHECK(chk(m, idx, {}));
}

// #26: an unknown body tile doesn't shorten us: our turn-start length 7 > 2 (v22 saw 2 of us: no threat)
PT_TEST(safety__test_unknown_body_tiles_do_not_shorten_us)
{
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    V body = south(m);
    body[body.size() - 2] = -1;   // (5, 7) unknown
    m.my_length = 7;
    put_part(m, 5, 4);
    known_length(2);
    CHECK(chk(m, idx, body));
    known_length(7);
    CHECK(!chk(m, idx, body));
}

// #26: our turn-start length 7 > enemy 2
PT_TEST(safety__test_enemy_head_through_a_linked_portal)
{
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    m.my_length = 7;
    m.set_edge(idx, E, 3, 1);
    m.set_edge(m.idx(7, 7), E, 3, 1);
    const int far = m.nbr[idx * 4 + E];
    CHECK_EQ(far, m.idx(8, 7));   // the portal's exit, not (6, 5)
    const V body = south(m);
    put_part(m, 8, 7);
    known_length(2);
    CHECK(chk(m, idx, body));
}

PT_TEST(safety__test_enemy_head_behind_kelp_or_unlinked_portal_does_not_count)
{
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    m.my_length = 7;   // #26: south(m) is 7 long, so only the reason below keeps the head out
    m.set_edge(idx, N, 2, -1);
    m.set_edge(idx, E, 3, 1);
    put_part(m, 5, 4);
    put_part(m, 6, 5, 1, 1, 5, 8);
    known_length(2);
    known_length(2, false, 8);
    CHECK(!chk(m, idx, south(m)));   // and too short to go round
}

// sprints of more than one step

// #26: our turn-start length 6 > enemy 4 and 3
PT_TEST(safety__test_three_step_sprint_counts_when_it_can_pay)
{
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    const V body = tiles(m, ROW6);
    m.my_length = 6;
    put_part(m, 2, 5);   // (3, 5), (4, 5), then (5, 5)
    known_length(4);
    CHECK(chk(m, idx, body));
    known_length(3);   // still shorter than us, can't pay
    CHECK(!chk(m, idx, body));
}

// #26: our turn-start length 6 > enemy 3
PT_TEST(safety__test_pearl_on_the_enemys_way_pays_for_a_step)
{
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    const V body = tiles(m, ROW6);
    m.my_length = 6;
    put_part(m, 2, 5);
    known_length(3);
    CHECK(!chk(m, idx, body));
    m.pearl[m.idx(3, 5)] = 1;
    CHECK(chk(m, idx, body));
}

// #26: our turn-start length 6 > enemy 3
PT_TEST(safety__test_diagonal_head_needs_one_open_route)
{
    for (int block = 0; block < 2; ++block) {
        mapping::Map m = head_board();
        const int idx = m.idx(5, 5);
        const V body = tiles(m, ROW6);
        m.my_length = 6;
        put_part(m, 6, 4);
        known_length(3);
        if (block == 0) m.set_edge(m.idx(5, 5), N, 2, -1);   // kelp into (5, 4)
        else put_part(m, 5, 4, 1, 0, 5, 3);                  // another dragon's body on (5, 4)
        CHECK(chk(m, idx, body));   // still open via (6, 5)
        m.set_edge(m.idx(6, 5), N, 2, -1);   // kelp between (6, 5) and the head
        CHECK(!chk(m, idx, body));
    }
}

// #26: our turn-start length 6 > enemy 3
PT_TEST(safety__test_other_dragon_on_the_middle_tile_blocks_this_round_only)
{
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    const V body = tiles(m, ROW6);
    m.my_length = 6;
    put_part(m, 5, 3);
    known_length(3);
    CHECK(chk(m, idx, body));
    put_part(m, 5, 4, 1, 0, 5, 3);
    CHECK(!chk(m, idx, body));   // round it is 4 steps
    m.last_seen[m.idx(5, 4)] = 4;
    CHECK(chk(m, idx, body));
}

// #26: our turn-start length 8 > enemy 5, so only the blocked route keeps it out
PT_TEST(safety__test_our_body_after_the_move_blocks_the_route)
{
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    // our head at (6, 5), next to the checked tile; (5, 4) stays a body segment
    const V body = tiles(m, {{2, 4}, {3, 4}, {4, 4}, {5, 4}, {6, 4}, {7, 4}, {7, 5}, {6, 5}});
    m.my_length = 8;
    put_part(m, 5, 3);
    known_length(5);
    CHECK(!chk(m, idx, body));
}

// #26: our turn-start length 7 > enemy 3; eating leaves it 7, so only the tail staying blocks the route
PT_TEST(safety__test_our_tail_moving_away_opens_the_route)
{
    // the tail leaves (5, 4) as we step, so the head on (5, 3) sprints through it
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    const V body = tiles(m, {{5, 4}, {6, 4}, {7, 4}, {8, 4}, {8, 5}, {7, 5}, {6, 5}});
    m.my_length = 7;
    put_part(m, 5, 3);
    known_length(3);
    CHECK(chk(m, idx, body));
    m.pearl[idx] = 1;   // we eat: the tail stays on (5, 4)
    CHECK(!chk(m, idx, body));
}

// #26: our turn-start length 6 > enemy 4, so only the blocked route keeps it out
PT_TEST(safety__test_kelp_or_unlinked_portal_on_the_route_blocks_it)
{
    mapping::Map m = head_board();
    int idx = m.idx(5, 5);
    const V body = tiles(m, ROW6);
    m.my_length = 6;
    put_part(m, 2, 5);
    known_length(4);
    CHECK(chk(m, idx, body));   // the open route: 3 steps
    m.set_edge(m.idx(3, 5), E, 2, -1);   // kelp between (3, 5) and (4, 5)
    CHECK(!chk(m, idx, body));   // round it is 5 steps
    m = head_board();
    idx = m.idx(5, 5);
    m.my_length = 6;
    put_part(m, 2, 5);
    m.set_edge(m.idx(3, 5), E, 3, 4);   // a portal we haven't seen the exit of
    CHECK(!chk(m, idx, body));
}

// #26: our turn-start length 6 > enemy 4
PT_TEST(safety__test_unseen_edge_on_the_route_is_usable)
{
    mapping::Map m = head_board(5, 16, 16, {{3, 5, E}, {4, 5, W}});
    const int idx = m.idx(5, 5);
    m.my_length = 6;
    CHECK_EQ(m.edge[m.idx(3, 5) * 4 + E], 0);
    const V body = tiles(m, ROW6);
    put_part(m, 2, 5);
    known_length(4);
    CHECK(chk(m, idx, body));
}

// #26: our turn-start length 7 > enemy 3 and 2
PT_TEST(safety__test_two_step_sprint_through_a_linked_portal)
{
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    m.set_edge(idx, E, 3, 1);
    m.set_edge(m.idx(7, 7), E, 3, 1);
    const V body = south(m);
    m.my_length = 7;
    put_part(m, 8, 8);   // (8, 7), the exit, then (5, 5)
    known_length(3);
    CHECK(chk(m, idx, body));
    known_length(2);
    CHECK(!chk(m, idx, body));
}

// #26: our turn-start length 3 > enemy 2 (a tie at 3 is no threat), then 4 > 3
PT_TEST(safety__test_enemy_across_the_board_edge)
{
    mapping::Map m = head_board();
    const int edge_idx = m.idx(0, 5);
    V body = tiles(m, {{3, 5}, {2, 5}, {1, 5}});
    m.my_length = 3;
    put_part(m, 15, 5);   // next to (0, 5) across the edge
    known_length(2);
    CHECK(chk(m, edge_idx, body));
    known_length(3);
    CHECK(!chk(m, edge_idx, body));
    // 2 steps across the top edge: (5, 14) -> (5, 15) -> (5, 0)
    m = head_board();
    const int top = m.idx(5, 0);
    body = tiles(m, {{9, 0}, {8, 0}, {7, 0}, {6, 0}});
    m.my_length = 4;
    put_part(m, 5, 14);
    known_length(3);
    CHECK(chk(m, top, body));
}

// --- enemy_check: per-turn cache ---

// #26: our turn-start length 7 > enemy 2 for both bodies (the length is the Map's, not the body's)
// Python counts safety._can_reach calls with a monkeypatch; C++ has no seam, so this counts _enemy_cache
// misses: each counted call misses with one head shorter than us (one _can_reach). The round-6 call
// (no head seen then, so no _can_reach in Python) is left uncounted.
PT_TEST(safety__test_enemy_check_caches_per_turn)
{
    mapping::Map m = head_board();
    const int idx = m.idx(5, 5);
    const V body = south(m);
    m.my_length = 7;
    put_part(m, 5, 4);
    known_length(2);
    EnemyMisses made;
    safety::clear_cache();
    bool r = false;
    made([&] { r = safety::enemy_check(m, idx, 5, body, checks::Enemy::E1); });
    CHECK(r);
    made([&] { r = safety::enemy_check(m, idx, 5, body, checks::Enemy::E1); });
    CHECK(r);
    CHECK_EQ(made.count, 1);
    made([&] { r = safety::enemy_check(m, idx, 5, south(m, 6), checks::Enemy::E1); });   // another body
    CHECK(r);
    CHECK_EQ(made.count, 2);
    safety::enemy_check(m, idx, 6, body, checks::Enemy::E1);   // another round (no head seen then)
    safety::clear_cache();
    made([&] { r = safety::enemy_check(m, idx, 5, body, checks::Enemy::E1); });
    CHECK(r);
    CHECK_EQ(made.count, 3);
}

PT_TEST(safety__test_enemy_check_cached_matches_uncached_on_random_states)
{
    Rng rng(3);   // Python's random.Random(3) draws differ; same property on 60 random states
    for (int rep = 0; rep < 60; ++rep) {
        const int w = rng.randrange(6, 14);
        const int h = rng.randrange(6, 14);
        mapping::Map m = head_board(5, w, h);
        for (int k = rng.randrange(m.n / 2); k > 0; --k) {
            const int i = rng.randrange(m.n);
            const int d = rng.randrange(4);
            m.set_edge(i, d, 2, -1);
        }
        for (int k = 0, heads = rng.randrange(1, 4); k < heads; ++k) {
            const int x = rng.randrange(m.w);
            const int y = rng.randrange(m.h);
            put_part(m, x, y, 1, 1, 5, k);
            known_length(rng.randrange(1, 8), false, k);
        }
        V body{rng.randrange(m.n)};
        for (int k = rng.randrange(1, 8); k > 0; --k) body.insert(body.begin(), m.geo(body[0] * 4 + rng.randrange(4)));
        m.my_length = static_cast<int>(body.size());   // #26: 2..8 against enemies of 1..7, so some flag
        V queries;
        for (int rep2 = 0; rep2 < 2; ++rep2)
            for (int d = 0; d < 4; ++d) queries.push_back(m.geo(body.back() * 4 + d));
        rng.shuffle(queries);
        safety::clear_cache();
        std::vector<bool> cached, fresh;
        for (int q : queries) cached.push_back(safety::enemy_check(m, q, 5, body, checks::Enemy::E1));
        for (int q : queries) fresh.push_back(chk(m, q, body));
        CHECK_EQ(cached, fresh);
    }
}

// --- escape_check (spec 2026-09-30 §4): the tail half, split off after the last bite, walks out ---

PT_TEST(safety__test_escape_open_board_passes)
{
    mapping::Map m = _open_board();
    CHECK_EQ(safety::escape_check(m, tiles(m, _line()), 1, Room::R1, NORMAL), true);
}

PT_TEST(safety__test_escape_needs_both_halves_at_least_two)
{
    mapping::Map m = _open_board();
    CHECK_EQ(safety::escape_check(m, tiles(m, {{5, 5}, {5, 4}, {5, 3}}), 1, Room::R1, NORMAL), false);
}

PT_TEST(safety__test_escape_unknown_child_head_fails)
{
    mapping::Map m = _open_board();
    CHECK_EQ(safety::escape_check(m, tiles(m, {std::nullopt, {5, 4}, {5, 3}, {5, 2}}), 1, Room::R1, NORMAL), false);
}

PT_TEST(safety__test_escape_parent_tiles_block)
{
    // U shape: the child's head (5,5) touches the parent's head (6,5); past the parent is open water.
    mapping::Map m = blank(12, 12);
    XYs open{{5, 5}, {5, 6}, {6, 6}, {6, 5}};
    for (int x = 7; x < 12; ++x)
        for (int y = 0; y < 12; ++y) open.push_back({x, y});
    carve(m, open);
    CHECK_EQ(safety::escape_check(m, tiles(m, {{5, 5}, {5, 6}, {6, 6}, {6, 5}}), 1, Room::R1, NORMAL), false);
}

// #9: the child's first turn now runs the normal planner, but escape_check still models the old
// first_turn_dir step order (heading, right, left, back); this pins the current escape_check.
PT_TEST(safety__test_escape_models_first_turn_step_order)
{
    mapping::Map m = _open_board();
    const V F = tiles(m, _line());
    CHECK_EQ(safety::escape_check(m, F, 1, Room::R1, NORMAL), true);
    safety::clear_cache();
    for (int d : {EE, ES, EW}) m.set_edge(m.idx(5, 6), d, 2, -1);   // (5,6), straight ahead of the child, is a 1-tile nook
    CHECK_EQ(safety::escape_check(m, F, 1, Room::R1, NORMAL), false);   // first_turn_dir would step into it
}

// Python monkeypatches safety.enemy_check to always say True; here the board makes the real enemy_check
// flag the child's first step (an enemy head next to (5,6) shorter than our turn-start length, #26), and
// escape_check still passes.
PT_TEST(safety__test_escape_ignores_enemy_heads_that_could_reach_the_step)
{
    // user 2026-09-30: other dragons will have moved by the split; they must not count
    mapping::Map m = _open_board();
    m.my_team = 0;
    m.my_length = 4;   // #26: _line() is 4 long, the enemy 1
    put_part(m, 5, 7, 1, 1, 1);
    known_length(1, false, 9, 1);
    const V child = tiles(m, {{5, 4}, {5, 5}});   // the child half, tail first
    CHECK(chk(m, m.idx(5, 6), child, 1));   // the patch's True, from the real function
    safety::clear_cache();
    CHECK_EQ(safety::escape_check(m, tiles(m, _line()), 1, Room::R1, NORMAL), true);
}

PT_TEST(safety__test_escape_ignores_a_dragon_on_the_first_step)
{
    mapping::Map m = _only_step_south();
    m.occ[m.idx(5, 6)] = occ_of(1, 0, 0, 9);   // seen this round; it will have moved by the split
    CHECK_EQ(safety::escape_check(m, tiles(m, _line()), 1, Room::R1, NORMAL), true);
}

PT_TEST(safety__test_escape_ignores_dragons_round_the_first_step)
{
    // the #146 case: dragons next to the child's first step walled its whole room search in
    mapping::Map m = _only_step_south();
    for (auto [x, y] : XYs{{4, 6}, {6, 6}, {5, 7}}) m.occ[m.idx(x, y)] = occ_of(1, 0, 0, 9);
    CHECK_EQ(safety::escape_check(m, tiles(m, _line()), 1, Room::R1, NORMAL), true);
}

PT_TEST(safety__test_escape_fog_counts_as_room_after_enough_tiles)
{
    auto [m, F] = _fog_strip(hp::ESCAPE_FOG_TILES + 1);   // reaches ESCAPE_FOG_TILES tiles
    CHECK_EQ(safety::escape_check(m, F, 1, Room::R1, NORMAL), true);
}

PT_TEST(safety__test_escape_fog_before_enough_tiles_fails)
{
    auto [m, F] = _fog_strip(hp::ESCAPE_FOG_TILES);   // one tile short
    CHECK_EQ(safety::escape_check(m, F, 1, Room::R1, NORMAL), false);
}

// --- _report_near (public since #37, spec docs/specs/2026-10-04-trade-attack-37.md §2): the 7x7 box only ---

PT_TEST(safety__test_report_near_inside_the_box_only)
{
    mapping::Map m(20, 20);
    CHECK(!safety::_report_near(m, m.idx(10, 10)));   // no reports
    _reported(m, {{10, 10}});
    CHECK(safety::_report_near(m, m.idx(10, 10)));
    CHECK(safety::_report_near(m, m.idx(13, 13)));    // Chebyshev 3: in the box, reach is not asked
    CHECK(!safety::_report_near(m, m.idx(14, 10)));   // Chebyshev 4
    CHECK(!safety::_report_near(m, m.idx(10, 6)));
    _reported(m, {{18, 1}});
    CHECK(safety::_report_near(m, m.idx(1, 18)));     // dx = dy = 3 across the edges
    CHECK(!safety::_report_near(m, m.idx(2, 18)));    // dx = 4 across the edge
    CHECK(!safety::_report_near(m, -1));
}

// --- reported_danger: enemy heads reported by sonar (spec docs/specs/2026-10-02-sonar.md §6) ---

// #34 (spec docs/specs/2026-10-04-queen-death-34.md §2): reported_danger takes our body after the move and the
// round, and a report flags only a tile its enemy could see AND reach in 5 free steps. On a fresh Map every tile
// is open and none was seen this round, so the reach is plain walking distance <= 5.
PT_TEST(safety__test_reported_danger_within_vision_radius_only)
{
    mapping::Map m(20, 20);
    _reported(m, {{10, 10}});
    // was true (Chebyshev 3: it could see her); #34: 6 steps on foot, out of its 5-step reach
    CHECK(!safety::reported_danger(m, m.idx(13, 13), {}, 1));
    CHECK(safety::reported_danger(m, m.idx(13, 12), {}, 1));   // Chebyshev 3, 5 steps
    CHECK(safety::reported_danger(m, m.idx(7, 12), {}, 1));
    CHECK(!safety::reported_danger(m, m.idx(14, 10), {}, 1));  // 4
    CHECK(!safety::reported_danger(m, m.idx(10, 6), {}, 1));
}

PT_TEST(safety__test_reported_danger_wraps_round_the_map)
{
    mapping::Map m(20, 20);
    _reported(m, {{18, 1}});
    // was true (dx = dy = 3 across the edges); #34: 6 steps on foot, out of reach
    CHECK(!safety::reported_danger(m, m.idx(1, 18), {}, 1));
    CHECK(safety::reported_danger(m, m.idx(1, 19), {}, 1));    // dx = 3, dy = 2 across the edges: 5 steps
    CHECK(!safety::reported_danger(m, m.idx(2, 18), {}, 1));   // dx = 4 across the edge
}

PT_TEST(safety__test_reported_danger_no_reports_or_unknown_tile)
{
    mapping::Map m(20, 20);
    CHECK(!safety::reported_danger(m, m.idx(10, 10), {}, 1));
    _reported(m, {{10, 10}});
    CHECK(!safety::reported_danger(m, -1, {}, 1));
}

PT_TEST(safety__test_reported_danger_in_the_box_and_reachable)
{
    mapping::Map m(20, 20);
    _reported(m, {{10, 10}});
    CHECK(safety::reported_danger(m, m.idx(12, 11), {m.idx(12, 13), m.idx(12, 12), m.idx(12, 11)}, 1));
}

PT_TEST(safety__test_reported_danger_in_the_box_behind_kelp_is_no_danger)
{
    // a kelp column east of x = 11, y = 4..16: from (10, 10) round it is far more than 5 steps
    mapping::Map m(20, 20);
    for (int y = 4; y < 17; ++y) m.set_edge(m.idx(11, y), E, 2, -1);
    _reported(m, {{10, 10}});
    CHECK(!safety::reported_danger(m, m.idx(12, 10), {}, 1));
    CHECK(!safety::reported_danger(m, m.idx(13, 12), {}, 1));
    CHECK(safety::reported_danger(m, m.idx(11, 10), {}, 1));   // this side of the kelp
}

PT_TEST(safety__test_reported_danger_blocked_by_our_body_after_the_move)
{
    mapping::Map m(20, 20);
    _reported(m, {{10, 10}});
    const int idx = m.idx(10, 12);
    const std::set<int> round_it = {m.idx(10, 11), m.idx(9, 12), m.idx(11, 12), m.idx(10, 13), idx};
    CHECK(!safety::reported_danger(m, idx, round_it, 1));
    CHECK(safety::reported_danger(m, idx, {idx}, 1));
}

PT_TEST(safety__test_reported_danger_blocked_by_a_dragon_seen_this_round)
{
    // a dragon seen this round blocks the reach (as for visible heads); seen last round, it may have moved
    mapping::Map m = see_all(blank(20, 20, 5));
    _reported(m, {{10, 10}});
    for (const int x : {9, 10, 11}) m.occ.at(static_cast<std::size_t>(m.idx(x, 11))) = occ_of(1, 0, 0, 7);
    m.occ.at(static_cast<std::size_t>(m.idx(9, 10))) = occ_of(1, 0, 0, 7);
    m.occ.at(static_cast<std::size_t>(m.idx(11, 10))) = occ_of(1, 0, 0, 7);
    m.occ.at(static_cast<std::size_t>(m.idx(10, 9))) = occ_of(1, 0, 0, 7);
    CHECK(!safety::reported_danger(m, m.idx(10, 12), {}, 5));
    CHECK(safety::reported_danger(m, m.idx(10, 12), {}, 6));
}

PT_TEST(safety__test_reported_danger_out_of_the_box_but_reachable_is_no_danger)
{
    mapping::Map m(20, 20);
    _reported(m, {{10, 10}});
    CHECK(!safety::reported_danger(m, m.idx(14, 10), {}, 1));   // 4 steps in a straight line, Chebyshev 4
}

PT_TEST(safety__test_reported_danger_on_the_reported_tile_itself)
{
    // _can_reach(h, h) is false; the reported tile itself stays flagged
    mapping::Map m(20, 20);
    _reported(m, {{10, 10}});
    const int idx = m.idx(10, 10);
    for (int d = 0; d < 4; ++d) m.set_edge(idx, d, 2, -1);   // even boxed in by kelp
    CHECK(safety::reported_danger(m, idx, {idx}, 1));
}

PT_TEST(safety__test_reported_danger_ignores_the_report_age)
{
    // a report a round old is tested from its reported tile like a fresh one (intel keeps both)
    mapping::Map m(20, 20);
    _reported(m, {{10, 10}});
    CHECK(safety::reported_danger(m, m.idx(12, 10), {}, 1));
    CHECK(safety::reported_danger(m, m.idx(12, 10), {}, 2));
}

PT_TEST(safety__test_queen_enemy_check_skips_a_report_that_cannot_reach)
{
    mapping::Map m(20, 20);
    for (int y = 4; y < 17; ++y) m.set_edge(m.idx(11, y), E, 2, -1);
    _reported(m, {{10, 10}});
    CHECK_EQ(safety::enemy_check(m, m.idx(12, 10), 1, {m.idx(12, 12), m.idx(12, 11)}, checks::Enemy::E4), false);
    CHECK_EQ(safety::enemy_check_pre(m, m.idx(12, 10), 1, {}, {}, checks::Enemy::E4), false);
    CHECK_EQ(safety::enemy_check(m, m.idx(11, 10), 1, {m.idx(11, 12), m.idx(11, 11)}, checks::Enemy::E4), true);
    CHECK_EQ(safety::enemy_check_pre(m, m.idx(11, 10), 1, {}, {}, checks::Enemy::E4), true);
}

PT_TEST(safety__test_queen_enemy_check_tests_a_report_past_her_body_after_the_step)
{
    // idx (10, 12) has kelp W and E; the reported enemy (10, 10) reaches it in 2 steps through (10, 11), else
    // in 6 round the west side. Stepping S onto it, her neck (10, 11) walls it off; stepping N, it doesn't.
    mapping::Map m(20, 20);
    const int idx = m.idx(10, 12);
    m.set_edge(idx, W, 2, -1);
    m.set_edge(idx, E, 2, -1);
    _reported(m, {{10, 10}});
    const checks::Enemy queen = checks::Enemy::E4;
    CHECK_EQ(safety::enemy_check(m, idx, 1, {m.idx(12, 11), m.idx(11, 11), m.idx(10, 11)}, queen), false);
    CHECK_EQ(safety::enemy_check_pre(m, idx, 1, {m.idx(12, 11), m.idx(11, 11), m.idx(10, 11)}, {}, queen), false);
    CHECK_EQ(safety::enemy_check(m, idx, 1, {m.idx(10, 15), m.idx(10, 14), m.idx(10, 13)}, queen), true);
    CHECK_EQ(safety::enemy_check_pre(m, idx, 1, {m.idx(10, 15), m.idx(10, 14), m.idx(10, 13)}, {}, queen), true);
}

PT_TEST(safety__test_queen_enemy_check_flags_reported_danger_with_no_enemy_in_view)
{
    mapping::Map m(20, 20);
    _reported(m, {{10, 10}});
    CHECK(m.enemy_view.empty());
    CHECK_EQ(safety::enemy_check(m, m.idx(12, 12), 1, {m.idx(12, 14), m.idx(12, 13)}, checks::Enemy::E4), true);
    CHECK_EQ(safety::enemy_check(m, m.idx(14, 12), 1, {m.idx(14, 14), m.idx(14, 13)}, checks::Enemy::E4), false);
    CHECK_EQ(safety::enemy_check_pre(m, m.idx(12, 12), 1, {}, {}, checks::Enemy::E4), true);
    CHECK_EQ(safety::enemy_check_pre(m, m.idx(12, 12), 1, {}, {}, checks::Enemy::E4, false), false);
}

PT_TEST(safety__test_normal_enemy_check_ignores_reports)
{
    mapping::Map m(20, 20);
    _reported(m, {{10, 10}});
    CHECK_EQ(safety::enemy_check(m, m.idx(12, 12), 1, {m.idx(12, 14), m.idx(12, 13)}, checks::Enemy::E1), false);
    CHECK_EQ(safety::enemy_check_pre(m, m.idx(12, 12), 1, {}, {}, checks::Enemy::E1), false);
}

PT_TEST(safety__test_reported_danger_leaves_the_enemy_cache_alone)
{
    safety::clear_cache();
    mapping::Map m(20, 20);
    m.enemy_view = {m.idx(0, 0)};   // something in view, so the cache is used
    _reported(m, {{10, 10}});
    CHECK_EQ(safety::enemy_check(m, m.idx(12, 12), 1, {}, checks::Enemy::E4), true);
    CHECK_EQ(safety::_enemy_cache.size(), 0u);
}

// --- spec 2026-10-08-queen-safety-bundle P1: an unsure enemy length gets +2 (was +4) from E2 up ---

PT_TEST(safety__queen_safety_p1_reach_length_unsure_adds_two)
{
    mapping::Map m(20, 20);
    const int h = m.idx(3, 3);
    m.occ[static_cast<std::size_t>(h)] = occ_of(1, 1, 0, 12);
    CHECK_EQ(hp::QUEEN_UNSURE_EXTRA, 2);
    CHECK_EQ(safety::reach_length(m, h, checks::Enemy::E4).value(), 4 * hp::SPRINT_ATTACK_MAX_STEPS);   // no record
    enemy_length::enemies.table.set(12, {1, false, 3});                                                // unsure 3
    CHECK_EQ(safety::reach_length(m, h, checks::Enemy::E4).value(), 5);
    CHECK_EQ(safety::reach_length(m, h, checks::Enemy::E2).value(), 5);
    CHECK_EQ(safety::reach_length(m, h, checks::Enemy::E1).value(), 3);   // E1 never adds it
    enemy_length::enemies.table.set(12, {1, true, 3});                                                 // sure 3
    CHECK_EQ(safety::reach_length(m, h, checks::Enemy::E4).value(), 3);
}

// --- spec 2026-10-08-queen-safety-bundle P2: sprint_body (the engine-true body after a sprint) and enemy_check's
// post_body ---

namespace {
// A seen open 20x20 board in round 1 with our team 0: an enemy (team 1) of dragon id `id` on xys (head first), seen
// this round, in enemy_view, with a sure table length of its size.
mapping::Map p2_board(const std::vector<std::pair<int, int>>& enemy_xys, int id)
{
    mapping::Map m = see_all(blank(20, 20, 1));
    m.my_team = 0;
    for (std::size_t i = 0; i < enemy_xys.size(); ++i) {
        const int t = m.idx(enemy_xys[i].first, enemy_xys[i].second);
        m.occ[static_cast<std::size_t>(t)] = occ_of(1, i == 0 ? 1 : 0, 0, id);
        m.enemy_view.push_back(t);
    }
    enemy_length::enemies.table.set(id, {1, true, static_cast<int>(enemy_xys.size())});
    return m;
}
}  // namespace

PT_TEST(safety__queen_safety_p2_sprint_body_free_steps_and_pearls)
{
    mapping::Map m = see_all(blank(20, 20, 1));
    const V body = tiles(m, {{5, 9}, {5, 8}, {5, 7}, {5, 6}, {5, 5}});   // length 5: 2 free steps, head (5, 5)
    CHECK_EQ(safety::sprint_body(m, body, {}), body);
    CHECK_EQ(safety::sprint_body(m, body, tiles(m, {{5, 4}, {5, 3}})),
             (tiles(m, {{5, 7}, {5, 6}, {5, 5}, {5, 4}, {5, 3}})));
    put_pearl(m, 5, 4);                                                    // a pearl on a free step keeps the tail
    CHECK_EQ(safety::sprint_body(m, body, tiles(m, {{5, 4}, {5, 3}})),
             (tiles(m, {{5, 8}, {5, 7}, {5, 6}, {5, 5}, {5, 4}, {5, 3}})));
}

PT_TEST(safety__queen_safety_p2_sprint_body_paid_steps)
{
    mapping::Map m = see_all(blank(20, 20, 1));
    const V body = tiles(m, {{5, 7}, {5, 6}, {5, 5}});                     // length 3: 1 free step
    // step 2 is paid: the tail advances and one more segment goes (3 -> 2)
    CHECK_EQ(safety::sprint_body(m, body, tiles(m, {{5, 4}, {6, 4}})), (tiles(m, {{5, 4}, {6, 4}})));
    // a pearl on the paid step cancels the tail advance, the paid segment still goes: length kept
    put_pearl(m, 6, 4);
    CHECK_EQ(safety::sprint_body(m, body, tiles(m, {{5, 4}, {6, 4}})), (tiles(m, {{5, 5}, {5, 4}, {6, 4}})));
    // a path she can't pay for: never below the head
    CHECK_EQ(safety::sprint_body(m, body, tiles(m, {{5, 4}, {4, 4}, {3, 4}, {2, 4}})), (tiles(m, {{2, 4}})));
}

PT_TEST(safety__queen_safety_p2_sprint_body_single_step_is_final_body)
{
    mapping::Map m = see_all(blank(20, 20, 1));
    put_pearl(m, 6, 5);
    const V body = tiles(m, {{5, 7}, {5, 6}, {5, 5}});
    for (const auto& [x, y] : XYs{{5, 4}, {6, 5}, {4, 5}}) {
        const int t = m.idx(x, y);
        const bool eat = m.pearl[static_cast<std::size_t>(t)] != 0;
        CHECK_EQ(safety::sprint_body(m, body, {t}), safety::final_body(body, {t}, eat));
    }
    // unknown (-1) tail tiles stay -1 and drop like any segment; a pearl tile entered twice is eaten once
    const V unknown_tail = {-1, -1, m.idx(5, 6), m.idx(5, 5)};             // length 4: 1 free step
    CHECK_EQ(safety::sprint_body(m, unknown_tail, tiles(m, {{6, 5}})),
             (V{-1, -1, m.idx(5, 6), m.idx(5, 5), m.idx(6, 5)}));
    CHECK_EQ(safety::sprint_body(m, unknown_tail, tiles(m, {{5, 4}, {6, 4}})), (tiles(m, {{5, 5}, {5, 4}, {6, 4}})));
    // length 8 (2 free steps): eat (6, 5), step off, step back on it (paid): no second growth, 9 -> 8 segments
    const V long8 = tiles(m, {{5, 12}, {5, 11}, {5, 10}, {5, 9}, {5, 8}, {5, 7}, {5, 6}, {5, 5}});
    CHECK_EQ(safety::sprint_body(m, long8, tiles(m, {{6, 5}, {6, 4}, {6, 5}})).size(), 8u);
}

PT_TEST(safety__queen_safety_p2_enemy_check_two_step_path_through_her_neck)
{
    // 1448647-shaped: queen length 3, head (10, 10), tail (11, 11); a sure length-3 enemy head at (9, 9) (body west).
    // NE ends on (11, 9) with her neck on (10, 9): the enemy needs 4 steps round it and has 2. With the one-step body
    // (start body + (11, 9)) the neck tile is open and the enemy gets there in 2: flagged before P2.
    mapping::Map m = p2_board({{9, 9}, {8, 9}, {7, 9}}, 7);
    const V start = tiles(m, {{11, 11}, {10, 11}, {10, 10}});
    stamp_self(m, start);
    const V path = tiles(m, {{10, 9}, {11, 9}});
    const V post = safety::sprint_body(m, start, path);
    CHECK_EQ(post, (tiles(m, {{10, 9}, {11, 9}})));
    const int end = m.idx(11, 9);
    CHECK(safety::enemy_check(m, end, 1, start, checks::Enemy::E4));
    CHECK(!safety::enemy_check(m, end, 1, start, checks::Enemy::E4, {}, &post));
    // cached apart: the default form still answers true
    CHECK(safety::enemy_check(m, end, 1, start, checks::Enemy::E4));
    const std::vector<safety::Reach> reaches = safety::enemy_reaches(m, 1, {}, checks::Enemy::E4);
    safety::clear_cache();
    CHECK(!safety::enemy_check_pre(m, end, 1, start, reaches, checks::Enemy::E4, true, &post));
    CHECK(safety::enemy_check_pre(m, end, 1, start, reaches, checks::Enemy::E4));
}

PT_TEST(safety__queen_safety_p2_one_free_step_post_body_answers_as_before)
{
    // every single step from her head, with two heads around and a pearl: post_body = final_body gives today's answer
    mapping::Map m = p2_board({{9, 9}, {8, 9}, {7, 9}}, 7);
    const int h2 = m.idx(12, 11);
    m.occ[static_cast<std::size_t>(h2)] = occ_of(1, 1, 0, 8);
    m.enemy_view.push_back(h2);
    put_pearl(m, 11, 10);
    const V start = tiles(m, {{10, 12}, {10, 11}, {10, 10}});
    stamp_self(m, start);
    for (int d = 0; d < 4; ++d) {
        const int t = m.nbr[static_cast<std::size_t>(m.idx(10, 10) * 4 + d)];
        const V post = safety::final_body(start, {t}, m.pearl[static_cast<std::size_t>(t)] != 0);
        for (checks::Enemy lv : {checks::Enemy::E1, checks::Enemy::E2, checks::Enemy::E4})
            CHECK_EQ(safety::enemy_check(m, t, 1, start, lv, {}, &post), safety::enemy_check(m, t, 1, start, lv));
    }
}
