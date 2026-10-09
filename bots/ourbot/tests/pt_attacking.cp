// Port of v22 tests/test_attacking.py (16 tests; 16 ported, 0 not ported: see NOT_PORTED).
#include "attacking.hpp"
#include "check.hh"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include <utility>
#include <vector>

using namespace pt;
using Dirs = std::vector<int>;
using XYs = std::vector<std::pair<int, int>>;

namespace {

const int NOW = 5;

struct Board {
    mapping::Map m;
    std::vector<int> body;
};

Board board(const XYs& body_xys_tail_first, int w = 12, int h = 12)
{
    Board b{see_all(blank(w, h, NOW)), {}};
    b.m.my_team = 0;
    b.body = tiles(b.m, body_xys_tail_first);
    stamp_self(b.m, b.body);
    return b;
}

int part(mapping::Map& m, int x, int y, int team = 1, int is_head = 1, int seen = NOW)
{
    const int i = m.idx(x, y);
    m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(team, is_head, 0, 9));
    m.last_seen[static_cast<std::size_t>(i)] = seen;
    return i;
}

const XYs LEN3 = {{5, 7}, {5, 6}, {5, 5}};   // head (5, 5) facing north
XYs len4()
{
    XYs v = {{5, 8}};
    v.insert(v.end(), LEN3.begin(), LEN3.end());
    return v;
}

std::optional<Dirs> viable(const Board& b, int target)
{
    return attacking::sprint_attack_viable(b.m, b.body, b.body.back(), target, NOW);
}

int enemy_in_view(mapping::Map& m, int x, int y, int dragon_id, int min_len)
{
    const int i = part(m, x, y);
    m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(1, 1, 0, dragon_id));
    m.enemy_view.push_back(i);
    enemy_length::enemies.table.set(dragon_id, {NOW, false, min_len});
    return i;
}

// A straight body of length n (n <= 5 fits the board), tail first, head (5, 7) facing north.
XYs column(int n)
{
    XYs v;
    for (int i = 0; i < n; ++i) v.push_back({5, 7 + n - 1 - i});
    return v;
}

}  // namespace

PT_TEST(attacking__test_enemy_head_next_to_us_is_one_step)
{
    auto b = board(LEN3);
    CHECK(viable(b, part(b.m, 5, 4)) == std::optional<Dirs>(Dirs{N}));
}

PT_TEST(attacking__test_length_pays_for_the_steps)
{
    auto b = board(LEN3);
    int t = part(b.m, 5, 3);   // 2 steps: length 3 pays for step 2
    CHECK(viable(b, t) == std::optional<Dirs>(Dirs{N, N}));
    b = board(LEN3);
    t = part(b.m, 5, 2);   // 3 steps: length 2 before step 3, can't pay
    CHECK(viable(b, t) == std::nullopt);
    b = board(len4());
    t = part(b.m, 5, 2);
    CHECK(viable(b, t) == std::optional<Dirs>(Dirs{N, N, N}));
}

PT_TEST(attacking__test_pearl_midway_pays_for_a_step)
{
    auto b = board(LEN3);
    put_pearl(b.m, 5, 3);   // eaten on step 2: length stays 3
    const int t = part(b.m, 5, 2);
    CHECK(viable(b, t) == std::optional<Dirs>(Dirs{N, N, N}));
}

PT_TEST(attacking__test_pearl_on_the_first_step_counts_too)
{
    auto b = board(LEN3);
    put_pearl(b.m, 5, 4);
    const int t = part(b.m, 5, 2);
    CHECK(viable(b, t) == std::optional<Dirs>(Dirs{N, N, N}));
}

PT_TEST(attacking__test_cap_on_steps)
{
    XYs long_body;   // (5, 11) .. (5, 5), length 7
    for (int i = 0; i < 7; ++i) long_body.push_back({5, 11 - i});
    auto b = board(long_body, 12, 20);
    const int t = part(b.m, 5, 0);   // 5 steps north
    CHECK(viable(b, t) == std::optional<Dirs>(Dirs(5, N)));
    hp::SPRINT_ATTACK_MAX_STEPS = 4;
    CHECK(viable(b, t) == std::nullopt);
}

PT_TEST(attacking__test_only_enemy_heads_seen_this_round)
{
    auto b = board(LEN3);
    CHECK(viable(b, part(b.m, 5, 4, 0)) == std::nullopt);   // teammate head
    b = board(LEN3);
    CHECK(viable(b, part(b.m, 5, 4, 1, 0)) == std::nullopt);   // enemy body
    b = board(LEN3);
    CHECK(viable(b, part(b.m, 5, 4, 1, 1, NOW - 1)) == std::nullopt);   // old sighting
    b = board(LEN3);
    const int t = part(b.m, 5, 4);
    CHECK(attacking::sprint_attack_viable(b.m, b.body, -1, t, NOW) == std::nullopt);
    CHECK(attacking::sprint_attack_viable(b.m, b.body, b.body.back(), -1, NOW) == std::nullopt);
}

PT_TEST(attacking__test_other_dragons_block_the_path)
{
    auto b = board(len4());
    part(b.m, 5, 4, 1, 0);   // enemy body straight ahead
    int t = part(b.m, 5, 3);
    CHECK(viable(b, t) == std::nullopt);   // round it is 4 steps: length 4 can't pay step 4
    XYs five = {{5, 9}};
    for (const auto& p : len4()) five.push_back(p);
    b = board(five);
    part(b.m, 5, 4, 1, 0);
    t = part(b.m, 5, 3);
    const auto got = viable(b, t);
    CHECK(got == std::optional<Dirs>(Dirs{E, N, N, W}) || got == std::optional<Dirs>(Dirs{W, N, N, E}));
}

