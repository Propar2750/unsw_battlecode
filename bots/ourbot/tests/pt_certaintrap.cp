// certaintrap (spec docs/specs/2026-10-09-enoptl.md §2):
// - tiles (§2.1, the R0.5 mask moved from safety::certain_death; spec 2026-10-06-defense-r05 §2): every case of that
//   spec's §6 (corridor, 3- and 4-walled tiles, loop pocket, fog side, known and unknown portal sides, enemy walls,
//   own / ally / stale-enemy tiles open, a tree spread across the map, two slots into one neighbour). Moved from
//   tests/test_safety_r05.cp unchanged but for the names.
// - timed (§2.2, the ENOPTL trap check): a pocket closed only by our own body (transparent: not a trap), a labelled
//   ally (in time / too late / slack 0), an unlabelled ally, a labelled enemy in time; a loop; fog and portal sides;
//   a head in a 1-wide corridor (not a trap) vs on a kelp dead end (trap); a head walking out of a dead-end
//   corridor (not a trap: the neck's death keeps the head's neck side) vs into one (trap); empty / unknown head.
#include "certaintrap.hpp"
#include "check.hh"
#include "hyperparameters.hpp"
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

// --- timed (§2.2) -----------------------------------------------------------------
// Board: 16x16 seen at R (team 0), carved out of kelp: a corridor (1..10, 3) into an open area (11..14, 1..14), and
// a pocket chain (2, 2) - (2, 1) - (3, 1) - (4, 1) - (4, 2) hanging off the corridor at (2, 3) and (4, 3). Our head
// sits on (2, 2) with the corridor behind it, so the only way out is round the chain to (4, 3): 5 steps.
//
//   y=1   . (2,1) (3,1) (4,1)
//   y=2   . (2,2)   #   (4,2)
//   y=3 (1,3) (2,3) (3,3) (4,3) (5,3) ... (10,3) -> area

namespace {
constexpr int R = 300;
constexpr int OTHER = 7;   // another dragon's id

mapping::Map pocket_board(const std::vector<std::tuple<int, int, int>>& unseen = {})
{
    fresh_board();
    std::vector<XY> open;
    for (int x = 1; x <= 10; ++x) open.push_back({x, 3});
    for (int x = 11; x <= 14; ++x)
        for (int y = 1; y <= 14; ++y) open.push_back({x, y});
    for (XY p : {XY{2, 2}, XY{2, 1}, XY{3, 1}, XY{4, 1}, XY{4, 2}}) open.push_back(p);
    mapping::Map m = blank(16, 16, R);
    m.my_team = 0;
    carve(m, open, unseen);
    return m;
}
// A non-head part of OTHER on (x, y), seen this round, team `team`, bodytrack label v (0 = none).
void dragon_cell(mapping::Map& m, int x, int y, int team, int v)
{
    const std::size_t i = static_cast<std::size_t>(m.idx(x, y));
    m.occ[i] = static_cast<int>(mapping::pack_occ(team, 0, mapping::E, OTHER));
    m.vacate[i] = v;
    m.vacate_id[i] = v != 0 ? OTHER : 0;
}
bool mask_dead(const mapping::Map& m, int x, int y)
{
    return certaintrap::tiles(m, R)[static_cast<std::size_t>(m.idx(x, y))] != 0;
}
}  // namespace

// A pocket closed only by our own body is not a trap: our body is transparent (spec §2.2, round 3). Body (8, 3) ..
// (2, 3) (2, 2), length 8, head in the pocket: (4, 3) is segment 3 from the head and would block until depth 6 if
// our body timed out like another dragon's (the search reaches it round the chain at depth 5, and (2, 3) at depth
// 1), which would leave only the chain, a tree, and peel to the head. Transparent, the loop chain - (4, 3) - (3, 3)
// - (2, 3) - (2, 2) is reached, so nothing in it dies. Shorter bodies, and -1 entries, change nothing.
PT_TEST(certaintrap__timed_pocket_closed_by_own_body_is_not_a_trap)
{
    mapping::Map m = pocket_board();
    CHECK(!certaintrap::timed(
        m, tiles(m, {{8, 3}, {7, 3}, {6, 3}, {5, 3}, {4, 3}, {3, 3}, {2, 3}, {2, 2}}), R));
    CHECK(!certaintrap::timed(m, tiles(m, {{4, 3}, {3, 3}, {2, 3}, {2, 2}}), R));
    CHECK(!certaintrap::timed(m, tiles(m, {{4, 3}, std::nullopt, {2, 3}, {2, 2}}), R));
}

