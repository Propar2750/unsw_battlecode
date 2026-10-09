// checks module (spec docs/specs/2026-10-06-sprint-checks-41.md §3-4): levels, presets, the room rules.
#include "check.hh"
#include "checks.hpp"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "portalprobe.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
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

// --- enemy levels (spec §3, §9): safety's enemy functions take a checks::Enemy ---
namespace {
constexpr int NOW = 7;
// 16x16, every edge open and seen at NOW, nothing spawning; we are team 0
mapping::Map open16()
{
    mapping::Map m = see_all(blank(16, 16, NOW));
    m.my_team = 0;
    safety::clear_cache();
    enemy_length::enemies.table.clear();
    return m;
}
// an enemy head (team 1, id) on tile h, seen this round, its length known and sure
void enemy_head(mapping::Map& m, int h, int id, int length)
{
    m.occ[static_cast<std::size_t>(h)] = static_cast<int>(mapping::pack_occ(1, 1, 0, id));
    m.enemy_view.push_back(h);
    enemy_length::enemies.table.set(id, {NOW, true, length});
}
}  // namespace

PT_TEST(checks__enemy_levels_e0_e1_e2)
{
    mapping::Map m = open16();
    const int idx = m.idx(5, 5);
    enemy_head(m, m.idx(6, 5), 9, 3);                 // next to idx (east), length 3
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), m.idx(5, 6)};
    m.my_length = 4;                                  // #26: we are longer: E1 flags
    CHECK(!safety::enemy_check(m, idx, NOW, body, Enemy::E0));
    CHECK(safety::enemy_check(m, idx, NOW, body, Enemy::E1));
    safety::clear_cache();
    m.my_length = 3;                                  // a tie: E1 doesn't flag, E2 (all heads) does
    CHECK(!safety::enemy_check(m, idx, NOW, body, Enemy::E1));
    CHECK(safety::enemy_check(m, idx, NOW, body, Enemy::E2));
}

PT_TEST(checks__enemy_cache_does_not_mix_levels)
{
    mapping::Map m = open16();
    const int idx = m.idx(5, 5);
    enemy_head(m, m.idx(6, 5), 9, 3);
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), m.idx(5, 6)};
    m.my_length = 3;                                  // same idx, body and turn: E1 false, E4 true
    CHECK(!safety::enemy_check(m, idx, NOW, body, Enemy::E1));
    CHECK(safety::enemy_check(m, idx, NOW, body, Enemy::E4));
    CHECK(!safety::enemy_check(m, idx, NOW, body, Enemy::E1));
}

PT_TEST(checks__enemy_e3_adds_sonar_reports_e4_adds_portal_sides)
{
    mapping::Map m = open16();
    const int idx = m.idx(5, 5);
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), m.idx(5, 6)};
    m.my_length = 3;
    intel::board.reported = {m.idx(7, 5)};            // a reported enemy two tiles east: it can see and reach idx
    CHECK(!safety::enemy_check(m, idx, NOW, body, Enemy::E2));
    CHECK(safety::enemy_check(m, idx, NOW, body, Enemy::E3));
    intel::board.reported.clear();
    safety::clear_cache();
    const int side = m.idx(10, 10);
    m.set_edge(side, N, 3, 4);                        // a portal edge on side's north: a portal-side tile
    CHECK(!safety::enemy_check(m, side, NOW, body, Enemy::E3));
    CHECK(safety::enemy_check(m, side, NOW, body, Enemy::E4));
}

PT_TEST(checks__reach_length_by_level)
{
    mapping::Map m = open16();
    const int h = m.idx(3, 3);
    m.occ[static_cast<std::size_t>(h)] = static_cast<int>(mapping::pack_occ(1, 1, 0, 12));   // not in the table
    CHECK(!safety::reach_length(m, h, Enemy::E1).has_value());
    CHECK_EQ(safety::reach_length(m, h, Enemy::E2).value(), 4 * hp::SPRINT_ATTACK_MAX_STEPS);
    enemy_length::enemies.table.set(12, {NOW, false, 5});                                     // unsure, 5
    CHECK_EQ(safety::reach_length(m, h, Enemy::E1).value(), 5);
    CHECK_EQ(safety::reach_length(m, h, Enemy::E2).value(), 5 + hp::QUEEN_UNSURE_EXTRA);
}

// --- friendly levels (spec §3, §9): safety::friendly_check takes a checks::Friendly ---

