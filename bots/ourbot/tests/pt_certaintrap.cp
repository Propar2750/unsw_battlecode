// certaintrap (spec docs/specs/2026-10-09-enoptl.md §2):
// - tiles (§2.1, the R0.5 mask moved from safety::certain_death; spec 2026-10-06-defense-r05 §2): every case of that
//   spec's §6 (corridor, 3- and 4-walled tiles, loop pocket, fog side, known and unknown portal sides, enemy walls,
//   own / ally / stale-enemy tiles open, a tree spread across the map, two slots into one neighbour). Moved from
//   tests/test_safety_r05.cp unchanged but for the names.
#include "certaintrap.hpp"
#include "check.hh"
#include "mapping.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include <initializer_list>
#include <set>
#include <tuple>
#include <vector>

using namespace pt;

namespace {
constexpr int NOW = 1;
}  // namespace

// --- tiles (R0.5) -----------------------------------------------------------------

namespace {
// see_all(blank) seen at NOW, we are team 0
mapping::Map open_board(int w = 12, int h = 12)
{
    mapping::Map m = see_all(blank(w, h, NOW));
    m.my_team = 0;
    return m;
}
void kelp(mapping::Map& m, int x, int y, std::initializer_list<int> ds)
{
    for (int d : ds) m.set_edge(m.idx(x, y), d, 2, -1);
}
std::set<XY> dead_xy(const mapping::Map& m)
{
    const std::vector<char> dead = certaintrap::tiles(m, NOW);
    CHECK_EQ(dead.size(), static_cast<std::size_t>(m.n));
    std::set<XY> out;
    for (int t = 0; t < m.n; ++t)
        if (dead[static_cast<std::size_t>(t)]) {
            const auto [x, y] = m.xy(t);
            out.insert({x, y});
        }
    return out;
}
int occ(int team, int id) { return static_cast<int>(mapping::pack_occ(team, 0, 0, id)); }
// A 1-wide north-south corridor (5, 1)..(5, 4) into a 3x3 room (4..6, 5..7), carved out of kelp on an unseen 12x12
// board; unseen: edges left unwritten.
mapping::Map corridor_board(const std::vector<std::tuple<int, int, int>>& unseen = {})
{
    mapping::Map m = blank(12, 12, NOW);
    m.my_team = 0;
    std::vector<XY> open;
    for (int y = 1; y < 5; ++y) open.push_back({5, y});
    for (int x = 4; x < 7; ++x)
        for (int y = 5; y < 8; ++y) open.push_back({x, y});
    carve(m, open, unseen);
    return m;
}
const std::set<XY> CORRIDOR_TILES{{5, 1}, {5, 2}, {5, 3}, {5, 4}};
}  // namespace

PT_TEST(certaintrap__tiles_open_board_has_none)
{
    CHECK(dead_xy(open_board()).empty());
    CHECK(dead_xy(blank(12, 12, NOW)).empty());   // nothing seen: all fog
}

PT_TEST(certaintrap__tiles_three_and_four_walled_tiles)
{
    mapping::Map m = open_board();
    kelp(m, 2, 8, {N, E, W});
    kelp(m, 5, 8, {N, E, S, W});
    kelp(m, 8, 8, {N, E});   // two walls: two open sides, alive
    CHECK_EQ(dead_xy(m), (std::set<XY>{{2, 8}, {5, 8}}));
}

PT_TEST(certaintrap__tiles_corridor_dies_back_to_its_mouth)
{
    CHECK_EQ(dead_xy(corridor_board()), CORRIDOR_TILES);   // the room (a loop) and the fog outside live
    // the same corridor on a seen open board: kelp both sides and its north end
    mapping::Map m = open_board();
    for (int y = 1; y < 5; ++y) kelp(m, 5, y, {E, W});
    kelp(m, 5, 1, {N});
    CHECK_EQ(dead_xy(m), CORRIDOR_TILES);   // (5, 5), its mouth, keeps 3 sides
}

PT_TEST(certaintrap__tiles_loop_pocket_never_dies)
{
    // a sealed 2x2 pocket with a 1-tile stub: the stub dies, the loop doesn't
    mapping::Map m = blank(12, 12, NOW);
    m.my_team = 0;
    carve(m, {{8, 8}, {9, 8}, {8, 9}, {9, 9}, {10, 9}});
    CHECK_EQ(dead_xy(m), (std::set<XY>{{10, 9}}));
    // a sealed region with no loop dies whole
    mapping::Map m2 = blank(12, 12, NOW);
    m2.my_team = 0;
    carve(m2, {{2, 2}, {3, 2}, {4, 2}, {3, 3}});
    CHECK_EQ(dead_xy(m2), (std::set<XY>{{2, 2}, {3, 2}, {4, 2}, {3, 3}}));
}

