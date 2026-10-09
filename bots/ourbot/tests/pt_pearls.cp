// Port of v22 tests/test_pearls.py (32 tests; 32 ported, 0 not ported: see NOT_PORTED).
// pearls__41_*: not in v22, issue #41 (spec 2026-10-06-sprint-checks-41 §6.2, §12).
#include "check.hh"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "checks.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "movement.hpp"
#include "pearls.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "safety.hpp"
#include <set>
#include <string>
#include <vector>
using namespace pt;

namespace {

using First = std::optional<std::tuple<int, int, int>>;   // (idx, dist, first direction) or None

First F(int idx, int dist, int d) { return First(std::make_tuple(idx, dist, d)); }

// test_pearls._first: checks the whole path walks head -> idx in exactly dist steps, returns its first direction.
First first_of(const mapping::Map& m, int head, const pearls::PearlResult& got)
{
    if (!got) return std::nullopt;
    const auto& [idx, dist, path] = *got;
    CHECK_EQ(path.size(), static_cast<std::size_t>(dist));
    int t = head;
    for (int d : path) t = m.nbr[static_cast<std::size_t>(t * 4 + d)];
    CHECK_EQ(t, idx);
    CHECK(!path.empty());
    return F(idx, dist, path.empty() ? -1 : path[0]);
}

First find_nearest_pearl(const mapping::Map& m, int head, int now, const std::vector<int>& body)
{
    return first_of(m, head, pearls::find_nearest_pearl(m, head, now, body, policy::NORMAL));
}

First find_remembered_pearl(const mapping::Map& m, int head, int now, const std::vector<int>& body)
{
    return first_of(m, head, pearls::find_remembered_pearl(m, head, now, body, policy::NORMAL));
}

mapping::Map make(int w = 10, int h = 10)
{
    mapping::Map m(w, h);
    m.last_seen.assign(static_cast<std::size_t>(m.n), 1);   // whole board seen at round 1, no spawns known
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    see_all(m);                                              // every edge seen open, as around a real head
    return m;
}

std::vector<int> body_at(mapping::Map& m, const std::vector<XY>& xys_tail_first)
{
    std::vector<int> b = tiles(m, xys_tail_first);
    stamp_self(m, b);
    return b;
}

const std::vector<XY> SOUTH_TAIL{{5, 7}, {5, 6}, {5, 5}};   // head (5, 5) facing north

const std::vector<XY> POCKET{{6, 1}, {6, 2}, {6, 3}};         // 1-wide dead end, mouth at (6, 4)
const std::vector<XY> UP_TO_POCKET{{6, 8}, {6, 7}, {6, 6}};   // head (6, 6) facing north

void kelp_pocket(mapping::Map& m)
{
    for (const auto& [x, y] : POCKET) {
        m.set_edge(m.idx(x, y), E, 2, -1);
        m.set_edge(m.idx(x, y), W, 2, -1);
    }
    m.set_edge(m.idx(6, 1), N, 2, -1);
}

// A seen room x 0..5 plus a corridor y=5 x 6..9 whose far end leads into unseen space.
mapping::Map room_and_corridor()
{
    mapping::Map m = blank();
    std::vector<XY> open;
    for (int x = 0; x < 6; ++x)
        for (int y = 0; y < 12; ++y) open.push_back({x, y});
    for (int x = 6; x < 10; ++x) open.push_back({x, 5});
    carve(m, open, {{9, 5, E}});
    return m;
}

// An enemy head (team 1, id 9) on (x, y) seen in round now, listed in m.enemy_view as Map.update would, with its
// known minimum length (enemy_length.enemies) set to length.
int enemy_head(mapping::Map& m, int x, int y, int now = 1, int length = 2)
{
    const int i = m.idx(x, y);
    m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(1, 1, 0, 9));   // team 1 head
    m.last_seen[static_cast<std::size_t>(i)] = now;
    m.enemy_view.push_back(i);
    enemy_length::enemies.table.set(9, std::make_tuple(now, false, length));
    return i;
}

const std::vector<XY> LONG_EAST_TAIL{{0, 5}, {1, 5}, {2, 5}, {3, 5}, {4, 5}, {5, 5}, {5, 4}, {5, 3}};   // head (5, 3), len 8

std::vector<int> long_body(mapping::Map& m)
{
    m.my_team = 0;
    m.my_length = static_cast<int>(LONG_EAST_TAIL.size());
    return body_at(m, LONG_EAST_TAIL);
}

struct Big {
    mapping::Map m;
    std::vector<int> body;
};

// 30x30 open board, all seen in round now, head (5, 5) facing north (len 3).
Big big(int now = 10)
{
    mapping::Map m = blank(30, 30, now);
    see_all(m);
    std::vector<int> body = body_at(m, SOUTH_TAIL);
    return Big{std::move(m), std::move(body)};
}

const std::vector<XY> LONG5{{5, 9}, {5, 8}, {5, 7}, {5, 6}, {5, 5}};   // head (5, 5) facing north, length 5: 2 free steps

}  // namespace

// --- nearest pearl (unchanged behaviour on open boards) ---

PT_TEST(pearls__test_no_pearl_returns_none)
{
    mapping::Map m = make();
    CHECK(find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL)) == std::nullopt);
}

PT_TEST(pearls__test_bad_head_or_no_body_returns_none)
{
    mapping::Map m = make();
    put_pearl(m, 5, 3);
    CHECK(find_nearest_pearl(m, -1, 1, body_at(m, SOUTH_TAIL)) == std::nullopt);
    CHECK(find_nearest_pearl(m, m.idx(5, 5), 1, {}) == std::nullopt);
}

PT_TEST(pearls__test_existing_pearl_nearest_wins)
{
    mapping::Map m = make();
    put_pearl(m, 5, 2);   // 3 north
    put_pearl(m, 7, 5);   // 2 east
    CHECK_EQ(find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL)), F(m.idx(7, 5), 2, E));
}