PT_TEST(attacking__test_unseen_edges_are_not_sprinted_over)
{
    mapping::Map m = blank(12, 12, NOW);   // nothing seen
    m.my_team = 0;
    const auto body = tiles(m, len4());
    stamp_self(m, body);
    carve(m, {{5, 5}, {5, 4}, {5, 6}, {5, 7}, {5, 8}}, {{5, 4, N}});
    const int t = part(m, 5, 3);
    CHECK(attacking::sprint_attack_viable(m, body, body.back(), t, NOW) == std::nullopt);
}

PT_TEST(attacking__test_simulate_own_body)
{
    auto b = board(len4());
    // a path back through our own neck dies on step 1
    CHECK(!attacking::simulate(b.m, b.body, {b.m.idx(5, 6), b.m.idx(5, 7)}));
    CHECK(attacking::simulate(b.m, b.body, {b.m.idx(6, 5), b.m.idx(6, 6)}));
}

// --- find_attack / attack ---

PT_TEST(attacking__test_find_attack_only_longer_or_equal_enemies)
{
    auto b = board(LEN3);
    enemy_in_view(b.m, 5, 3, 11, 2);   // shorter: no
    CHECK(attacking::find_attack(b.m, b.body, b.body.back(), NOW, 3) == std::nullopt);
    enemy_length::enemies.table.set(11, {NOW, false, 3});   // same length: yes (payoff 3 - 3 = 0)
    CHECK(attacking::find_attack(b.m, b.body, b.body.back(), NOW, 3) == std::optional<Dirs>(Dirs{N, N}));
    enemy_length::enemies.table.set(11, {NOW, false, 4});
    CHECK(attacking::find_attack(b.m, b.body, b.body.back(), NOW, 3) == std::optional<Dirs>(Dirs{N, N}));
}

PT_TEST(attacking__test_find_attack_2_into_2)
{
    auto b = board({{5, 6}, {5, 5}});   // length 2, head (5, 5) facing north
    enemy_in_view(b.m, 5, 4, 11, 2);    // right in front, no ally needed
    CHECK(attacking::find_attack(b.m, b.body, b.body.back(), NOW, 2) == std::optional<Dirs>(Dirs{N}));
}

PT_TEST(attacking__test_find_attack_needs_a_length_record)
{
    auto b = board(LEN3);
    const int i = enemy_in_view(b.m, 5, 3, 11, 9);
    enemy_length::enemies.table.erase(11);
    CHECK(attacking::find_attack(b.m, b.body, b.body.back(), NOW, 3) == std::nullopt);
    bool in_view = false;
    for (int v : b.m.enemy_view) in_view |= (v == i);
    CHECK(in_view);
}

PT_TEST(attacking__test_find_attack_prefers_the_longest_viable)
{
    auto b = board(LEN3);
    enemy_in_view(b.m, 5, 3, 11, 5);   // 2 steps north
    enemy_in_view(b.m, 7, 5, 12, 8);   // 2 steps east, longer
    // spec 2026-10-09-near3-enemy-view: each is another enemy in view for the other and no ally is near, so the enemy
    // side eats the drops: 8 - 3 - 4 - 2 < 0 and 5 - 3 - 3 - 2 < 0, both refused
    CHECK(attacking::find_attack(b.m, b.body, b.body.back(), NOW, 3) == std::nullopt);
    CHECK_EQ(attacking::drop_vetoes, 2);
    b.m.ally_heads.push_back(part(b.m, 9, 5, 0, 1));   // an ally head 2 steps from the hit (7, 5): b >= L as before
    fresh_board();
    CHECK(attacking::find_attack(b.m, b.body, b.body.back(), NOW, 3) == std::optional<Dirs>(Dirs{E, E}));
    CHECK_EQ(attacking::drop_vetoes, 0);
    enemy_in_view(b.m, 5, 0, 13, 20);   // longest, but 5 steps: length 3 can't pay
    fresh_board();
    CHECK(attacking::find_attack(b.m, b.body, b.body.back(), NOW, 3) == std::optional<Dirs>(Dirs{E, E}));
}

PT_TEST(attacking__test_attack_sends_move_or_sprint)
{
    FakeCt ct(10, 10, {5, 5});
    attacking::attack(ct, {E});
    attacking::attack(ct, {N, N, W});
    CHECK_EQ(ct.sent, (Strs{"MOVE E", "MOVE NNW"}));
}

// --- sprint cost since unswbc 1.2.3: the first ceil(L/4) steps are free ------

PT_TEST(attacking__test_length5_has_two_free_steps_and_reaches_5)
{
    // old rule (only step 1 free): length 2 before step 5, can't pay
    // new rule: steps 1-2 free, 3-5 paid: length 3 before step 5, pays
    auto b = board(column(5));
    const int t = part(b.m, 5, 2);
    CHECK(viable(b, t) == std::optional<Dirs>(Dirs(5, N)));
}

PT_TEST(attacking__test_length4_has_one_free_step_and_cannot_reach_5)
{
    auto b = board(column(4));
    const int t = part(b.m, 5, 2);
    CHECK(viable(b, t) == std::nullopt);
}

PT_TEST(attacking__test_free_steps_fixed_by_the_length_at_the_start)
{
    // length 4 -> 1 free step; the pearl on step 1 makes us 5, but still 1 free step
    auto b = board(column(4));
    put_pearl(b.m, 5, 6);
    Dirs path;
    for (int y : {6, 5, 4, 3}) path.push_back(b.m.idx(5, y));   // 4 -> 5 -> 4 -> 3, pays the last step
    CHECK(attacking::simulate(b.m, b.body, path));
    path.push_back(b.m.idx(5, 2));
    CHECK(!attacking::simulate(b.m, b.body, path));   // length 2 before step 5
}

