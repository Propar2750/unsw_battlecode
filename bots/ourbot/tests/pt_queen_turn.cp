// Port of v22 tests/test_queen_turn.py (33 tests; 31 ported, 2 not ported: see NOT_PORTED).
// The Python fixture's `queen_turn._first = False; queen_turn._load_rest()` has no C++ counterpart (issue #9:
// no first-turn state); the rest of it is pt::reset().
#include "actions.hpp"
#include "certaintrap.hpp"
#include "check.hh"
#include "communication.hpp"
#include "config.hpp"
#include "enemy_length.hpp"
#include "fallback.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "queen_turn.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
#include "splitting.hpp"
#include "stay.hpp"
#include <optional>
#include <set>
#include <string>
#include <variant>
#include <vector>

using namespace pt;

namespace {
const int NOW = 5;

struct Setup {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
};

// test_queen_turn.py setup: a queen (id 0) with body_xys (head first), no spawn tiles, seen in round now.
// box: tiles walled in by kelp; kelp: extra (x, y, d) kelp edges. Both are set before the first Map.update.
Setup setup(int w, int h, const std::vector<XY>& body_xys, const std::optional<std::vector<XY>>& box = std::nullopt,
            const std::set<XYD>& kelp = {}, int now = NOW)
{
    Setup s{FakeCt(w, h, body_xys.at(0), 3, 0, Team::A, D::NORTH, -1), mapping::Map(w, h), selfbody::SelfBody()};
    s.ct.set_body(body_xys);
    s.ct.kelp.insert(kelp.begin(), kelp.end());
    if (box) {
        const std::set<XY> inside(box->begin(), box->end());
        for (const auto& [x, y] : inside)
            for (int d = 0; d < 4; ++d)
                if (!inside.count({((x + OFF[d].first) % w + w) % w, ((y + OFF[d].second) % h + h) % h}))
                    s.ct.kelp.insert({x, y, d});
    }
    s.m.update(s.ct, now);
    s.body.update(s.ct, s.m);
    enemy_length::enemies.update(s.ct, s.m);
    return s;
}

// no_rule_split: Python patches splitting.decide to return 0. C++ has no seam, so the real decide is made to
// return 0 on the same board: SPLIT_UNTIL_ROUND = 0 fails its first round test, before any DEBUG line (as the
// patch). SPLIT_UNTIL_ROUND is read by decide only.
void no_rule_split() { hp::SPLIT_UNTIL_ROUND = 0; }

int spawn_tile(mapping::Map& m, int x, int y, int rnd)
{
    const int i = m.idx(x, y);
    m.pearl_tiles.insert(i);
    m.next_spawn.at(static_cast<std::size_t>(i)) = rnd;
    return i;
}

bool any_split(const Strs& sent)
{
    for (const auto& c : sent)
        if (startswith(c, "SPLIT")) return true;
    return false;
}

const std::vector<XY> QUEEN4 = {{10, 10}, {10, 11}, {10, 12}, {10, 13}};   // length 4 at round 5: rule 1 splits 2
const std::vector<XY> BODY3 = {{10, 10}, {10, 11}, {10, 12}};
}  // namespace

// NOT PORTED: test_defense_goes_first (see docs/specs/port-pytests/NOT_PORTED.md)

PT_TEST(queen_turn__test_pearl_before_exploring)
{
    hp::ROUTES = false;
    auto [ct, m, body] = setup(20, 20, BODY3);
    ct.pearls.insert({10, 8});
    m.update(ct, NOW);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "pearl");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));   // length 3: one free step
}

PT_TEST(queen_turn__41_remembered_pearl_sends_its_plan)
{
    // #41 (not in v22; spec 2026-10-06-sprint-checks-41 §7): the remembered search hands its plan to the pearl block
    // too (one TurnPlan for both searches). Routes off; one pearl 9 N, out of view, seen 2 rounds ago.
    hp::ROUTES = false;
    auto [ct, m, body] = setup(20, 20, BODY3);
    const int far = m.idx(10, 1);
    m.pearl[static_cast<std::size_t>(far)] = 1;
    m.pearl_tiles.insert(far);
    m.last_seen[static_cast<std::size_t>(far)] = NOW - 2;
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "pearl");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(queen_turn__test_route_when_routes_on)
{
    auto [ct, m, body] = setup(20, 20, BODY3);
    ct.pearls.insert({10, 8});
    m.update(ct, NOW);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "route");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(queen_turn__test_explores_when_no_pearl)
{
    auto [ct, m, body] = setup(20, 20, BODY3);   // tiles beyond the 7x7 view are unseen
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "explore");
    CHECK_EQ(ct.sent.size(), 1u);
}

PT_TEST(queen_turn__test_idle_with_nothing_to_do_takes_a_safe_step)
{
    // no pearl, nothing to explore, no pearl tile: she just keeps moving, heading first
    hp::EXPLORE = false;
    config::DEBUG = true;
    auto [ct, m, body] = setup(20, 20, BODY3);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "idle");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    CHECK(!ct.logs.empty());
    if (!ct.logs.empty()) CHECK_EQ(ct.logs.back(), "IDLE " + std::to_string(NOW) + " " + std::to_string(N));
}

PT_TEST(queen_turn__test_idle_never_takes_a_self_trapping_step)
{
    // north is a one-tile pocket (kelp all round it): a dead end, so she turns right instead
    hp::EXPLORE = false;
    const std::set<XYD> pocket = {{10, 9, N}, {10, 9, E}, {10, 9, W}};
    auto [ct, m, body] = setup(20, 20, BODY3, std::nullopt, pocket);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "idle");
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
}

PT_TEST(queen_turn__test_idle_keeps_off_a_pearl_tile_before_its_spawn)
{
    hp::EXPLORE = false;
    auto [ct, m, body] = setup(20, 20, BODY3);
    spawn_tile(m, 10, 9, NOW + 10);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "idle");
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
}