PT_TEST(pearls__test_future_spawn_counts_if_due_when_we_arrive)
{
    mapping::Map m = make();
    put_spawn(m, 5, 2, 3);   // 3 steps: our 3rd step is in round 1 + 2 = 3
    CHECK_EQ(find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL)), F(m.idx(5, 2), 3, N));
}

PT_TEST(pearls__test_future_spawn_too_late_is_skipped)
{
    mapping::Map m = make();
    put_spawn(m, 5, 2, 4);   // spawns one round after we'd step on it
    put_pearl(m, 9, 5);
    CHECK_EQ(find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL)), F(m.idx(9, 5), 4, E));
}

PT_TEST(pearls__test_kelp_is_not_crossed)
{
    mapping::Map m = make();
    put_pearl(m, 6, 5);
    m.set_edge(m.idx(5, 5), E, 2, -1);   // kelp on our east side
    First got = find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL));
    CHECK(got.has_value());
    if (!got) return;
    CHECK_EQ(std::get<1>(*got), 3);   // around the kelp
}

PT_TEST(pearls__test_other_dragon_seen_now_blocks)
{
    mapping::Map m = make();
    put_pearl(m, 5, 3);
    m.occ[static_cast<std::size_t>(m.idx(5, 4))] = static_cast<int>(mapping::pack_occ(1, 0, 0, 9));
    First got = find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL));
    CHECK(got.has_value());
    if (!got) return;
    const int dist = std::get<1>(*got), fd = std::get<2>(*got);
    CHECK(dist == 4 && (fd == E || fd == W));
}

PT_TEST(pearls__test_own_neck_blocks_but_tail_frees)
{
    mapping::Map m = make();
    std::vector<int> body = body_at(m, SOUTH_TAIL);
    put_pearl(m, 5, 6);   // under our neck: not reachable at t=1
    put_pearl(m, 2, 2);   // 6 steps: farther than the neck pearl, a distractor only
    First got = find_nearest_pearl(m, m.idx(5, 5), 1, body);
    CHECK(got.has_value());
    if (!got) return;
    CHECK(std::get<0>(*got) == m.idx(5, 6) && std::get<1>(*got) == 3);   // loop round and come back once it's free
}

// --- search radius and known pearl tiles ---

PT_TEST(pearls__test_pearl_exactly_radius_steps_away_is_found)
{
    mapping::Map m = make(20, 20);
    const int r = hp::PEARL_RADIUS;
    put_pearl(m, 5 + r, 5);
    First got = find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL));
    CHECK_EQ(got, F(m.idx(5 + r, 5), r, E));
}

PT_TEST(pearls__test_pearl_one_step_past_radius_is_none)
{
    mapping::Map m = make(20, 20);
    put_pearl(m, 5 + hp::PEARL_RADIUS + 1, 5);
    CHECK(find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL)) == std::nullopt);
}

PT_TEST(pearls__test_radius_is_walking_distance_not_board_distance)
{
    mapping::Map m = make(20, 20);
    for (int y = 3; y < 8; ++y) m.set_edge(m.idx(6, y), E, 2, -1);   // kelp wall between x=6 and x=7, y 3..7
    put_pearl(m, 8, 5);   // 3 tiles east, 9 steps round the wall
    pathfinding::clear_cache();
    CHECK(find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL)) == std::nullopt);
    CHECK_EQ(pathfinding::bfs(m, m.idx(5, 5), 1)->dist_to(m.idx(8, 5)), 9);
}

PT_TEST(pearls__test_no_pearl_tiles_returns_none_without_searching)
{
    mapping::Map m = make();
    const int head = m.idx(5, 5);
    pathfinding::clear_cache();
    CHECK(find_nearest_pearl(m, head, 1, body_at(m, SOUTH_TAIL)) == std::nullopt);
    // only the start tile
    CHECK_EQ(pathfinding::bfs(m, head, 1, {}, 0)->order, (std::vector<int>{head}));
}

// --- trap avoidance ---

PT_TEST(pearls__test_skips_nearer_trap_pearl_for_farther_safe_one)
{
    mapping::Map m = blank();
    see_all(m);
    kelp_pocket(m);
    put_pearl(m, 6, 2);   // 4 away, inside the pocket
    put_pearl(m, 1, 6);   // 5 away, open ground
    First got = find_nearest_pearl(m, m.idx(6, 6), 1, body_at(m, UP_TO_POCKET));
    CHECK_EQ(got, F(m.idx(1, 6), 5, W));
}

PT_TEST(pearls__test_trap_only_pearl_gives_none)
{
    mapping::Map m = blank();
    see_all(m);
    kelp_pocket(m);
    put_pearl(m, 6, 2);
    CHECK(find_nearest_pearl(m, m.idx(6, 6), 1, body_at(m, UP_TO_POCKET)) == std::nullopt);
}

PT_TEST(pearls__test_enemy_pocket_pearl_is_skipped)
{
    mapping::Map m = blank();
    see_all(m);
    for (const auto& [x, y] : std::vector<XY>{{5, 1}, {5, 2}, {5, 3}, {7, 1}, {7, 2}, {7, 3}, {6, 0}})
        m.occ[static_cast<std::size_t>(m.idx(x, y))] = static_cast<int>(mapping::pack_occ(1, 0, 0, 9));
    put_pearl(m, 6, 2);
    put_pearl(m, 1, 6);
    First got = find_nearest_pearl(m, m.idx(6, 6), 1, body_at(m, UP_TO_POCKET));
    CHECK(got.has_value());
    if (!got) return;
    CHECK_EQ(std::get<0>(*got), m.idx(1, 6));
}

