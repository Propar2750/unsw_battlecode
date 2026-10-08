// Hand tests for movement (Task 20) on what the golden cases don't reach:
// - plan_turn's ks[-1] crash when SPRINT_MAX_CHECKS <= 0, and its k order (v22 movement.py :346-357);
// - the queen's bubble with a negative % (plan_turn stage A; v22 movement.py :334);
// - last_resort's `occ & 4` team test with my_team 0 and 1;
// - _trapped's `pol is policy.QUEEN` identity (an inline copy of QUEEN is not the queen);
// - DIRS[-1] wrapping in step;
// - the DEBUG SPRINT line and probe.next_dir (no recorded case has DEBUG on for a sprint).
// Expected values were printed by the Python reference (movement.py at v22) on the same boards, with
// tests/conftest.py's FakeCt. #41: the sprint tests run through movement::plan_turn / sprint(plan) with
// checks::no_room(pol), the levels (E1 F1, no room check) the v22 calls used.
#include "check.hh"
#include "checks.hpp"
#include "config.hpp"
#include "helper.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "portalprobe.hpp"
#include "safety.hpp"
#include <iostream>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

namespace {
constexpr int NOW = 7;

// trapboard.see_all(blank(16, 16, now=NOW))
mapping::Map open_board(int team = 0)
{
    mapping::Map m(16, 16);
    m.last_seen.assign(static_cast<std::size_t>(m.n), NOW);
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    for (int i = 0; i < m.n; ++i)
        for (int d = 0; d < 4; ++d) m.set_edge(i, d, 1, -1);
    m.my_team = team;
    return m;
}
void fresh()
{
    safety::clear_cache();
    pathfinding::clear_cache();
    portalprobe::probe.reset();
}
int occ_of(int team, int is_head, int d, int id) { return static_cast<int>(mapping::pack_occ(team, is_head, d, id)); }
unswbc::Controller fake_ct(int length, int id)
{
    unswbc::Controller ct(id, unswbc::Team('A'), unswbc::Direction('N'), unswbc::Vision(), 10);
    ct.head.position = unswbc::Position(5, 5);
    ct.length = length;
    return ct;
}
// Runs f with std::cout captured.
template <class F> std::string captured(F f)
{
    std::ostringstream buf;
    std::streambuf* old = std::cout.rdbuf(buf.rdbuf());
    try {
        f();
    } catch (...) {
        std::cout.rdbuf(old);
        throw;
    }
    std::cout.rdbuf(old);
    return buf.str();
}
using V = std::vector<int>;
}  // namespace

TEST(movement_plan_turn_crashes_without_checks_and_tries_longest_then_one)
{
    fresh();
    const mapping::Map m = open_board();
    V body;                                        // 9 long, head (5, 5) heading north: 3 free steps
    for (int k = 8; k >= 0; --k) body.push_back(m.idx(5, 5 + k));
    const int head = m.idx(5, 5);
    const int saved = hp::SPRINT_MAX_CHECKS;
    // Python: IndexError for 0 and -1
    for (int mc : {0, -1}) {
        hp::SPRINT_MAX_CHECKS = mc;
        bool threw = false;
        try {
            movement::plan_turn(m, body, head, {0, 0, 0}, NOW, {}, checks::none(), policy::NORMAL);
        } catch (const std::out_of_range&) {
            threw = true;
        }
        CHECK(threw);
    }
    const std::set<int> pace = {m.idx(5, 2)};      // k = 3 ends on a target with no pearl
    hp::SPRINT_MAX_CHECKS = 1;                     // ks = [3, 1]. Python: [0]
    CHECK(movement::plan_turn(m, body, head, {0, 0, 0}, NOW, pace, checks::none(), policy::NORMAL).steps == (V{0}));
    hp::SPRINT_MAX_CHECKS = 2;                     // ks = [3, 2, 1]. Python: [0, 0]
    CHECK(movement::plan_turn(m, body, head, {0, 0, 0}, NOW, pace, checks::none(), policy::NORMAL).steps == (V{0, 0}));
    hp::SPRINT_MAX_CHECKS = saved;
}

TEST(movement_plan_turn_queen_bubble_wraps_negative_offsets)
{
    // (head, path, QUEEN result, NORMAL result); a straight path leaves her 5x5 at step 3 whichever way it goes
    // (dy = -3 needs Python's %: C++'s % would keep her going north and west). Spec 2026-10-08-room20-queen-sprint2:
    // radius 2 (was 1: a 3x3, 2-step paths, 5-long body).
    const std::vector<std::tuple<int, int, V, V, V>> rows = {
        {5, 5, {0, 0, 0}, {0, 0}, {0, 0, 0}}, {5, 5, {2, 2, 2}, {2, 2}, {2, 2, 2}},
        {5, 5, {1, 1, 1}, {1, 1}, {1, 1, 1}}, {5, 5, {3, 3, 3}, {3, 3}, {3, 3, 3}},
        {5, 5, {0, 1, 1}, {0, 1, 1}, {0, 1, 1}}, {0, 0, {3, 0, 3}, {3, 0, 3}, {3, 0, 3}},
        {0, 0, {0, 0, 0}, {0, 0}, {0, 0, 0}}, {0, 0, {3, 3, 3}, {3, 3}, {3, 3, 3}}};
    for (const auto& [hx, hy, path, queen, normal] : rows) {
        fresh();
        const mapping::Map m = open_board();
        V body;
        for (int k : {8, 7, 6, 5, 4, 3, 2, 1, 0})   // 9 long: 3 free steps
            body.push_back(m.idx(hx, path[0] != 2 ? (hy + k) % 16 : ((hy - k) % 16 + 16) % 16));
        const int head = m.idx(hx, hy);
        CHECK(movement::plan_turn(m, body, head, path, NOW, {}, checks::no_room(policy::QUEEN), policy::QUEEN).steps
              == queen);
        CHECK(movement::plan_turn(m, body, head, path, NOW, {}, checks::no_room(policy::NORMAL), policy::NORMAL).steps
              == normal);
    }
}