PT_TEST(certaintrap__tiles_fog_side_is_open)
{
    mapping::Map m = corridor_board({{5, 1, N}});   // the far end's north edge unseen
    CHECK_EQ(m.edge[static_cast<std::size_t>(m.idx(5, 1) * 4 + N)], 0);
    CHECK(dead_xy(m).empty());
}

PT_TEST(certaintrap__tiles_portal_side_is_open_known_exit_or_not)
{
    {
        mapping::Map m = corridor_board();
        m.set_edge(m.idx(5, 1), N, 3, 4);   // exit unknown
        CHECK_EQ(m.nbr[static_cast<std::size_t>(m.idx(5, 1) * 4 + N)], -2);
        CHECK(dead_xy(m).empty());
    }
    {
        // a linked portal whose exit tile (1, 9) is itself walled on its other 3 sides: the exit dies (one open
        // side, the portal), the corridor's portal side stays open all the same
        mapping::Map m = open_board();
        for (int y = 1; y < 5; ++y) kelp(m, 5, y, {E, W});
        m.set_edge(m.idx(5, 1), N, 3, 7);
        m.set_edge(m.idx(1, 9), E, 3, 7);
        CHECK(m.nbr[static_cast<std::size_t>(m.idx(5, 1) * 4 + N)] >= 0);
        kelp(m, 1, 9, {N, S, W});
        CHECK_EQ(dead_xy(m), (std::set<XY>{{1, 9}}));
    }
}

PT_TEST(certaintrap__tiles_enemy_seen_this_round_is_a_wall)
{
    mapping::Map m = open_board();
    kelp(m, 2, 8, {N, W});
    m.occ[static_cast<std::size_t>(m.idx(3, 8))] = occ(1, 9);   // an enemy body segment E of (2, 8)
    kelp(m, 8, 8, {N, E, W});
    m.occ[static_cast<std::size_t>(m.idx(8, 8))] = occ(1, 11);  // an enemy on a 3-walled tile
    CHECK_EQ(dead_xy(m), (std::set<XY>{{2, 8}}));                // the enemy tile itself is never dead
    // a stale sighting is open
    m.last_seen[static_cast<std::size_t>(m.idx(3, 8))] = NOW - 1;
    m.last_seen[static_cast<std::size_t>(m.idx(8, 8))] = NOW - 1;
    CHECK_EQ(dead_xy(m), (std::set<XY>{{8, 8}}));
}

PT_TEST(certaintrap__tiles_own_and_ally_bodies_are_open)
{
    mapping::Map m = open_board();
    kelp(m, 2, 8, {N, W});
    m.occ[static_cast<std::size_t>(m.idx(3, 8))] = occ(0, 5);   // an ally E of (2, 8)
    kelp(m, 8, 8, {N, W});
    stamp_self(m, tiles(m, std::vector<XY>{{9, 9}, {9, 8}}));    // our body E of (8, 8) (occ stays 0)
    CHECK(dead_xy(m).empty());
}

PT_TEST(certaintrap__tiles_spreads_through_a_tree_across_the_map)
{
    // a sealed 3x3 room with a 13-tile corridor east, branching south at x = 8: every corridor tile dies
    mapping::Map m = blank(16, 16, NOW);
    m.my_team = 0;
    std::vector<XY> open;
    for (int x = 1; x < 4; ++x)
        for (int y = 1; y < 4; ++y) open.push_back({x, y});
    std::set<XY> tree;
    for (int x = 4; x < 14; ++x) tree.insert({x, 2});
    for (int y = 3; y < 6; ++y) tree.insert({8, y});
    open.insert(open.end(), tree.begin(), tree.end());
    carve(m, open);
    CHECK_EQ(dead_xy(m), tree);
}

PT_TEST(certaintrap__tiles_two_slots_into_one_neighbour_are_two_sides)
{
    // 2 wide: (0, 1)'s E and W both lead to (1, 1). Kelp N and S of both: two sides each, alive.
    mapping::Map m = open_board(2, 3);
    kelp(m, 0, 1, {N, S});
    kelp(m, 1, 1, {N, S});
    CHECK(dead_xy(m).empty());
    // kelp on one of the two: each has one open side left and dies
    kelp(m, 0, 1, {E});
    CHECK_EQ(dead_xy(m), (std::set<XY>{{0, 1}, {1, 1}}));
}
