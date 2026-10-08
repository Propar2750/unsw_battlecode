// enoptl (spec docs/specs/2026-10-09-enoptl.md): one test per term on small hand-made boards, plus every case of the
// spec's Tests section: kelp step (T1 = L, T3 = 0); portal with an unknown exit; sure enemy too short; unsure enemy
// needing +1 / +2 / +3; enemy longer than us; two enemies (the max wins); queen with a reported head vs a normal
// dragon; room >= T; two allies closed (T4 adds both); crowd pushing the total negative (clamped); portal-adjacent end;
// split = child + parent, each clamped. Exact numbers at the defaults: ENOPTL_RECOVERY 0.979, ALPHA_CROSS 0.093,
// ALPHA_ADJ 0.0137, ROOM_TILES = QUEEN_ROOM_TILES 20, SPRINT_ATTACK_MAX_STEPS 5. We are team 0, the round is NOW.
#include "check.hh"
#include "enemy_length.hpp"
#include "enoptl.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include <cmath>
#include <cstdio>
#include <utility>
#include <vector>

using namespace pt;

#define CHECK_NEAR(a, b) do { const double _a = (a), _b = (b); if (!(std::abs(_a - _b) <= 1e-9)) { \
    ++check::failures; std::fprintf(stderr, "%s:%d: CHECK_NEAR(%s, %s) failed: %.12g != %.12g\n", __FILE__, \
    __LINE__, #a, #b, _a, _b); } } while (0)

namespace {

constexpr int NOW = 5;
constexpr double R = 0.979;
const policy::Policy& NORMAL = policy::NORMAL;
const policy::Policy& QUEEN = policy::QUEEN;

// A 16x16 board, every edge open, seen at NOW.
mapping::Map open_board()
{
    fresh_board();
    mapping::Map m = see_all(blank(16, 16, NOW));
    m.my_team = 0;
    return m;
}

// 12x12 carved out of kelp: a dead-end corridor (1..5, 5) off an open area (6..10, 2..8).
mapping::Map corridor_board()
{
    fresh_board();
    mapping::Map m = blank(12, 12, NOW);
    m.my_team = 0;
    std::vector<XY> open;
    for (int x = 1; x <= 5; ++x) open.push_back({x, 5});
    for (int x = 6; x <= 10; ++x)
        for (int y = 2; y <= 8; ++y) open.push_back({x, y});
    carve(m, open);
    return m;
}

// A part of dragon `id` on (x, y), seen at NOW, as Map::update lists it (enemy_view, or ally_heads for an ally head).
void put_part(mapping::Map& m, int x, int y, int team, bool head, int id)
{
    const int i = m.idx(x, y);
    m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(team, head ? 1 : 0, 0, id));
    m.last_seen[static_cast<std::size_t>(i)] = NOW;
    if (team != m.my_team) m.enemy_view.push_back(i);
    else if (head) m.ally_heads.push_back(i);
}
// An enemy head of `id` on (x, y) with its table record (length, sure), as enemy_length::update writes it.
void enemy(mapping::Map& m, int x, int y, int id, int length, bool sure)
{
    put_part(m, x, y, 1, true, id);
    enemy_length::enemies.table.set(id, {NOW, sure, length});
}

// Our end body for the enemy tests: L = 6 along y = 8, head (7, 8). An enemy head d steps straight north of it,
// (7, 8 - d), needs length 2 / 3 / 4 / 5 to reach it for d = 1 / 2 / 3 / 4..5 (ceil(l/4) free steps, then one
// segment per step while longer than 2, capped at 5 steps).
std::vector<int> line6(const mapping::Map& m)
{
    return tiles(m, {{2, 8}, {3, 8}, {4, 8}, {5, 8}, {6, 8}, {7, 8}});
}

}  // namespace

// --- friend_loss ------------------------------------------------------------------

// length - 0.979 * ceil(length / 2) (spec §5's examples); below MIN_SIZE: 0.
PT_TEST(enoptl__friend_loss_values)
{
    CHECK_NEAR(enoptl::friend_loss(2), 2 - R);
    CHECK_NEAR(enoptl::friend_loss(2), 1.021);
    CHECK_NEAR(enoptl::friend_loss(3), 1.042);
    CHECK_NEAR(enoptl::friend_loss(4), 2.042);
    CHECK_NEAR(enoptl::friend_loss(10), 5.105);
    CHECK_NEAR(enoptl::friend_loss(1), 0);
    CHECK_NEAR(enoptl::friend_loss(0), 0);
    CHECK_NEAR(enoptl::friend_loss(-3), 0);
}