PT_TEST(checks__friendly_levels)
{
    mapping::Map m = open16();
    const int H = m.idx(5, 5);
    m.occ[static_cast<std::size_t>(H)] = static_cast<int>(mapping::pack_occ(0, 1, 0, 7));   // an ally head
    for (int d = 0; d < 3; ++d) m.set_edge(H, d, 2, -1);       // kelp N, E, S: west is its last free side
    m.ally_heads = {H};
    const std::vector<int> body = {m.idx(2, 5), m.idx(3, 5)};
    CHECK(!safety::friendly_check(m, m.idx(4, 5), NOW, body, Friendly::F0));
    CHECK(safety::friendly_check(m, m.idx(4, 5), NOW, body, Friendly::F1));
    hp::FRIENDLY_CHECK = false;                                 // the master switch still wins
    safety::clear_cache();
    CHECK(!safety::friendly_check(m, m.idx(4, 5), NOW, body, Friendly::F1));
}

// --- room levels (spec §3, §9): safety returns raw codes; the level gives the tile goal ---

PT_TEST(checks__safety_returns_raw_fog_for_every_level)
{
    // a 3-tile seen corridor, then edges never seen: fewer tiles than any goal, unseen skipped -> fog
    mapping::Map m = blank(16, 16, NOW);          // nothing seen: edges 0
    for (int x = 2; x <= 5; ++x) m.set_edge(m.idx(x, 5), E, 1, -1);
    const std::vector<int> body = {m.idx(2, 5), m.idx(3, 5)};
    safety::clear_cache();
    for (Room r : {Room::R1, Room::R2, Room::R3})
        CHECK_EQ(safety::safe_check(m, body, {m.idx(4, 5)}, NOW, false, r, policy::QUEEN),
                 safety::UNCERTAIN_DEAD_END);
}

PT_TEST(checks__room_tile_goal_follows_the_level)
{
    mapping::Map m = see_all(blank(10, 10, NOW));   // 100 open tiles, every edge seen
    const std::vector<int> body = {m.idx(2, 5), m.idx(3, 5)};
    hp::ROOM_TILES = 1000;                          // R1's goal can't be met: DEAD_END
    hp::QUEEN_ROOM_TILES = 20;                      // R2 / R3's can: ROOM
    hp::TRAIL_GAP = 1000;                           // no trail back round our own body counts as room
    safety::clear_cache();
    CHECK_EQ(safety::safe_check(m, body, {m.idx(4, 5)}, NOW, false, Room::R1, policy::NORMAL), safety::DEAD_END);
    CHECK_EQ(safety::safe_check(m, body, {m.idx(4, 5)}, NOW, false, Room::R3, policy::NORMAL), safety::ROOM);
}

// --- checks(): every requested check runs; the fail mask and the raw room code (spec §4) ---

PT_TEST(checks__checks_evaluates_every_requested_check)
{
    mapping::Map m = open16();
    hp::ROOM_TILES = 1000;                            // R1 fails on this fully seen 16x16 board
    hp::TRAIL_GAP = 1000;
    const int head = m.idx(5, 6);
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), head};
    enemy_head(m, m.idx(5, 4), 9, 1);                 // a length-1 head next to (5, 5), the step's end
    m.my_length = 3;
    const Spec all{Enemy::E1, Friendly::F1, Room::R1, false};
    const checks::Result r = checks::checks(m, all, body, head, N, NOW, policy::NORMAL);
    CHECK_EQ(r.failed, checks::FAIL_ENEMY | checks::FAIL_ROOM);   // the room check ran after the enemy failure
    CHECK_EQ(r.room_code, safety::DEAD_END);
    CHECK(r.room_count > 0);
}

PT_TEST(checks__checks_portal_only_on_a_first_step_and_room_off_gives_minus_one)
{
    mapping::Map m = open16();
    const int head = m.idx(5, 6);
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), head};
    portalprobe::probe.avoid_dirs = {N};
    const Spec portal_only = checks::with_portal(checks::none());
    CHECK_EQ(checks::checks(m, portal_only, body, head, N, NOW, policy::NORMAL).failed, checks::FAIL_PORTAL);
    const std::vector<int> after = safety::final_body(body, {m.idx(5, 5)}, false);
    CHECK_EQ(checks::checks(m, portal_only, m.idx(5, 5), body, after, -1, NOW, policy::NORMAL).failed, 0u);
    CHECK_EQ(checks::checks(m, portal_only, body, head, N, NOW, policy::NORMAL).room_code, -1);
}

PT_TEST(checks__checks_negative_end_fails_room_only)
{
    mapping::Map m = open16();
    const int head = m.idx(5, 6);
    m.set_edge(head, N, 2, -1);                       // kelp north: nbr -1
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), head};
    const Spec s{Enemy::E4, Friendly::F1, Room::R1, false};
    CHECK_EQ(checks::checks(m, s, body, head, N, NOW, policy::NORMAL).failed, checks::FAIL_ROOM);
}

