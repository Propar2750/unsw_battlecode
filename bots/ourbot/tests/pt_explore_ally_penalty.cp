// Port of v22 tests/test_explore_ally_penalty.py (17 tests; 16 ported, 1 not ported: see NOT_PORTED).
// Spec docs/specs/2026-10-02-explore-ally-penalty.md. Board as in test_explore: 21x21, every tile seen except
// the ones a test marks, our head (8, 10) facing north with the body straight south; we are team 0, id 7, round 1.
// Python's monkeypatch of intel._cheb ("no distance computed") has no C++ seam: those asserts are dropped
// (NOT_PORTED lists them as partial), the behavioural asserts are kept.
#include "check.hh"
#include "config.hpp"
#include "enemy_length.hpp"
#include "explorer.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"
#include <algorithm>

using namespace pt;

namespace {
using XYs = std::vector<std::pair<int, int>>;
using explorer::Cand;
constexpr int NOW = 1;
constexpr int PORTAL = 3;

policy::Policy off_policy()
{
    policy::Policy p = policy::NORMAL;
    p.explore_ally_penalty = 0;
    return p;
}
const policy::Policy NO_PEN = off_policy();

// #41: seen in round NOW, the round every call is in (was round 0): this turn's sprint plan walks only tiles seen this
// round (spec 2026-10-06-sprint-checks-41 §5, §6.3), as a dragon's neighbours always are in a game.
mapping::Map make(int w = 21, int h = 21)
{
    mapping::Map m(w, h);
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    m.last_seen.assign(static_cast<std::size_t>(m.n), NOW);
    see_all(m);
    return m;
}

void unseen(mapping::Map& m, const XYs& xys)
{
    for (const auto& [x, y] : xys) m.last_seen[static_cast<std::size_t>(m.idx(x, y))] = -1;
}

std::vector<int> body_at(mapping::Map& m, const XYs& xys_tail_first)
{
    std::vector<int> b = tiles(m, xys_tail_first);
    stamp_self(m, b);
    return b;
}

struct Start {
    mapping::Map m;
    std::vector<int> body;
    int head;
};
Start start(const XYs& unknown = {})
{
    mapping::Map m = make();
    m.my_team = 0;
    m.my_id = 7;
    unseen(m, unknown);
    std::vector<int> b = body_at(m, {{8, 12}, {8, 11}, {8, 10}});
    const int head = m.idx(8, 10);
    return Start{std::move(m), std::move(b), head};
}

// A dragon head on (x, y) seen this round, listed as Map.update would: an ally's in m.ally_heads, an enemy's
// in m.enemy_view.
int ally(mapping::Map& m, int x, int y, int did = 4, int team = 0)
{
    const int i = m.idx(x, y);
    m.occ[static_cast<std::size_t>(i)] = mapping::pack_occ(team, 1, 0, did);
    m.last_seen[static_cast<std::size_t>(i)] = NOW;
    (team == m.my_team ? m.ally_heads : m.enemy_view).push_back(i);
    return i;
}

void clear_caches()
{
    pathfinding::clear_cache();
    safety::clear_cache();
}

// explore_dir's first direction, -1 for None, from clean caches.
int first(const mapping::Map& m, const std::vector<int>& body, int head, int heading = 0,
          const policy::Policy& pol = policy::NORMAL)
{
    clear_caches();
    auto p = explorer::explore_dir(m, body, head, NOW, heading, pol);
    return p && !p->empty() ? (*p)[0] : -1;
}

std::vector<Cand> today(std::vector<Cand> cands, int heading)
{
    std::stable_sort(cands.begin(), cands.end(), [&](const Cand& a, const Cand& b) {
        return std::make_pair(std::get<0>(a), std::get<1>(a) != heading) <
               std::make_pair(std::get<0>(b), std::get<1>(b) != heading);
    });
    return cands;
}

// 9 candidates: ties, every first step, a portal side, the head crossing, BFS order mixed.
std::vector<Cand> many(const mapping::Map& m, int head)
{
    auto i = [&](int x, int y) { return m.idx(x, y); };
    return {{1, E, head, E},      {3, N, i(8, 7), -1},  {3, W, i(5, 10), -1}, {4, N, i(8, 7), N},
            {4, E, i(12, 10), -1}, {4, S, i(8, 14), -1}, {3, E, i(11, 10), -1}, {5, W, i(3, 10), -1},
            {2, N, i(9, 9), -1}};
}
}  // namespace

// --- penalised vs unpenalised, by distance ---