// --- T1 trap ------------------------------------------------------------------------

// Heading west into the dead-end corridor, head (3, 5), neck (4, 5): a certain trap. T1 = L = 3, T3 = 0, nothing
// else. Heading east out of it, head (3, 5), neck (2, 5): no trap, and the room search from (3, 5) reaches the area
// (20 tiles): 0.
PT_TEST(enoptl__trap_term_is_L_and_room_is_zero)
{
    mapping::Map m = corridor_board();
    const enoptl::Terms t = enoptl::terms(m, tiles(m, {{5, 5}, {4, 5}, {3, 5}}), false, NOW, NORMAL);
    CHECK_NEAR(t.trap, 3);
    CHECK_NEAR(t.room, 0);
    CHECK_NEAR(t.enemy, 0);
    CHECK_NEAR(t.friends, 0);
    CHECK_NEAR(t.crowd, 0);
    CHECK_NEAR(t.portal, 0);
    CHECK_NEAR(enoptl::value(m, tiles(m, {{5, 5}, {4, 5}, {3, 5}}), false, NOW, NORMAL), 3);
    CHECK_NEAR(enoptl::value(m, tiles(m, {{1, 5}, {2, 5}, {3, 5}}), false, NOW, NORMAL), 0);
}

// The kelp step: body (3, 5) (2, 5) (1, 5) on the dead end, stepping W into kelp. End body (2, 5) (1, 5) -1:
// T1 = L = 3, T3 = 0, value 3.
PT_TEST(enoptl__kelp_step_is_L)
{
    mapping::Map m = corridor_board();
    const std::vector<int> body = tiles(m, {{3, 5}, {2, 5}, {1, 5}});
    CHECK_EQ(m.nbr[static_cast<std::size_t>(m.idx(1, 5) * 4 + W)], -1);
    const enoptl::Terms t = enoptl::terms(m, tiles(m, {{2, 5}, {1, 5}, std::nullopt}), false, NOW, NORMAL);
    CHECK_NEAR(t.trap, 3);
    CHECK_NEAR(t.room, 0);
    CHECK_NEAR(t.total(), 3);
    CHECK_NEAR(enoptl::step_value(m, body, m.idx(1, 5), W, NOW, NORMAL), 3);
}

// --- T3 room ------------------------------------------------------------------------

// A kelp-sealed 2x3 room (8..10, 8..9), our body (9, 8) -> (9, 9), L = 2: no trap (a loop), and the room search
// reaches (10, 9), (8, 9), (10, 8), (8, 8), then our old tail (9, 8) with a step to spare (TRAIL_GAP 1): ROOM after
// 5 tiles. T3 = (2 / 3) * (1 - 5 / 20) = 0.5. The queen's goal (QUEEN_ROOM_TILES) is the same 20: the same 0.5.
PT_TEST(enoptl__room_term_counts_reached_tiles)
{
    fresh_board();
    mapping::Map m = blank(16, 16, NOW);
    m.my_team = 0;
    carve(m, {{8, 8}, {9, 8}, {10, 8}, {8, 9}, {9, 9}, {10, 9}});
    const std::vector<int> body = tiles(m, {{9, 8}, {9, 9}});
    const enoptl::Terms t = enoptl::terms(m, body, false, NOW, NORMAL);
    CHECK_NEAR(t.trap, 0);
    CHECK_NEAR(t.room, 0.5);
    CHECK_NEAR(t.total(), 0.5);
    CHECK_NEAR(enoptl::terms(m, body, false, NOW, QUEEN).room, 0.5);
    // the goal is the variable: ROOM_TILES 10 -> (2 / 3) * (1 - 5 / 10)
    hp::ROOM_TILES = 10;
    fresh_board();
    CHECK_NEAR(enoptl::terms(m, body, false, NOW, NORMAL).room, 1.0 / 3);
}

// room >= T: on the open board the search stops at its goal max(20, L + 10) = 20 tiles: T3 = 0, value 0.
PT_TEST(enoptl__room_at_goal_is_zero)
{
    mapping::Map m = open_board();
    const enoptl::Terms t = enoptl::terms(m, tiles(m, {{5, 7}, {5, 6}, {5, 5}}), false, NOW, NORMAL);
    CHECK_NEAR(t.room, 0);
    CHECK_NEAR(t.total(), 0);
    CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, QUEEN).total(), 0);
}

// --- T2 enemy -----------------------------------------------------------------------