// --- hit_length (#37, spec docs/specs/2026-10-04-trade-attack-37.md §1): our length as the last step runs ---

namespace {
Dirs north_path(const Board& b, std::initializer_list<int> ys)
{
    Dirs path;
    for (int y : ys) path.push_back(b.m.idx(5, y));
    return path;
}
}  // namespace

PT_TEST(attacking__test_hit_length_straight_path_is_our_length)
{
    auto b = board(column(5));   // 2 free steps
    CHECK(attacking::hit_length(b.m, b.body, north_path(b, {6, 5})) == std::optional<int>(5));
    CHECK(attacking::hit_length(b.m, b.body, {}) == std::optional<int>(5));   // empty path: len(body)
    CHECK(attacking::simulate(b.m, b.body, {}));
}

PT_TEST(attacking__test_hit_length_pearl_on_the_path_adds_one)
{
    auto b = board(column(5));
    put_pearl(b.m, 5, 6);   // eaten on free step 1
    CHECK(attacking::hit_length(b.m, b.body, north_path(b, {6, 5})) == std::optional<int>(6));
}

PT_TEST(attacking__test_hit_length_paid_step_before_the_last_removes_one)
{
    auto b = board(column(4));   // 1 free step: step 2 is paid, step 3 is the hit
    CHECK(attacking::hit_length(b.m, b.body, north_path(b, {6, 5, 4})) == std::optional<int>(3));
}

PT_TEST(attacking__test_hit_length_paid_last_step_removes_nothing)
{
    auto b = board(column(4));   // step 2 is paid, but it is the hit: both die before the segment goes
    CHECK(attacking::hit_length(b.m, b.body, north_path(b, {6, 5})) == std::optional<int>(4));
}

PT_TEST(attacking__test_hit_length_unpayable_step_is_none)
{
    auto b = board(LEN3);   // step 2 paid -> 2, step 3 can't be paid
    Dirs path = {b.m.idx(5, 4), b.m.idx(5, 3), b.m.idx(5, 2)};
    CHECK(attacking::hit_length(b.m, b.body, path) == std::nullopt);
    CHECK(!attacking::simulate(b.m, b.body, path));
    b = board(len4());   // back through our own neck: dies on step 1
    path = {b.m.idx(5, 6), b.m.idx(5, 7)};
    CHECK(attacking::hit_length(b.m, b.body, path) == std::nullopt);
    CHECK(!attacking::simulate(b.m, b.body, path));
}

// --- near_collision (spec 2026-10-09-attack-near-3 §2): walking steps from a head onto the collision tile ---

PT_TEST(attacking__test_near_collision_one_three_four_steps)
{
    Board b{see_all(blank(12, 12, NOW)), {}};
    b.m.my_team = 0;
    const int t = part(b.m, 5, 5);   // the enemy head: the collision tile
    CHECK(attacking::near_collision(b.m, b.m.idx(5, 4), t, NOW));    // next to it: 1 step
    CHECK(attacking::near_collision(b.m, b.m.idx(5, 2), t, NOW));    // 3 steps
    CHECK(attacking::near_collision(b.m, b.m.idx(7, 4), t, NOW));    // 3 steps, round the corner
    CHECK(!attacking::near_collision(b.m, b.m.idx(5, 1), t, NOW));   // 4 steps
    CHECK(!attacking::near_collision(b.m, b.m.idx(8, 6), t, NOW));   // 4 steps
    hp::DROP_NEAR_STEPS = 4;
    CHECK(attacking::near_collision(b.m, b.m.idx(5, 1), t, NOW));
    hp::DROP_NEAR_STEPS = 0;
    CHECK(!attacking::near_collision(b.m, b.m.idx(5, 4), t, NOW));   // nothing is near
}

PT_TEST(attacking__test_near_collision_wall_in_between)
{
    Board b{see_all(blank(12, 12, NOW)), {}};
    b.m.my_team = 0;
    const int t = part(b.m, 5, 5);
    const int from = b.m.idx(5, 3);
    CHECK(attacking::near_collision(b.m, from, t, NOW));   // 2 steps straight south
    fresh_board();   // the cached search from (5, 3) saw no kelp
    b.m.set_edge(b.m.idx(5, 4), S, 2, -1);   // kelp between (5, 4) and the head: round it is 4 steps
    CHECK(!attacking::near_collision(b.m, from, t, NOW));
    CHECK(attacking::near_collision(b.m, b.m.idx(5, 4), t, NOW));   // (5, 4) -> (4, 4) -> (4, 5) -> head: 3
}

PT_TEST(attacking__test_near_collision_bad_tiles)
{
    Board b{see_all(blank(12, 12, NOW)), {}};
    b.m.my_team = 0;
    const int t = part(b.m, 5, 5);
    CHECK(!attacking::near_collision(b.m, -1, t, NOW));
    CHECK(!attacking::near_collision(b.m, b.m.idx(5, 4), -1, NOW));
    CHECK(!attacking::near_collision(b.m, t, t, NOW));   // not another dragon's head
}

// --- find_trade (#37, spec docs/specs/2026-10-04-trade-attack-37.md §4): ram an enemy no longer than us when an
// ally is near to eat the drops and no other enemy is near. Near (spec 2026-10-09-attack-near-3 §5): within
// DROP_NEAR_STEPS = 3 walking steps of the collision tile ---