PT_TEST(queen_turn__test_idle_takes_the_pearl_tile_when_it_is_the_only_safe_step)
{
    hp::EXPLORE = false;
    const std::set<XYD> sides = {{10, 10, E}, {10, 10, W}};   // only north is legal
    auto [ct, m, body] = setup(20, 20, BODY3, std::nullopt, sides);
    spawn_tile(m, 10, 9, NOW + 10);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "idle");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(queen_turn__test_general_fallback_moves_rather_than_splits)
{
    // length 4 facing east into a dead end: her room check fails, but with no enemy around
    // the general fallback moves (user 2026-10-02: move before splitting)
    config::DEBUG = true;
    no_rule_split();
    std::vector<XY> dead_end;   // 1-wide corridor x=8..12, closed at both ends
    for (int x = 8; x < 13; ++x) dead_end.push_back({x, 9});
    auto [ct, m, body] = setup(20, 20, {{11, 9}, {10, 9}, {9, 9}, {8, 9}}, dead_end);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "fallback");
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
}

PT_TEST(queen_turn__test_runs_with_the_least_risky_move_when_every_step_is_in_enemy_reach)
{
    // Python patches fallback.fallback_dir to return SPLIT on an empty board. No C++ seam: the real
    // fallback_dir returns SPLIT here because an enemy head (12, 8), sure length 8 (2 free steps, then paid),
    // reaches all three of her steps (10, 9), (9, 10), (11, 10). Python passes on this board too.
    config::DEBUG = true;
    auto [ct, m, body] = setup(20, 20, QUEEN4);
    ct.place({{12, 8}, {13, 8}}, 9, Team::B);
    m.update(ct, NOW);
    enemy_length::enemies.update(ct, m);
    enemy_length::enemies.table.set(9, {NOW, true, 8});
    CHECK_EQ(fallback::fallback_dir(m, body.tiles, m.idx(10, 10), NOW, N, true, policy::QUEEN), fallback::SPLIT);
    CHECK_EQ(queen_turn::_fallback(ct, m, body.tiles, m.idx(10, 10), NOW, N), "risky");
    CHECK(!ct.logs.empty() && startswith(ct.logs.back(), "QUEEN fallback 5 risky"));
}

PT_TEST(queen_turn__test_splits_only_when_no_step_is_legal)
{
    config::DEBUG = true;
    no_rule_split();
    const std::set<XYD> box = {{10, 10, N}, {10, 10, E}, {10, 10, W}};   // kelp on three sides, neck south
    auto [ct, m, body] = setup(20, 20, QUEEN4, std::nullopt, box);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK(!ct.logs.empty() && ct.logs.back() == "QUEEN fallback 5 split 2 4");
}

// #34 §3: boxed by kelp and her own body (certain death), a length-6 queen splits off all but 2, and the
// fallback's DEBUG line logs the k actually split (was hp::QUEEN_FALLBACK_SPLIT whatever was sent)
PT_TEST(queen_turn__test_certain_death_splits_all_but_2_and_logs_that_k)
{
    config::DEBUG = true;
    no_rule_split();
    const std::set<XYD> box = {{10, 10, N}, {10, 10, E}, {10, 10, W}};
    auto [ct, m, body] = setup(20, 20, {{10, 10}, {10, 11}, {10, 12}, {10, 13}, {10, 14}, {10, 15}}, std::nullopt, box);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 4"}));
    CHECK(!ct.logs.empty() && ct.logs.back() == "QUEEN fallback 5 split 4 6");
}

// --- fallback escape split (spec docs/specs/2026-10-08-queen-fallback-escape-split.md, match 1470495) ---

namespace {
// A length-6 queen coiled at (10, 10) facing N: neck (10, 11) S, own segment 3 (11, 10) E, ally 7's head (9, 10)
// W, so N (10, 9) is her only step. N is a 1-wide kelp corridor (10, 9)..(10, 7), closed at the top when sealed
// (certain death), else open to (10, 6). Her tail (12, 9) is the child's head; tail_boxed walls its free sides.
// The team is at unit_limit - 1 (spec 2026-10-09-queen-stay): the stay may not take the last slot, while the escape
// split may. With a free slot fallback_dir answers STAY on every coil (N is not ROOM at either tier, and with ally 7
// gone staying is ROOM); since §S3 revision 3 the escape split still goes first on a certain-death step with k > 0
// (queen_turn__fallback_escape_split_beats_the_stay), but the no-k and not-certain-death coils would stay, so the
// last slot keeps these tests on the step they check.
Setup coil(bool sealed, bool tail_boxed)
{
    std::set<XYD> kelp = {{10, 9, E}, {10, 9, W}, {10, 8, E}, {10, 8, W}, {10, 7, E}, {10, 7, W}};
    if (sealed) kelp.insert({10, 7, N});
    if (tail_boxed) kelp.insert({{12, 9, N}, {12, 9, E}, {12, 9, W}});
    no_rule_split();
    Setup s = setup(20, 20, {{10, 10}, {10, 11}, {11, 11}, {11, 10}, {12, 10}, {12, 9}}, std::nullopt, kelp);
    s.ct.place({{9, 10}, {8, 10}}, 7, Team::A);
    s.ct.unit_count = s.ct.unit_limit - 1;
    s.m.update(s.ct, NOW);
    return s;
}
}  // namespace