// An enemy head 3 steps north of our head (req 4), L = 6. Sure 4: est 4, weight 1 -> 6 - 4 = 2. Unsure 4: the same
// 2 (add 0). Unsure 3 (+1): est 4, weight 2/3 -> 4/3. Unsure 2 (+2): weight 1/3 -> 2/3.
PT_TEST(enoptl__enemy_term_weights_by_additional_length)
{
    const int cases[][2] = {{4, 1}, {4, 0}, {3, 0}, {2, 0}};
    const double want[] = {2, 2, 4.0 / 3, 2.0 / 3};
    for (int c = 0; c < 4; ++c) {
        reset();
        mapping::Map m = open_board();
        enemy(m, 7, 5, 9, cases[c][0], cases[c][1] != 0);
        const enoptl::Terms t = enoptl::terms(m, line6(m), false, NOW, NORMAL);
        CHECK_NEAR(t.enemy, want[c]);
        CHECK_NEAR(t.total(), want[c]);
    }
}

// Unsure, +3 or more: weight 0. A head 4 steps north needs 5; seen 2 unsure: add 3 -> 0.
PT_TEST(enoptl__enemy_needing_three_more_is_zero)
{
    mapping::Map m = open_board();
    enemy(m, 7, 4, 9, 2, false);
    CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, NORMAL).enemy, 0);
    // seen 3 instead: add 2 -> (6 - 5) * 1/3
    enemy_length::enemies.table.set(9, {NOW, false, 3});
    CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, NORMAL).enemy, 1.0 / 3);
}

// A sure enemy too short to reach us: 3 steps away (req 4), sure length 3: no threat. Unsure it would score 4/3.
PT_TEST(enoptl__sure_enemy_too_short_is_zero)
{
    mapping::Map m = open_board();
    enemy(m, 7, 5, 9, 3, true);
    CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, NORMAL).enemy, 0);
}

// An enemy longer than us (or as long): a head-on trade costs us nothing net, 0, never negative. Adjacent (req 2),
// sure 8 vs L 6: max(0, 6 - 8) = 0; sure 6: 0. Out of reach (6 steps): 0 at any length.
PT_TEST(enoptl__enemy_longer_than_us_is_zero)
{
    for (int len : {8, 6}) {
        reset();
        mapping::Map m = open_board();
        enemy(m, 7, 7, 9, len, true);
        CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, NORMAL).enemy, 0);
    }
    reset();
    mapping::Map m = open_board();
    enemy(m, 7, 2, 9, 2, true);
    CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, NORMAL).enemy, 0);
}

// Two enemies: the worst one counts, they don't add. Sure 4 three steps north (6 - 4 = 2) and sure 2 adjacent on
// (8, 8) (req 2, 6 - 2 = 4): T2 = 4, not 6.
PT_TEST(enoptl__two_enemies_max_wins)
{
    mapping::Map m = open_board();
    enemy(m, 7, 5, 9, 4, true);
    CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, NORMAL).enemy, 2);
    enemy(m, 8, 8, 10, 2, true);
    CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, NORMAL).enemy, 4);
}

// No table record (never live): seen = its segments in view, unsure. Head 3 steps north plus one body segment:
// seen 2, req 4, add 2 -> (6 - 4) * 1/3.
PT_TEST(enoptl__enemy_without_record_uses_parts_in_view)
{
    mapping::Map m = open_board();
    put_part(m, 7, 5, 1, true, 9);
    put_part(m, 7, 4, 1, false, 9);
    CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, NORMAL).enemy, 2.0 / 3);
}

// The queen reads sonar reports with their (length, sure); a normal dragon ignores them. A report 3 steps north of
// our head (req 4): (4, unsure) -> 2 for the queen, 0 for a normal dragon; (3, unsure) -> 4/3; (3, sure) -> 0. A
// missing reported_len entry reads (0, unsure): add 4 -> 0.
PT_TEST(enoptl__queen_reads_reported_heads_normal_does_not)
{
    mapping::Map m = open_board();
    intel::board.reported = {m.idx(7, 5)};
    intel::board.reported_len = {{4, false}};
    CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, QUEEN).enemy, 2);
    CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, NORMAL).enemy, 0);
    intel::board.reported_len = {{3, false}};
    CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, QUEEN).enemy, 4.0 / 3);
    intel::board.reported_len = {{3, true}};
    CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, QUEEN).enemy, 0);
    intel::board.reported_len.clear();
    CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, QUEEN).enemy, 0);
}