namespace {
// A straight body of length n, tail first, head (5, 7) facing north, on a 12 x 20 board.
Board tall(int n)
{
    XYs v;
    for (int i = 0; i < n; ++i) v.push_back({5, 7 + n - 1 - i});
    return board(v, 12, 20);
}

void ally_in_view(mapping::Map& m, int x, int y)
{
    m.ally_heads.push_back(part(m, x, y, 0, 1));
}

void enemy_body_in_view(mapping::Map& m, int x, int y, int dragon_id)
{
    const int i = part(m, x, y);
    m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(1, 0, 0, dragon_id));
    m.enemy_view.push_back(i);
}

std::optional<Dirs> trade(const Board& b, int my_length)
{
    return attacking::find_trade(b.m, b.body, b.body.back(), NOW, my_length);
}

// length 8 next to an enemy of length 3 (id 11) whose head (5, 6) is right in front of us, an ally at (7, 6): 2 steps
// from the hit (via (6, 6))
Board eight_into_three()
{
    auto b = tall(8);
    enemy_in_view(b.m, 5, 6, 11, 3);
    enemy_body_in_view(b.m, 5, 5, 11);
    enemy_body_in_view(b.m, 5, 4, 11);
    ally_in_view(b.m, 7, 6);
    return b;
}
}  // namespace

PT_TEST(attacking__test_find_trade_8_into_3_with_an_ally_near)
{
    auto b = eight_into_three();   // 3 + 2 + 4 - 8 = 1
    CHECK(trade(b, 8) == std::optional<Dirs>(Dirs{N}));
    CHECK(attacking::find_attack(b.m, b.body, b.body.back(), NOW, 8) == std::nullopt);   // not longer
}

PT_TEST(attacking__test_find_trade_not_10_into_3)
{
    auto b = tall(10);   // 3 + 2 + 5 - 10 = 0
    const int t = enemy_in_view(b.m, 5, 6, 11, 3);
    ally_in_view(b.m, 7, 6);
    CHECK(viable(b, t) == std::optional<Dirs>(Dirs{N}));   // the path is there; the payoff is not
    CHECK(trade(b, 10) == std::nullopt);
}

PT_TEST(attacking__test_find_trade_5_into_5)
{
    auto b = board(column(5));   // equal lengths: 5 + 3 + 3 - 5 = 6
    enemy_in_view(b.m, 5, 6, 11, 5);
    ally_in_view(b.m, 7, 6);
    CHECK(trade(b, 5) == std::optional<Dirs>(Dirs{N}));
}

PT_TEST(attacking__test_find_trade_needs_an_ally_head_near)
{
    auto b = tall(8);
    enemy_in_view(b.m, 5, 6, 11, 3);
    CHECK(trade(b, 8) == std::nullopt);   // no ally in view
    ally_in_view(b.m, 9, 6);              // in view, but 4 steps from the hit (5, 6)
    fresh_board();
    CHECK(trade(b, 8) == std::nullopt);
    ally_in_view(b.m, 8, 6);              // 3 steps
    fresh_board();
    CHECK(trade(b, 8) == std::optional<Dirs>(Dirs{N}));
}

PT_TEST(attacking__test_find_trade_not_with_a_second_enemy_body_in_view)
{
    // spec 2026-10-09-near3-enemy-view: another dragon anywhere in view blocks it, a body alone too
    auto b = eight_into_three();
    enemy_body_in_view(b.m, 9, 3, 12);   // another dragon, its head out of view, 6 steps from the hit
    CHECK(trade(b, 8) == std::nullopt);
}

PT_TEST(attacking__test_find_trade_not_with_a_second_enemy_head_far_in_view)
{
    // spec 2026-10-09-near3-enemy-view: two dragons in view block every candidate (only one in view may be traded)
    auto b = eight_into_three();
    enemy_in_view(b.m, 9, 3, 12, 5);   // a head 6 steps from the hit (5, 6), itself a candidate with no ally near
    CHECK(trade(b, 8) == std::nullopt);
}

PT_TEST(attacking__test_find_trade_not_with_only_a_body_in_view)
{
    auto b = tall(8);
    enemy_body_in_view(b.m, 5, 6, 11);
    enemy_length::enemies.table.set(11, {NOW, false, 3});
    ally_in_view(b.m, 7, 6);
    CHECK(trade(b, 8) == std::nullopt);
}

PT_TEST(attacking__test_find_trade_not_with_a_report_in_the_box)
{
    // spec 2026-10-09-near3-enemy-view: a report in the 7x7 box round our head (5, 7) blocks it
    auto b = eight_into_three();
    intel::board.reported = {b.m.idx(5, 13)};   // 6 south of our head: out of the box
    CHECK(trade(b, 8) == std::optional<Dirs>(Dirs{N}));
    intel::board.reported = {b.m.idx(8, 9)};    // Chebyshev 3
    CHECK(trade(b, 8) == std::nullopt);
    intel::board.reported = {b.m.idx(5, 6)};    // the target's own head tile: _report_near can't tell, it blocks
    CHECK(trade(b, 8) == std::nullopt);
    intel::board.reported.clear();
}

PT_TEST(attacking__test_find_trade_needs_a_length_record)
{
    auto b = eight_into_three();
    enemy_length::enemies.table.erase(11);
    CHECK(trade(b, 8) == std::nullopt);
}