PT_TEST(explore_ally_penalty__test_penalised_loses_to_unpenalised_up_to_3_farther)
{
    for (int k : {1, 2}) {
        pt::reset();
        // A: (8, 7) north at 3, the ally on (8, 5) is 2 from it: 3 + 3 = 6. B: east at 3 + k, ally not closer
        auto [m, body, head] = start({{8, 7}, {11 + k, 10}});
        CHECK_EQ(first(m, body, head), N);   // without the ally: A
        ally(m, 8, 5);
        CHECK_EQ(first(m, body, head), E);
    }
}

PT_TEST(explore_ally_penalty__test_exactly_3_farther_is_a_tie_broken_by_the_heading)
{
    auto [m, body, head] = start({{8, 7}, {14, 10}});   // A 3 + 3 = 6, B 6
    ally(m, 8, 5);
    CHECK_EQ(first(m, body, head, N), N);
    CHECK_EQ(first(m, body, head, E), E);
}

PT_TEST(explore_ally_penalty__test_penalised_beats_one_4_or_more_farther)
{
    auto [m, body, head] = start({{8, 7}, {15, 10}});   // A 3 + 3 = 6, B 7
    ally(m, 8, 5);
    CHECK_EQ(first(m, body, head, E), N);   // even with the heading on B's side
}

PT_TEST(explore_ally_penalty__test_unlinked_portal_target_is_the_portal_tile)
{
    // portal on (8, 7)'s north side counts 4; the ally on (8, 5) is 2 from (8, 7), we are 3: 7
    auto [m, body, head] = start({{13, 10}});   // B east at 5
    m.set_edge(m.idx(8, 7), N, PORTAL, 7);
    CHECK_EQ(first(m, body, head), N);
    ally(m, 8, 5);
    CHECK_EQ(first(m, body, head), E);
}

// --- who counts ---

PT_TEST(explore_ally_penalty__test_a_tie_is_not_penalised)
{
    auto [m, body, head] = start({{8, 7}, {12, 10}});   // A 3, B 4
    ally(m, 8, 4);                                      // 3 from A, as we are
    CHECK_EQ(first(m, body, head), N);
}

PT_TEST(explore_ally_penalty__test_our_queen_as_the_only_ally_head_gives_no_penalty)
{
    for (int did : {0, 1}) {
        pt::reset();
        auto [m, body, head] = start({{8, 7}, {12, 10}});
        ally(m, 8, 5, did);
        CHECK_EQ(first(m, body, head), N);   // (Python also asserted intel._cheb is never called: not ported)
        ally(m, 7, 5, 2);                    // a normal ally beside her does count
        CHECK_EQ(first(m, body, head), E);
    }
}

PT_TEST(explore_ally_penalty__test_an_enemy_head_closer_is_not_penalised)
{
    auto [m, body, head] = start({{8, 7}, {12, 10}});
    ally(m, 8, 5, 9, 1);
    CHECK(m.ally_heads.empty());
    CHECK_EQ(first(m, body, head), N);
}

PT_TEST(explore_ally_penalty__test_several_allies_closer_add_the_penalty_once)
{
    // A: (8, 7) at 3, allies (8, 5) and (7, 6) both closer: 6 once (9 if twice). B: (15, 10) at 7
    auto [m, body, head] = start({{8, 7}, {15, 10}});
    ally(m, 8, 5);
    ally(m, 7, 6);
    CHECK_EQ(first(m, body, head), N);
}

PT_TEST(explore_ally_penalty__test_all_candidates_penalised_keep_todays_order)
{
    // A (8, 7) at 3, B (12, 10) at 4; (8, 5) is closer to A, (13, 9) closer to B
    auto [m, body, head] = start({{8, 7}, {12, 10}});
    ally(m, 8, 5);
    ally(m, 13, 9);
    auto with_allies = explorer::explore_dir(m, body, head, NOW, E, policy::NORMAL);
    CHECK(with_allies.has_value());
    CHECK(with_allies == explorer::explore_dir(m, body, head, NOW, E, NO_PEN));
    if (with_allies && !with_allies->empty()) CHECK_EQ((*with_allies)[0], N);
}

PT_TEST(explore_ally_penalty__test_crossing_from_our_head_tile_is_never_penalised)
{
    // the crossing E from the head counts 1; (8, 7) north counts 3; the ally right next to us
    auto [m, body, head] = start({{8, 7}});
    m.set_edge(head, E, PORTAL, 7);
    ally(m, 9, 9);
    CHECK_EQ(first(m, body, head), E);
    // even an ally head listed on our own tile (impossible in a game) leaves it alone
    std::vector<Cand> cands{{1, E, head, E}, {3, N, m.idx(8, 7), -1}};
    m.ally_heads = {head};
    m.occ[static_cast<std::size_t>(head)] = mapping::pack_occ(0, 1, 0, 4);
    explorer::_sort(m, cands, head, NOW, N, policy::NORMAL);
    CHECK(cands[0] == Cand(1, E, head, E));
}