// Our own table record wins for a head in view: the report on (7, 5) with (4, unsure) scores 2 alone; once we see a
// head there ourselves with a sure 8 in our table, the report is skipped and the head scores 0.
PT_TEST(enoptl__own_record_wins_over_a_report)
{
    mapping::Map m = open_board();
    intel::board.reported = {m.idx(7, 5)};
    intel::board.reported_len = {{4, false}};
    CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, QUEEN).enemy, 2);
    enemy(m, 7, 5, 9, 8, true);
    CHECK_NEAR(enoptl::terms(m, line6(m), false, NOW, QUEEN).enemy, 0);
}

// --- T4 friends ---------------------------------------------------------------------

// Two ally heads, each with kelp N and S and its neck E: A (10, 10) -> neck (11, 10), tail (12, 10); B (10, 12) ->
// (11, 12), (12, 12). Their only open sides, (9, 10) and (9, 12), are both in our end body
// (9, 13) (9, 12) (9, 11) (9, 10): both closed in, 3 segments in view each: T4 = 2 * (3 - 0.979 * 2) = 2.084.
// Two enemy heads far away (no reach) keep the crowd even (2 vs 2): T5 = 0. With B's S side open it is not closed:
// 1.042.
PT_TEST(enoptl__friend_term_adds_every_ally_closed_in)
{
    mapping::Map m = open_board();
    for (int y : {10, 12}) {
        put_part(m, 10, y, 0, true, y);
        put_part(m, 11, y, 0, false, y);
        put_part(m, 12, y, 0, false, y);
        m.set_edge(m.idx(10, y), N, 2, -1);
        m.set_edge(m.idx(10, y), S, 2, -1);
    }
    put_part(m, 1, 1, 1, true, 20);
    put_part(m, 3, 1, 1, true, 21);
    const std::vector<int> body = tiles(m, {{9, 13}, {9, 12}, {9, 11}, {9, 10}});
    enoptl::Terms t = enoptl::terms(m, body, false, NOW, NORMAL);
    CHECK_NEAR(t.friends, 2 * (3 - R * 2));
    CHECK_NEAR(t.friends, 2.084);
    CHECK_NEAR(t.crowd, 0);
    CHECK_NEAR(t.enemy, 0);
    CHECK_NEAR(t.total(), 2.084);
    m.set_edge(m.idx(10, 12), S, 1, -1);
    fresh_board();
    t = enoptl::terms(m, body, false, NOW, NORMAL);
    CHECK_NEAR(t.friends, 1.042);
}

// friend_len is the ally's segments in view; a lone visible head (its neck out of view) still counts MIN_SIZE (2):
// 2 - 0.979 = 1.021. Independent of hp::FRIENDLY_CHECK.
PT_TEST(enoptl__friend_term_lone_head_counts_min_size)
{
    mapping::Map m = open_board();
    put_part(m, 10, 10, 0, true, 7);
    m.set_edge(m.idx(10, 10), N, 2, -1);
    m.set_edge(m.idx(10, 10), S, 2, -1);
    m.set_edge(m.idx(10, 10), E, 2, -1);
    put_part(m, 1, 1, 1, true, 20);   // crowd even: 1 vs 1
    hp::FRIENDLY_CHECK = false;
    const enoptl::Terms t = enoptl::terms(m, tiles(m, {{9, 12}, {9, 11}, {9, 10}}), false, NOW, NORMAL);
    CHECK_NEAR(t.friends, 1.021);
    CHECK_NEAR(t.crowd, 0);
}

// --- T5 crowd -----------------------------------------------------------------------

// One ally head in view, no enemy: T5 = -0.979 * ceil(L / 2). L = 4: -1.958, and value() clamps the total at 0.
// L = 3: also -1.958 (ceil). One enemy head too (1 vs 1): 0. Two allies vs one enemy: back to -1.958.
PT_TEST(enoptl__crowd_term_negative_total_clamps_to_zero)
{
    mapping::Map m = open_board();
    put_part(m, 12, 12, 0, true, 7);
    const std::vector<int> l4 = tiles(m, {{5, 8}, {5, 7}, {5, 6}, {5, 5}});
    enoptl::Terms t = enoptl::terms(m, l4, false, NOW, NORMAL);
    CHECK_NEAR(t.crowd, -R * 2);
    CHECK_NEAR(t.total(), -1.958);
    CHECK_NEAR(enoptl::value(m, l4, false, NOW, NORMAL), 0);
    CHECK_NEAR(enoptl::terms(m, tiles(m, {{5, 7}, {5, 6}, {5, 5}}), false, NOW, NORMAL).crowd, -1.958);
    CHECK_NEAR(enoptl::terms(m, tiles(m, {{5, 9}, {5, 8}, {5, 7}, {5, 6}, {5, 5}}), false, NOW, NORMAL).crowd,
               -R * 3);
    put_part(m, 1, 14, 1, true, 20);
    CHECK_NEAR(enoptl::terms(m, l4, false, NOW, NORMAL).crowd, 0);
    put_part(m, 14, 1, 0, true, 8);
    CHECK_NEAR(enoptl::terms(m, l4, false, NOW, NORMAL).crowd, -1.958);
}