// Spec 2026-10-09-pearl-enoptl: no fog rule any more, ENOPTL decides by length. The corridor pearl (8, 5) ends with
// 1 tile of room reached ((9, 5); its E side unseen): T3 = (L / 3) * (1 - 1 / 20). A 3-long dragon (L 4 there) pays
// 1.267 (this turn's stop 0.85): taken, the nearer one. A 7-long one (L 8) pays 2.533: vetoed, and the room pearl
// (5, 9) is taken (was: the room pearl at every length, the fog candidate never taken while a ROOM one followed).
PT_TEST(pearls__test_prefers_farther_room_pearl_over_nearer_unknown)
{
    mapping::Map m = room_and_corridor();
    const int fog = put_pearl(m, 8, 5);   // 3 away, only exit is unseen
    put_pearl(m, 5, 9);   // 4 away, in the seen room
    First got = find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, {{3, 5}, {4, 5}, {5, 5}}));
    CHECK_EQ(got, F(fog, 3, E));
    CHECK(pearls::veto.size() == 0u);
    fresh_board();
    mapping::Map l = room_and_corridor();
    put_pearl(l, 8, 5);
    put_pearl(l, 5, 9);
    got = find_nearest_pearl(l, l.idx(5, 5), 1, body_at(l, {{0, 4}, {0, 5}, {1, 5}, {2, 5}, {3, 5}, {4, 5}, {5, 5}}));
    CHECK_EQ(got, F(l.idx(5, 9), 4, S));
    CHECK(pearls::veto.contains(l.idx(8, 5)) && pearls::veto.get(l.idx(8, 5)) == 1 + hp::PEARL_VETO_ROUNDS);
}

PT_TEST(pearls__test_takes_unknown_pearl_when_first_step_is_room)
{
    mapping::Map m = room_and_corridor();
    put_pearl(m, 8, 5);
    First got = find_nearest_pearl(m, m.idx(3, 5), 1, body_at(m, {{1, 5}, {2, 5}, {3, 5}}));
    CHECK_EQ(got, F(m.idx(8, 5), 5, E));
}

// Spec 2026-10-09-pearl-enoptl (was: refused, the first step's room is fog): one step east puts the head in the
// corridor whose only way on is unseen, but no first-step room rule is left. A 3-long dragon's stop (6, 5) scores
// 0.85 and the end 1.267 (T3 alone): taken.
PT_TEST(pearls__test_unknown_pearl_via_unseen_corridor_taken_by_a_short_dragon)
{
    mapping::Map m = room_and_corridor();
    put_pearl(m, 8, 5);
    CHECK_EQ(find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, {{3, 5}, {4, 5}, {5, 5}})), F(m.idx(8, 5), 3, E));
}

// Spec 2026-10-09-pearl-enoptl (was: never taken, the eat leaves no known room). The only step is the eat itself:
// this turn's stop is the end, one state scored once (now = end = 1.267, T3 with 1 tile reached, L 4): taken.
PT_TEST(pearls__test_unknown_pearl_one_step_away_scores_one_state)
{
    config::DEBUG = true;
    mapping::Map m = room_and_corridor();
    put_pearl(m, 8, 5);
    CHECK_EQ(find_nearest_pearl(m, m.idx(7, 5), 1, body_at(m, {{5, 5}, {6, 5}, {7, 5}})), F(m.idx(8, 5), 1, E));
    const std::vector<PyLogLine> want{{std::string("PEARL enoptl"), 1, std::string("8,5"), std::string("now=1.267"),
                                       std::string("end=1.267"), std::string("take")}};
    CHECK(checks::log == want);
    checks::log.clear();
}

// 1-wide corridor north from (6, 7) to (6, 0); (6, 0)'s sides and top unseen. Spec 2026-10-09-pearl-enoptl (was:
// refused at every length, the end is fog): ENOPTL prices the end by the tiles its room search reaches (2: T3 =
// (L / 3) * 0.9). A 3-long dragon (L 4 at the pearl) pays 1.2, its stop 0.7: taken.
PT_TEST(pearls__test_dilemma_style_corridor_end_just_out_of_view)
{
    mapping::Map m = blank();
    std::vector<XY> open;
    for (int x = 0; x < 12; ++x)
        for (int y = 7; y < 11; ++y) open.push_back({x, y});   // y=11 would wrap onto (6, 0)
    for (int y = 0; y < 7; ++y) open.push_back({6, y});
    carve(m, open, {{6, 0, N}, {6, 0, E}, {6, 0, W}});
    put_pearl(m, 6, 2);
    std::vector<int> body = body_at(m, {{6, 9}, {6, 8}, {6, 7}});   // heading north into the corridor
    CHECK_EQ(find_nearest_pearl(m, m.idx(6, 7), 1, body), F(m.idx(6, 2), 5, N));
}

// --- enemy heads: the first step never goes where one would sprint into us ---

PT_TEST(pearls__test_first_step_next_to_enemy_head_goes_round)
{
    // replay botv1-vs-claudebot13 big_empty round 142: S was next to the enemy head, W reaches the same pearl
    mapping::Map m = make();
    std::vector<int> body = long_body(m);
    const int p = put_pearl(m, 4, 2);   // W then N, or N then W
    enemy_head(m, 5, 1);   // next to (5, 2), our N step; 2 long, shorter than our 8
    // The candidate search still leaves the N step out (first_step_avoid): with nothing refused the path goes round.
    hp::PEARL_ENOPTL_MAX = 1e9;
    CHECK_EQ(find_nearest_pearl(m, m.idx(5, 3), 1, body), F(p, 2, W));
    // Spec 2026-10-09-pearl-enoptl (was: taken by W): the end (4, 2) is 2 steps from the 2-long unsure head (req 3,
    // add 1): T2 = (9 - 3) * 2/3 = 4 >= 2, vetoed.
    hp::PEARL_ENOPTL_MAX = 2.0;
    pathfinding::clear_cache();
    safety::clear_cache();
    CHECK(find_nearest_pearl(m, m.idx(5, 3), 1, body) == std::nullopt);
    CHECK(pearls::veto.contains(p) && pearls::veto.get(p) == 1 + hp::PEARL_VETO_ROUNDS);
}

PT_TEST(pearls__test_same_board_without_enemy_takes_bfs_order)
{
    mapping::Map m = make();
    std::vector<int> body = long_body(m);
    put_pearl(m, 4, 2);
    CHECK_EQ(find_nearest_pearl(m, m.idx(5, 3), 1, body), F(m.idx(4, 2), 2, N));
}