PT_TEST(attacking__test_find_trade_not_into_a_longer_enemy)
{
    auto b = eight_into_three();
    enemy_length::enemies.table.set(11, {NOW, false, 9});
    CHECK(trade(b, 8) == std::nullopt);   // find_attack's
    CHECK(attacking::find_attack(b.m, b.body, b.body.back(), NOW, 8) == std::optional<Dirs>(Dirs{N}));
}

PT_TEST(attacking__test_find_trade_off_switch)
{
    auto b = eight_into_three();
    hp::TRADE_ATTACK = false;
    CHECK(trade(b, 8) == std::nullopt);
    hp::TRADE_ATTACK = true;
    CHECK(trade(b, 8) == std::optional<Dirs>(Dirs{N}));
}

PT_TEST(attacking__test_find_trade_sprint_cost_flips_it)
{
    // 8 into 3 five steps north: 2 free steps, steps 3 and 4 paid, so we hit at 6: 3 + 2 + 3 - 8 = 0
    auto b = tall(8);
    const int t = enemy_in_view(b.m, 5, 2, 11, 3);
    ally_in_view(b.m, 7, 2);   // 2 steps from the hit (via (6, 2))
    CHECK(viable(b, t) == std::optional<Dirs>(Dirs(5, N)));
    Dirs path;
    for (int y : {6, 5, 4, 3, 2}) path.push_back(b.m.idx(5, y));
    CHECK(attacking::hit_length(b.m, b.body, path) == std::optional<int>(6));
    CHECK(trade(b, 8) == std::nullopt);
    fresh_board();
    b = eight_into_three();   // next to us it trades
    CHECK(trade(b, 8) == std::optional<Dirs>(Dirs{N}));
}

// --- attack enemy drops (spec 2026-10-09-attack-enemy-drops §2): with no ally near and another enemy near, find_attack
// takes a candidate only if b - L - ceil(b/2) - ceil(a'/2) >= 0. Ally near (spec 2026-10-09-attack-near-3 §3): a
// head within DROP_NEAR_STEPS = 3 walking steps of the collision tile. Enemy near (spec 2026-10-09-near3-enemy-view):
// any tile in view of another dragon, or a report in the 7x7 box round our head ---

namespace {
std::optional<Dirs> attack(const Board& b, int my_length)
{
    return attacking::find_attack(b.m, b.body, b.body.back(), NOW, my_length);
}

// length 4, head (5, 7) facing north, an enemy (id 11) of known length b right in front: a' = 4. The collision tile
// (5, 6); its open neighbours (5, 5), (4, 6), (6, 6). 3 steps from it: (7, 5), (8, 6), (5, 3); 4 steps: (9, 6), (5, 2).
Board four_into(int b_len)
{
    auto b = tall(4);
    enemy_in_view(b.m, 5, 6, 11, b_len);
    return b;
}
}  // namespace

PT_TEST(attacking__test_find_attack_drops_gate_off_attacks_as_before)
{
    auto b = four_into(4);   // the target is the only enemy, no report: b >= L
    CHECK(attack(b, 4) == std::optional<Dirs>(Dirs{N}));
    CHECK_EQ(attacking::drop_vetoes, 0);
    enemy_body_in_view(b.m, 9, 3, 12);   // another dragon in view, but an ally head 3 steps from the hit
    ally_in_view(b.m, 8, 6);
    fresh_board();
    CHECK(attack(b, 4) == std::optional<Dirs>(Dirs{N}));
    CHECK_EQ(attacking::drop_vetoes, 0);
}

PT_TEST(attacking__test_find_attack_drops_second_enemy_body_in_view)
{
    auto b = four_into(8);   // b = 2L: 8 - 4 - 4 - 2 = -2
    enemy_body_in_view(b.m, 9, 3, 12);   // another dragon, its head out of view, 6 steps from the hit
    CHECK(attack(b, 4) == std::nullopt);
    CHECK_EQ(attacking::drop_vetoes, 1);
    enemy_length::enemies.table.set(11, {NOW, false, 11});   // 11 - 4 - 6 - 2 = -1
    CHECK(attack(b, 4) == std::nullopt);
    enemy_length::enemies.table.set(11, {NOW, false, 12});   // b = 2L + 2 ceil(L/2): 12 - 4 - 6 - 2 = 0
    CHECK(attack(b, 4) == std::optional<Dirs>(Dirs{N}));
    CHECK_EQ(attacking::drop_vetoes, 0);
}

PT_TEST(attacking__test_find_attack_drops_second_enemy_head_in_view)
{
    // spec 2026-10-09-near3-enemy-view: another dragon counts anywhere in view, not only within 3 steps
    auto b = four_into(8);
    enemy_in_view(b.m, 9, 3, 12, 2);   // a shorter head 6 steps from the hit: not a candidate, but another enemy
    CHECK(attack(b, 4) == std::nullopt);
    CHECK_EQ(attacking::drop_vetoes, 1);
}

PT_TEST(attacking__test_find_attack_drops_report_in_the_box)
{
    auto b = four_into(8);   // the target alone in view
    enemy_body_in_view(b.m, 5, 5, 11);   // the target's own body: its own tiles never count
    CHECK(attack(b, 4) == std::optional<Dirs>(Dirs{N}));
    intel::board.reported = {b.m.idx(5, 13)};   // 6 south of our head (5, 7): out of the box
    CHECK(attack(b, 4) == std::optional<Dirs>(Dirs{N}));
    intel::board.reported = {b.m.idx(8, 9)};    // Chebyshev 3: in the box
    CHECK(attack(b, 4) == std::nullopt);
    CHECK_EQ(attacking::drop_vetoes, 1);
    intel::board.reported = {b.m.idx(5, 6)};    // the target's own head tile: _report_near can't tell, it counts
    CHECK(attack(b, 4) == std::nullopt);
    CHECK_EQ(attacking::drop_vetoes, 1);
    ally_in_view(b.m, 8, 6);   // an ally head 3 steps from the hit turns the gate off again
    fresh_board();
    CHECK(attack(b, 4) == std::optional<Dirs>(Dirs{N}));
    intel::board.reported.clear();
}

