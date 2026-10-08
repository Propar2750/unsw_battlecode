// Port of v22 tests/test_queen_policy.py (11 tests; 11 ported, 0 not ported: see NOT_PORTED).
#include "check.hh"
#include "enemy_length.hpp"
#include "explorer.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "movement.hpp"
#include "policy.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"
#include <utility>
#include <vector>

using namespace pt;

namespace {
constexpr int NOW = 5;
using Tiles = std::vector<std::pair<int, int>>;
const policy::Policy& NORMAL = policy::NORMAL;
const policy::Policy& QUEEN = policy::QUEEN;

void fresh()
{
    safety::clear_cache();
    enemy_length::enemies.table.clear();
}

struct EnemyBoard {
    mapping::Map m;
    std::vector<int> body;
    int idx;
};
// Open 16x16 board seen this round; our body south of (5, 5), which is the step checked.
EnemyBoard enemy_board()
{
    fresh();
    mapping::Map m = see_all(blank(16, 16, NOW));
    m.my_team = 0;
    std::vector<int> body = tiles(m, Tiles{{5, 8}, {5, 7}, {5, 6}});
    m.my_length = 3;   // #26: enemy_check compares our turn-start length
    const int idx = m.idx(5, 5);
    return EnemyBoard{std::move(m), std::move(body), idx};
}

void enemy_head(mapping::Map& m, int x, int y, int did = 9)
{
    const int i = m.idx(x, y);
    m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(1, 1, 0, did));
    m.last_seen[static_cast<std::size_t>(i)] = NOW;
    m.enemy_view.push_back(i);
}

// test_safety._fog_strip: dead end x=3, y 4..7 (the final body), then a 1-wide strip east along y=7 from x=4
// to x=3+n whose far end leads somewhere unseen.
std::pair<mapping::Map, std::vector<int>> fog_strip(int n)
{
    mapping::Map m = blank(16, 12);
    Tiles open_xy{{3, 4}, {3, 5}, {3, 6}, {3, 7}};
    for (int x = 4; x < 4 + n; ++x) open_xy.push_back({x, 7});
    carve(m, open_xy, {{3 + n, 7, E}});
    std::vector<int> f = tiles(m, Tiles{{3, 7}, {3, 6}, {3, 5}, {3, 4}});
    return {std::move(m), std::move(f)};
}
}  // namespace

// room-40 (spec docs/specs/2026-10-05-room-40.md): the queen needs 40 tiles like a normal dragon (was 75)
PT_TEST(queen_policy__test_queen_needs_20_tiles_of_room)
{
    fresh();
    const std::pair<int, int> cases[] = {{59, safety::ROOM}, {20, safety::ROOM}, {19, safety::DEAD_END}};
    for (auto [free, code] : cases) {
        mapping::Map m = blank(80, 3, NOW);
        Tiles open_xy;
        for (int x = 0; x < 3 + free; ++x) open_xy.push_back({x, 1});   // 1-wide dead end east of the head
        carve(m, open_xy);
        const auto body = tiles(m, Tiles{{0, 1}, {1, 1}, {2, 1}});
        safety::clear_cache();
        CHECK_EQ(safety::safe_check(m, body, {}, NOW, true, checks::Room::R1, NORMAL), code);
        CHECK_EQ(safety::safe_check(m, body, {}, NOW, true, checks::Room::R2, QUEEN), code);
    }
}

PT_TEST(queen_policy__test_queen_reads_unknown_no_path_as_no_way_back)
{
    fresh();
    mapping::Map m = blank(12, 12, NOW);
    Tiles open_xy;
    for (int x = 2; x < 9; ++x) open_xy.push_back({x, 5});
    open_xy.push_back({8, 6});
    open_xy.push_back({8, 7});
    carve(m, open_xy, {{8, 7, S}});
    const auto body = tiles(m, Tiles{{2, 5}, {3, 5}, {4, 5}});
    const auto path = tiles(m, Tiles{{5, 5}, {6, 5}, {7, 5}});
    CHECK_EQ(safety::safe_check(m, body, path, NOW, true, checks::Room::R1, NORMAL), safety::UNCERTAIN_DEAD_END);
    // #41: safety returns the raw fog now; the queen's level R2 reads it as DEAD_END (too few tiles before the fog)
    const auto [raw, cnt] = safety::_safety(m, body, path, NOW, true, checks::Room::R2, QUEEN);
    CHECK_EQ(checks::level_code(checks::Room::R2, raw, cnt), safety::DEAD_END);
}