PT_TEST(queen_turn__test_fallback_certain_death_step_takes_the_escape_split)
{
    config::DEBUG = true;
    auto [ct, m, body] = coil(true, false);
    CHECK(certaintrap::tiles(m, NOW)[static_cast<std::size_t>(m.idx(10, 9))]);
    CHECK_EQ(queen_turn::_fallback(ct, m, body.tiles, m.idx(10, 10), NOW, N), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 3"}));   // k = L - i = 6 - 3: the child's first step frees (11, 10)
    CHECK(!ct.logs.empty() && ct.logs.back() == "QUEEN fallback 5 escape 3 6");
    CHECK(intel::board.distress.has_value() && intel::board.distress->id == 7);   // _trapped's distress call
}

PT_TEST(queen_turn__test_fallback_certain_death_step_without_escape_k_steps)
{
    auto [ct, m, body] = coil(true, true);   // the child would have no free step: escape_split = 0
    CHECK(certaintrap::tiles(m, NOW)[static_cast<std::size_t>(m.idx(10, 9))]);
    CHECK_EQ(movement::escape_split(m, m.idx(10, 10), NOW, 6), 0);
    CHECK_EQ(queen_turn::_fallback(ct, m, body.tiles, m.idx(10, 10), NOW, N), "fallback");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(queen_turn__test_fallback_step_not_certain_death_steps)
{
    auto [ct, m, body] = coil(false, false);   // corridor open at the top: escape k exists but is not used
    CHECK(!certaintrap::tiles(m, NOW)[static_cast<std::size_t>(m.idx(10, 9))]);
    CHECK_EQ(movement::escape_split(m, m.idx(10, 10), NOW, 6), 3);
    CHECK_EQ(queen_turn::_fallback(ct, m, body.tiles, m.idx(10, 10), NOW, N), "fallback");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(queen_turn__test_fallback_certain_death_step_with_no_split_allowed_steps)
{
    auto [ct, m, body] = coil(true, false);
    ct.unit_count = ct.unit_limit;   // team full: may_split is false even with the queen's last slot
    CHECK_EQ(movement::escape_split(m, m.idx(10, 10), NOW, 6), 3);
    CHECK_EQ(queen_turn::_fallback(ct, m, body.tiles, m.idx(10, 10), NOW, N), "fallback");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

// C++ only (spec 2026-10-09-queen-stay §S3 revision 3): with a free slot, the coil's sealed corridor is a DEAD_END at
// both tiers and staying is ROOM once ally 7 (W) is gone, so fallback_dir answers STAY; but the step she would take
// without the stay, N, is certain death with an escape k (3): the escape split goes first, the stay is not taken.
PT_TEST(queen_turn__fallback_escape_split_beats_the_stay)
{
    config::DEBUG = true;
    auto [ct, m, body] = coil(true, false);
    ct.unit_count = 1;
    const int head = m.idx(10, 10);
    const auto allies = stay::allies_next_to(ct, m, head, NOW);
    int side = -1;
    CHECK_EQ(fallback::fallback_dir(m, body.tiles, head, NOW, N, true, policy::QUEEN, &allies, &side), fallback::STAY);
    CHECK_EQ(queen_turn::_fallback(ct, m, body.tiles, head, NOW, N), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 3"}));
    CHECK(!ct.logs.empty() && ct.logs.back() == "QUEEN fallback 5 escape 3 6");
    CHECK(intel::board.distress.has_value() && intel::board.distress->id == 7);   // today's now % n pick
}

// C++ only (§S3 revision 3): the step is certain death but the escape split has no k (the child boxed in): she stays.
PT_TEST(queen_turn__fallback_certain_death_step_without_escape_k_stays)
{
    auto [ct, m, body] = coil(true, true);
    ct.unit_count = 1;
    CHECK(certaintrap::tiles(m, NOW)[static_cast<std::size_t>(m.idx(10, 9))]);
    CHECK_EQ(movement::escape_split(m, m.idx(10, 10), NOW, 6), 0);
    CHECK_EQ(queen_turn::_fallback(ct, m, body.tiles, m.idx(10, 10), NOW, N), "stay");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK(intel::board.distress.has_value() && intel::board.distress->id == 7 && intel::board.distress->side == W);
}

// --- the stay in the fallback (spec docs/specs/2026-10-09-queen-stay.md §S3, C++ only) ---

namespace {
// 1508108 r385's shape at (10, 10): the queen 4 long in a 1-wide column (10, 10..13) facing N, N (10, 9) a 1-tile
// dead end, E kelp, S her neck; W ally 7 on (9, 10) (head) and (8, 10), the only way into a walled 21-tile area
// (7..9, 7..13), all in view. N is a DEAD_END at both tiers; with 7 gone, staying is ROOM. loop: N is instead a
// 2x2 pocket (10..11, 8..9), still a DEAD_END but a loop, so (10, 9) is not a certaintrap tile.
Setup stay_corner(bool loop = false)
{
    std::vector<XY> box{{10, 9}, {10, 10}, {10, 11}, {10, 12}, {10, 13}};
    for (int x = 7; x < 10; ++x)
        for (int y = 7; y < 14; ++y) box.push_back({x, y});
    std::set<XYD> walls = {{10, 9, W}, {10, 11, W}, {10, 12, W}, {10, 13, W}};   // column apart from the area
    if (loop) {
        box.insert(box.end(), {{10, 8}, {11, 8}, {11, 9}});
        walls.insert({10, 8, W});
    }
    no_rule_split();
    Setup s = setup(20, 20, QUEEN4, box, walls);
    s.ct.place({{9, 10}, {8, 10}}, 7, Team::A);
    s.m.update(s.ct, NOW);
    return s;
}
}  // namespace

PT_TEST(queen_turn__fallback_stay_splits_2_and_calls_distress_on_the_named_ally)
{
    config::DEBUG = true;
    auto [ct, m, body] = stay_corner();
    CHECK_EQ(queen_turn::_fallback(ct, m, body.tiles, m.idx(10, 10), NOW, N), "stay");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK(intel::board.distress.has_value() && intel::board.distress->id == 7 && intel::board.distress->side == W);
    CHECK(!ct.logs.empty() && ct.logs.back() == "QUEEN stay 5 fallback 4 3");
}

// §S3 revision 3: the stay is available and the step she would take without it (N, into the loop pocket) is a
// DEAD_END but not certain death: no escape split is asked, she stays.
PT_TEST(queen_turn__fallback_stay_when_the_step_is_not_certain_death)
{
    auto [ct, m, body] = stay_corner(true);
    const int head = m.idx(10, 10);
    CHECK(!certaintrap::tiles(m, NOW)[static_cast<std::size_t>(m.idx(10, 9))]);
    CHECK_EQ(fallback::fallback_dir(m, body.tiles, head, NOW, N, true, policy::QUEEN), N);
    CHECK_EQ(queen_turn::_fallback(ct, m, body.tiles, head, NOW, N), "stay");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK(intel::board.distress.has_value() && intel::board.distress->id == 7 && intel::board.distress->side == W);
}

PT_TEST(queen_turn__fallback_no_stay_in_the_last_slot_or_at_length_3)
{
    {
        auto [ct, m, body] = stay_corner();
        ct.unit_count = ct.unit_limit - 1;   // the last slot is the trapped / escape split's: she steps
        CHECK_EQ(queen_turn::_fallback(ct, m, body.tiles, m.idx(10, 10), NOW, N), "fallback");
        CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
        CHECK(!intel::board.distress.has_value());
    }
    pt::reset();
    {
        auto [ct, m, body] = stay_corner();
        ct.length = 3;                        // stay::can reads the turn-start length
        CHECK_EQ(queen_turn::_fallback(ct, m, body.tiles, m.idx(10, 10), NOW, N), "fallback");
        CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    }
}

PT_TEST(queen_turn__test_least_risky_avoids_an_enemy_head_in_reach)
{
    // length 3 in a 1-tall corridor y=9, x=7..13, head (10, 9) facing N into kelp; W and E are legal
    std::vector<XY> corridor;
    for (int x = 7; x < 14; ++x) corridor.push_back({x, 9});
    corridor.push_back({10, 10});
    corridor.push_back({10, 11});
    auto [ct, m, body] = setup(20, 20, {{10, 9}, {10, 10}, {10, 11}}, corridor);
    ct.place({{13, 9}, {14, 9}}, 9, Team::B);   // enemy head 2 east of the E step
    m.update(ct, NOW);
    enemy_length::enemies.update(ct, m);
    enemy_length::enemies.table.set(9, {NOW, true, 6});   // 2 free steps: reaches (11, 9)
    CHECK_EQ(queen_turn::_least_risky(m, body.tiles, m.idx(10, 9), NOW), W);
}

PT_TEST(queen_turn__test_nothing_legal_sends_nothing_and_never_trades)
{
    // head (10, 9): kelp N, W, E; south is our neck; an enemy head would be the only "move"
    auto [ct, m, body] = setup(20, 20, {{10, 9}, {10, 10}, {10, 11}}, std::vector<XY>{{10, 9}, {10, 10}, {10, 11}});
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "none");
    CHECK_EQ(ct.sent, Strs{});
}

PT_TEST(queen_turn__test_queen_turn_never_moves_into_an_adjacent_enemy_head)
{
    const std::vector<XY> box = {{10, 9}, {10, 10}, {10, 11}, {10, 8}};
    auto [ct, m, body] = setup(20, 20, {{10, 9}, {10, 10}, {10, 11}}, box);
    ct.place({{10, 8}, {11, 8}}, 9, Team::B);   // enemy head right in front
    m.update(ct, NOW);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "none");
    CHECK_EQ(ct.sent, Strs{});
}

// #9: rewritten. Python set _first = True and expected the cheap first turn ("first", MOVE W). The first
// turn now runs the normal chain: the route step takes the adjacent pearl.
PT_TEST(queen_turn__test_queens_first_turn_is_cheap_and_takes_an_adjacent_pearl)
{
    auto [ct, m, body] = setup(20, 20, BODY3);
    ct.pearls.insert({9, 10});
    m.update(ct, NOW);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "route");
    CHECK_EQ(ct.sent, (Strs{"MOVE W"}));
}

// #9: rewritten. Python's first turn split only with no legal step. The first turn now runs the normal
// chain: at length 4 in round 5 step 1b splits (the box makes no difference), still SPLIT 2.
PT_TEST(queen_turn__test_queens_first_turn_splits_only_with_no_legal_step)
{
    config::DEBUG = true;
    const std::set<XYD> box = {{10, 10, N}, {10, 10, E}, {10, 10, W}};
    auto [ct, m, body] = setup(20, 20, QUEEN4, std::nullopt, box);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK(!ct.logs.empty() && ct.logs.back() == "QUEEN split 5 2 4");   // step 1b, not the fallback
}

// --- trapped: split, and the distress call (spec docs/specs/2026-10-02-distress.md) ---

namespace {
// The id the queen's distress call names (spec 2026-10-07-queen-room-tiers-distress A2: one ally), or -1 for none.
int called() { return intel::board.distress ? intel::board.distress->id : -1; }
}  // namespace

PT_TEST(queen_turn__test_trapped_by_a_friendly_splits_and_calls_distress_on_it)
{
    no_rule_split();
    // head (10, 10): kelp N and W, neck south, our dragon 7's body east
    const std::set<XYD> kelp = {{10, 10, N}, {10, 10, W}};
    auto [ct, m, body] = setup(20, 20, QUEEN4, std::nullopt, kelp);
    ct.place({{11, 9}, {11, 10}, {12, 10}}, 7, Team::A);
    m.update(ct, NOW);
    intel::board.update(ct, m, NOW, policy::QUEEN);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK_EQ(called(), 7);
    body.predict(ct, m);
    ct.sent.clear();
    intel::board.send(ct, m, body, NOW, policy::QUEEN);
    std::set<std::uint64_t> words;
    for (const auto& x : ct.sent) words.insert(std::stoull(split(x).at(2)));
    CHECK(ct.sent.size() == 4u && words.size() == 1u);
    if (words.size() == 1u) {
        const auto dec = communication::decode(*words.begin());
        CHECK(dec.has_value());
        if (dec) {
            CHECK_EQ(static_cast<int>(dec->index()) + 1, communication::TYPE_DISTRESS);
            if (const auto* msg = std::get_if<communication::DistressMsg>(&*dec)) {
                CHECK_EQ(msg->id, 7);                                   // ally 7's (11, 10) is her east side
                CHECK_EQ(std::make_tuple(msg->qx, msg->qy, msg->side), std::make_tuple(10, 10, 1));
            }
        }
    }
}

PT_TEST(queen_turn__test_trapped_by_enemies_only_splits_without_distress)
{
    no_rule_split();
    const std::set<XYD> kelp = {{10, 10, N}, {10, 10, W}};
    auto [ct, m, body] = setup(20, 20, QUEEN4, std::nullopt, kelp);
    ct.place({{11, 10}, {12, 10}}, 9, Team::B);
    m.update(ct, NOW);
    intel::board.update(ct, m, NOW, policy::QUEEN);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK_EQ(called(), -1);
}

// #9: the first turn runs the normal chain: at length 4 in round 5 step 1b splits first (her tile is safe
// from enemies), still SPLIT 2. Boxed in (no legal step), step 1b also makes trapped's distress call
// (spec docs/specs/2026-10-04-queen-ally-distress.md), so distress names the ally, as in Python.
PT_TEST(queen_turn__test_first_turn_trapped_by_a_friendly_calls_distress)
{
    const std::set<XYD> kelp = {{10, 10, N}, {10, 10, W}};
    auto [ct, m, body] = setup(20, 20, QUEEN4, std::nullopt, kelp);
    ct.place({{11, 10}, {12, 10}}, 7, Team::A);   // ally head facing west into hers
    m.update(ct, NOW);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK_EQ(called(), 7);
}

// Not in Python (spec docs/specs/2026-10-04-queen-ally-distress.md): the same box on a later turn, her body
// predicted from last turn's MOVE N. Step 1b splits and calls distress on the ally, once.
PT_TEST(queen_turn__test_later_turn_trapped_by_a_friendly_calls_distress)
{
    config::DEBUG = true;
    const std::set<XYD> kelp = {{10, 10, N}, {10, 10, W}};
    auto [ct, m, body] = setup(20, 20, {{10, 11}, {10, 12}, {10, 13}, {10, 14}}, std::nullopt, kelp, NOW - 1);
    actions::move(ct, D::NORTH);
    body.predict(ct, m);
    CHECK(body.predicted.has_value());
    ct.set_body(QUEEN4);                           // the engine applies MOVE N
    ct.place({{11, 10}, {12, 10}}, 7, Team::A);   // ally head facing west into hers
    m.update(ct, NOW);
    body.update(ct, m);
    enemy_length::enemies.update(ct, m);
    intel::board.update(ct, m, NOW, policy::QUEEN);
    CHECK_EQ(body.tiles, (std::vector<int>{m.idx(10, 13), m.idx(10, 12), m.idx(10, 11), m.idx(10, 10)}));
    ct.sent.clear();
    ct.logs.clear();
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK(!ct.logs.empty() && ct.logs.back() == "QUEEN split 5 2 4");   // step 1b, not movement::trapped
    CHECK_EQ(called(), 7);
}

PT_TEST(queen_turn__test_no_split_possible_means_no_distress)
{
    const std::set<XYD> kelp = {{10, 10, N}, {10, 10, W}};
    auto [ct, m, body] = setup(20, 20, BODY3, std::nullopt, kelp);   // length 3: can't split 2
    ct.place({{11, 10}, {12, 10}}, 7, Team::A);
    m.update(ct, NOW);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "none");
    CHECK(ct.sent.empty() && called() == -1);
}

// --- step 1b: she splits by the normal rules (spec docs/specs/2026-10-02-queen-split.md) ---

PT_TEST(queen_turn__test_splits_by_the_normal_rules_when_her_tile_is_safe)
{
    config::DEBUG = true;
    auto [ct, m, body] = setup(20, 20, QUEEN4);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK(!ct.logs.empty() && ct.logs.back() == "QUEEN split " + std::to_string(NOW) + " 2 4");
}

PT_TEST(queen_turn__test_no_split_when_decide_says_no)
{
    auto [ct, m, body] = setup(20, 20, BODY3);   // length 3: no rule splits
    CHECK(queen_turn::execute_turn(ct, m, body, NOW) != "split");
    CHECK(!any_split(ct.sent));
}

PT_TEST(queen_turn__test_no_split_when_an_enemy_in_view_can_reach_her_tile)
{
    // Python patches defense.defend to return False ("the guard alone") with the enemy head 2 east of hers.
    // No C++ seam, and the real defend acts on that board. So a board where the real defend returns False:
    // enemy head (11, 12), sure length 6, in a kelp pocket whose only way out is west onto (10, 12). Her
    // whole body blocks it (defense: nothing flagged), but after a split of 2 (10, 12) is the child's and
    // the guard's body is tiles[2:], so the enemy reaches her tile through it. Python passes on this board.
    const std::set<XYD> pocket = {{11, 12, N}, {11, 12, E}, {11, 13, E}, {11, 13, S}, {11, 13, W}};
    auto [ct, m, body] = setup(20, 20, QUEEN4, std::nullopt, pocket);
    ct.place({{11, 12}, {11, 13}}, 9, Team::B);
    m.update(ct, NOW);
    enemy_length::enemies.update(ct, m);
    enemy_length::enemies.table.set(9, {NOW, true, 6});
    CHECK(!queen_turn::_split_safe(m, body.tiles, m.idx(10, 10), 2, NOW));
    const std::string r = queen_turn::execute_turn(ct, m, body, NOW);
    CHECK(r != "defense");   // the real defend returned False on this board (the Python patch's value)
    CHECK(r != "split");
    CHECK(!any_split(ct.sent));
}

PT_TEST(queen_turn__test_split_when_the_enemy_in_view_cannot_reach_her_tile)
{
    // Python patches defense.defend to return False; the real defend returns False on this board.
    auto [ct, m, body] = setup(20, 20, QUEEN4);
    ct.place({{13, 10}, {13, 9}}, 9, Team::B);   // enemy head 3 east of hers
    m.update(ct, NOW);
    enemy_length::enemies.update(ct, m);
    enemy_length::enemies.table.set(9, {NOW, true, 2});   // 1 free step, can't pay more
    CHECK(queen_turn::_split_safe(m, body.tiles, m.idx(10, 10), 2, NOW));
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
}

PT_TEST(queen_turn__test_no_split_when_a_reported_enemy_could_see_her_tile)
{
    auto [ct, m, body] = setup(20, 20, QUEEN4);
    // injected 3 east: a real report never lies inside her 7x7 view (intel drops those), so
    // this only pins the guard's wiring to reported_danger
    intel::board.reported = {m.idx(13, 10)};
    CHECK(!queen_turn::_split_safe(m, body.tiles, m.idx(10, 10), 2, NOW));
    CHECK(queen_turn::execute_turn(ct, m, body, NOW) != "split");
    CHECK(!any_split(ct.sent));
}

PT_TEST(queen_turn__test_split_guard_checks_her_body_after_the_split)
{
    // the body enemy_check simulates (final_body of what it is given, plus idx = head) is
    // exactly her body after the split, tiles[k:]
    // Python spies on safety.enemy_check. No C++ seam: enemy_check's cache key holds its arguments (idx, body)
    // instead. With no enemy in view enemy_check returns before caching, so a far enemy is added in view
    // (head (7, 13), sure length 2: it can't reach her tile, so the answer is still True as in Python).
    auto [ct, m, body] = setup(20, 20, QUEEN4);
    ct.place({{7, 13}, {6, 13}}, 9, Team::B);
    m.update(ct, NOW);
    enemy_length::enemies.update(ct, m);
    enemy_length::enemies.table.set(9, {NOW, true, 2});
    safety::clear_cache();
    CHECK(queen_turn::_split_safe(m, body.tiles, m.idx(10, 10), 2, NOW));
    std::vector<std::vector<int>> seen;
    for (const auto& kv : safety::_enemy_cache) {
        const int idx = kv.first.idx;
        std::vector<int> b;
        for (int t : safety::final_body(kv.first.body, {idx}, m.pearl.at(static_cast<std::size_t>(idx)) != 0))
            if (t >= 0) b.push_back(t);
        seen.push_back(b);
    }
    CHECK_EQ(seen, (std::vector<std::vector<int>>{std::vector<int>(body.tiles.begin() + 2, body.tiles.end())}));
}

PT_TEST(queen_turn__test_split_guard_without_head_or_body_is_false)
{
    mapping::Map m(20, 20);
    CHECK(!queen_turn::_split_safe(m, {}, m.idx(10, 10), 2, NOW));
    CHECK(!queen_turn::_split_safe(m, {1, 2, 3, 4}, -1, 2, NOW));
}

// NOT PORTED: test_defense_acting_wins_over_the_split (see docs/specs/port-pytests/NOT_PORTED.md)

// --- step 1b's round cutoff (spec docs/specs/2026-10-03-split-rule-v2.md §2) ---

PT_TEST(queen_turn__test_strategic_split_until_round_74)
{
    config::DEBUG = true;
    const int last = hp::QUEEN_SPLIT_UNTIL_ROUND - 1;
    auto [ct, m, body] = setup(20, 20, QUEEN4, std::nullopt, {}, last);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, last), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK(!ct.logs.empty() && ct.logs.back() == "QUEEN split " + std::to_string(last) + " 2 4");
}