// Spec 2026-10-09-enoptl-fallback §2b: an ally head this end state closes in is left out of the crowd count (it is
// about to die and eats nothing). Two ally heads and one enemy head in view. Ally A (10, 10) has kelp N and S and
// its body E (11, 10), (12, 10): its only open side is (9, 10). Ally B (2, 2) is free; the enemy (14, 14) is far.
// End body (9, 13) (9, 12) (9, 11) (9, 10), L = 4, closes A in: T4 = friend_loss(3) = 1.042, and the crowd is
// 1 ally (B) vs 1 enemy: T5 0. Total 1.042. An end body that leaves (9, 10) free boxes nobody: 2 allies > 1 enemy,
// T5 = -0.979 * 2 = -1.958.
PT_TEST(enoptl__crowd_leaves_out_an_ally_the_end_state_boxes_in)
{
    mapping::Map m = open_board();
    put_part(m, 10, 10, 0, true, 7);
    put_part(m, 11, 10, 0, false, 7);
    put_part(m, 12, 10, 0, false, 7);
    m.set_edge(m.idx(10, 10), N, 2, -1);
    m.set_edge(m.idx(10, 10), S, 2, -1);
    put_part(m, 2, 2, 0, true, 8);
    put_part(m, 14, 14, 1, true, 20);
    const enoptl::Terms boxing = enoptl::terms(m, tiles(m, {{9, 13}, {9, 12}, {9, 11}, {9, 10}}), false, NOW, NORMAL);
    CHECK_NEAR(boxing.friends, 1.042);
    CHECK_NEAR(boxing.crowd, 0);
    CHECK_NEAR(boxing.total(), 1.042);
    const enoptl::Terms free_ = enoptl::terms(m, tiles(m, {{9, 14}, {9, 13}, {9, 12}, {9, 11}}), false, NOW, NORMAL);
    CHECK_NEAR(free_.friends, 0);
    CHECK_NEAR(free_.crowd, -1.958);
}

// --- T6 portal ----------------------------------------------------------------------

// A portal edge (exit unknown) on the E side of our end head: portal-adjacent, T6 = 0.0137 * L. A crossing flag
// wins over adjacency: 0.093 * L. L = 4.
PT_TEST(enoptl__portal_adjacent_end)
{
    mapping::Map m = open_board();
    m.set_edge(m.idx(5, 5), E, 3, 42);
    const std::vector<int> l4 = tiles(m, {{5, 8}, {5, 7}, {5, 6}, {5, 5}});
    enoptl::Terms t = enoptl::terms(m, l4, false, NOW, NORMAL);
    CHECK_NEAR(t.portal, 0.0137 * 4);
    CHECK_NEAR(t.total(), 0.0548);
    CHECK_NEAR(enoptl::terms(m, l4, true, NOW, NORMAL).portal, 0.093 * 4);
    // a head with no portal side and no crossing: 0
    CHECK_NEAR(enoptl::terms(m, tiles(m, {{9, 8}, {9, 7}, {9, 6}, {9, 5}}), false, NOW, NORMAL).portal, 0);
}

// step_value onto a portal-adjacent tile: (6, 5) has a portal edge E. Body L = 3 heading E from (5, 5): 0.0137 * 3.
// A pearl on (6, 5) keeps the tail (body_after): L = 4, 0.0137 * 4.
PT_TEST(enoptl__step_value_portal_adjacent_and_pearl_growth)
{
    mapping::Map m = open_board();
    m.set_edge(m.idx(6, 5), E, 3, 42);
    const std::vector<int> body = tiles(m, {{3, 5}, {4, 5}, {5, 5}});
    CHECK_NEAR(enoptl::step_value(m, body, m.idx(5, 5), E, NOW, NORMAL), 0.0137 * 3);
    put_pearl(m, 6, 5);
    fresh_board();
    CHECK_NEAR(enoptl::step_value(m, body, m.idx(5, 5), E, NOW, NORMAL), 0.0137 * 4);
}

