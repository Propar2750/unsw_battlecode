// Hand tests for spec docs/specs/2026-10-08-explore-enemy-pull.md: a normal dragon's explore ranks candidates by
// Chebyshev distance to the nearest enemy tile seen this round (option D), collects every candidate within
// EXPLORE_RADIUS while the pull is active, and compares the sticky target on enemy distance. Board as in pt_explore:
// 21x21, every tile and edge seen except the ones a test marks; our head (8, 10) facing north with the body straight
// south; we are team 0, id 7, round 1.
#include "check.hh"
#include "config.hpp"
#include "enemy_length.hpp"
#include "explorer.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"
#include <algorithm>
#include <string>

using namespace pt;

namespace {
using XYs = std::vector<std::pair<int, int>>;
using explorer::Cand;
constexpr int NOW = 1;

policy::Policy off_policy()
{
    policy::Policy p = policy::NORMAL;
    p.explore_enemy_pull = false;
    return p;
}
const policy::Policy NO_PULL = off_policy();

// Seen in round NOW, the round every call is in: this turn's sprint plan walks only tiles seen this round.
mapping::Map make()
{
    mapping::Map m(21, 21);
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    m.last_seen.assign(static_cast<std::size_t>(m.n), NOW);
    see_all(m);
    return m;
}

void unseen(mapping::Map& m, const XYs& xys)
{
    for (const auto& [x, y] : xys) m.last_seen[static_cast<std::size_t>(m.idx(x, y))] = -1;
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
    std::vector<int> b = tiles(m, {{8, 12}, {8, 11}, {8, 10}});
    stamp_self(m, b);
    const int head = m.idx(8, 10);
    return Start{std::move(m), std::move(b), head};
}

// An enemy dragon tile on (x, y) seen in round `seen` (a body tile unless head: then also in m.enemy_view).
int enemy(mapping::Map& m, int x, int y, int seen = NOW, bool head = false)
{
    const int i = m.idx(x, y);
    m.occ[static_cast<std::size_t>(i)] = mapping::pack_occ(1, head ? 1 : 0, 0, 9);
    m.last_seen[static_cast<std::size_t>(i)] = seen;
    if (head) m.enemy_view.push_back(i);
    return i;
}

void clear_caches()
{
    pathfinding::clear_cache();
    safety::clear_cache();
}

// explore_dir's path from clean caches, walked to its last tile: the tile index it ends on (for a final crossing,
// the portal tile), -1 for None.
int target(const mapping::Map& m, const std::vector<int>& body, int head, int heading = N,
           const policy::Policy& pol = policy::NORMAL)
{
    clear_caches();
    auto p = explorer::explore_dir(m, body, head, NOW, heading, pol);
    if (!p) return -1;
    int t = head;
    for (int d : *p) {
        const int nxt = m.nbr[static_cast<std::size_t>(t * 4 + d)];
        if (nxt < 0) break;
        t = nxt;
    }
    return t;
}

std::vector<Cand> plain(std::vector<Cand> cands, int heading)
{
    std::stable_sort(cands.begin(), cands.end(), [&](const Cand& a, const Cand& b) {
        return std::make_pair(std::get<0>(a), std::get<1>(a) != heading) <
               std::make_pair(std::get<0>(b), std::get<1>(b) != heading);
    });
    return cands;
}

// The "EXPLORE enemy" lines in ally_log.
std::vector<PyLogLine> enemy_lines()
{
    std::vector<PyLogLine> out;
    for (const PyLogLine& l : explorer::ally_log)
        if (std::get<std::string>(l.at(0)) == "EXPLORE enemy") out.push_back(l);
    return out;
}
}  // namespace

// --- the order ---

PT_TEST(explore_enemy_pull__orders_by_enemy_distance_over_our_distance)
{
    // A (8, 7) north at 3, 8 from the enemy; B (14, 10) east at 6, 2 from the enemy body tile on (16, 10)
    auto [m, body, head] = start({{8, 7}, {14, 10}});
    CHECK_EQ(target(m, body, head), m.idx(8, 7));   // no enemy: the nearer one
    enemy(m, 16, 10);
    CHECK_EQ(target(m, body, head), m.idx(14, 10));
    CHECK_EQ(target(m, body, head, N, NO_PULL), m.idx(8, 7));   // switch off: as before
}