PT_TEST(queen_turn__test_no_strategic_split_from_round_75)
{
    // Python spies on splitting.decide to show step 1b never calls it. No C++ seam: with DEBUG on, decide on
    // this board (QUEEN4, round < SPLIT_UNTIL_ROUND) always logs "SPLIT rule1" or "SPLIT eat-first", so no
    // "SPLIT ..." log line means it was never called. The last call below shows decide does log here.
    config::DEBUG = true;
    const int cutoff = hp::QUEEN_SPLIT_UNTIL_ROUND;
    for (int now : {cutoff, 200}) {
        actions::take();
        safety::clear_cache();
        pathfinding::clear_cache();
        auto [ct, m, body] = setup(20, 20, QUEEN4, std::nullopt, {}, now);
        CHECK(queen_turn::execute_turn(ct, m, body, now) != "split");
        CHECK(!any_split(ct.sent));
        for (const auto& l : ct.logs) CHECK(!startswith(l, "SPLIT "));   // step 1b never asks decide
    }
    // a normal dragon at the same round still gets k = 2 from decide (the cutoff is the queen's)
    safety::clear_cache();
    pathfinding::clear_cache();
    auto [ct, m, body] = setup(20, 20, QUEEN4, std::nullopt, {}, cutoff);
    CHECK_EQ(splitting::decide(ct, m, body, cutoff, policy::NORMAL), 2);
    CHECK(!ct.logs.empty() && startswith(ct.logs.back(), "SPLIT rule1"));
}

