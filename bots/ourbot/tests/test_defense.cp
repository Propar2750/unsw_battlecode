// Hand tests for defense (Task 23) on what the golden cases don't reach:
// - choose's ranking. The queen-survival tests do this with a monkeypatched trap_class (not recorded); here the
//   trap classes are seeded into safety's turn cache, which trap_class reads first, under the same
//   (body, room_tiles, cross_portals) key;
// - TRAP_NAMES, including a code it lacks (KeyError).
// Expected values were printed by the Python reference (defense.py at v22) with test_queen_survival's
// fake_choose on the same candidates; defense-r05 (spec docs/specs/2026-10-06-defense-r05.md §4.3) changed the
// key to (flagged, code, ...) and dropped the room-check cap: the rows it changes say so.
#include "check.hh"
#include "defense.hpp"
#include "pathfinding.hpp"
#include "safety.hpp"
#include <stdexcept>
#include <tuple>
#include <vector>

namespace {
constexpr int NOW = 450;
// cands: (tile, dist, steps, class, reached), in path order. The after-body of tile t is [t].
std::tuple<int, int, int, int> fake_choose(const mapping::Map& m,
                                           const std::vector<std::tuple<int, int, int, int, int>>& cands,
                                           const std::set<int>& flagged)
{
    safety::clear_cache();
    auto& cache = safety::_turn_cache(m, NOW);
    defense::Ends ends;
    defense::Dist dist;
    for (const auto& [t, d, steps, code, reached] : cands) {
        safety::SafetyKey key;
        key.body = {t};
        key.room_tiles = checks::room_tiles(checks::Room::R3);   // #41: the level defense reads trap classes at
        key.cross_portals = defense::POL.cross_portals;
        for (int tier = 1; tier <= 3; ++tier) {   // the same class at every room tier: rank follows the class
            key.allies_open = tier >= 2;           // _raw's key for the queen at this tier
            key.own_open = tier == 3;
            cache.set(key, safety::SafetyVal(std::make_tuple(code, reached)));
        }
        ends.set(t, defense::End{std::vector<int>(static_cast<std::size_t>(steps), 0), {}, {t}});
        dist.set(t, d);
    }
    return defense::choose(m, ends, flagged, dist, NOW);
}
using C = std::tuple<int, int, int, int>;
}  // namespace

TEST(defense_choose_ranking_like_fake_choose)
{
    const mapping::Map m(16, 16);
    const int ROOM = safety::ROOM, MAYBE = safety::UNCERTAIN_DEAD_END, TRAPPED = safety::DEAD_END;
    // test_queen_survival.py §4 asserts
    // defense-r05: unflagged first, whatever its class (was (2, ROOM, 40, 2))
    CHECK(fake_choose(m, {{1, 9, 1, TRAPPED, 3}, {2, 2, 1, ROOM, 40}}, {2}) == (C{1, TRAPPED, 3, 2}));
    CHECK(std::get<0>(fake_choose(m, {{1, 9, 1, TRAPPED, 30}, {2, 1, 1, MAYBE, 2}}, {})) == 2);
    {
        const C r = fake_choose(m, {{1, 9, 1, TRAPPED, 3}, {2, 1, 1, TRAPPED, 7}, {3, 5, 1, TRAPPED, 5}}, {});
        CHECK(std::get<0>(r) == 2 && std::get<2>(r) == 7);
    }
    CHECK(std::get<0>(fake_choose(m, {{1, 9, 1, MAYBE, 50}, {2, 1, 1, MAYBE, 4}}, {1})) == 2);
    CHECK(std::get<0>(fake_choose(m, {{1, 3, 1, ROOM, 75}, {2, 6, 1, ROOM, 10}}, {1, 2})) == 2);
    {
        const C r = fake_choose(m, {{1, 9, 1, TRAPPED, 9}, {2, 5, 1, MAYBE, 3}, {3, 1, 1, MAYBE, 6}}, {1, 2, 3});
        CHECK(std::get<0>(r) == 3 && std::get<1>(r) == MAYBE);
    }
    {
        // defense-r05: every end is checked (was 1, stopping at the first unflagged ROOM)
        const C r = fake_choose(m, {{1, 2, 1, TRAPPED, 5}, {2, 8, 1, ROOM, 75}, {3, 9, 1, ROOM, 75}}, {3});
        CHECK(std::get<0>(r) == 2 && std::get<3>(r) == 3);
    }
    {
        // defense-r05: the 11th end is checked and wins (was end 1, MAYBE, 8 checked under the cap)
        std::vector<std::tuple<int, int, int, int, int>> cands;
        for (int t = 1; t < 11; ++t) cands.emplace_back(t, 20 - t, 1, MAYBE, 1);
        cands.emplace_back(11, 0, 1, ROOM, 75);
        const C r = fake_choose(m, cands, {});
        CHECK(std::get<0>(r) == 11 && std::get<1>(r) == ROOM && std::get<3>(r) == 11);
    }
    // defense-r05: the cap rows (Python slice rule, #34 overflow) are gone with the cap; every end is checked
    const std::vector<std::tuple<int, int, int, int, int>> cands = {
        {1, 9, 1, TRAPPED, 3}, {2, 5, 2, MAYBE, 7}, {3, 5, 1, MAYBE, 4}, {4, 1, 1, ROOM, 75}};
    CHECK(fake_choose(m, cands, {3}) == (C{4, ROOM, 75, 4}));
    safety::clear_cache();
}