PT_TEST(attacking__test_find_attack_drops_ally_in_view_but_far)
{
    // spec 2026-10-09-attack-near-3 §4: an ally head in view turns the gate off only within 3 steps of the hit
    auto b = four_into(8);
    enemy_body_in_view(b.m, 9, 3, 12);   // another enemy in view
    ally_in_view(b.m, 9, 6);             // 4 steps from (5, 6): the gate stays on
    CHECK(attack(b, 4) == std::nullopt);
    CHECK_EQ(attacking::drop_vetoes, 1);
    ally_in_view(b.m, 8, 6);             // 3 steps: off
    fresh_board();
    CHECK(attack(b, 4) == std::optional<Dirs>(Dirs{N}));
    CHECK_EQ(attacking::drop_vetoes, 0);
}

PT_TEST(attacking__test_find_attack_drops_longer_fails_next_is_tried)
{
    // length 4. Id 13 (b = 13) is 2 east with a pearl on (6, 7): we hit at a' = 5, 13 - 4 - 7 - 3 = -1. Id 11
    // (b = 12) right in front: a' = 4, 12 - 4 - 6 - 2 = 0. The longer one goes first, fails, and 11 is taken.
    auto b = four_into(12);
    enemy_in_view(b.m, 7, 7, 13, 13);
    put_pearl(b.m, 6, 7);
    Dirs path = {b.m.idx(6, 7), b.m.idx(7, 7)};
    CHECK(viable(b, b.m.idx(7, 7)) == std::optional<Dirs>(Dirs{E, E}));
    CHECK(attacking::hit_length(b.m, b.body, path) == std::optional<int>(5));
    CHECK(attack(b, 4) == std::optional<Dirs>(Dirs{N}));
    CHECK_EQ(attacking::drop_vetoes, 1);
}

PT_TEST(attacking__test_find_attack_drops_off_switch)
{
    auto b = four_into(8);
    enemy_body_in_view(b.m, 9, 3, 12);   // the gate's conditions are there
    hp::ATTACK_ENEMY_DROPS = false;
    CHECK(attack(b, 4) == std::optional<Dirs>(Dirs{N}));   // b >= L, as before
    CHECK_EQ(attacking::drop_vetoes, 0);
    hp::ATTACK_ENEMY_DROPS = true;
    CHECK(attack(b, 4) == std::nullopt);
}

// --- tail attack (spec 2026-10-07-tail-attack §2): the split child's sprint ---

namespace {
// tail first (6,9) (6,10) (5,10) (5,9) (5,8) (5,7), head (5,7) facing north
XYs bent6() { return {{6, 9}, {6, 10}, {5, 10}, {5, 9}, {5, 8}, {5, 7}}; }
}  // namespace

PT_TEST(attacking__test_child_body_is_the_rear_reversed)
{
    CHECK_EQ(attacking::child_body({10, 11, 12, 13, 14}, 3), (std::vector<int>{12, 11, 10}));
    CHECK_EQ(attacking::child_body({10, 11, 12, 13}, 2), (std::vector<int>{11, 10}));
}

PT_TEST(attacking__test_child_sprint_from_the_old_tail)
{
    auto b = tall(6);   // tail (5, 12)
    const int s = enemy_in_view(b.m, 5, 13, 11, 3);
    CHECK(attacking::child_sprint(b.m, b.body, 2, s, NOW) == std::optional<Dirs>(Dirs{S}));
    const int e = enemy_in_view(b.m, 6, 12, 12, 3);
    CHECK(attacking::child_sprint(b.m, b.body, 2, e, NOW) == std::optional<Dirs>(Dirs{E}));
}

PT_TEST(attacking__test_child_sprint_length_two_reaches_one_tile_only)
{
    auto b = tall(6);
    const int t = enemy_in_view(b.m, 5, 14, 11, 3);   // two steps from the old tail
    CHECK(attacking::child_sprint(b.m, b.body, 2, t, NOW) == std::nullopt);   // the 2nd step is paid at length 2
    CHECK(attacking::child_sprint(b.m, b.body, 3, t, NOW) == std::optional<Dirs>(Dirs{S, S}));
}

PT_TEST(attacking__test_child_sprint_not_through_the_parent)
{
    // k = 3: child (6,9) (6,10) (5,10), head (6,9); parent (5,9) (5,8) (5,7). E's head (4,9): the 2-step way
    // W, W crosses the parent's (5,9); every other way is too long for length 3
    auto b = board(bent6(), 12, 20);
    const int t = enemy_in_view(b.m, 4, 9, 11, 3);
    CHECK(attacking::child_sprint(b.m, b.body, 3, t, NOW) == std::nullopt);
    const int e = enemy_in_view(b.m, 8, 9, 12, 3);   // east, clear: E, E
    CHECK(attacking::child_sprint(b.m, b.body, 3, e, NOW) == std::optional<Dirs>(Dirs{E, E}));
}

