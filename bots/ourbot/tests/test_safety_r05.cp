// Hand tests for the safety pieces of the queen defense rework (spec docs/specs/2026-10-06-defense-r05.md):
// - reach_steps (§3): the step an enemy sprint first enters a tile, 0 when it can't; _can_reach is reach_steps > 0,
//   checked against reach_set (an independent search) and a plain BFS on every tile of a few boards;
// - in_view_box (§3): the wrapped 7x7 box, now public;
// - certain_death (§2, R0.5): every case of spec §6 (corridor, 3- and 4-walled tiles, loop pocket, fog side, known
//   and unknown portal sides, enemy walls, own / ally / stale-enemy tiles open, a tree spread across the map, two
//   slots into one neighbour).
#include "check.hh"
#include "certaintrap.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"
#include <set>
#include <vector>

using namespace pt;

namespace {
constexpr int NOW = 1;

int steps(const mapping::Map& m, XY h, XY idx, int length, const std::vector<XY>& post = {})
{
    const std::vector<int> t = tiles(m, post);
    return safety::reach_steps(m, m.idx(h.first, h.second), m.idx(idx.first, idx.second), length,
                               std::set<int>(t.begin(), t.end()), NOW);
}

// Fewest steps from h to idx (<= SPRINT_ATTACK_MAX_STEPS) never walking through blocked or a dragon seen this round
// (idx itself may be either), 0 if none: reach_steps for a dragon long enough that every step is free.
int plain_bfs(const mapping::Map& m, int h, int idx, const std::set<int>& blocked)
{
    if (h == idx) return 0;
    std::set<int> seen{h};
    std::vector<int> layer{h};
    for (int j = 1; j <= hp::SPRINT_ATTACK_MAX_STEPS; ++j) {
        std::vector<int> nxt;
        for (int t : layer) {
            for (int d = 0; d < 4; ++d) {
                const int n = m.nbr[static_cast<std::size_t>(t * 4 + d)];
                if (n < 0) continue;
                if (n == idx) return j;
                if (seen.count(n) || blocked.count(n) || (m.occ[static_cast<std::size_t>(n)] != 0
                                                          && m.last_seen[static_cast<std::size_t>(n)] == NOW))
                    continue;
                seen.insert(n);
                nxt.push_back(n);
            }
        }
        layer = std::move(nxt);
    }
    return 0;
}
}  // namespace

// --- reach_steps ------------------------------------------------------------------

PT_TEST(safety_r05__reach_steps_counts_the_step_that_enters_the_tile)
{
    mapping::Map m = see_all(blank(20, 20));
    CHECK_EQ(steps(m, {5, 4}, {5, 5}, 2), 1);
    CHECK_EQ(steps(m, {6, 4}, {5, 5}, 3), 2);      // round a corner
    CHECK_EQ(steps(m, {5, 0}, {5, 5}, 10), 5);     // the furthest step
    CHECK_EQ(steps(m, {5, 19}, {5, 1}, 3), 2);     // across the board edge: (5, 0) then (5, 1)
    // our body in the way: 3 straight, 5 round it
    CHECK_EQ(steps(m, {5, 2}, {5, 5}, 6), 3);
    CHECK_EQ(steps(m, {5, 2}, {5, 5}, 6, {{5, 3}}), 5);
    // idx itself in post_set is still entered
    CHECK_EQ(steps(m, {5, 2}, {5, 5}, 6, {{5, 5}}), 3);
}

PT_TEST(safety_r05__reach_steps_zero_when_it_cannot)
{
    mapping::Map m = see_all(blank(20, 20));
    CHECK_EQ(steps(m, {5, 5}, {5, 5}, 10), 0);     // its own tile is no sprint
    CHECK_EQ(steps(m, {5, 19}, {5, 5}, 10), 0);    // 6 steps
    CHECK_EQ(steps(m, {5, 3}, {5, 5}, 2), 0);      // can't pay for step 2
    CHECK_EQ(steps(m, {5, 2}, {5, 5}, 4, {{5, 3}}), 0);   // round the body costs 4
    hp::SPRINT_ATTACK_MAX_STEPS = 6;
    CHECK_EQ(steps(m, {5, 19}, {5, 5}, 10), 6);
    m.set_edge(m.idx(5, 4), S, 2, -1);              // kelp
    CHECK_EQ(steps(m, {5, 4}, {5, 5}, 2), 0);
}