PT_TEST(pearls__test_pearl_on_the_dangerous_tile_is_not_a_first_step)
{
    mapping::Map m = make();
    std::vector<int> body = long_body(m);
    const int p = put_pearl(m, 5, 2);   // one step N, next to the enemy head
    enemy_head(m, 5, 1);
    hp::PEARL_ENOPTL_MAX = 1e9;   // the candidate search alone: round by E, N, W
    CHECK_EQ(find_nearest_pearl(m, m.idx(5, 3), 1, body), F(p, 3, E));
    // Spec 2026-10-09-pearl-enoptl (was: taken round by E, N, W): the end sits next to the 2-long unsure head (req 2,
    // add 0): T2 = 9 - 2 = 7, vetoed.
    hp::PEARL_ENOPTL_MAX = 2.0;
    pathfinding::clear_cache();
    safety::clear_cache();
    CHECK(find_nearest_pearl(m, m.idx(5, 3), 1, body) == std::nullopt);
    CHECK(pearls::veto.contains(p));
}

PT_TEST(pearls__test_enemy_head_not_shorter_than_us_is_ignored)
{
    mapping::Map m = make();
    std::vector<int> body = body_at(m, SOUTH_TAIL);   // length 3: a tie with the length-3 head
    m.my_team = 0;
    put_pearl(m, 5, 3);   // 2 north, via (5, 4) next to the enemy head
    enemy_head(m, 6, 4, 1, 3);
    CHECK_EQ(find_nearest_pearl(m, m.idx(5, 5), 1, body), F(m.idx(5, 3), 2, N));
}

PT_TEST(pearls__test_short_dragon_is_checked_too)
{
    mapping::Map m = make();
    std::vector<int> body = body_at(m, SOUTH_TAIL);   // length 3: no length gate
    m.my_team = 0;
    put_pearl(m, 5, 3);
    enemy_head(m, 6, 4, 1, 2);
    First got = find_nearest_pearl(m, m.idx(5, 5), 1, body);
    CHECK(got.has_value() && std::get<0>(*got) == m.idx(5, 3) && std::get<2>(*got) != N);
}

// --- remembered pearls (find_remembered_pearl) ---

PT_TEST(pearls__test_remembered_pearl_beyond_pearl_radius)
{
    auto [m, body] = big();
    put_pearl(m, 16, 5);   // 11 east (PEARL_RADIUS 8)
    CHECK(find_nearest_pearl(m, m.idx(5, 5), 10, body) == std::nullopt);
    CHECK_EQ(find_remembered_pearl(m, m.idx(5, 5), 10, body), F(m.idx(16, 5), 11, E));
}

PT_TEST(pearls__test_remembered_pearl_budget_counts_age)
{
    auto [m, body] = big(10);
    const int i = put_pearl(m, 16, 5);   // 11 steps
    m.last_seen[static_cast<std::size_t>(i)] = 10 - 14;   // 11 + 14 = 25: still counts
    CHECK_EQ(find_remembered_pearl(m, m.idx(5, 5), 10, body), F(i, 11, E));
    m.last_seen[static_cast<std::size_t>(i)] = 10 - 15;   // 26: too old
    CHECK(find_remembered_pearl(m, m.idx(5, 5), 10, body) == std::nullopt);
}

PT_TEST(pearls__test_remembered_pearl_radius)
{
    auto [m, body] = big();
    put_pearl(m, 5, 17);   // 12 south, but our body is south: 14 steps round it
    put_pearl(m, 17, 5);   // 12 east
    CHECK_EQ(find_remembered_pearl(m, m.idx(5, 5), 10, body), F(m.idx(17, 5), 12, E));
    m.pearl[static_cast<std::size_t>(m.idx(17, 5))] = 0;
    put_pearl(m, 18, 5);   // 13 east: out of radius
    CHECK(find_remembered_pearl(m, m.idx(5, 5), 10, body) == std::nullopt);
}

PT_TEST(pearls__test_remembered_pearl_skips_near_pearls_and_spawn_guesses)
{
    auto [m, body] = big();
    put_pearl(m, 8, 5);   // 3 east: find_nearest_pearl's job
    put_spawn(m, 16, 5, 3);   // 11 east, spawn due round 3 after we looked: a guess, not seen
    m.last_seen[static_cast<std::size_t>(m.idx(16, 5))] = 1;
    CHECK(find_remembered_pearl(m, m.idx(5, 5), 10, body) == std::nullopt);
}

PT_TEST(pearls__test_remembered_pearl_first_step_not_next_to_enemy_head)
{
    auto [m, body] = big();
    m.my_team = 0;
    put_pearl(m, 5, 0);   // 5 north: pearl search's job, so use 10 north
    m.pearl[static_cast<std::size_t>(m.idx(5, 0))] = 0;
    put_pearl(m, 5, 25);   // 10 north (wraps); 12 steps round the enemy-flagged N step
    enemy_head(m, 5, 3, 10);   // 2 north: next to our N step (5, 4); 2 long, shorter than our 3
    First got = find_remembered_pearl(m, m.idx(5, 5), 10, body);
    CHECK(got.has_value() && std::get<0>(*got) == m.idx(5, 25) && std::get<2>(*got) != N);
}

// --- whole paths, and the remembered budget in turns (free-step sprints) ---

PT_TEST(pearls__test_nearest_pearl_returns_the_whole_path)
{
    mapping::Map m = make();
    put_pearl(m, 7, 3);   // 2 east, 2 north of the head
    auto got = pearls::find_nearest_pearl(m, m.idx(5, 5), 1, body_at(m, SOUTH_TAIL), policy::NORMAL);
    CHECK(got.has_value());
    if (!got) return;
    auto [idx, dist, path] = *got;
    CHECK(idx == m.idx(7, 3) && dist == 4 && path.size() == 4u);
    std::sort(path.begin(), path.end());
    CHECK_EQ(path, (std::vector<int>{N, N, E, E}));
}