// A labelled ally cell on (4, 3) closes the pocket; our body (3, 3) (2, 3) (2, 2). The search tries it at depth 3
// (through our transparent body) and depth 5 (round the chain), so it opens when R + 5 >= vacate + 1: vacate R + 4
// is in time (not a trap), R + 5 too late (trap: the chain, our body's tiles and (1, 3) are all that is reached, a
// tree, and peel back to the head). The R0.5 mask (allies open) says not dead either way.
PT_TEST(certaintrap__timed_labelled_ally_in_time_or_too_late)
{
    CHECK_EQ(hp::BODY_VACATE_SLACK, 1);
    {
        mapping::Map m = pocket_board();
        dragon_cell(m, 4, 3, 0, R + 4);
        CHECK(!certaintrap::timed(m, tiles(m, {{3, 3}, {2, 3}, {2, 2}}), R));
    }
    {
        mapping::Map m = pocket_board();
        dragon_cell(m, 4, 3, 0, R + 5);
        CHECK(certaintrap::timed(m, tiles(m, {{3, 3}, {2, 3}, {2, 2}}), R));
        CHECK(!mask_dead(m, 2, 2));
    }
    {
        mapping::Map m = pocket_board();   // slack 0: R + 5 >= (R + 5) + 0 opens in time
        dragon_cell(m, 4, 3, 0, R + 5);
        hp::BODY_VACATE_SLACK = 0;
        CHECK(!certaintrap::timed(m, tiles(m, {{3, 3}, {2, 3}, {2, 2}}), R));
    }
}

// An unlabelled ally cell (vacate 0: its tail isn't confirmed) is a wall at every depth: trap. The mask says no.
// Seen last round instead, it is open (stale): not a trap.
PT_TEST(certaintrap__timed_unlabelled_ally_is_a_trap)
{
    mapping::Map m = pocket_board();
    dragon_cell(m, 4, 3, 0, 0);
    const std::vector<int> body = tiles(m, {{3, 3}, {2, 3}, {2, 2}});
    CHECK(certaintrap::timed(m, body, R));
    CHECK(!mask_dead(m, 2, 2));
    m.last_seen[static_cast<std::size_t>(m.idx(4, 3))] = R - 1;
    CHECK(!certaintrap::timed(m, body, R));
}

// A labelled enemy that opens in time is not a trap, where the mask (enemies seen this round are walls) says dead.
PT_TEST(certaintrap__timed_labelled_enemy_in_time_is_not_a_trap)
{
    mapping::Map m = pocket_board();
    dragon_cell(m, 4, 3, 1, R + 4);
    CHECK(!certaintrap::timed(m, tiles(m, {{3, 3}, {2, 3}, {2, 2}}), R));
    CHECK(mask_dead(m, 2, 2));
}

// A kelp-sealed pocket holding a loop is never a trap: a 2x2 room plus a 1-tile stub, our body (9, 8) -> (9, 9).
// A head in the stub (10, 9) has one open side, its neck (9, 9): it dies in the peel like any 1-sided tile: trap.
PT_TEST(certaintrap__timed_loop_is_not_a_trap)
{
    fresh_board();
    mapping::Map m = blank(12, 12, R);
    m.my_team = 0;
    carve(m, {{8, 8}, {9, 8}, {8, 9}, {9, 9}, {10, 9}});
    CHECK(!certaintrap::timed(m, tiles(m, {{9, 8}, {9, 9}}), R));
    CHECK(!certaintrap::timed(m, tiles(m, {{8, 8}, {9, 8}, {9, 9}}), R));
    CHECK(certaintrap::timed(m, tiles(m, {{9, 9}, {10, 9}}), R));
}

