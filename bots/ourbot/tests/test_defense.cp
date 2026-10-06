// Hand tests for defense (Task 23) on what the golden cases don't reach:
// - choose's ranking and its DEFENSE_ROOM_CHECKS cap with Python's slice rule (a negative cap counts from the
//   end; 0 checks nothing and returns (-1, DEAD_END, 0, 0)). The queen-survival tests do this with a
//   monkeypatched trap_class (not recorded); here the trap classes are seeded into safety's turn cache,
//   which trap_class reads first, under the same (body, room_tiles, cross_portals) key;
// - TRAP_NAMES, including a code it lacks (KeyError).
// Expected values were printed by the Python reference (defense.py at v22) with test_queen_survival's
// fake_choose on the same candidates.
#include "check.hh"
#include "defense.hpp"
#include "hyperparameters.hpp"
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
        cache.set(key, safety::SafetyVal(std::make_tuple(code, reached)));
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
    const int cap = hp::DEFENSE_ROOM_CHECKS;
    hp::DEFENSE_ROOM_CHECKS = 8;
    // test_queen_survival.py §4 asserts
    CHECK(fake_choose(m, {{1, 9, 1, TRAPPED, 3}, {2, 2, 1, ROOM, 40}}, {2}) == (C{2, ROOM, 40, 2}));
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
        const C r = fake_choose(m, {{1, 2, 1, TRAPPED, 5}, {2, 8, 1, ROOM, 75}, {3, 9, 1, ROOM, 75}}, {3});
        CHECK(std::get<0>(r) == 2 && std::get<3>(r) == 1);
    }
    {
        std::vector<std::tuple<int, int, int, int, int>> cands;
        for (int t = 1; t < 11; ++t) cands.emplace_back(t, 20 - t, 1, MAYBE, 1);
        cands.emplace_back(11, 0, 1, ROOM, 75);   // nearest to the threats: never checked
        const C r = fake_choose(m, cands, {});
        CHECK(std::get<0>(r) == 1 && std::get<1>(r) == MAYBE && std::get<3>(r) == 8);
    }
    // the cap as a Python slice. Python: 8 (4,0,75,3); 2 (2,1,7,2); 0 (-1,2,0,0); -1 (4,0,75,3);
    // -3 (1,2,3,1); -9 (-1,2,0,0)
    // #34 (spec 2026-10-04-queen-death-34.md §1c): -3 is now (2,1,7,2): its one checked end (1) is TRAPPED, so
    // checking goes on past the cap to the first non-TRAPPED end (2, MAYBE). 0 and -9 still check nothing.
    const std::vector<std::tuple<int, int, int, int, int>> cands = {
        {1, 9, 1, TRAPPED, 3}, {2, 5, 2, MAYBE, 7}, {3, 5, 1, MAYBE, 4}, {4, 1, 1, ROOM, 75}};
    const std::vector<std::tuple<int, C>> rows = {{8, {4, 0, 75, 3}}, {2, {2, 1, 7, 2}},   {0, {-1, 2, 0, 0}},
                                                  {-1, {4, 0, 75, 3}}, {-3, {2, 1, 7, 2}}, {-9, {-1, 2, 0, 0}}};
    for (const auto& [n, want] : rows) {
        hp::DEFENSE_ROOM_CHECKS = n;
        CHECK(fake_choose(m, cands, {3}) == want);
    }
    hp::DEFENSE_ROOM_CHECKS = cap;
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