PT_TEST(queen_turn__test_trapped_queen_still_splits_from_round_75)
{
    config::DEBUG = true;
    const int cutoff = hp::QUEEN_SPLIT_UNTIL_ROUND;
    const std::set<XYD> box = {{10, 10, N}, {10, 10, E}, {10, 10, W}};   // kelp on three sides, neck south
    auto [ct, m, body] = setup(20, 20, QUEEN4, std::nullopt, box, cutoff);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, cutoff), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK(!ct.logs.empty() && ct.logs.back() == "QUEEN fallback " + std::to_string(cutoff) + " split 2 4");   // 4.3
}

// #9: rewritten. Python's first turn never took the split step ("first", MOVE N). The first turn now runs the
// normal chain, step 1b included: at length 4 in round 5 she splits (#9 spec §3: the queen can split on
// round 0).
PT_TEST(queen_turn__test_first_turn_never_takes_the_split_step)
{
    auto [ct, m, body] = setup(20, 20, QUEEN4);
    CHECK_EQ(queen_turn::execute_turn(ct, m, body, NOW), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
}

// --- #34: _least_risky ranks a sure dead end below any enemy flag (spec docs/specs/2026-10-04-queen-death-34.md
// §1a). Boards are fully seen (trapboard); a sonar report flags a step for the queen with no enemy in view. ---

namespace {
void kelp_edge(mapping::Map& m, int x, int y, int d) { m.set_edge(m.idx(x, y), d, 2, -1); }

// A fully seen 20x20 board in round NOW; the queen, length 3, head (10, 9) facing N, neck south, kelp on her
// west side: N and E are her legal steps. Returns her body, tail first.
std::vector<int> risky_board(mapping::Map& m)
{
    see_all(m);
    kelp_edge(m, 10, 9, W);
    const std::vector<int> body = tiles(m, {{10, 11}, {10, 10}, {10, 9}});
    stamp_self(m, body);
    return body;
}

int raw_code(const mapping::Map& m, const std::vector<int>& body, int x, int y)
{
    return std::get<0>(safety::_safety(m, body, {m.idx(x, y)}, NOW, false, checks::Room::R1, policy::NORMAL));
}

bool flagged(const mapping::Map& m, const std::vector<int>& body, int x, int y)
{
    return safety::enemy_check(m, m.idx(x, y), NOW, body, checks::Enemy::E4);
}
}  // namespace

PT_TEST(queen_turn__test_least_risky_takes_a_flagged_room_step_over_a_clear_dead_end)
{
    mapping::Map m = blank(20, 20, NOW);
    const std::vector<int> body = risky_board(m);
    kelp_edge(m, 10, 8, N);   // N: a one-tile pocket
    kelp_edge(m, 10, 8, E);
    kelp_edge(m, 10, 8, W);
    intel::board.reported = {m.idx(14, 10)};   // 3 east of E's step, 4 steps on foot; 4 east of N's step
    CHECK_EQ(raw_code(m, body, 10, 8), safety::DEAD_END);
    CHECK_EQ(raw_code(m, body, 11, 9), safety::ROOM);
    CHECK(!flagged(m, body, 10, 8));
    CHECK(flagged(m, body, 11, 9));
    CHECK_EQ(queen_turn::_least_risky(m, body, m.idx(10, 9), NOW), E);   // was N: (False, 2) < (True, 0)
}

PT_TEST(queen_turn__test_least_risky_takes_a_clear_fog_step_over_a_flagged_room_one)
{
    // raw fog is not a sure dead end: clear fog still beats a flagged ROOM step (answer A)
    mapping::Map m = blank(20, 20, NOW);
    const std::vector<int> body = risky_board(m);
    kelp_edge(m, 10, 8, E);   // N: a two-tile corridor north ending in an unseen edge
    kelp_edge(m, 10, 8, W);
    kelp_edge(m, 10, 7, E);
    kelp_edge(m, 10, 7, W);
    m.set_edge(m.idx(10, 7), N, 0, -1);
    intel::board.reported = {m.idx(14, 10)};
    CHECK_EQ(raw_code(m, body, 10, 8), safety::UNCERTAIN_DEAD_END);
    CHECK_EQ(raw_code(m, body, 11, 9), safety::ROOM);
    CHECK(!flagged(m, body, 10, 8));
    CHECK(flagged(m, body, 11, 9));
    CHECK_EQ(queen_turn::_least_risky(m, body, m.idx(10, 9), NOW), N);
}

PT_TEST(queen_turn__test_least_risky_with_every_step_a_dead_end_takes_the_clear_one)
{
    mapping::Map m = blank(20, 20, NOW);
    const std::vector<int> body = risky_board(m);
    kelp_edge(m, 10, 8, N);   // N: a one-tile pocket
    kelp_edge(m, 10, 8, E);
    kelp_edge(m, 10, 8, W);
    for (int x = 11; x < 15; ++x) {   // E: a four-tile pocket, the reported enemy at its far end
        kelp_edge(m, x, 9, N);
        kelp_edge(m, x, 9, S);
    }
    kelp_edge(m, 14, 9, E);
    intel::board.reported = {m.idx(14, 9)};   // 4 east of N's step: only E is in its 7x7 box
    CHECK_EQ(raw_code(m, body, 10, 8), safety::DEAD_END);
    CHECK_EQ(raw_code(m, body, 11, 9), safety::DEAD_END);
    CHECK(!flagged(m, body, 10, 8));
    CHECK(flagged(m, body, 11, 9));
    CHECK_EQ(queen_turn::_least_risky(m, body, m.idx(10, 9), NOW), N);   // as before #34
}

PT_TEST(queen_turn__test_968480_cornered_queen_runs_past_a_far_report_not_into_the_dead_end)
{
    // ladder match 968480 round 379, on a 20x20 board: the queen, length 9, head (19, 1) facing E. A kelp
    // column runs down the east side of x = 19 (so E is kelp); W is her body. N (19, 0) is a one-tile dead end;
    // S (19, 2) has room. Sonar reported an enemy at (1, 5): Chebyshev 3 of S across the wrap, but 18 steps
    // away on foot past the kelp column. Before #34 she took N (clear, DEAD_END), split down to 2 and died.
    mapping::Map m = blank(20, 20, NOW);
    see_all(m);
    for (int y = 0; y < 20; ++y) kelp_edge(m, 19, y, E);
    kelp_edge(m, 19, 0, N);
    kelp_edge(m, 19, 0, W);
    std::vector<std::pair<int, int>> xys;
    for (int x = 11; x < 20; ++x) xys.push_back({x, 1});
    const std::vector<int> body = tiles(m, xys);
    stamp_self(m, body);
    intel::board.reported = {m.idx(1, 5)};
    FakeCt ct(20, 20, {19, 1}, 9, 0, Team::A, D::EAST, -1);
    config::DEBUG = true;
    // #34 §2: the report cannot reach S, so S is not flagged and the plain fallback takes it (with §1a alone S
    // was flagged and she reached it as "risky": flagged S beats the dead end)
    CHECK(!flagged(m, body, 19, 2));
    CHECK_EQ(queen_turn::_fallback(ct, m, body, m.idx(19, 1), NOW, E), "fallback");
    CHECK_EQ(ct.sent, (Strs{"MOVE S"}));
}

// --- early distress: her move this turn boxes her in (spec docs/specs/2026-10-05-queen-early-distress.md) ---

namespace {
// The sonar word type intel::board.send sends after this turn (predict first, as main does), or -1.
int sonar_type(Setup& s)
{
    s.body.predict(s.ct, s.m);
    s.ct.sent.clear();
    intel::board.send(s.ct, s.m, s.body, NOW, policy::QUEEN);
    if (s.ct.sent.empty()) return -1;
    const auto dec = communication::decode(std::stoull(split(s.ct.sent.front()).at(2)));
    return dec ? static_cast<int>(dec->index()) + 1 : -1;
}

// BODY3, head (10, 10) facing N: kelp E and W of her head, so N (10, 9) is her only step. At (10, 9): kelp N and
// W, and her neck S after the step; east_ally puts our dragon 7's body on (11, 9), else kelp there when east_kelp.
Setup pocket(bool east_ally, bool east_kelp)
{
    std::set<XYD> kelp = {{10, 10, E}, {10, 10, W}, {10, 9, N}, {10, 9, W}};
    if (east_kelp) kelp.insert({10, 9, E});
    Setup s = setup(20, 20, BODY3, std::nullopt, kelp);
    if (east_ally) {
        s.ct.place({{12, 9}, {11, 9}}, 7, Team::A);
        s.m.update(s.ct, NOW);
    }
    intel::board.update(s.ct, s.m, NOW, policy::QUEEN);
    return s;
}
}  // namespace

PT_TEST(queen_turn__test_early_distress_move_into_a_pocket_closed_by_an_ally)
{
    config::DEBUG = true;
    Setup s = pocket(true, false);
    const std::string did = queen_turn::execute_turn(s.ct, s.m, s.body, NOW);
    CHECK(did != "split");
    CHECK_EQ(s.ct.sent, (Strs{"MOVE N"}));
    CHECK_EQ(called(), 7);   // the ally next to her new head
    CHECK(!s.ct.logs.empty() && s.ct.logs.back() == "QUEEN early distress 5 7 1");   // id 7, east side
    CHECK_EQ(sonar_type(s), communication::TYPE_DISTRESS);    // replaces her position this turn
}

PT_TEST(queen_turn__test_early_distress_box_of_kelp_and_her_body_sends_her_position)
{
    Setup s = pocket(false, true);
    queen_turn::execute_turn(s.ct, s.m, s.body, NOW);
    CHECK_EQ(s.ct.sent, (Strs{"MOVE N"}));
    CHECK_EQ(called(), -1);                     // boxed, but no ally to call
    CHECK_EQ(sonar_type(s), communication::TYPE_QUEEN_POS);
}

PT_TEST(queen_turn__test_early_distress_not_called_with_a_side_left_free)
{
    config::DEBUG = true;
    Setup s = pocket(false, false);                           // (11, 9) open
    queen_turn::execute_turn(s.ct, s.m, s.body, NOW);
    CHECK_EQ(s.ct.sent, (Strs{"MOVE N"}));
    CHECK_EQ(called(), -1);
    for (const auto& l : s.ct.logs) CHECK(!startswith(l, "QUEEN early distress"));
    CHECK_EQ(sonar_type(s), communication::TYPE_QUEEN_POS);
}

PT_TEST(queen_turn__test_early_distress_a_pearl_eaten_keeps_the_tail_blocking)
{
    // L5 coiled, head first: (10, 10), (10, 11), (9, 11), (9, 10), tail (9, 9). MOVE N to (10, 9): kelp N, our
    // dragon 7 east (11, 9), her old head S, her tail W. Eating a pearl on (10, 9) keeps the tail: boxed.
    for (bool pearl : {true, false}) {
        pt::fresh_board();
        intel::board.reset();
        actions::_sent.reset();
        const std::set<XYD> kelp = {{10, 9, N}};
        auto [ct, m, body] = setup(20, 20, {{10, 10}, {10, 11}, {9, 11}, {9, 10}, {9, 9}}, std::nullopt, kelp);
        ct.place({{12, 9}, {11, 9}}, 7, Team::A);
        if (pearl) ct.pearls.insert({10, 9});
        m.update(ct, NOW);
        CHECK_EQ(m.pearl[static_cast<std::size_t>(m.idx(10, 9))] != 0, pearl);
        actions::move(ct, D::NORTH);
        queen_turn::_early_distress(ct, m, body.tiles, m.idx(10, 10), NOW);
        CHECK_EQ(called(), pearl ? 7 : -1);   // no pearl: W free
    }
}

PT_TEST(queen_turn__test_early_distress_a_sprint_checks_the_final_head)
{
    // BODY3, MOVE NN to (10, 8): kelp N and W, our dragon 7 east (11, 8), her body S. Dragon 8 is east of the
    // first step (10, 9) only: distress names 7, not 8.
    const std::set<XYD> kelp = {{10, 8, N}, {10, 8, W}};
    auto [ct, m, body] = setup(20, 20, BODY3, std::nullopt, kelp);
    ct.place({{12, 8}, {11, 8}}, 7, Team::A);
    ct.place({{11, 10}, {11, 9}}, 8, Team::A);
    m.update(ct, NOW);
    actions::moves(ct, {D::NORTH, D::NORTH});
    queen_turn::_early_distress(ct, m, body.tiles, m.idx(10, 10), NOW);
    CHECK_EQ(called(), 7);
}

PT_TEST(queen_turn__test_early_distress_no_call_on_a_split_no_action_or_unknown_head)
{
    // her head (10, 10) already boxed: kelp N and W, our dragon 7 east, her neck S
    const std::set<XYD> kelp = {{10, 10, N}, {10, 10, W}};
    auto [ct, m, body] = setup(20, 20, QUEEN4, std::nullopt, kelp);
    ct.place({{11, 10}, {12, 10}}, 7, Team::A);
    m.update(ct, NOW);
    const int head = m.idx(10, 10);
    queen_turn::_early_distress(ct, m, body.tiles, head, NOW);   // no action
    CHECK_EQ(called(), -1);
    actions::split(ct, 2);                                       // a split: the split-time call is not this one
    queen_turn::_early_distress(ct, m, body.tiles, head, NOW);
    CHECK_EQ(called(), -1);
    // a move into a box with an ally (kelp N and W of (10, 9), dragon 7 east), but head unknown or no tiles
    pt::fresh_board();
    const std::set<XYD> kelp2 = {{10, 9, N}, {10, 9, W}};
    auto [ct2, m2, body2] = setup(20, 20, BODY3, std::nullopt, kelp2);
    ct2.place({{12, 9}, {11, 9}}, 7, Team::A);
    m2.update(ct2, NOW);
    actions::move(ct2, D::NORTH);
    queen_turn::_early_distress(ct2, m2, body2.tiles, m2.idx(10, 10), NOW);
    CHECK_EQ(called(), 7);   // the same move with her head known: called
    intel::board.distress.reset();
    queen_turn::_early_distress(ct2, m2, body2.tiles, -1, NOW);
    queen_turn::_early_distress(ct2, m2, {}, m2.idx(10, 10), NOW);
    CHECK_EQ(called(), -1);
}

PT_TEST(queen_turn__test_early_distress_no_call_through_an_unknown_portal_exit)
{
    // MOVE N onto an unknown portal exit (nbr -2): her new head is unknown, no call (even with an ally around)
    auto [ct, m, body] = setup(20, 20, BODY3);
    ct.place({{11, 10}, {12, 10}}, 7, Team::A);
    m.update(ct, NOW);
    const int head = m.idx(10, 10);
    m.set_edge(head, N, 3, 7);
    CHECK_EQ(m.nbr[static_cast<std::size_t>(head * 4 + N)], -2);
    actions::move(ct, D::NORTH);
    queen_turn::_early_distress(ct, m, body.tiles, head, NOW);
    CHECK_EQ(called(), -1);
}
