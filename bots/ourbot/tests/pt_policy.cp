// Port of v22 tests/test_policy.py (5 tests; 5 ported, 0 not ported: see NOT_PORTED).
// The echoes test reads the C++ protocol (UNIT_COUNT / NUM_MSGS / DRAGON_BODIES), not v22's PROTOCOL 3 text.
#include "check.hh"
#include "checks.hpp"
#include "helper.hpp"
#include "hyperparameters.hpp"
#include "policy.hpp"
#include "pt_fake.hh"
#include <set>
#include <sstream>
#include <stdexcept>

using namespace pt;

PT_TEST(policy__test_queen_differs_from_normal_in_exactly_the_spec_fields)
{
    const auto q = policy::QUEEN._values();
    const auto n = policy::NORMAL._values();
    CHECK_EQ(q.size(), n.size());
    std::set<std::size_t> differ, all;
    for (std::size_t i = 0; i < q.size(); ++i) {
        all.insert(i);
        if (q[i] != n[i]) differ.insert(i);
    }
    // every field differs (spec table) except may_split (field 1): the queen splits by the normal rules too
    // #41: room_tiles was the other equal one (room-40); it is the level's hp knob now, not a field
    all.erase(1);
    CHECK(differ == all);
}

PT_TEST(policy__test_values)
{
    // #41: the room goals are the levels' now: the queen's R2 reads QUEEN_ROOM_TILES, a normal dragon's R1 ROOM_TILES
    CHECK(checks::room_tiles(checks::Room::R2) == hp::QUEEN_ROOM_TILES && hp::QUEEN_ROOM_TILES == 40);
    CHECK(checks::room_tiles(checks::Room::R1) == hp::ROOM_TILES && hp::ROOM_TILES == 40);
    CHECK(!policy::QUEEN.may_trade && policy::QUEEN.may_split && policy::NORMAL.may_split);
    // #41: levels replace the policy fields: the queen's E4 fears every head (+ the unsure extra), sonar reports and
    // portal sides; a normal dragon's E1 has none of them
    CHECK(hp::QUEEN_UNSURE_EXTRA == 2);   // spec 2026-10-08-queen-safety-bundle P1: was 4
    const checks::Enemy queen = checks::full(policy::QUEEN).enemy, normal = checks::full(policy::NORMAL).enemy;
    for (const checks::Enemy rule : {checks::Enemy::E2, checks::Enemy::E3, checks::Enemy::E4})
        CHECK(queen >= rule && normal < rule);
    // spec 2026-10-08-explore-enemy-pull: a normal dragon's explore pulls towards enemies, the queen's never
    CHECK(policy::NORMAL.explore_enemy_pull == hp::EXPLORE_ENEMY_PULL && hp::EXPLORE_ENEMY_PULL);
    CHECK(!policy::QUEEN.explore_enemy_pull);
}

PT_TEST(policy__test_for_id_queens_are_0_and_1)
{
    CHECK(&policy::for_id(0) == &policy::QUEEN && &policy::for_id(1) == &policy::QUEEN);
    CHECK(&policy::for_id(2) == &policy::NORMAL && &policy::for_id(40) == &policy::NORMAL);
}

PT_TEST(policy__test_plain_class_keeps_the_namedtuple_api)
{
    // Policy is a plain class now (spec docs/specs/2026-10-03-cpu-cuts.md section P)
    // #41: sprint_radius is the tweaked field now (room_tiles is a level's knob, not a field; explore_ally_penalty
    // is gone, spec 2026-10-08-explore-enemy-pull)
    policy::Policy p = policy::NORMAL._replace({{"sprint_radius", 9}});
    CHECK(p.sprint_radius == 9 && policy::NORMAL.sprint_radius == 3 && p.name == "NORMAL");
    CHECK(!(p == policy::NORMAL) && p._replace({{"sprint_radius", 3}}) == policy::NORMAL);
    CHECK_EQ(p._replace({{"sprint_radius", 3}}).hash(), policy::NORMAL.hash());
    CHECK_EQ(policy::NORMAL._values().size(), 7u);   // #41: the enemy, friendly and room fields are levels now
    bool type_error = false;
    try { policy::init({std::string("X"), true}); } catch (const std::invalid_argument&) { type_error = true; }
    CHECK(type_error);
    bool value_error = false;
    try { policy::NORMAL._replace({{"no_such_field", 1}}); } catch (const std::invalid_argument&) { value_error = true; }
    CHECK(value_error);
}

PT_TEST(policy__test_sonar_echoes_from_an_echoes_line)
{
    unswbc::Game game(9, 9, 10);
    unswbc::Controller ct(4, Team::A, D::NORTH, unswbc::Vision(), 10);
    std::ostringstream text;
    text << "ROUND 3\nDIR N\nLENGTH 3\nUNIT_COUNT 1\nNUM_MSGS 0\nECHOES 1 2 3 4 5\n";
    for (int y = 0; y < 7; ++y)
        for (int x = 0; x < 7; ++x) text << x << " " << y << " 0 -1\n";
    text << "DRAGON_BODIES 1\nA 4 3 3 N 1\n";
    for (int i = 0; i < 8; ++i) text << ". . . . . . .\n";
    for (int i = 0; i < 7; ++i) text << ". . . . . . . .\n";
    std::istringstream in(text.str());
    auto* old = std::cin.rdbuf(in.rdbuf());
    bool ok = false;
    try {
        ok = unswbc::update(ct, game);
    } catch (...) {
        std::cin.rdbuf(old);
        throw;
    }
    std::cin.rdbuf(old);
    CHECK(ok);
    const auto e = ct.get_sonar_echoes();
    CHECK(e.kelp == 1 && e.ally == 2 && e.ally_head == 3 && e.enemy == 4 && e.enemy_head == 5);
    CHECK_EQ(unswbc::SonarEchoes().enemy_head, 0);
}