PT_TEST(queen_policy__test_queen_escape_check_never_counts_fog)
{
    fresh();
    auto [m, F] = fog_strip(hp::ESCAPE_FOG_TILES + 1);
    CHECK(safety::escape_check(m, F, 1, checks::Room::R1, NORMAL) == true);
    CHECK(safety::escape_check(m, F, 1, checks::Room::R2, QUEEN) == false);
}

// spec 2026-10-06-sprint-checks-41 §9: R0 never reaches escape_check live; passed, it counts as R1 (a fog end with
// ESCAPE_FOG_TILES+ tiles is a way out), and R3 is as R2 (ROOM only)
PT_TEST(queen_policy__41_escape_check_counts_r0_as_r1_and_r3_as_r2)
{
    fresh();
    auto [m, F] = fog_strip(hp::ESCAPE_FOG_TILES + 1);
    CHECK(safety::escape_check(m, F, 1, checks::Room::R0, NORMAL) == true);
    CHECK(safety::escape_check(m, F, 1, checks::Room::R3, QUEEN) == false);
}

PT_TEST(queen_policy__test_queen_fears_a_head_longer_than_us)
{
    auto [m, body, idx] = enemy_board();
    enemy_head(m, 6, 5);                                           // next to the step
    enemy_length::enemies.table.set(9, {NOW, true, 10});           // longer than us
    CHECK(!safety::enemy_check(m, idx, NOW, body, checks::Enemy::E1));   // #26: our turn-start length 3 <= 10
    CHECK(safety::enemy_check(m, idx, NOW, body, checks::Enemy::E4));
}

PT_TEST(queen_policy__test_queen_adds_4_to_an_unsure_length)
{
    auto [m, body, idx] = enemy_board();
    enemy_head(m, 7, 5);                                           // 2 steps from the step
    enemy_length::enemies.table.set(9, {NOW, false, 2});           // "at least 2": 1 free step, can't pay a 2nd
    CHECK(!safety::enemy_check(m, idx, NOW, body, checks::Enemy::E1));
    CHECK(safety::enemy_check(m, idx, NOW, body, checks::Enemy::E4));   // 2 + 4 = 6: 2 free steps
}

PT_TEST(queen_policy__test_queen_assumes_full_reach_for_an_unmeasured_enemy)
{
    auto [m, body, idx] = enemy_board();
    enemy_head(m, 8, 5);                                           // 3 steps away, no length record
    CHECK(!safety::enemy_check(m, idx, NOW, body, checks::Enemy::E1));
    CHECK(safety::enemy_check(m, idx, NOW, body, checks::Enemy::E4));
}

PT_TEST(queen_policy__test_queen_treats_an_unknown_portal_as_unsafe)
{
    fresh();
    mapping::Map m = see_all(blank(12, 12, NOW));
    const int head = m.idx(5, 5);
    m.set_edge(head, N, 3, 4);                                     // exit not seen
    CHECK_EQ(movement::why_not(m, head, N, NOW, NORMAL), std::string(""));
    CHECK_EQ(movement::why_not(m, head, N, NOW, QUEEN), std::string("portal"));
    const auto body = tiles(m, Tiles{{5, 7}, {5, 6}, {5, 5}});
    CHECK_EQ(movement::plan_turn(m, body, head, {N}, NOW, {}, checks::no_room(NORMAL), NORMAL).steps,
             (std::vector<int>{N}));
    CHECK_EQ(movement::plan_turn(m, body, head, {N}, NOW, {}, checks::no_room(QUEEN), QUEEN).steps,
             (std::vector<int>{}));
}

