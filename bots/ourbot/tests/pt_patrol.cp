// Port of v22 tests/test_patrol.py (6 tests; 6 ported, 0 not ported).
#include "check.hh"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "patrol.hpp"
#include <utility>
#include <vector>

using namespace pt;

namespace {

const int NOW = 50;

struct Board {
    mapping::Map m;
    std::vector<int> body;
};

Board board()
{
    mapping::Map m = see_all(mapping::Map(20, 20));
    m.last_seen.assign(static_cast<std::size_t>(m.n), NOW);
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    std::vector<int> body = tiles(m, {{10, 12}, {10, 11}, {10, 10}});   // head (10, 10) facing north
    stamp_self(m, body);
    return {std::move(m), std::move(body)};
}

int spawn(mapping::Map& m, int x, int y, int rnd)
{
    const int i = m.idx(x, y);
    m.next_spawn[static_cast<std::size_t>(i)] = rnd;
    m.pearl_tiles.insert(i);
    return i;
}

}  // namespace

PT_TEST(patrol__test_earliest_eat_round_wins_over_a_nearer_later_spawn)
{
    auto [m, body] = board();
    spawn(m, 10, 8, NOW + 30);                     // 2 steps, spawns in 30 rounds
    const int far = spawn(m, 10, 2, NOW + 3);      // 8 steps (8 turns at length 3), spawns in 3
    const auto r = patrol::target(m, body, m.idx(10, 10), NOW, 3);
    CHECK(r.has_value());
    if (!r) return;
    const auto& [t, path] = *r;
    CHECK_EQ(t, far);
    CHECK(path.has_value() && path->size() == 8u);
}

PT_TEST(patrol__test_pearl_on_the_board_beats_a_spawn_due_later)
{
    auto [m, body] = board();
    spawn(m, 10, 8, NOW + 10);
    const int i = m.idx(14, 10);                   // 4 steps, a pearl there now
    m.pearl[static_cast<std::size_t>(i)] = 1;
    m.pearl_tiles.insert(i);
    const auto r = patrol::target(m, body, m.idx(10, 10), NOW, 3);
    CHECK(r.has_value() && std::get<0>(*r) == i);
}

PT_TEST(patrol__test_no_pearl_tile_is_none)
{
    // the oldest-seen target is gone (spec 2026-10-02-queen-cpu.md §2a): she idles instead
    auto [m, body] = board();
    m.last_seen[static_cast<std::size_t>(m.idx(13, 10))] = NOW - 40;
    CHECK(patrol::target(m, body, m.idx(10, 10), NOW, 3) == std::nullopt);
}

PT_TEST(patrol__test_pearl_tile_beyond_the_radius_is_ignored)
{
    hp::PATROL_RADIUS = 5;
    auto [m, body] = board();
    spawn(m, 10, 3, NOW + 1);                      // 7 steps
    CHECK(patrol::target(m, body, m.idx(10, 10), NOW, 3) == std::nullopt);
    const int near = spawn(m, 13, 10, NOW + 9);    // 3 steps
    const auto r = patrol::target(m, body, m.idx(10, 10), NOW, 3);
    CHECK(r.has_value() && std::get<0>(*r) == near);
}

PT_TEST(patrol__test_tile_that_never_spawns_is_skipped)
{
    auto [m, body] = board();
    spawn(m, 10, 8, -1);
    CHECK(patrol::target(m, body, m.idx(10, 10), NOW, 3) == std::nullopt);
}

PT_TEST(patrol__test_unknown_head_is_none)
{
    auto [m, body] = board();
    CHECK(patrol::target(m, body, -1, NOW, 3) == std::nullopt);
}
