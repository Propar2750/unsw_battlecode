// Port of v22 tests/test_queen_cpu.py (7 tests; 7 ported, 0 not ported). The parametrized tests loop over
// their parameter lists (39 Python cases in all), with pt::reset() before each case.
#include "check.hh"
#include "defense.hpp"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"
#include "selfbody.hpp"
#include <algorithm>
#include <map>
#include <optional>
#include <set>
#include <tuple>
#include <vector>

using namespace pt;

namespace {
const int NOW = 50;
const std::vector<XY> QUEEN10 = {{10, 10}, {10, 11}, {10, 12}, {10, 13}, {9, 13},
                                 {8, 13},  {8, 12},  {8, 11},  {8, 10},  {8, 9}};

// One BOARDS entry: enemies [(xys head first, id)], kelp, pearls, lengths [(id, sure, n)] overrides.
struct Board {
    std::vector<std::pair<std::vector<XY>, int>> enemies;
    std::set<XYD> kelp;
    std::set<XY> pearls;
    std::vector<std::tuple<int, bool, int>> lengths;
};

const std::vector<Board> BOARDS = {
    // open board, one short enemy and one long one
    Board{{{{{12, 10}, {13, 10}}, 9}, {{{11, 7}, {12, 7}, {13, 7}, {13, 8}}, 11}},
          {},
          {},
          {{9, true, 2}, {11, false, 4}}},
    // kelp walls, a pearl on the way (a paid step paid for), an enemy with no record
    Board{{{{{13, 9}, {13, 8}, {13, 7}}, 9}, {{{7, 7}, {6, 7}}, 12}},
          {{11, 9, E}, {11, 10, E}, {12, 11, N}, {9, 8, S}},
          {{12, 9}, {11, 8}, {9, 9}},
          {{9, true, 3}}},
    // enemies packed round the queen, bodies as barriers
    Board{{{{{11, 11}, {12, 11}, {12, 12}}, 9}, {{{9, 9}, {9, 8}, {10, 8}}, 11}, {{{11, 13}, {11, 14}}, 13}},
          {},
          {},
          {{9, true, 3}, {11, true, 12}, {13, false, 2}}},
};

struct Setup {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
};

// The queen (id 0, team A) on a 20x20 board.
Setup setup(const std::vector<XY>& body_xys, const Board& b = Board{})
{
    const int w = 20, h = 20;
    Setup s{FakeCt(w, h, body_xys.at(0), 3, 0, Team::A, D::NORTH, -1), mapping::Map(w, h), selfbody::SelfBody()};
    s.ct.set_body(body_xys);
    for (const auto& [xys, did] : b.enemies) s.ct.place(xys, did, Team::B);
    s.ct.kelp.insert(b.kelp.begin(), b.kelp.end());
    s.ct.pearls.insert(b.pearls.begin(), b.pearls.end());
    s.m.update(s.ct, NOW);
    s.body.update(s.ct, s.m);
    enemy_length::enemies.update(s.ct, s.m);
    for (const auto& [did, sure, n] : b.lengths) enemy_length::enemies.table.set(did, {NOW, sure, n});
    return s;
}

// Enemy heads seen this round, in enemy_view order without repeats.
std::vector<int> heads(const mapping::Map& m)
{
    std::vector<int> out;
    for (int h : m.enemy_view) {
        if (std::find(out.begin(), out.end(), h) != out.end()) continue;
        if ((m.occ.at(static_cast<std::size_t>(h)) & 4) && m.last_seen.at(static_cast<std::size_t>(h)) == NOW)
            out.push_back(h);
    }
    return out;
}

std::set<int> known(const std::vector<int>& tiles, std::size_t from = 0)
{
    std::set<int> out;
    for (std::size_t i = from; i < tiles.size(); ++i)
        if (tiles[i] >= 0) out.insert(tiles[i]);
    return out;
}

int defense_depth(const std::vector<int>& tiles)
{
    return pathfinding::free_steps(static_cast<int>(tiles.size()));   // defense-r05: free steps only
}

const std::vector<checks::Enemy> LEVELS = {checks::Enemy::E4, checks::Enemy::E1};   // QUEEN, NORMAL
}  // namespace