// The one-step overload reads m.nbr[head * 4 + d]. For head -1 py_at would wrap to the last tile's edge: an unknown
// head has no neighbours instead, so end is -1 as for kelp (the negative-end rule: enemy and friendly pass, a room
// level fails) and no other tile is read.
PT_TEST(checks__one_step_overload_with_a_negative_head_reads_no_tile)
{
    mapping::Map m = open16();
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), -1};   // the head is unknown
    // py_at(nbr, -1 * 4 + N) is the last tile's north edge: (15, 14) on this fully open board. A wrapped read would
    // see an open tile (the room check passes) with a length-1 head beside it (the enemy check fails).
    CHECK_EQ(m.nbr[static_cast<std::size_t>(m.idx(15, 15) * 4 + N)], m.idx(15, 14));
    enemy_head(m, m.idx(14, 14), 9, 1);
    m.my_length = 4;                                  // #26: we are longer, so E1 flags a tile beside that head
    const Spec all{Enemy::E4, Friendly::F1, Room::R1, false};
    const checks::Result r = checks::checks(m, all, body, -1, N, NOW, policy::NORMAL);
    CHECK_EQ(r.failed, checks::FAIL_ROOM);            // as for kelp: no enemy failure from the wrapped tile
    CHECK_EQ(r.room_code, safety::DEAD_END);
    CHECK_EQ(r.room_count, 0);
    CHECK_EQ(checks::checks(m, all, body, -1, E, NOW, policy::NORMAL).failed, checks::FAIL_ROOM);   // any direction
    const Spec off{Enemy::E4, Friendly::F1, Room::R0, false};
    CHECK_EQ(checks::checks(m, off, body, -1, N, NOW, policy::NORMAL).failed, 0u);   // no room level: nothing fails
}

PT_TEST(checks__one_step_overload_grows_on_a_pearl)
{
    mapping::Map m = open16();
    const int head = m.idx(5, 6);
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), head};
    m.pearl[static_cast<std::size_t>(m.idx(5, 5))] = 1;
    // the one-step state is final_body(body, {end}, eat = pearl on end): the tail stays
    const auto [code, count] = safety::_safety(m, body, {m.idx(5, 5)}, NOW, true, Room::R1, policy::NORMAL);
    const checks::Result r = checks::checks(m, Spec{Enemy::E0, Friendly::F0, Room::R1, false}, body, head, N, NOW,
                                            policy::NORMAL);
    CHECK_EQ(r.room_code, code);
    CHECK_EQ(r.room_count, count);
}

// --- last round (spec 2026-10-09-last-round-room): the room check passes, the other checks still run ---

PT_TEST(checks__last_round_step_into_a_dead_end_passes_room)
{
    mapping::Map m = open16();
    hp::ROOM_TILES = 1000;                            // R1 fails on this fully seen 16x16 board
    hp::TRAIL_GAP = 1000;
    const int head = m.idx(5, 6);
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), head};
    const Spec room_only{Enemy::E0, Friendly::F0, Room::R1, false};
    const checks::Result before = checks::checks(m, room_only, body, head, N, 498, policy::NORMAL);
    CHECK_EQ(before.failed, checks::FAIL_ROOM);
    CHECK_EQ(before.room_code, safety::DEAD_END);
    const checks::Result last = checks::checks(m, room_only, body, head, N, 499, policy::NORMAL);
    CHECK_EQ(last.failed, 0u);
    CHECK_EQ(last.room_code, safety::ROOM);
    CHECK_EQ(last.room_count, 1000);                  // max(room_tiles(R1), 3 + ROOM_LENGTH_MARGIN)
}

PT_TEST(checks__last_round_enemy_check_still_fails)
{
    constexpr int LAST = 499;
    mapping::Map m = see_all(blank(16, 16, LAST));
    m.my_team = 0;
    safety::clear_cache();
    enemy_length::enemies.table.clear();
    const int head = m.idx(5, 6);
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), head};
    const int h = m.idx(5, 4);                        // a head next to (5, 5), the step's end, seen this round
    m.occ[static_cast<std::size_t>(h)] = static_cast<int>(mapping::pack_occ(1, 1, 0, 9));
    m.enemy_view.push_back(h);
    enemy_length::enemies.table.set(9, {LAST, true, 5});
    m.my_length = 3;                                  // the head is longer than us; E2 flags every head
    const Spec all{Enemy::E2, Friendly::F1, Room::R1, false};
    const checks::Result r = checks::checks(m, all, body, head, N, LAST, policy::NORMAL);
    CHECK_EQ(r.failed, checks::FAIL_ENEMY);           // the enemy check still runs; room passes
    CHECK_EQ(r.room_code, safety::ROOM);
}