PT_TEST(explore_enemy_pull__ties_on_enemy_distance_go_to_dist_then_heading)
{
    mapping::Map m = make();
    m.my_team = 0;
    const int head = m.idx(8, 10);
    const std::vector<int> enemies{m.idx(8, 0)};
    auto i = [&](int x, int y) { return m.idx(x, y); };
    // enemy distances: (8, 3) 3; (8, 7), (11, 7), (4, 7) 7; (8, 12) 9 (wrapped: 21 - 12)
    const std::vector<Cand> cands{{2, S, i(8, 12), -1}, {5, W, i(4, 7), -1}, {3, N, i(8, 7), -1},
                                  {3, E, i(11, 7), -1}, {6, N, i(8, 3), -1}, {1, E, head, E}};
    // the head crossing is at the head: max(0, 10) = 10 from (8, 0), so it sorts last
    std::vector<Cand> c = cands;
    explorer::_sort(m, c, NOW, E, enemies);
    CHECK(c == (std::vector<Cand>{{6, N, i(8, 3), -1}, {3, E, i(11, 7), -1}, {3, N, i(8, 7), -1},
                                  {5, W, i(4, 7), -1}, {2, S, i(8, 12), -1}, {1, E, head, E}}));
    c = cands;
    explorer::_sort(m, c, NOW, N, enemies);
    CHECK(c == (std::vector<Cand>{{6, N, i(8, 3), -1}, {3, N, i(8, 7), -1}, {3, E, i(11, 7), -1},
                                  {5, W, i(4, 7), -1}, {2, S, i(8, 12), -1}, {1, E, head, E}}));
    // no enemies: (dist, heading) as before
    for (int heading = 0; heading < 4; ++heading) {
        c = cands;
        explorer::_sort(m, c, NOW, heading, {});
        CHECK(c == plain(cands, heading));
    }
}

// --- who pulls ---

PT_TEST(explore_enemy_pull__queen_is_unchanged_by_enemies)
{
    auto [m, body, head] = start({{8, 7}, {14, 10}});
    const int before = target(m, body, head, N, policy::QUEEN);
    CHECK_EQ(before, m.idx(8, 7));
    enemy(m, 16, 10);
    CHECK(explorer::_enemy_tiles(m, NOW, policy::QUEEN).empty());
    CHECK_EQ(target(m, body, head, N, policy::QUEEN), before);
}

PT_TEST(explore_enemy_pull__no_enemy_gives_the_old_order)
{
    auto [m, body, head] = start({{8, 7}, {14, 10}, {5, 10}, {8, 14}});
    CHECK(explorer::_enemy_tiles(m, NOW, policy::NORMAL).empty());
    for (int heading = 0; heading < 4; ++heading) {
        const int with_pull = target(m, body, head, heading);
        pt::reset();
        CHECK_EQ(with_pull, target(m, body, head, heading, NO_PULL));
        pt::reset();
    }
}

PT_TEST(explore_enemy_pull__an_enemy_seen_in_an_earlier_round_does_not_pull)
{
    auto [m, body, head] = start({{8, 7}, {14, 10}});
    enemy(m, 16, 10, NOW - 1);
    CHECK(explorer::_enemy_tiles(m, NOW, policy::NORMAL).empty());
    CHECK_EQ(target(m, body, head), m.idx(8, 7));
    m.last_seen[static_cast<std::size_t>(m.idx(16, 10))] = NOW;   // seen this round: it pulls
    CHECK(explorer::_enemy_tiles(m, NOW, policy::NORMAL) == std::vector<int>{m.idx(16, 10)});
    CHECK_EQ(target(m, body, head), m.idx(14, 10));
}

// --- the cap ---

PT_TEST(explore_enemy_pull__collects_past_explore_tries_only_while_pulled)
{
    // 8 unseen tiles within 4 steps on the west / north side, and (17, 10) 9 steps east, 2 from the enemy on (19, 10).
    // Without the pull collection stops at 7 nearer ones, so (17, 10) is never a candidate.
    const XYs near{{8, 8}, {6, 10}, {7, 9}, {7, 11}, {6, 9}, {6, 11}, {5, 10}, {7, 8}};
    XYs unknown = near;
    unknown.push_back({17, 10});
    auto [m, body, head] = start(unknown);
    enemy(m, 19, 10);
    CHECK_EQ(target(m, body, head), m.idx(17, 10));
    pt::reset();
    const int t = target(m, body, head, N, NO_PULL);
    bool is_near = false;
    for (const auto& [x, y] : near) is_near = is_near || m.idx(x, y) == t;
    CHECK(is_near);   // one of the 7 nearer ones, never (17, 10)
}