PT_TEST(pearls__test_remembered_pearl_budget_counts_turns_not_steps)
{
    mapping::Map m = blank(30, 30, 10);
    see_all(m);
    std::vector<int> body = body_at(m, LONG5);
    const int i = put_pearl(m, 15, 5);   // 10 steps east = 5 turns at 2 free steps
    m.last_seen[static_cast<std::size_t>(i)] = 10 - 20;   // 5 + 20 = 25: still counts (10 + 20 = 30 would not)
    CHECK_EQ(find_remembered_pearl(m, m.idx(5, 5), 10, body), F(i, 10, E));
    m.last_seen[static_cast<std::size_t>(i)] = 10 - 21;   // 5 + 21 = 26: too old
    CHECK(find_remembered_pearl(m, m.idx(5, 5), 10, body) == std::nullopt);
}

// --- #41: the turn plan handed back with the pearl (spec 2026-10-06-sprint-checks-41 §6.2) ---

PT_TEST(pearls__41_turn_out_param_only_written_on_success)
{
    // *turn is written only when a pearl is returned: the turn functions hand one plan to both searches.
    movement::TurnPlan preset;
    preset.steps = {W};
    {   // no pearl
        mapping::Map m = make();
        auto body = body_at(m, SOUTH_TAIL);
        movement::TurnPlan plan = preset;
        CHECK(pearls::find_nearest_pearl(m, m.idx(5, 5), 1, body, policy::NORMAL, &plan) == std::nullopt);
        CHECK(pearls::find_remembered_pearl(m, m.idx(5, 5), 1, body, policy::NORMAL, &plan) == std::nullopt);
        CHECK_EQ(plan.steps, preset.steps);
    }
    {   // the candidate gets a turn plan, then ENOPTL refuses it (a certain trap, vetoed): plan untouched (the fog
        // fallback this block tested is gone, spec 2026-10-09-pearl-enoptl)
        fresh_board();
        mapping::Map m = make();
        kelp_pocket(m);
        put_pearl(m, 6, 2);
        movement::TurnPlan plan = preset;
        CHECK(pearls::find_nearest_pearl(m, m.idx(6, 6), 1, body_at(m, UP_TO_POCKET), policy::NORMAL, &plan)
              == std::nullopt);
        CHECK_EQ(plan.steps, preset.steps);
    }
    {   // the only candidate's turn plan is empty: its first step (5,4) is not in view this round
        fresh_board();
        mapping::Map m = make();
        auto body = body_at(m, SOUTH_TAIL);
        put_pearl(m, 5, 3);
        m.last_seen[static_cast<std::size_t>(m.idx(5, 4))] = 0;
        movement::TurnPlan plan = preset;
        CHECK(pearls::find_nearest_pearl(m, m.idx(5, 5), 1, body, policy::NORMAL, &plan) == std::nullopt);
        CHECK_EQ(plan.steps, preset.steps);
    }
    {   // an empty stage-A plan skips the candidate (spec 2026-10-09-pearl-enoptl step 3). The board of
        // pearls__test_takes_unknown_pearl_when_first_step_is_room, which takes (8,5); with its first step (4,5) out
        // of view this round it has no plan: skipped, no veto.
        fresh_board();
        mapping::Map m = room_and_corridor();
        put_pearl(m, 8, 5);
        m.last_seen[static_cast<std::size_t>(m.idx(4, 5))] = 0;
        movement::TurnPlan plan = preset;
        CHECK(pearls::find_nearest_pearl(m, m.idx(3, 5), 1, body_at(m, {{1, 5}, {2, 5}, {3, 5}}), policy::NORMAL,
                                         &plan) == std::nullopt);
        CHECK_EQ(plan.steps, preset.steps);
        CHECK(!pearls::veto.contains(m.idx(8, 5)));
    }
    {   // a pearl: the plan is this turn's prefix of the returned path, exactly plan_turn's with checks::none() (a
        // normal dragon's nearest search runs stage A only, spec 2026-10-09-pearl-enoptl step 3)
        fresh_board();
        mapping::Map m = make();
        auto body = body_at(m, LONG5);   // 2 free steps
        const int p = put_pearl(m, 7, 3);
        const int head = m.idx(5, 5);
        movement::TurnPlan plan = preset;
        auto got = pearls::find_nearest_pearl(m, head, 1, body, policy::NORMAL, &plan);
        CHECK(got.has_value());
        if (!got) return;
        const std::vector<int>& path = std::get<2>(*got);
        CHECK_EQ(path.size(), 4u);
        CHECK_EQ(plan.steps, std::vector<int>(path.begin(), path.begin() + 2));
        CHECK_EQ(plan.next_dir, path[2]);
        const movement::TurnPlan want =
            movement::plan_turn(m, body, head, path, 1, std::set<int>{p}, checks::none(), policy::NORMAL);
        CHECK(plan.steps == want.steps && plan.next_dir == want.next_dir && plan.failed == want.failed);
    }
    {   // the remembered search hands its plan back too
        fresh_board();
        auto [m, body] = big();
        const int i = put_pearl(m, 16, 5);   // 11 east
        movement::TurnPlan plan = preset;
        auto got = pearls::find_remembered_pearl(m, m.idx(5, 5), 10, body, policy::NORMAL, &plan);
        CHECK(got.has_value() && std::get<0>(*got) == i);
        CHECK_EQ(plan.steps, std::vector<int>{E});
    }
}