// A portal with an unknown exit (nbr -2) N of our head: stepping through it is not a trap (T1 0), the room search
// sees a negative head (T3 = L/3 = 1), no enemy term, and the crossing (T6 = 0.093 * 3 = 0.279): 1.279.
PT_TEST(enoptl__unknown_portal_exit_step)
{
    mapping::Map m = open_board();
    m.set_edge(m.idx(5, 5), N, 3, 42);
    CHECK_EQ(m.nbr[static_cast<std::size_t>(m.idx(5, 5) * 4 + N)], -2);
    enemy(m, 6, 5, 9, 2, true);   // adjacent to our old head: no tile to reach, T2 0
    const std::vector<int> body = tiles(m, {{5, 7}, {5, 6}, {5, 5}});
    const enoptl::Terms t =
        enoptl::terms(m, std::vector<int>{m.idx(5, 6), m.idx(5, 5), -2}, true, NOW, NORMAL);
    CHECK_NEAR(t.trap, 0);
    CHECK_NEAR(t.enemy, 0);
    CHECK_NEAR(t.room, 1);
    CHECK_NEAR(t.portal, 0.279);
    CHECK_NEAR(t.total(), 1.279);
    CHECK_NEAR(enoptl::step_value(m, body, m.idx(5, 5), N, NOW, NORMAL), 1.279);
}

// --- split --------------------------------------------------------------------------

// Our body (1, 5) .. (6, 5), tail in the dead-end corridor, head in the area, one ally head in view, no enemy.
// Split k = 2: the child (2, 5) -> (1, 5) sits on the dead end: T1 = 2, crowd -0.979 * 1 -> 1.021. The parent
// (3, 5) .. (6, 5) has room (0) and crowd -0.979 * 2 -> -1.958, clamped to 0. Split = 1.021 + 0 (the unclamped sum
// would be -0.937). k out of [2, L - 2]: 0.
PT_TEST(enoptl__split_is_child_plus_parent_each_clamped)
{
    mapping::Map m = corridor_board();
    put_part(m, 9, 3, 0, true, 7);
    const std::vector<int> body = tiles(m, {{1, 5}, {2, 5}, {3, 5}, {4, 5}, {5, 5}, {6, 5}});
    const enoptl::Terms child = enoptl::terms(m, tiles(m, {{2, 5}, {1, 5}}), false, NOW, NORMAL);
    CHECK_NEAR(child.trap, 2);
    CHECK_NEAR(child.crowd, -R);
    const enoptl::Terms parent = enoptl::terms(m, tiles(m, {{3, 5}, {4, 5}, {5, 5}, {6, 5}}), false, NOW, NORMAL);
    CHECK_NEAR(parent.total(), -1.958);
    CHECK_NEAR(enoptl::split_value(m, body, 2, NOW, NORMAL), 1.021);
    CHECK_NEAR(enoptl::split_value(m, body, 1, NOW, NORMAL), 0);
    CHECK_NEAR(enoptl::split_value(m, body, 5, NOW, NORMAL), 0);
    CHECK_NEAR(enoptl::split_value(m, {}, 2, NOW, NORMAL), 0);
}

// T6 is 0 for both parts: a portal edge on the parent's head (6, 5) adds nothing to the split. The plain end state
// of that body would carry 0.0137 * 4 for the parent.
PT_TEST(enoptl__split_has_no_portal_term)
{
    mapping::Map m = corridor_board();
    m.set_edge(m.idx(6, 5), N, 3, 42);
    const std::vector<int> body = tiles(m, {{1, 5}, {2, 5}, {3, 5}, {4, 5}, {5, 5}, {6, 5}});
    CHECK_NEAR(enoptl::terms(m, tiles(m, {{3, 5}, {4, 5}, {5, 5}, {6, 5}}), false, NOW, NORMAL).portal, 0.0548);
    CHECK_NEAR(enoptl::split_value(m, body, 2, NOW, NORMAL), 2);   // child T1 only; parent 0
}

// --- split: each half sees the other as an ally body (spec 2026-10-09-enoptl-fallback §3) --------------------

