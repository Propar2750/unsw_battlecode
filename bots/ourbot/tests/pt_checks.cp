// checks module (spec docs/specs/2026-10-06-sprint-checks-41.md §3-4): levels, presets, the room rules.
#include "check.hh"
#include "checks.hpp"
#include "hyperparameters.hpp"
#include "pt_fake.hh"
#include "safety.hpp"
using namespace pt;
using checks::Enemy;
using checks::Friendly;
using checks::Room;
using checks::Spec;

PT_TEST(checks__presets_by_dragon)
{
    CHECK(checks::full(policy::NORMAL) == (Spec{Enemy::E1, Friendly::F1, Room::R1, false}));
    CHECK(checks::full(policy::QUEEN) == (Spec{Enemy::E4, Friendly::F0, Room::R3, false}));
    CHECK(checks::fog_ok(policy::NORMAL) == (Spec{Enemy::E1, Friendly::F1, Room::R1, false}));
    CHECK(checks::fog_ok(policy::QUEEN) == (Spec{Enemy::E4, Friendly::F0, Room::R2, false}));
    CHECK(checks::no_room(policy::NORMAL) == (Spec{Enemy::E1, Friendly::F1, Room::R0, false}));
    CHECK(checks::no_room(policy::QUEEN) == (Spec{Enemy::E4, Friendly::F0, Room::R0, false}));
    CHECK(checks::none() == (Spec{Enemy::E0, Friendly::F0, Room::R0, false}));
    CHECK(checks::with_portal(checks::none()) == (Spec{Enemy::E0, Friendly::F0, Room::R0, true}));
}

PT_TEST(checks__a_copy_of_the_queen_policy_gets_normal_levels)
{
    const policy::Policy copy = policy::QUEEN;   // presets key on identity (spec ⚑8)
    CHECK(checks::full(copy) == checks::full(policy::NORMAL));
}

PT_TEST(checks__room_tiles_by_level)
{
    hp::ROOM_TILES = 11;
    hp::QUEEN_ROOM_TILES = 22;
    CHECK_EQ(checks::room_tiles(Room::R0), 11);
    CHECK_EQ(checks::room_tiles(Room::R1), 11);
    CHECK_EQ(checks::room_tiles(Room::R2), 22);
    CHECK_EQ(checks::room_tiles(Room::R3), 22);
}

PT_TEST(checks__level_code_turns_fog_into_room_or_dead_end_only_at_r2)
{
    hp::QUEEN_FOG_TILES = 25;
    const int ROOM = safety::ROOM, FOG = safety::UNCERTAIN_DEAD_END, DEAD = safety::DEAD_END;
    for (Room r : {Room::R0, Room::R1, Room::R3}) CHECK_EQ(checks::level_code(r, FOG, 99), FOG);
    CHECK_EQ(checks::level_code(Room::R2, FOG, 24), DEAD);
    CHECK_EQ(checks::level_code(Room::R2, FOG, 25), ROOM);
    CHECK_EQ(checks::level_code(Room::R2, DEAD, 99), DEAD);
    CHECK_EQ(checks::level_code(Room::R2, ROOM, 0), ROOM);
}

PT_TEST(checks__room_ok_per_level)
{
    hp::QUEEN_FOG_TILES = 25;
    const int ROOM = safety::ROOM, FOG = safety::UNCERTAIN_DEAD_END, DEAD = safety::DEAD_END;
    CHECK(checks::room_ok(Room::R0, DEAD, 0));
    CHECK(checks::room_ok(Room::R1, ROOM, 0));
    CHECK(checks::room_ok(Room::R1, FOG, 0));
    CHECK(!checks::room_ok(Room::R1, DEAD, 0));
    CHECK(checks::room_ok(Room::R2, ROOM, 0));
    CHECK(!checks::room_ok(Room::R2, FOG, 24));
    CHECK(checks::room_ok(Room::R2, FOG, 25));
    CHECK(!checks::room_ok(Room::R2, DEAD, 99));
    CHECK(checks::room_ok(Room::R3, ROOM, 0));
    CHECK(!checks::room_ok(Room::R3, FOG, 99));
    CHECK(!checks::room_ok(Room::R3, DEAD, 99));
}

PT_TEST(checks__fail_str_names_the_bits_in_order)
{
    CHECK_EQ(checks::fail_str(0), std::string("ok"));
    CHECK_EQ(checks::fail_str(checks::FAIL_ROOM | checks::FAIL_ENEMY), std::string("enemy,room"));
    CHECK_EQ(checks::fail_str(checks::FAIL_FRIENDLY | checks::FAIL_PORTAL), std::string("friendly,portal"));
    CHECK_EQ(checks::fail_str(checks::FAIL_PACING | checks::FAIL_NO_STEP), std::string("pacing,no_step"));
}

PT_TEST(checks__flush_log_prints_and_empties)
{
    checks::log.push_back(PyLogLine{std::string("RERANK route"), 7, std::string("3,4")});
    const std::string out = capture([] { checks::flush_log(); });
    CHECK_EQ(out, std::string("LOG RERANK route 7 3,4\n"));
    CHECK(checks::log.empty());
}