PT_TEST(pearls__41_turn_end_has_room_now)
{
    hp::ROOM_TILES = 40;         // spec 2026-10-08-room20-queen-sprint2: this board is built for the old 40-tile
    hp::QUEEN_ROOM_TILES = 40;   // goal (both 20 now); pinned so the test still checks the same mechanism
    // 12 x 12: a 3 x 3 room (2..4, 3..5) whose only openings are (2,5)-(2,6) and (4,5)-(4,6) ((3,5) S is kelp); our
    // body lies along y=6, tail (10,6), head (3,6), length 8 (2 free steps); the open rows 7-11 below. The pearl (4,3)
    // is W, N, N, N, E, E. The whole path's end state has room ((4,6), then (5,6) free behind us: the trail). This
    // turn's 2 steps W, N end in the room while (4,6) is still ours: a dead end. The 1-step end (2,6) has room (the
    // rows below).
    // The nearest search (spec 2026-10-09-pearl-enoptl; was S7: the plan W alone, the pearl taken): stage A only, so
    // the plan would be W, N, and ENOPTL judges both states by tiles reached against the 40-tile goal: this turn's stop
    // 2.133, the end 2.55 (L 9, 6 tiles: its ROOM comes from the trail rule, which stops the count early) >= 2:
    // vetoed, no plan.
    mapping::Map m = blank();
    std::vector<XY> open;
    for (int x = 2; x <= 4; ++x)
        for (int y = 3; y <= 5; ++y) open.push_back({x, y});
    for (int x = 2; x <= 10; ++x) open.push_back({x, 6});
    for (int x = 0; x < 12; ++x)
        for (int y = 7; y < 12; ++y) open.push_back({x, y});
    carve(m, open);
    m.set_edge(m.idx(3, 5), S, 2, -1);
    auto body = body_at(m, {{10, 6}, {9, 6}, {8, 6}, {7, 6}, {6, 6}, {5, 6}, {4, 6}, {3, 6}});
    const int p = put_pearl(m, 4, 3);
    const int head = m.idx(3, 6);
    auto room = [&](const std::vector<XY>& xys) {
        return safety::safe_check(m, tiles(m, xys), {}, 1, false, checks::Room::R1, policy::NORMAL);
    };
    CHECK_EQ(room({{9, 6}, {8, 6}, {7, 6}, {6, 6}, {5, 6}, {4, 6}, {3, 6}, {2, 6}}), safety::ROOM);       // 1 step
    CHECK_EQ(room({{8, 6}, {7, 6}, {6, 6}, {5, 6}, {4, 6}, {3, 6}, {2, 6}, {2, 5}}), safety::DEAD_END);   // 2 steps
    CHECK_EQ(room({{5, 6}, {4, 6}, {3, 6}, {2, 6}, {2, 5}, {2, 4}, {2, 3}, {3, 3}, {4, 3}}), safety::ROOM);   // path
    movement::TurnPlan plan;
    auto got = pearls::find_nearest_pearl(m, head, 1, body, policy::NORMAL, &plan);
    CHECK(got == std::nullopt);
    CHECK(plan.steps.empty());
    CHECK(pearls::veto.contains(p) && pearls::veto.get(p) == 1 + hp::PEARL_VETO_ROUNDS);
    // S7 stays in the remembered search: its plan has the room check (E1 F1 R1). 20 x 20: the same room, deeper
    // (2..4, 4..11), above our body along y=12 (tail (10,12), head (3,12)), the open rows 13-19 below. The pearl (2,4)
    // is 9 steps, W then N: this turn's 2-step end (2,11) is a dead end ((4,12) is still ours), the 1-step end (2,12)
    // has room: the plan is W alone.
    fresh_board();
    mapping::Map r = blank(20, 20);
    std::vector<XY> ropen;
    for (int x = 2; x <= 4; ++x)
        for (int y = 4; y <= 11; ++y) ropen.push_back({x, y});
    for (int x = 2; x <= 10; ++x) ropen.push_back({x, 12});
    for (int x = 0; x < 20; ++x)
        for (int y = 13; y < 20; ++y) ropen.push_back({x, y});
    carve(r, ropen);
    r.set_edge(r.idx(3, 11), S, 2, -1);
    auto rbody = body_at(r, {{10, 12}, {9, 12}, {8, 12}, {7, 12}, {6, 12}, {5, 12}, {4, 12}, {3, 12}});
    const int far = put_pearl(r, 2, 4);
    const std::vector<int> two = tiles(r, std::vector<XY>{{8, 12}, {7, 12}, {6, 12}, {5, 12}, {4, 12}, {3, 12}, {2, 12},
                                                          {2, 11}});
    CHECK_EQ(safety::safe_check(r, two, {}, 1, false, checks::Room::R1, policy::NORMAL), safety::DEAD_END);   // 2 steps
    plan = movement::TurnPlan{};
    got = pearls::find_remembered_pearl(r, r.idx(3, 12), 1, rbody, policy::NORMAL, &plan);
    CHECK(got.has_value() && std::get<0>(*got) == far && std::get<1>(*got) == 9);
    CHECK_EQ(plan.steps, std::vector<int>{W});
    CHECK_EQ(plan.next_dir, N);
}

// --- ally-closer pearls (spec 2026-10-08-ally-closer-pearl §1, §2) ---

namespace {
// A segment of an ally (our team 0) with id `id` on (x, y), seen in round 1, as Map.update writes it: a head is
// listed in m.ally_heads.
int ally_at(mapping::Map& m, int x, int y, bool head, int id)
{
    const int i = m.idx(x, y);
    m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(0, head ? 1 : 0, 0, id));
    m.last_seen[static_cast<std::size_t>(i)] = 1;
    if (head) m.ally_heads.push_back(i);
    return i;
}

// make() with us (team 0, id 7) on SOUTH_TAIL (head (5, 5), length 3), pearls (5, 3) (2 steps N) and (8, 5) (3 E).
struct AllyBoard {
    mapping::Map m;
    std::vector<int> body;
    int nearp;
    int farp;
};
AllyBoard ally_board()
{
    mapping::Map m = make();
    m.my_team = 0;
    m.my_id = 7;
    std::vector<int> body = body_at(m, SOUTH_TAIL);
    const int nearp = put_pearl(m, 5, 3);
    const int farp = put_pearl(m, 8, 5);
    return AllyBoard{std::move(m), std::move(body), nearp, farp};
}
}  // namespace