namespace {
// 16x16 carved out of kelp: a 1-wide corridor (1..8, 5) into an open area (9..13, 2..8), and a niche (2..4, 4) above
// the corridor's west end. Our body, tail first, (2, 5) (2, 4) (3, 4) (4, 4) (4, 5) (5, 5) (6, 5): L = 7, head
// (6, 5) facing east. Split k = 2: the child (2, 4) -> (2, 5), head on our old tail (2, 5), its neck up in the
// niche; its only way out is east along the corridor, through (3, 5), which the parent (3, 4) (4, 4) (4, 5) (5, 5)
// (6, 5) seals: (3, 5) touches the parent's tail (3, 4) (segment 0) and (4, 5) (segment 2). The parent's head
// (6, 5) has the corridor east and the area ahead: room, no trap, value 0.
struct Sealed {
    mapping::Map m;
    std::vector<int> body, child;
};
Sealed sealed_child()
{
    fresh_board();
    mapping::Map m = blank(16, 16, NOW);
    m.my_team = 0;
    std::vector<XY> open;
    for (int x = 1; x <= 8; ++x) open.push_back({x, 5});
    for (int x = 2; x <= 4; ++x) open.push_back({x, 4});
    for (int x = 9; x <= 13; ++x)
        for (int y = 2; y <= 8; ++y) open.push_back({x, y});
    carve(m, open);
    std::vector<int> body = tiles(m, {{2, 5}, {2, 4}, {3, 4}, {4, 4}, {4, 5}, {5, 5}, {6, 5}});
    std::vector<int> child = tiles(m, {{2, 4}, {2, 5}});
    return {std::move(m), std::move(body), std::move(child)};
}
}  // namespace

// The room count stops at the other half. Scored alone on m (the old rule: the parent's tiles are our own, open),
// the child's room search reaches (3, 5), (1, 5), (3, 4), (4, 5), (4, 4), then the child's neck (2, 4) at depth 3
// with a step to spare (the trail rule): ROOM after 6 tiles, T3 = (2 / 3) * (1 - 6 / 20) = 7/15 (T3 counts tiles,
// whatever the code). Seen by the child as an ally body, the parent walls (3, 4) and (4, 5) (untimed): the search
// reaches (3, 5) and (1, 5) only (the neck (2, 4) is still under the child at depth 1 and is never tried again):
// 2 tiles, T3 = (2 / 3) * (1 - 2 / 20) = 0.6. No trap (next test). The parent scores 0 either way: split = 0.6.
PT_TEST(enoptl__split_room_stops_at_the_other_half)
{
    Sealed s = sealed_child();
    const enoptl::Terms alone = enoptl::terms(s.m, s.child, false, NOW, NORMAL);
    CHECK_NEAR(alone.trap, 0);
    CHECK_NEAR(alone.room, 7.0 / 15);
    CHECK_NEAR(alone.total(), 7.0 / 15);
    CHECK_NEAR(enoptl::split_value(s.m, s.body, 2, NOW, NORMAL), 0.6);
}

// A child spawned into a pocket sealed only by the parent's body: the parent's tail timer decides. The child reaches
// the parent's tail (3, 4) (segment 0, vacate NOW + 1) at depth 2, through its own neck (our body is transparent),
// and its segment j at depth j + 2 along the body. BODY_VACATE_SLACK 1 opens segment j at depth j + 2: in time, the
// child follows the parent's trail out, no trap (split 0.6, the room term of the test above). Slack 2 opens it at
// j + 3: (3, 4) is tried at depth 2 from (2, 4) and (3, 5) and never again, (4, 5) (segment 2) at depth 2 from
// (3, 5) only, so nothing past (3, 5) is reached and the peel kills (1, 5), (3, 5), then the head: a certain trap,
// T1 = 2 (it was not: scored alone on m the child is no trap at either slack).
PT_TEST(enoptl__split_child_sealed_by_parent_tail_timer)
{
    Sealed s = sealed_child();
    CHECK_NEAR(enoptl::split_value(s.m, s.body, 2, NOW, NORMAL), 0.6);   // slack 1: opens in time
    hp::BODY_VACATE_SLACK = 2;
    fresh_board();
    CHECK_NEAR(enoptl::split_value(s.m, s.body, 2, NOW, NORMAL), 2);     // slack 2: opens too late, trap
    CHECK_NEAR(enoptl::terms(s.m, s.child, false, NOW, NORMAL).trap, 0);
}