PT_TEST(queen_cpu__test_reach_set_is_can_reach_for_every_tile)
{
    for (const Board& board : BOARDS) {
        for (int length : {2, 3, 4, 5, 8, 12, 20}) {
            pt::reset();
            auto [ct, m, body] = setup(QUEEN10, board);
            const std::set<int> blocked = known(body.tiles);
            for (int h : heads(m)) {
                const std::set<int> r = safety::reach_set(m, h, length, blocked, NOW);
                for (int idx = 0; idx < m.n; ++idx) {
                    const bool got = r.count(idx) != 0;
                    const bool want = safety::_can_reach(m, h, idx, length, blocked, NOW);
                    if (got != want) std::fprintf(stderr, "  h=%d idx=%d length=%d\n", h, idx, length);
                    CHECK_EQ(got, want);
                }
            }
        }
    }
}

PT_TEST(queen_cpu__test_enemy_check_pre_equals_enemy_check_on_every_end_tile)
{
    for (const Board& board : BOARDS) {
        for (const checks::Enemy level : LEVELS) {
            pt::reset();
            auto [ct, m, body] = setup(QUEEN10, board);
            const std::vector<int>& tiles = body.tiles;
            const defense::Ends ends = defense::end_tiles(m, tiles, m.idx(10, 10), NOW, static_cast<int>(tiles.size()));
            const int depth = defense_depth(tiles);
            const auto reaches = safety::enemy_reaches(m, NOW, known(tiles, static_cast<std::size_t>(depth)), level);
            CHECK(ends.size() > 0);
            for (const auto& [e, end] : ends) {
                const std::vector<int>& before = std::get<1>(end);
                safety::clear_cache();
                const bool want = safety::enemy_check(m, e, NOW, before, level);
                safety::clear_cache();
                const bool got = safety::enemy_check_pre(m, e, NOW, before, reaches, level);
                if (got != want) std::fprintf(stderr, "  e=%d level=%d\n", e, static_cast<int>(level));
                CHECK_EQ(got, want);
            }
        }
    }
}

PT_TEST(queen_cpu__test_enemy_check_pre_equals_enemy_check_with_sonar_reports)
{
    // a reported enemy head (sonar spec §6) whose 7x7 window covers some of her end tiles
    for (const Board& board : BOARDS) {
        for (const checks::Enemy level : LEVELS) {
            pt::reset();
            auto [ct, m, body] = setup(QUEEN10, board);
            // #34: was (14, 7); a report now flags only tiles it can reach, and on boards 2 and 3 the enemy
            // bodies and kelp wall (14, 7) off from every end tile. (10, 6) reaches (10, 9) on all three.
            intel::board.reported = {m.idx(10, 6)};
            const std::vector<int>& tiles = body.tiles;
            const defense::Ends ends = defense::end_tiles(m, tiles, m.idx(10, 10), NOW, static_cast<int>(tiles.size()));
            const int depth = defense_depth(tiles);
            const auto reaches = safety::enemy_reaches(m, NOW, known(tiles, static_cast<std::size_t>(depth)), level);
            bool any = false;
            for (const auto& [e, end] : ends) {   // #34: each end's after-body, -1 dropped, as defend passes
                std::set<int> after;
                for (int t : std::get<2>(end))
                    if (t >= 0) after.insert(t);
                any = any || safety::reported_danger(m, e, after, NOW);
            }
            CHECK(any);
            for (const auto& [e, end] : ends) {
                const std::vector<int>& before = std::get<1>(end);
                safety::clear_cache();
                const bool want = safety::enemy_check(m, e, NOW, before, level);
                safety::clear_cache();
                const bool got = safety::enemy_check_pre(m, e, NOW, before, reaches, level);
                if (got != want) std::fprintf(stderr, "  e=%d level=%d\n", e, static_cast<int>(level));
                CHECK_EQ(got, want);
            }
        }
    }
}