PT_TEST(pearls__ally_closer_no_ally_is_todays_result)
{
    auto [m, body, nearp, farp] = ally_board();
    (void)farp;
    CHECK(!pearls::ally_closer(m, m.idx(5, 5), nearp, 1));
    CHECK(find_nearest_pearl(m, m.idx(5, 5), 1, body) == F(nearp, 2, N));
}

PT_TEST(pearls__ally_nearer_to_the_closest_pearl_makes_us_take_the_next)
{
    // an ally head on (4, 3) (body (3, 3)) is 1 step from (5, 3), we are 2: we take (8, 5); the skipped pearl gets
    // no veto
    auto [m, body, nearp, farp] = ally_board();
    ally_at(m, 4, 3, true, 9);
    ally_at(m, 3, 3, false, 9);
    CHECK(pearls::ally_closer(m, m.idx(5, 5), nearp, 1));
    CHECK(!pearls::ally_closer(m, m.idx(5, 5), farp, 1));
    CHECK(find_nearest_pearl(m, m.idx(5, 5), 1, body) == F(farp, 3, E));
    CHECK(!pearls::veto.contains(nearp));
    // the queen yields too
    fresh_board();
    CHECK(first_of(m, m.idx(5, 5), pearls::find_nearest_pearl(m, m.idx(5, 5), 1, body, policy::QUEEN))
          == F(farp, 3, E));
}

PT_TEST(pearls__ally_closer_tie_goes_to_the_lower_id)
{
    // an ally head on (5, 1) (body (5, 0)) is 2 steps from (5, 3), as we are: a lower id (4, or the queen's 0) keeps
    // it, a higher id (9) leaves it to us
    for (int id : {4, 0, 9}) {
        pt::reset();
        auto [m, body, nearp, farp] = ally_board();
        ally_at(m, 5, 1, true, id);
        ally_at(m, 5, 0, false, id);
        const bool yields = id < 7;
        CHECK_EQ(pearls::ally_closer(m, m.idx(5, 5), nearp, 1), yields);
        CHECK(find_nearest_pearl(m, m.idx(5, 5), 1, body) == (yields ? F(farp, 3, E) : F(nearp, 2, N)));
    }
}

PT_TEST(pearls__ally_walled_off_by_kelp_does_not_count)
{
    // the ally head on (4, 3) has kelp N, E and S and its own body W: it reaches nothing
    auto [m, body, nearp, farp] = ally_board();
    (void)farp;
    ally_at(m, 4, 3, true, 9);
    ally_at(m, 3, 3, false, 9);
    for (int d : {N, E, S}) m.set_edge(m.idx(4, 3), d, 2, -1);
    CHECK(!pearls::ally_closer(m, m.idx(5, 5), nearp, 1));
    CHECK(find_nearest_pearl(m, m.idx(5, 5), 1, body) == F(nearp, 2, N));
}

PT_TEST(pearls__ally_closer_searches_each_ally_once_per_turn)
{
    // the ally's search is cached for the round: walling it off later in the same round changes nothing, a new
    // round searches again
    auto [m, body, nearp, farp] = ally_board();
    (void)body;
    (void)farp;
    ally_at(m, 4, 3, true, 9);
    ally_at(m, 3, 3, false, 9);
    CHECK(pearls::ally_closer(m, m.idx(5, 5), nearp, 1));
    for (int d : {N, E, S}) m.set_edge(m.idx(4, 3), d, 2, -1);
    CHECK(pearls::ally_closer(m, m.idx(5, 5), nearp, 1));
    CHECK(!pearls::ally_closer(m, m.idx(5, 5), nearp, 2));
}

PT_TEST(pearls__ally_closer_our_plain_walk_out_of_reach_keeps_it)
{
    // 30 x 30, head (5, 5): the pearl (15, 5) is 10 steps from us, beyond PEARL_RADIUS 8, and 2 from the ally: our plain
    // search doesn't reach it, so it is not ally-closer (spec 2026-10-08-ally-closer-pearl amendment)
    Big b = big(1);
    mapping::Map& m = b.m;
    m.my_team = 0;
    m.my_id = 7;
    const int p = put_pearl(m, 15, 5);
    ally_at(m, 17, 5, true, 4);
    ally_at(m, 18, 5, false, 4);
    CHECK(!pearls::ally_closer(m, m.idx(5, 5), p, 1));
    // within our radius the same ally is closer: (12, 5) is 7 from us, 5 from it
    CHECK(pearls::ally_closer(m, m.idx(5, 5), put_pearl(m, 12, 5), 1));
}

PT_TEST(pearls__ally_closer_ignores_our_detour_round_a_flagged_first_step)
{
    // spec 2026-10-08-ally-closer-pearl amendment. An ally head on (5, 3) (body (5, 2), kelp E and W) has the pearl
    // (5, 4) as its last way out, so the friendly check flags our step N onto it and our search goes round: 3 steps.
    // Plain walks are 1 and 1: a tie, decided by id. A higher id (9) leaves it to us; a lower one (4) keeps it.
    for (int id : {9, 4}) {
        pt::reset();
        mapping::Map m = make();
        m.my_team = 0;
        m.my_id = 7;
        std::vector<int> body = body_at(m, SOUTH_TAIL);
        ally_at(m, 5, 3, true, id);
        ally_at(m, 5, 2, false, id);
        for (int d : {E, W}) m.set_edge(m.idx(5, 3), d, 2, -1);
        const int p = put_pearl(m, 5, 4);
        CHECK(safety::friendly_check(m, p, 1, body, checks::Friendly::F1));   // N is flagged
        CHECK_EQ(pearls::ally_closer(m, m.idx(5, 5), p, 1), id < 7);
        const auto got = pearls::find_nearest_pearl(m, m.idx(5, 5), 1, body, policy::NORMAL);
        if (id < 7) {
            CHECK(!got.has_value());
        } else {
            CHECK(got.has_value() && std::get<0>(*got) == p && std::get<1>(*got) == 3);   // round the flagged step
            if (got) CHECK(std::get<2>(*got).at(0) != N);
        }
    }
}