PT_TEST(safety_r05__reach_steps_agrees_with_can_reach_and_reach_set)
{
    // a kelp wall, our body and a dragon seen this round; every tile, several lengths and heads
    mapping::Map m = see_all(blank(16, 16));
    m.my_team = 0;
    for (int y = 3; y < 9; ++y) m.set_edge(m.idx(7, y), E, 2, -1);
    m.occ[static_cast<std::size_t>(m.idx(4, 6))] = static_cast<int>(mapping::pack_occ(1, 0, 0, 3));
    m.pearl[static_cast<std::size_t>(m.idx(6, 4))] = 1;
    const std::vector<int> body = tiles(m, std::vector<XY>{{5, 7}, {5, 8}, {6, 8}});
    const std::set<int> post(body.begin(), body.end());
    int reached = 0, missed = 0;
    for (const XY& h : std::vector<XY>{{5, 5}, {8, 5}, {6, 9}}) {
        const int hi = m.idx(h.first, h.second);
        for (int length : {2, 3, 4, 5, 9, 40}) {
            const std::set<int> rs = safety::reach_set(m, hi, length, post, NOW);
            for (int idx = 0; idx < m.n; ++idx) {
                const int s = safety::reach_steps(m, hi, idx, length, post, NOW);
                CHECK(s >= 0 && s <= hp::SPRINT_ATTACK_MAX_STEPS);
                CHECK_EQ(s > 0, safety::_can_reach(m, hi, idx, length, post, NOW));
                CHECK_EQ(s > 0, rs.count(idx) != 0);
                if (length == 40) CHECK_EQ(s, plain_bfs(m, hi, idx, post));   // 10 free steps: every step free
                (s > 0 ? reached : missed) += 1;
            }
        }
    }
    CHECK(reached > 0 && missed > 0);
}

// --- in_view_box ------------------------------------------------------------------

PT_TEST(safety_r05__in_view_box_is_the_wrapped_7x7_box)
{
    const mapping::Map m(20, 20);
    const int c = m.idx(10, 10);
    CHECK(safety::in_view_box(m, c, c));
    CHECK(safety::in_view_box(m, c, m.idx(13, 13)));      // corner of the box
    CHECK(safety::in_view_box(m, c, m.idx(7, 13)));
    CHECK(!safety::in_view_box(m, c, m.idx(14, 10)));     // one past
    CHECK(!safety::in_view_box(m, c, m.idx(10, 6)));
    CHECK(safety::in_view_box(m, m.idx(1, 1), m.idx(18, 19)));   // across both board edges
    CHECK(!safety::in_view_box(m, m.idx(1, 1), m.idx(16, 1)));
    CHECK(safety::in_view_box(m, m.idx(18, 19), m.idx(1, 1)));   // symmetric
}

// --- certain_death (R0.5) ---------------------------------------------------------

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

PT_TEST(safety_r05__certain_death_open_board_has_none)
{
    CHECK(dead_xy(open_board()).empty());
    CHECK(dead_xy(blank(12, 12, NOW)).empty());   // nothing seen: all fog
}

PT_TEST(safety_r05__certain_death_three_and_four_walled_tiles)
{
    mapping::Map m = open_board();
    kelp(m, 2, 8, {N, E, W});
    kelp(m, 5, 8, {N, E, S, W});
    kelp(m, 8, 8, {N, E});   // two walls: two open sides, alive
    CHECK_EQ(dead_xy(m), (std::set<XY>{{2, 8}, {5, 8}}));
}

PT_TEST(safety_r05__certain_death_corridor_dies_back_to_its_mouth)
{
    CHECK_EQ(dead_xy(corridor_board()), CORRIDOR_TILES);   // the room (a loop) and the fog outside live
    // the same corridor on a seen open board: kelp both sides and its north end
    mapping::Map m = open_board();
    for (int y = 1; y < 5; ++y) kelp(m, 5, y, {E, W});
    kelp(m, 5, 1, {N});
    CHECK_EQ(dead_xy(m), CORRIDOR_TILES);   // (5, 5), its mouth, keeps 3 sides
}

PT_TEST(safety_r05__certain_death_loop_pocket_never_dies)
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

PT_TEST(safety_r05__certain_death_fog_side_is_open)
{
    mapping::Map m = corridor_board({{5, 1, N}});   // the far end's north edge unseen
    CHECK_EQ(m.edge[static_cast<std::size_t>(m.idx(5, 1) * 4 + N)], 0);
    CHECK(dead_xy(m).empty());
}

PT_TEST(safety_r05__certain_death_portal_side_is_open_known_exit_or_not)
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

PT_TEST(safety_r05__certain_death_enemy_seen_this_round_is_a_wall)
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

PT_TEST(safety_r05__certain_death_own_and_ally_bodies_are_open)
{
    mapping::Map m = open_board();
    kelp(m, 2, 8, {N, W});
    m.occ[static_cast<std::size_t>(m.idx(3, 8))] = occ(0, 5);   // an ally E of (2, 8)
    kelp(m, 8, 8, {N, W});
    stamp_self(m, tiles(m, std::vector<XY>{{9, 9}, {9, 8}}));    // our body E of (8, 8) (occ stays 0)
    CHECK(dead_xy(m).empty());
}

PT_TEST(safety_r05__certain_death_spreads_through_a_tree_across_the_map)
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

PT_TEST(safety_r05__certain_death_two_slots_into_one_neighbour_are_two_sides)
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