PT_TEST(queen_cpu__test_some_board_flags_some_end_tiles_and_not_others)
{
    // guard against the equality test passing trivially (all True or all False)
    auto [ct, m, body] = setup(QUEEN10, BOARDS[0]);
    const std::vector<int>& tiles = body.tiles;
    const defense::Ends ends = defense::end_tiles(m, tiles, m.idx(10, 10), NOW, static_cast<int>(tiles.size()));
    std::set<bool> got;
    for (const auto& [e, end] : ends) got.insert(safety::enemy_check(m, e, NOW, std::get<1>(end), checks::Enemy::E4));
    CHECK_EQ(got, (std::set<bool>{true, false}));
}

PT_TEST(queen_cpu__test_flag_ends_matches_the_full_searches)
{
    // defense-r05 (spec 2026-10-06-defense-r05 §3; replaces threats / distances): per end, the heads that could see
    // it and can reach it past its after-body, dist the fewest steps of any of them
    int some_flagged = 0, some_clear = 0;
    for (const Board& board : BOARDS) {
        pt::reset();
        auto [ct, m, body] = setup(QUEEN10, board);
        const std::vector<int>& tiles = body.tiles;
        const defense::Ends ends = defense::end_tiles(m, tiles, m.idx(10, 10), NOW, static_cast<int>(tiles.size()));
        const defense::Flags f = defense::flag_ends(m, ends, NOW);
        for (const auto& [e, end] : ends) {
            int want = defense::NO_REACH();
            for (int h : heads(m)) {
                if (!safety::in_view_box(m, h, e)) continue;
                const int length = *safety::reach_length(m, h, checks::Enemy::E4);
                if (!safety::_can_reach(m, h, e, length, known(std::get<2>(end)), NOW)) continue;
                for (int s = 1; s <= hp::SPRINT_ATTACK_MAX_STEPS; ++s) {   // the fewest steps: shrink the sprint cap
                    HpGuard g;
                    hp::SPRINT_ATTACK_MAX_STEPS = s;
                    if (safety::_can_reach(m, h, e, length, known(std::get<2>(end)), NOW)) {
                        want = std::min(want, s);
                        break;
                    }
                }
            }
            CHECK_EQ(f.dist.get(e), want);
            CHECK_EQ(f.reached_by_head.count(e) != 0, want < defense::NO_REACH());
            (want < defense::NO_REACH() ? some_flagged : some_clear) += 1;
        }
    }
    CHECK(some_flagged > 0 && some_clear > 0);
}

PT_TEST(queen_cpu__test_enemy_check_pre_fills_the_enemy_check_cache)
{
    auto [ct, m, body] = setup(QUEEN10, BOARDS[0]);
    const std::vector<int>& tiles = body.tiles;
    const int e = m.idx(11, 10);
    const auto reaches = safety::enemy_reaches(m, NOW, {}, checks::Enemy::E4);
    const bool got = safety::enemy_check_pre(m, e, NOW, tiles, reaches, checks::Enemy::E4);
    const safety::EnemyKey key{e, tiles, static_cast<int>(checks::Enemy::E4), {}};
    CHECK(safety::_enemy_cache.contains(key));
    if (safety::_enemy_cache.contains(key)) CHECK_EQ(safety::_enemy_cache.get(key), got);
}

PT_TEST(queen_cpu__test_no_enemy_in_view_is_never_flagged)
{
    auto [ct, m, body] = setup(QUEEN10);
    const auto reaches = safety::enemy_reaches(m, NOW, {}, checks::Enemy::E4);
    CHECK(reaches.empty());
    CHECK(safety::enemy_check_pre(m, m.idx(11, 10), NOW, body.tiles, reaches, checks::Enemy::E4) == false);
}