// Spec 2026-10-07-queen-room-tiers-distress B3.1: choose ranks each end by the first room tier (1, 2, 3) whose
// trap class is ROOM, else 4 (fog at tier 3) / 5 (DEAD_END at tier 3). Each tier's class is seeded on its own key.
// cands: (tile, dist, steps, {(code, reached) at tiers 1, 2, 3}); tile t's after-body is [t].
namespace {
using Tiers = std::vector<std::tuple<int, int>>;
std::tuple<int, int, int, int> tiered_choose(const mapping::Map& m,
                                             const std::vector<std::tuple<int, int, int, Tiers>>& cands,
                                             const std::set<int>& flagged, int* rank)
{
    safety::clear_cache();
    auto& cache = safety::_turn_cache(m, NOW);
    defense::Ends ends;
    defense::Dist dist;
    for (const auto& [t, d, steps, tiers] : cands) {
        safety::SafetyKey key;
        key.body = {t};
        key.room_tiles = checks::room_tiles(checks::Room::R3);
        key.cross_portals = defense::POL.cross_portals;
        for (int tier = 1; tier <= 3; ++tier) {
            key.allies_open = tier >= 2;
            key.own_open = tier == 3;
            cache.set(key, safety::SafetyVal(tiers[static_cast<std::size_t>(tier - 1)]));
        }
        ends.set(t, defense::End{std::vector<int>(static_cast<std::size_t>(steps), 0), {}, {t}});
        dist.set(t, d);
    }
    return defense::choose(m, ends, flagged, dist, NOW, rank);
}
}  // namespace

TEST(defense_choose_ranks_by_room_tier)
{
    const mapping::Map m(16, 16);
    const int ROOM = safety::ROOM, MAYBE = safety::UNCERTAIN_DEAD_END, TRAPPED = safety::DEAD_END;
    const std::tuple<int, int> room40{ROOM, 40};
    int rank = -1;
    // both flagged: end 1 is ROOM at tier 1; end 2 only at tier 2 but farther from the threat and nearer to her
    CHECK(tiered_choose(m, {{1, 2, 2, {room40, room40, room40}}, {2, 5, 1, {{TRAPPED, 3}, {ROOM, 33}, room40}}},
                        {1, 2}, &rank) == (C{1, ROOM, 40, 2}));
    CHECK_EQ(rank, 1);
    // tier 2 beats tier 3; the code and reached returned are the winning tier's
    CHECK(tiered_choose(m, {{1, 2, 2, {{TRAPPED, 3}, {TRAPPED, 3}, room40}}, {2, 1, 2, {{TRAPPED, 1}, {ROOM, 21},
                        room40}}}, {1, 2}, &rank) == (C{2, ROOM, 21, 2}));
    CHECK_EQ(rank, 2);
    // ROOM at tier 3 beats fog at tier 3 (rank 4) however many tiles the fog end reached
    CHECK(tiered_choose(m, {{1, 9, 1, {{MAYBE, 39}, {MAYBE, 39}, {MAYBE, 39}}}, {2, 1, 3, {{TRAPPED, 2},
                        {TRAPPED, 2}, room40}}}, {1, 2}, &rank) == (C{2, ROOM, 40, 2}));
    CHECK_EQ(rank, 3);
    // no ROOM anywhere: tier 3's class and reached rank them (fog 4 < DEAD_END 5), whatever tiers 1 and 2 said
    CHECK(tiered_choose(m, {{1, 9, 1, {{MAYBE, 30}, {MAYBE, 30}, {TRAPPED, 30}}}, {2, 1, 1, {{TRAPPED, 3},
                        {TRAPPED, 5}, {MAYBE, 7}}}}, {1, 2}, &rank) == (C{2, MAYBE, 7, 2}));
    CHECK_EQ(rank, 4);
    // two tier-3 dead ends: more tiles reached at tier 3 wins
    CHECK(tiered_choose(m, {{1, 9, 1, {{TRAPPED, 30}, {TRAPPED, 30}, {TRAPPED, 8}}}, {2, 1, 1, {{TRAPPED, 3},
                        {TRAPPED, 5}, {TRAPPED, 9}}}}, {1, 2}, &rank) == (C{2, TRAPPED, 9, 2}));
    CHECK_EQ(rank, 5);
    // unflagged first, whatever its rank
    CHECK(tiered_choose(m, {{1, 9, 1, {room40, room40, room40}}, {2, 6, 1, {{TRAPPED, 3}, {TRAPPED, 3},
                        {TRAPPED, 3}}}}, {1}, &rank) == (C{2, TRAPPED, 3, 2}));
    CHECK_EQ(rank, 5);
    // no ends: rank 0
    CHECK(tiered_choose(m, {}, {}, &rank) == (C{-1, TRAPPED, 0, 0}));
    CHECK_EQ(rank, 0);
    safety::clear_cache();
}

TEST(defense_trap_names)
{
    CHECK_EQ(defense::TRAP_NAMES[safety::ROOM], std::string("ROOM"));
    CHECK_EQ(defense::TRAP_NAMES[safety::UNCERTAIN_DEAD_END], std::string("MAYBE"));
    CHECK_EQ(defense::TRAP_NAMES[safety::DEAD_END], std::string("TRAPPED"));
    bool threw = false;
    try {
        (void)defense::TRAP_NAMES[3];
    } catch (const std::out_of_range&) {
        threw = true;
    }
    CHECK(threw);
}