// --- the queen and a penalty of 0: today's order, byte for byte ---

PT_TEST(explore_ally_penalty__test_queen_and_penalty_0_sort_exactly_as_today)
{
    for (const policy::Policy* pol : {&policy::QUEEN, &NO_PEN}) {
        pt::reset();
        auto [m, body, head] = start();
        for (auto [x, y] : XYs{{8, 5}, {7, 6}, {12, 9}, {4, 10}, {8, 15}}) ally(m, x, y);   // allies closer to most targets
        for (int heading = 0; heading < 4; ++heading) {
            auto cands = many(m, head);
            explorer::_sort(m, cands, head, NOW, heading, *pol);
            CHECK(cands == today(many(m, head), heading));
        }
    }
}

PT_TEST(explore_ally_penalty__test_queen_explore_dir_is_unchanged_by_allies)
{
    auto [m, body, head] = start({{8, 7}, {12, 10}});
    auto before = explorer::explore_dir(m, body, head, NOW, N, policy::QUEEN);
    ally(m, 8, 5);
    clear_caches();
    CHECK(explorer::explore_dir(m, body, head, NOW, N, policy::QUEEN) == before);
}

PT_TEST(explore_ally_penalty__test_no_ally_head_sorts_as_today_without_distances)
{
    auto [m, body, head] = start();
    auto cands = many(m, head);
    explorer::_sort(m, cands, head, NOW, N, policy::NORMAL);
    CHECK(cands == today(many(m, head), N));
}

// --- only the order changes ---

// monkeypatches safety.safe_check to record its calls: not ported (NOT_PORTED): test_same_first_steps_rejected_either_way

PT_TEST(explore_ally_penalty__test_a_penalised_candidate_is_still_taken_when_the_others_are_rejected)
{
    // Python: a fake safe_check rejected B's first step east (9, 10). Here an enemy head on (10, 10) (length 2,
    // shorter than us) rejects that step through enemy_check, and leaves the north step (8, 9) alone.
    auto [m, body, head] = start({{8, 7}, {12, 10}});
    ally(m, 8, 5);
    m.enemy_view.push_back(m.idx(10, 10));
    m.occ[static_cast<std::size_t>(m.idx(10, 10))] = mapping::pack_occ(1, 1, 0, 9);
    m.last_seen[static_cast<std::size_t>(m.idx(10, 10))] = NOW;
    enemy_length::enemies.table.set(9, {NOW, false, 2});
    CHECK_EQ(first(m, body, head), N);
}

// --- DEBUG log (spec §5) ---

PT_TEST(explore_ally_penalty__test_debug_logs_when_the_penalty_changes_the_first_candidate)
{
    for (bool debug : {false, true}) {
        pt::reset();
        config::DEBUG = debug;
        explorer::ally_log.clear();
        auto [m, body, head] = start({{8, 7}, {12, 10}});   // A 3 + 3 = 6, B 4
        ally(m, 8, 5);
        CHECK_EQ(first(m, body, head), E);
        if (debug) {
            CHECK_EQ(explorer::ally_log.size(), 1u);
            if (explorer::ally_log.size() == 1) {
                const auto& l = explorer::ally_log[0];
                CHECK_EQ(l.size(), 5u);
                CHECK_EQ(std::get<std::string>(l.at(0)), std::string("EXPLORE ally"));
                CHECK_EQ(std::get<int>(l.at(1)), NOW);
                CHECK_EQ(std::get<std::string>(l.at(2)), std::string("8,7"));
                CHECK_EQ(std::get<std::string>(l.at(3)), std::string("->"));
                CHECK_EQ(std::get<std::string>(l.at(4)), std::string("12,10"));
            }
        } else {
            CHECK(explorer::ally_log.empty());
        }
        explorer::ally_log.clear();
    }
}

PT_TEST(explore_ally_penalty__test_debug_no_log_when_the_first_candidate_is_unchanged)
{
    config::DEBUG = true;
    explorer::ally_log.clear();
    auto [m, body, head] = start({{8, 7}, {12, 10}});
    ally(m, 13, 9);   // penalises B only: A stays first
    CHECK_EQ(first(m, body, head), N);
    ally(m, 8, 4);    // a tie on A: still nothing
    CHECK_EQ(first(m, body, head), N);
    CHECK(explorer::ally_log.empty());
}