PT_TEST(attacking__test_child_sprint_bad_k_and_unknown_child_tile)
{
    auto b = tall(6);
    const int t = enemy_in_view(b.m, 5, 13, 11, 3);
    CHECK(attacking::child_sprint(b.m, b.body, 1, t, NOW) == std::nullopt);   // child < 2
    CHECK(attacking::child_sprint(b.m, b.body, 5, t, NOW) == std::nullopt);   // parent < 2
    auto body = b.body;
    body[1] = -1;
    CHECK(attacking::child_sprint(b.m, body, 2, t, NOW) == std::nullopt);
}

// --- tail attack (spec 2026-10-07-tail-attack §2): find_tail and the sure test ---

namespace {
// A FakeCt for may_split: our length n, one dragon, limit 10.
FakeCt tail_ct(int n) { return FakeCt(12, 20, {5, 7}, n); }

// tail first (4,13) (4,12) (5,12) (5,11) (5,10) (5,9) (5,8) (5,7), head (5,7) facing north. A split of 2 cuts at
// the bend: the parent's tail (5,12) points S down an empty column, so no ray reaches the child (4,13) (4,12).
// E (id 11): head (3,13) right of the child's head, body (3,14) (3,15).
Board bend_with_enemy(int body_segments)
{
    auto b = board({{4, 13}, {4, 12}, {5, 12}, {5, 11}, {5, 10}, {5, 9}, {5, 8}, {5, 7}}, 12, 20);
    enemy_in_view(b.m, 3, 13, 11, 3);
    if (body_segments >= 1) enemy_body_in_view(b.m, 3, 14, 11);
    if (body_segments >= 2) enemy_body_in_view(b.m, 3, 15, 11);
    return b;
}
}  // namespace

PT_TEST(attacking__test_find_tail_smallest_k_by_the_ray)
{
    auto b = tall(6);   // tail (5, 12)
    FakeCt ct = tail_ct(6);
    const int t = enemy_in_view(b.m, 5, 13, 11, 3);
    const auto r = attacking::find_tail(ct, b.m, b.body, NOW);
    CHECK(r.has_value());
    CHECK_EQ(r->k, 2);
    CHECK_EQ(r->target, t);
    CHECK_EQ(r->enemy_id, 11);
    CHECK_EQ(r->route_mask, 1 << S);   // the parent's tail (5,10) points S at the child
    CHECK(!r->sure);                   // one segment in the window, not > 2
}

PT_TEST(attacking__test_find_tail_takes_the_next_k_when_the_smaller_cannot_reach)
{
    auto b = tall(6);
    FakeCt ct = tail_ct(6);
    enemy_in_view(b.m, 5, 14, 11, 3);   // two steps: length 2 can't pay
    const auto r = attacking::find_tail(ct, b.m, b.body, NOW);
    CHECK(r.has_value());
    CHECK_EQ(r->k, 3);
}

PT_TEST(attacking__test_find_tail_payoff)
{
    // tall(8): tail (5,14); E three steps away at (5,17). k = 2, 3 can't reach; k = 4 hits at a' = 3, k = 5 at 5,
    // k = 6 at 6. b = 1: 1 + 1 + 2 - 4 = 0, 1 + 1 + 3 - 5 = 0, 1 + 1 + 3 - 6 < 0: none. b = 2: k = 4 (2 + 1 + 2 - 4 = 1).
    auto b = tall(8);
    FakeCt ct = tail_ct(8);
    enemy_in_view(b.m, 5, 17, 11, 1);
    CHECK(attacking::find_tail(ct, b.m, b.body, NOW) == std::nullopt);
    enemy_length::enemies.table.set(11, {NOW, false, 2});
    const auto r = attacking::find_tail(ct, b.m, b.body, NOW);
    CHECK(r.has_value());
    CHECK_EQ(r->k, 4);
}

PT_TEST(attacking__test_find_tail_longer_enemy_first_within_a_k)
{
    auto b = tall(6);
    FakeCt ct = tail_ct(6);
    enemy_in_view(b.m, 5, 13, 11, 3);
    const int w = enemy_in_view(b.m, 4, 12, 12, 6);
    const auto r = attacking::find_tail(ct, b.m, b.body, NOW);
    CHECK(r.has_value());
    CHECK_EQ(r->k, 2);
    CHECK_EQ(r->target, w);
    CHECK_EQ(r->enemy_id, 12);
}

PT_TEST(attacking__test_find_tail_sure_route_when_no_ray)
{
    auto b = bend_with_enemy(2);   // E: 3 segments in the child's window > k = 2
    FakeCt ct = tail_ct(8);
    const auto r = attacking::find_tail(ct, b.m, b.body, NOW);
    CHECK(r.has_value());
    CHECK_EQ(r->k, 2);
    CHECK_EQ(r->route_mask, 0);
    CHECK(r->sure);
}

PT_TEST(attacking__test_find_tail_not_sure_then_the_next_k_by_the_ray)
{
    // E with 2 segments (== k = 2): k = 2 is not sure and no ray reaches; k = 3 (child (4,13) (4,12) (5,12)) is
    // reached by the parent's tail ray from (5,11), pointing S
    {
        auto b = bend_with_enemy(1);
        FakeCt ct = tail_ct(8);
        const auto r = attacking::find_tail(ct, b.m, b.body, NOW);
        CHECK(r.has_value());
        CHECK_EQ(r->k, 3);
        // S: the parent's tail ray; N: the head's ray wraps round the 20-high board to the child's tile (5,12)
        CHECK_EQ(r->route_mask, (1 << S) | (1 << N));
        CHECK(!r->sure);
    }
    pt::reset();
    // fog in the child's window that is no E tile is simply not counted: E's 3 seen segments > k = 2, still sure
    // (spec §2.4, relaxed rule)
    auto b = bend_with_enemy(2);
    b.m.last_seen[static_cast<std::size_t>(b.m.idx(7, 16))] = -1;
    FakeCt ct = tail_ct(8);
    const auto r = attacking::find_tail(ct, b.m, b.body, NOW);
    CHECK(r.has_value());
    CHECK_EQ(r->k, 2);
    CHECK_EQ(r->route_mask, 0);
    CHECK(r->sure);
}