PT_TEST(queen_policy__test_queen_never_trades_as_a_last_resort)
{
    fresh();
    mapping::Map m = see_all(blank(12, 12, NOW));
    m.my_team = 0;
    enemy_head(m, 5, 4);                                           // next to our head (5, 5)
    CHECK_EQ(movement::last_resort(m, m.idx(5, 5), NOW, NORMAL), N);
    CHECK_EQ(movement::last_resort(m, m.idx(5, 5), NOW, QUEEN), -1);
}

PT_TEST(queen_policy__test_queen_explorer_skips_unlinked_portals)
{
    fresh();
    mapping::Map m = see_all(blank(21, 21, 0));                    // every tile seen: only the portal is left
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    const int head = m.idx(10, 10);
    m.set_edge(head, N, 3, 4);
    const auto body = tiles(m, Tiles{{10, 12}, {10, 11}, {10, 10}});
    for (int i = 0; i < static_cast<int>(body.size()); ++i) m.self_seq[static_cast<std::size_t>(body[static_cast<std::size_t>(i)])] = i;
    m.head_seq = 2;
    m.my_length = 3;
    CHECK(explorer::explore_dir(m, body, head, 1, N, NORMAL) == std::optional<std::vector<int>>(std::vector<int>{N}));
    CHECK(explorer::explore_dir(m, body, head, 1, N, QUEEN) == std::nullopt);
}

PT_TEST(queen_policy__test_queen_counts_wide_fog_as_room)
{
    hp::ROOM_TILES = 40;         // spec 2026-10-08-room20-queen-sprint2: this board is built for the old 40-tile
    hp::QUEEN_ROOM_TILES = 40;   // goal (both 20 now); pinned so the test still checks the same mechanism
    // 1-wide corridors east of the head that end in fog (an unseen edge): no trail, no 50 tiles
    auto corridor = [](int n) {
        fresh();
        mapping::Map m = blank(80, 3, NOW);
        Tiles open_xy;
        for (int x = 0; x < n; ++x) open_xy.push_back({x, 1});
        carve(m, open_xy, {{n - 1, 1, E}});
        std::vector<int> body = tiles(m, Tiles{{0, 1}, {1, 1}, {2, 1}});
        return std::make_pair(std::move(m), std::move(body));
    };
    {
        auto [m, body] = corridor(31);                             // 28 tiles reached, then fog
        CHECK_EQ(safety::safe_check(m, body, {}, NOW, true, checks::Room::R1, NORMAL), safety::UNCERTAIN_DEAD_END);
        // #41: the raw fog, read through R2 (the queen's level), as the old rewrite did
        const auto [raw, cnt] = safety::_safety(m, body, {}, NOW, true, checks::Room::R2, QUEEN);
        CHECK_EQ(checks::level_code(checks::Room::R2, raw, cnt), safety::ROOM);   // >= QUEEN_FOG_TILES (25): wide fog
    }
    {
        auto [m, body] = corridor(20);                             // 17 tiles, then fog
        CHECK_EQ(safety::safe_check(m, body, {}, NOW, true, checks::Room::R1, NORMAL), safety::UNCERTAIN_DEAD_END);
        const auto [raw, cnt] = safety::_safety(m, body, {}, NOW, true, checks::Room::R2, QUEEN);   // #41: as above
        CHECK_EQ(checks::level_code(checks::Room::R2, raw, cnt), safety::DEAD_END);   // too little known before the fog
    }
}

PT_TEST(queen_policy__test_enemy_check_can_ignore_a_head)
{
    auto [m, body, idx] = enemy_board();
    enemy_head(m, 6, 5);                                           // next to the step
    enemy_length::enemies.table.set(9, {NOW, true, 2});
    const int h = m.idx(6, 5);
    CHECK(safety::enemy_check(m, idx, NOW, body, checks::Enemy::E4));
    safety::clear_cache();
    CHECK(!safety::enemy_check(m, idx, NOW, body, checks::Enemy::E4, {h}));
}