// A fog side or a portal side anywhere the search reaches is open for good: the unlabelled-ally pocket with (3, 1)'s
// north edge unseen, or a portal there (exit unknown, or linked to a dead-end tile), is not a trap.
PT_TEST(certaintrap__timed_fog_or_portal_side_is_not_a_trap)
{
    {
        mapping::Map m = pocket_board({{3, 1, N}});
        dragon_cell(m, 4, 3, 0, 0);
        CHECK_EQ(m.edge[static_cast<std::size_t>(m.idx(3, 1) * 4 + N)], 0);
        CHECK(!certaintrap::timed(m, tiles(m, {{3, 3}, {2, 3}, {2, 2}}), R));
    }
    {
        mapping::Map m = pocket_board();
        dragon_cell(m, 4, 3, 0, 0);
        m.set_edge(m.idx(3, 1), N, 3, 4);   // exit unknown
        CHECK(!certaintrap::timed(m, tiles(m, {{3, 3}, {2, 3}, {2, 2}}), R));
    }
}

// A head in a 1-wide corridor is not a trap: heading east on (7, 3), its neck (6, 3) is a reached tile, so it has 2
// open sides (neck and (8, 3) ahead), and the corridor leads to the area. A head on the corridor's dead west end
// (1, 3), kelp on three sides and its neck (2, 3) the only open one, has 1 open side and dies: trap, though our
// body is transparent.
PT_TEST(certaintrap__timed_head_in_corridor_is_not_a_trap_dead_end_is)
{
    mapping::Map m = pocket_board();
    CHECK(!certaintrap::timed(m, tiles(m, {{5, 3}, {6, 3}, {7, 3}}), R));
    CHECK(certaintrap::timed(m, tiles(m, {{3, 3}, {2, 3}, {1, 3}}), R));
}

// The neck's death never takes the head's neck side. A dead-end corridor (1..5, 5) off an open area (6..10, 2..8):
// heading east out of it, head (3, 5), the corridor behind peels ((1, 5), then the neck (2, 5)) but the head keeps
// its neck side and (4, 5) ahead: not a trap (without the exception it would die next and be called a trap).
// Heading west into it, head (3, 5) with its neck (4, 5): its only other side leads to the dead end, which peels,
// leaving the neck side alone: trap. On the dead end (1, 5) itself: trap.
PT_TEST(certaintrap__timed_head_walking_out_of_a_dead_end_is_not_a_trap)
{
    fresh_board();
    mapping::Map m = blank(12, 12, R);
    m.my_team = 0;
    std::vector<XY> open;
    for (int x = 1; x <= 5; ++x) open.push_back({x, 5});
    for (int x = 6; x <= 10; ++x)
        for (int y = 2; y <= 8; ++y) open.push_back({x, y});
    carve(m, open);
    CHECK(!certaintrap::timed(m, tiles(m, {{1, 5}, {2, 5}, {3, 5}}), R));
    CHECK(certaintrap::timed(m, tiles(m, {{5, 5}, {4, 5}, {3, 5}}), R));
    CHECK(certaintrap::timed(m, tiles(m, {{3, 5}, {2, 5}, {1, 5}}), R));
    // no neck known (-1): no exception, the head peels with the corridor behind it (errs toward trap)
    CHECK(certaintrap::timed(m, tiles(m, {{1, 5}, std::nullopt, {3, 5}}), R));
}

// Edge cases: an empty body or an unknown head (back() == -1) is not a trap (nothing to check; the ENOPTL caller
// handles kelp itself).
PT_TEST(certaintrap__timed_empty_body_or_unknown_head_is_false)
{
    mapping::Map m = pocket_board();
    dragon_cell(m, 4, 3, 0, 0);
    CHECK(!certaintrap::timed(m, {}, R));
    CHECK(!certaintrap::timed(m, tiles(m, {{3, 3}, {2, 3}, std::nullopt}), R));
    CHECK(certaintrap::timed(m, tiles(m, {{3, 3}, {2, 3}, {2, 2}}), R));   // the same board with a head: trap
}