PT_TEST(attacking__test_find_tail_far_enemy_is_skipped_early)
{
    // tall(6): old tail (5,12). E's head (5,18) is 6 steps away, its nearest neighbour (5,17) 5 > SPRINT_ATTACK_MAX_STEPS
    // - 1: the reach prefilter drops it (no k can reach). A near second E (below) is still found.
    auto b = tall(6);
    FakeCt ct = tail_ct(6);
    enemy_in_view(b.m, 5, 18, 11, 3);
    CHECK(attacking::find_tail(ct, b.m, b.body, NOW) == std::nullopt);
    enemy_in_view(b.m, 5, 14, 12, 3);   // a second, near E (two steps: k = 3)
    const auto r = attacking::find_tail(ct, b.m, b.body, NOW);
    CHECK(r.has_value());
    CHECK_EQ(r->enemy_id, 12);
}

PT_TEST(attacking__test_find_tail_off_cases)
{
    {
        auto b = tall(6);
        FakeCt ct = tail_ct(6);
        enemy_in_view(b.m, 5, 13, 11, 3);
        ct.unit_count = 9;   // may_split keeps the last slot: 9 < 10 - 1 is false
        CHECK(attacking::find_tail(ct, b.m, b.body, NOW) == std::nullopt);
        ct.unit_count = 1;
        hp::TAIL_ATTACK = false;
        CHECK(attacking::find_tail(ct, b.m, b.body, NOW) == std::nullopt);
        hp::TAIL_ATTACK = true;
        enemy_length::enemies.table.erase(11);   // no length record
        CHECK(attacking::find_tail(ct, b.m, b.body, NOW) == std::nullopt);
    }
    pt::reset();
    auto b = tall(3);   // L < 4: no k
    FakeCt ct = tail_ct(3);
    enemy_in_view(b.m, 5, 10, 11, 3);
    CHECK(attacking::find_tail(ct, b.m, b.body, NOW) == std::nullopt);
}

PT_TEST(attacking__test_child_sure_counts_each_tile_once_on_a_small_map)
{
    // 5 x 5: the 7 x 7 window wraps onto the whole board; E's 3 tiles count 3 times in the raw 49, once each here
    Board b{see_all(blank(5, 5, NOW)), {}};
    b.m.my_team = 0;
    enemy_in_view(b.m, 1, 1, 11, 3);
    enemy_body_in_view(b.m, 1, 2, 11);
    enemy_body_in_view(b.m, 1, 3, 11);
    const int c = b.m.idx(3, 3);
    CHECK(attacking::child_sure(b.m, c, 11, 2, NOW));    // 3 > 2
    CHECK(!attacking::child_sure(b.m, c, 11, 3, NOW));   // 3 > 3 is false
    CHECK(!attacking::child_sure(b.m, c, 12, 1, NOW));   // another id: no head in the window
}

PT_TEST(attacking__test_child_sure_with_only_the_parent_head_box_seen)
{
    // 12 x 20; the parent's head (6,6): only its 7 x 7 box (x 3..9, y 3..9) is seen this turn. The child's head
    // (the old tail) (5,8): window x 2..8, y 5..11, which reaches past the box.
    Board b{blank(12, 20, NOW), {}};
    b.m.my_team = 0;
    b.m.last_seen.assign(static_cast<std::size_t>(b.m.n), -1);   // blank() sees everything: unsee, then the box
    for (int y = 3; y <= 9; ++y)
        for (int x = 3; x <= 9; ++x) b.m.last_seen[static_cast<std::size_t>(b.m.idx(x, y))] = NOW;
    const int c = b.m.idx(5, 8);
    enemy_in_view(b.m, 6, 8, 11, 3);   // E's head, in both boxes
    enemy_body_in_view(b.m, 6, 9, 11);
    CHECK(!attacking::child_sure(b.m, c, 11, 2, NOW));   // 2 tiles seen, not > 2
    enemy_body_in_view(b.m, 7, 9, 11);
    CHECK(attacking::child_sure(b.m, c, 11, 2, NOW));    // 3 seen > 2 although most of the window is unseen
    CHECK(!attacking::child_sure(b.m, c, 11, 3, NOW));
    // a segment outside the parent's box (last_seen != NOW) is not counted
    enemy_body_in_view(b.m, 6, 10, 11);
    b.m.last_seen[static_cast<std::size_t>(b.m.idx(6, 10))] = NOW - 1;
    CHECK(!attacking::child_sure(b.m, c, 11, 3, NOW));
    // E's head unseen this turn: false whatever the count
    b.m.last_seen[static_cast<std::size_t>(b.m.idx(6, 8))] = NOW - 1;
    CHECK(!attacking::child_sure(b.m, c, 11, 1, NOW));
}

PT_TEST(attacking__test_enemy_head_by_id)
{
    auto b = tall(6);
    const int t = enemy_in_view(b.m, 5, 13, 11, 3);
    enemy_body_in_view(b.m, 5, 14, 11);
    CHECK_EQ(attacking::enemy_head(b.m, 11, NOW), t);
    CHECK_EQ(attacking::enemy_head(b.m, 12, NOW), -1);
    CHECK_EQ(attacking::enemy_head(b.m, 11, NOW + 1), -1);   // seen last round only
}