// split_value scores on a copy of m with every Map-keyed cache moved aside: afterwards the caches are exactly as
// before (same keyed Map, same entries), a check on m gives the same answer as before the call, and the copy's room
// result (2 tiles for the child) never answers for m (6 tiles, 7/15, for the child alone), nor m's for the copy.
PT_TEST(enoptl__split_value_leaves_caches_clean)
{
    Sealed s = sealed_child();
    const int head = s.m.idx(6, 5);
    // empty caches stay empty: no pointer to the copy is left behind
    CHECK_NEAR(enoptl::split_value(s.m, s.body, 2, NOW, NORMAL), 0.6);
    CHECK(safety::_safety_m == nullptr);
    CHECK_EQ(safety::_safety_cache.size(), std::size_t{0});
    CHECK(pathfinding::_cache_m == nullptr);
    // filled caches come back as they were
    const double step = enoptl::step_value(s.m, s.body, head, E, NOW, NORMAL);
    const double alone = enoptl::value(s.m, s.child, false, NOW, NORMAL);   // the child's room on m: cached
    pathfinding::bfs(s.m, head, NOW);
    const std::size_t safety_n = safety::_safety_cache.size();
    const std::size_t bfs_n = pathfinding::_cache.size();
    CHECK(safety_n > 0);
    CHECK_NEAR(enoptl::split_value(s.m, s.body, 2, NOW, NORMAL), 0.6);      // m's cached child room not used
    CHECK(safety::_safety_m == &s.m);
    CHECK(safety::_safety_now == NOW);
    CHECK_EQ(safety::_safety_cache.size(), safety_n);
    CHECK(pathfinding::_cache_m == &s.m);
    CHECK_EQ(pathfinding::_cache.size(), bfs_n);
    CHECK_NEAR(enoptl::step_value(s.m, s.body, head, E, NOW, NORMAL), step);
    CHECK_NEAR(enoptl::value(s.m, s.child, false, NOW, NORMAL), alone);     // not the copy's 2 tiles
    CHECK_NEAR(alone, 7.0 / 15);
}

// --- edge cases ---------------------------------------------------------------------

// Nothing to score: an empty end body, an unknown head in step_value, a direction out of range, an empty body.
PT_TEST(enoptl__empty_and_unknown_are_zero)
{
    mapping::Map m = open_board();
    put_part(m, 12, 12, 0, true, 7);
    CHECK_NEAR(enoptl::terms(m, {}, true, NOW, NORMAL).total(), 0);
    CHECK_NEAR(enoptl::value(m, {}, false, NOW, NORMAL), 0);
    const std::vector<int> body = tiles(m, {{5, 7}, {5, 6}, {5, 5}});
    CHECK_NEAR(enoptl::step_value(m, body, -1, N, NOW, NORMAL), 0);
    CHECK_NEAR(enoptl::step_value(m, body, m.idx(5, 5), 4, NOW, NORMAL), 0);
    CHECK_NEAR(enoptl::step_value(m, {}, m.idx(5, 5), N, NOW, NORMAL), 0);
}

// --- worked example -----------------------------------------------------------------

// Every term at once. A kelp-sealed room (4..10, 6..8), our end body along y = 8 from (4, 8) to the head (9, 8),
// L = 6. An enemy head on (9, 6), 2 steps north (req 3), table (3, unsure); two ally heads on (5, 6) and (6, 6),
// not closed in.
//   T1 0: the room holds loops (our body is transparent).
//   T2 3: req 3 = seen 3, add 0, est 3: (6 - 3) * 1.
//   T3 1: the room search reaches (9, 7) (10, 8) (10, 7) (8, 7) (10, 6) (8, 6) (7, 7) (7, 6) (6, 7), then our
//         segment (6, 8) (3 from the head) at depth 5 with a step to spare: ROOM after 10 tiles. (6 / 3) * (1 - 10/20).
//   T4 0, T6 0. T5 -2.937: 2 ally heads > 1 enemy head, -0.979 * ceil(6 / 2).
//   Total 3 + 1 - 2.937 = 1.063.
PT_TEST(enoptl__worked_example)
{
    fresh_board();
    mapping::Map m = blank(16, 16, NOW);
    m.my_team = 0;
    std::vector<XY> open;
    for (int x = 4; x <= 10; ++x)
        for (int y = 6; y <= 8; ++y) open.push_back({x, y});
    carve(m, open);
    enemy(m, 9, 6, 9, 3, false);
    put_part(m, 5, 6, 0, true, 7);
    put_part(m, 6, 6, 0, true, 8);
    const enoptl::Terms t =
        enoptl::terms(m, tiles(m, {{4, 8}, {5, 8}, {6, 8}, {7, 8}, {8, 8}, {9, 8}}), false, NOW, NORMAL);
    CHECK_NEAR(t.trap, 0);
    CHECK_NEAR(t.enemy, 3);
    CHECK_NEAR(t.room, 1);
    CHECK_NEAR(t.friends, 0);
    CHECK_NEAR(t.crowd, -2.937);
    CHECK_NEAR(t.portal, 0);
    CHECK_NEAR(t.total(), 1.063);
}