// --- the sticky target ---

PT_TEST(explore_enemy_pull__sticky_target_switches_on_the_enemy_distance_margin)
{
    // last round's target T (12, 10), 4 from us, 4 from the enemy on (16, 10). B is EXPLORE_STICKY_MARGIN (3) tiles
    // closer to the enemy: (15, 10) at 1 switches; (14, 10) at 2 does not, T is kept.
    for (const auto& [bx, want_b] : std::vector<std::pair<int, bool>>{{15, true}, {14, false}}) {
        pt::reset();
        auto [m, body, head] = start({{12, 10}, {bx, 10}});
        enemy(m, 16, 10);
        explorer::target = explorer::Key(m.idx(12, 10), -1);
        explorer::target_round = NOW - 1;
        CHECK_EQ(target(m, body, head), want_b ? m.idx(bx, 10) : m.idx(12, 10));
    }
    // without the enemy T's distance (4) is compared: (15, 10) at 7 is farther, T is kept
    pt::reset();
    auto [m, body, head] = start({{12, 10}, {15, 10}});
    explorer::target = explorer::Key(m.idx(12, 10), -1);
    explorer::target_round = NOW - 1;
    CHECK_EQ(target(m, body, head), m.idx(12, 10));
}

// --- safety unchanged ---

PT_TEST(explore_enemy_pull__an_enemy_refused_first_step_is_still_refused)
{
    // B (11, 11): 4 steps, first step east (9, 10) (south is our body), 1 from the enemy on (10, 10); A (5, 10): 3
    // steps west, 5 from it. A body tile there pulls B first and B is taken; a head there (length 2, shorter than us)
    // pulls the same, but enemy_check refuses the east step: A is taken. Refused, not blacklisted.
    for (bool head_there : {false, true}) {
        pt::reset();
        auto [m, body, head] = start({{5, 10}, {11, 11}});
        enemy(m, 10, 10, NOW, head_there);
        enemy_length::enemies.table.set(9, {NOW, false, 2});
        CHECK_EQ(target(m, body, head), head_there ? m.idx(5, 10) : m.idx(11, 11));
        CHECK(explorer::blacklist.empty());
    }
}

// --- DEBUG log (spec §7) ---

PT_TEST(explore_enemy_pull__debug_logs_when_the_pull_changes_the_first_candidate)
{
    for (bool debug : {false, true}) {
        pt::reset();
        config::DEBUG = debug;
        explorer::ally_log.clear();
        auto [m, body, head] = start({{8, 7}, {14, 10}});
        enemy(m, 16, 10);
        CHECK_EQ(target(m, body, head), m.idx(14, 10));
        const std::vector<PyLogLine> lines = enemy_lines();
        if (debug) {
            CHECK_EQ(lines.size(), 1u);
            if (lines.size() == 1) {
                const auto& l = lines[0];
                CHECK_EQ(l.size(), 5u);
                CHECK_EQ(std::get<int>(l.at(1)), NOW);
                CHECK_EQ(std::get<std::string>(l.at(2)), std::string("8,7"));
                CHECK_EQ(std::get<std::string>(l.at(3)), std::string("->"));
                CHECK_EQ(std::get<std::string>(l.at(4)), std::string("14,10"));
            }
        } else {
            CHECK(explorer::ally_log.empty());
        }
        explorer::ally_log.clear();
    }
}

PT_TEST(explore_enemy_pull__debug_no_log_when_the_first_candidate_is_unchanged)
{
    config::DEBUG = true;
    explorer::ally_log.clear();
    auto [m, body, head] = start({{8, 7}, {14, 10}});
    enemy(m, 8, 4);   // A is nearest the enemy and to us
    CHECK_EQ(target(m, body, head), m.idx(8, 7));
    CHECK(enemy_lines().empty());
}