PT_TEST(pearls__ally_closer_only_extends_the_callers_cached_search)
{
    // our plain search is the bfs cache's (head, 0, portals) Search, which a caller without an avoid set holds: a
    // search stopped early (the routes candidates' cap) is only extended, every tile it had keeps its dist and path
    auto [m, body, nearp, farp] = ally_board();
    (void)body;
    ally_at(m, 4, 3, true, 9);
    ally_at(m, 3, 3, false, 9);
    const std::shared_ptr<pathfinding::Search> s =
        pathfinding::bfs(m, m.idx(5, 5), 1, [&](int idx, int) { return idx == nearp; }, hp::PEARL_RADIUS);
    CHECK_EQ(s->found, nearp);
    CHECK(!s->reached(farp));
    const std::vector<int> order = s->order;
    std::vector<std::optional<std::vector<int>>> paths;
    for (int t : order) paths.push_back(s->path_tiles(t));
    CHECK(pearls::ally_closer(m, m.idx(5, 5), nearp, 1));
    CHECK(pathfinding::bfs(m, m.idx(5, 5), 1).get() == s.get());   // the same object
    CHECK(s->reached(farp));                                        // extended to PEARL_RADIUS
    CHECK(std::equal(order.begin(), order.end(), s->order.begin()));
    for (std::size_t i = 0; i < order.size(); ++i) CHECK(s->path_tiles(order[i]) == paths[i]);
}

// --- ally-rejected memory (spec 2026-10-09-ally-rejected-memory §1, §2, §5) ---

PT_TEST(pearls__ally_rejected_nearest_records_the_skipped_pearl_only)
{
    // the board of pearls__ally_nearer_to_the_closest_pearl_makes_us_take_the_next: (5, 3) is skipped for the ally
    // on (4, 3) and recorded with this round; (8, 5), taken, is not recorded
    auto [m, body, nearp, farp] = ally_board();
    ally_at(m, 4, 3, true, 9);
    ally_at(m, 3, 3, false, 9);
    CHECK(find_nearest_pearl(m, m.idx(5, 5), 1, body) == F(farp, 3, E));
    CHECK(pearls::ally_rejected.contains(nearp) && pearls::ally_rejected.get(nearp) == 1);
    CHECK(!pearls::ally_rejected.contains(farp));
    CHECK(!pearls::veto.contains(nearp));
}

PT_TEST(pearls__ally_rejected_holds_until_the_tile_is_seen_again)
{
    // listed while the rejection round >= last_seen; seeing the tile after it lifts it; never rejected is never
    // listed, a never-seen tile (last_seen -1) included
    mapping::Map m = make();   // every tile last seen in round 1
    const int p = m.idx(5, 3);
    CHECK(!pearls::rejected_for_ally(m, p));
    pearls::ally_rejected.set(p, 1);
    CHECK(pearls::rejected_for_ally(m, p));   // rejected the round we saw it
    pearls::ally_rejected.set(p, 4);
    CHECK(pearls::rejected_for_ally(m, p));   // rejected out of view, after we last saw it
    m.last_seen[static_cast<std::size_t>(p)] = 5;
    CHECK(!pearls::rejected_for_ally(m, p));  // seen again since
    const int never = m.idx(2, 2);
    m.last_seen[static_cast<std::size_t>(never)] = -1;
    CHECK(!pearls::rejected_for_ally(m, never));   // not get(idx, -1): -1 >= -1 would list it
    pearls::ally_rejected.set(never, 3);
    CHECK(pearls::rejected_for_ally(m, never));    // a rejected never-seen tile stays listed until we first see it
}

PT_TEST(pearls__ally_rejected_nearest_still_takes_a_listed_pearl_with_no_ally_closer_now)
{
    // nearest never reads the list (spec §3): with no ally in view it takes the listed (5, 3)
    auto [m, body, nearp, farp] = ally_board();
    (void)farp;
    pearls::ally_rejected.set(nearp, 1);
    CHECK(pearls::rejected_for_ally(m, nearp));
    CHECK(find_nearest_pearl(m, m.idx(5, 5), 1, body) == F(nearp, 2, N));
}

PT_TEST(pearls__ally_rejected_remembered_skips_a_listed_pearl_until_seen_again)
{
    // 30 x 30 seen in round 10, head (5, 5): remembered pearls (5, 25) 10 N (wraps) and (16, 5) 11 E. (5, 25),
    // rejected in round 8 when we last saw it, is skipped for (16, 5); seen in round 10 it is taken again.
    auto [m, body] = big(10);
    const int north = put_pearl(m, 5, 25);
    const int east = put_pearl(m, 16, 5);
    CHECK_EQ(find_remembered_pearl(m, m.idx(5, 5), 10, body), F(north, 10, N));
    m.last_seen[static_cast<std::size_t>(north)] = 8;
    pearls::ally_rejected.set(north, 8);
    CHECK_EQ(find_remembered_pearl(m, m.idx(5, 5), 10, body), F(east, 11, E));
    m.last_seen[static_cast<std::size_t>(north)] = 10;
    CHECK_EQ(find_remembered_pearl(m, m.idx(5, 5), 10, body), F(north, 10, N));
}

PT_TEST(pearls__ally_rejected_remembered_in_reach_leaves_out_listed_pearls)
{
    // the only remembered pearl (16, 5), 11 E, rejected this round: no candidate, so no BFS and no pearl
    auto [m, body] = big(10);
    const int p = put_pearl(m, 16, 5);
    const int free = pathfinding::free_steps(static_cast<int>(body.size()));
    CHECK(pearls::_remembered_in_reach(m, m.idx(5, 5), 10, free));
    pearls::ally_rejected.set(p, 10);
    CHECK(!pearls::_remembered_in_reach(m, m.idx(5, 5), 10, free));
    CHECK(find_remembered_pearl(m, m.idx(5, 5), 10, body) == std::nullopt);
}