TEST(movement_last_resort_team_bit)
{
    // N: a team-0 body, E: a team-1 head, S: a team-0 head. Python: team 0 -> (1, -1), team 1 -> (2, -1)
    for (int team : {0, 1}) {
        fresh();
        mapping::Map m = open_board(team);
        const int H = m.idx(5, 5);
        m.occ[static_cast<std::size_t>(m.idx(5, 4))] = occ_of(0, 0, 0, 9);
        m.occ[static_cast<std::size_t>(m.idx(6, 5))] = occ_of(1, 1, 0, 8);
        m.occ[static_cast<std::size_t>(m.idx(5, 6))] = occ_of(0, 1, 0, 7);
        CHECK_EQ(movement::last_resort(m, H, NOW, policy::NORMAL), team == 0 ? 1 : 2);
        CHECK_EQ(movement::last_resort(m, H, NOW, policy::QUEEN), -1);
    }
}

TEST(movement_trapped_queen_is_identity_not_value)
{
    const bool debug = config::DEBUG;
    config::DEBUG = true;
    const policy::Policy copy = policy::QUEEN;     // Python: policy.QUEEN._replace()
    struct Row {
        const policy::Policy* pol;
        int length;
        std::tuple<std::string, int> result;
        std::string out;
        int distress;   // the called id (99: the call set before the test, untouched)
    };
    // Python: QUEEN 6 ('split', -1) ['SPLIT 2'] [5]; QUEEN 3 ('portal', 3) ['MOVE W'] ['QUEEN portal 7 3'] [99];
    //         copy 6 ('split', -1) ['SPLIT 4'] [99]; copy 3 ('none', -1) [] [99]
    const std::vector<Row> rows = {
        {&policy::QUEEN, 6, {"split", -1}, "SPLIT 2\n", 5},
        {&policy::QUEEN, 3, {"portal", 3}, "LOG QUEEN portal 7 3\nMOVE W\n", 99},
        {&copy, 6, {"split", -1}, "SPLIT 4\n", 99},
        {&copy, 3, {"none", -1}, "", 99}};
    for (const Row& row : rows) {
        fresh();
        mapping::Map m = open_board();
        const int H = m.idx(5, 5);
        m.occ[static_cast<std::size_t>(m.idx(5, 4))] = occ_of(0, 1, 0, 5);   // a friendly head north of hers
        m.set_edge(H, 3, 3, 4);                                              // a portal west, exit unknown
        intel::board.distress = intel::DistressCall{99, 2, 0, 0};
        unswbc::Controller ct = fake_ct(row.length, 0);
        std::tuple<std::string, int> r;
        const std::string out = captured([&] { r = movement::_trapped(ct, m, H, NOW, *row.pol); });
        CHECK(r == row.result);
        CHECK_EQ(out, row.out);
        CHECK(intel::board.distress.has_value() && intel::board.distress->id == row.distress);
    }
    intel::board.reset();
    config::DEBUG = debug;
}

TEST(movement_step_negative_direction_wraps_dirs)
{
    // step(d=-1): slot head*4 - 1 is (4, 5)'s west edge, open; DIRS[-1] is WEST. Python: -1 ['MOVE W']
    fresh();
    const mapping::Map m = open_board();
    unswbc::Controller ct = fake_ct(3, 4);
    int r = 0;
    const std::string out = captured([&] { r = movement::step(ct, m, m.idx(5, 5), -1, NOW, policy::NORMAL); });
    CHECK_EQ(r, -1);
    CHECK_EQ(out, std::string("MOVE W\n"));
}

TEST(movement_sprint_debug_line_and_next_dir)
{
    const bool debug = config::DEBUG;
    config::DEBUG = true;
    // Python: (9, [0,0,0]) -> [0,0,0] MOVE NNN, SPRINT 7 [0, 0, 0], -1; (9, [0,0,0,1]) -> same, next_dir 1;
    //         (3, [0,1]) -> [0] MOVE N, 1; (3, []) -> [], nothing, -1
    const std::vector<std::tuple<int, V, V, std::string, int>> rows = {
        {9, {0, 0, 0}, {0, 0, 0}, "LOG SPRINT 7 [0, 0, 0]\nMOVE NNN\n", -1},
        {9, {0, 0, 0, 1}, {0, 0, 0}, "LOG SPRINT 7 [0, 0, 0]\nMOVE NNN\n", 1},
        {3, {0, 1}, {0}, "MOVE N\n", 1},
        {3, {}, {}, "", -1}};
    for (const auto& [length, dirs, sent, text, next_dir] : rows) {
        fresh();
        const mapping::Map m = open_board();
        V body;
        for (int k = length - 1; k >= 0; --k) body.push_back(m.idx(5, 5 + k));
        unswbc::Controller ct = fake_ct(length, 4);
        V r;
        const movement::TurnPlan plan =
            movement::plan_turn(m, body, m.idx(5, 5), dirs, NOW, {}, checks::no_room(policy::NORMAL), policy::NORMAL);
        const std::string out = captured([&] { r = movement::sprint(ct, plan, NOW); });
        CHECK(r == sent);
        CHECK_EQ(out, text);
        CHECK_EQ(portalprobe::probe.next_dir, next_dir);
    }
    portalprobe::probe.reset();
    config::DEBUG = debug;
}

TEST(movement_dir_int_matches_dirs)
{
    for (int i = 0; i < 4; ++i) CHECK_EQ(movement::DIR_INT[movement::DIRS[static_cast<std::size_t>(i)]], i);
}
