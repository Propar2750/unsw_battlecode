// Port of v22 tests/test_explore.py (23 tests; 22 ported, 1 not ported: see NOT_PORTED).
// Tests that monkeypatched safety.safe_check / movement.can_move are rebuilt on real seams (see each comment).
#include "check.hh"
#include "enemy_length.hpp"
#include "explorer.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "pearls.hpp"
#include "policy.hpp"
#include "portalprobe.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"

using namespace pt;

namespace {
using XYs = std::vector<std::pair<int, int>>;
constexpr int KELP = 2, PORTAL = 3;

// Every edge seen open (so safety checks find room), every tile seen except those unseen() marks.
mapping::Map make(int w = 21, int h = 21)
{
    mapping::Map m(w, h);
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    m.last_seen.assign(static_cast<std::size_t>(m.n), 0);
    see_all(m);
    return m;
}

void unseen(mapping::Map& m, const XYs& xys)
{
    for (const auto& [x, y] : xys) m.last_seen[static_cast<std::size_t>(m.idx(x, y))] = -1;
}

// The first direction of explore_dir's path, or -1 for None, after checking the path: it starts with that
// direction, walks over m.nbr, and either ends on a tile never seen or its last step crosses an unlinked portal.
int explore_first(const mapping::Map& m, const std::vector<int>& body, int head, int now, int heading,
                  const policy::Policy& pol = policy::NORMAL)
{
    auto path = explorer::explore_dir(m, body, head, now, heading, pol);
    if (!path) return -1;
    CHECK(!path->empty());
    if (path->empty()) return -1;
    int t = head;
    for (std::size_t i = 0; i < path->size(); ++i) {
        const int nxt = m.nbr[static_cast<std::size_t>(t * 4 + (*path)[i])];
        if (nxt == -2) {
            CHECK_EQ(i, path->size() - 1);   // only the last step crosses into the unknown
            return (*path)[0];
        }
        t = nxt;
    }
    CHECK_EQ(m.last_seen[static_cast<std::size_t>(t)], -1);
    return (*path)[0];
}

std::vector<int> body_at(mapping::Map& m, const XYs& xys_tail_first)
{
    std::vector<int> b = tiles(m, xys_tail_first);
    stamp_self(m, b);
    return b;
}

// 21x21, head (8, 10) facing north, body straight south.
const XYs BODY{{8, 12}, {8, 11}, {8, 10}};

struct Start {
    mapping::Map m;
    std::vector<int> body;
    int head;
};
Start start(const XYs& unknown = {}, const XYs& body_xys = BODY)
{
    mapping::Map m = make();
    unseen(m, unknown);
    std::vector<int> b = body_at(m, body_xys);
    const int head = m.idx(body_xys.back().first, body_xys.back().second);
    return Start{std::move(m), std::move(b), head};
}

// Python's fake safe_check gave DEAD_END to a chosen first step. The seam here is the room goal: a room of 1000
// tiles never fits on the 21x21 board, so the real safe_check gives DEAD_END to every one-step check on a board with
// no fog. #41: R1 (NORMAL's level) lets fog pass, so a test that wants a step rejected needs a fully seen board.
const policy::Policy& no_room()
{
    hp::ROOM_TILES = 1000;
    hp::TRAIL_GAP = 1000;   // and no trail back round our own body counts as room either
    return policy::NORMAL;
}

const XYs LONG_BODY = [] {
    XYs v;
    for (int i = 0; i < 7; ++i) v.push_back({8, 16 - i});   // 7 long, head (8, 10) facing north
    return v;
}();

// An enemy segment on (x, y) seen in round `now`, listed in m.enemy_view as Map.update would, and its
// dragon's known minimum length (enemy_length.enemies) set to `length`.
void enemy_head(mapping::Map& m, int x, int y, int now = 1, int is_head = 1, int length = 3)
{
    m.my_team = 0;
    const std::size_t i = static_cast<std::size_t>(m.idx(x, y));
    m.occ[i] = mapping::pack_occ(1, is_head, 0, 9);
    m.last_seen[i] = now;
    m.enemy_view.push_back(static_cast<int>(i));
    enemy_length::enemies.table.set(9, {now, false, length});
}
}  // namespace

// --- choosing by walking distance ---

PT_TEST(explore__test_nearest_unknown_by_walking_distance_wins)
{
    // (8, 8) is 2 away in a straight line but walled on its S, E and W sides:
    // the walk round to its north side is 6. (11, 10) is a 3-step walk east.
    auto [m, body, head] = start({{8, 8}, {11, 10}});
    for (int d : {S, E, W}) m.set_edge(m.idx(8, 8), d, KELP, -1);
    CHECK_EQ(explore_first(m, body, head, 1, N), E);
}

PT_TEST(explore__test_unlinked_portal_counts_one_more_than_its_tile)
{
    // portal tile (8, 7) is 3 away, so the portal counts as 4; the unknown (11, 10) is 3
    {
        auto [m, body, head] = start({{11, 10}});
        m.set_edge(m.idx(8, 7), N, PORTAL, 7);
        CHECK_EQ(explore_first(m, body, head, 1, N), E);
    }
    // an unknown tile 5 away loses to the portal at 4
    fresh_board();
    {
        auto [m, body, head] = start({{13, 10}});
        m.set_edge(m.idx(8, 7), N, PORTAL, 7);
        CHECK_EQ(explore_first(m, body, head, 1, N), N);
    }
}

PT_TEST(explore__test_portal_found_first_in_bfs_order_still_sorts_after_a_nearer_unknown)
{
    // BFS reaches portal tile (8, 8) (counts 3) before unknown tile (10, 10) (2), both at depth 2
    auto [m, body, head] = start({{10, 10}});
    m.set_edge(m.idx(8, 8), N, PORTAL, 7);
    CHECK_EQ(explore_first(m, body, head, 1, N), E);
}

PT_TEST(explore__test_equal_distance_prefers_the_heading)
{
    // unknown (8, 7) north and (11, 10) east, both 3 away; BFS alone would pick north
    {
        auto [m, body, head] = start({{8, 7}, {11, 10}}, {{6, 10}, {7, 10}, {8, 10}});
        CHECK_EQ(explore_first(m, body, head, 1, E), E);
    }
    fresh_board();
    {
        auto [m, body, head] = start({{8, 7}, {11, 10}});
        CHECK_EQ(explore_first(m, body, head, 1, N), N);
    }
}

// --- trying candidates ---

// monkeypatches safety.safe_check to record its calls: not ported (NOT_PORTED): test_rejected_first_step_falls_through_to_another_direction

PT_TEST(explore__test_unknown_no_path_is_accepted)
{
    // Python: safe_check answered UNCERTAIN_DEAD_END for the north step. Here no_room() makes the real safe_check
    // answer UNCERTAIN_DEAD_END (an unseen edge reached, fewer than 1000 tiles) for every step, and NORMAL allows it.
    // #41: NORMAL's level R1 is "fog passes", so the old allow_unknown_no_path override is just the default now.
    auto [m, body, head] = start({{8, 7}});
    m.edge[static_cast<std::size_t>(m.idx(9, 9) * 4 + E)] = 0;   // one edge never seen
    const policy::Policy& p = no_room();
    CHECK_EQ(safety::safe_check(m, body, {m.idx(8, 9)}, 1, false, checks::Room::R1, p),
             safety::UNCERTAIN_DEAD_END);   // the patch's code
    CHECK_EQ(explore_first(m, body, head, 1, N, p), N);
}

PT_TEST(explore__test_first_step_movement_refuses_is_not_taken)
{
    // Python: movement.can_move refused north. Here the portal probe walls the north exit (can_move says
    // "portal" for a dir in probe.wall_dirs); BFS ignores it, so (8, 7) still starts N.
    auto [m, body, head] = start({{8, 7}, {12, 10}});
    CHECK_EQ(explore_first(m, body, head, 1, N), N);   // control: with nothing refused, N is taken
    portalprobe::probe.wall_dirs = {N};
    CHECK_EQ(explore_first(m, body, head, 1, N), E);
    portalprobe::probe.wall_dirs = {};
}

PT_TEST(explore__test_all_rejected_gives_minus_one)
{
    // Python: safe_check gave DEAD_END for everything; here no_room() does it for real.
    auto [m, body, head] = start({{8, 7}, {11, 10}});
    CHECK_EQ(explore_first(m, body, head, 1, N, no_room()), -1);
}

PT_TEST(explore__test_tries_cap)
{
    // Python rejected the north step via a fake safe_check. Here an enemy head (7, 9) beside the north step
    // (8, 9) rejects it (enemy_check), as test_step_next_to_an_enemy_head does; east (9, 10) stays fine.
    {
        auto [m, body, head] = start({{8, 7}, {12, 10}}, LONG_BODY);
        enemy_head(m, 7, 9);
        hp::EXPLORE_TRIES = 1;
        CHECK_EQ(explore_first(m, body, head, 1, N), -1);   // only (8, 7) collected, and rejected
    }
    {
        auto [m, body, head] = start({{8, 7}, {12, 10}}, LONG_BODY);
        enemy_head(m, 7, 9, 2);   // the Python second call was round 2; the sighting must be as fresh
        hp::EXPLORE_TRIES = 2;
        CHECK_EQ(explore_first(m, body, head, 2, N), E);
    }
}

PT_TEST(explore__test_search_stops_once_tries_candidates_are_found)
{
    hp::EXPLORE_TRIES = 1;
    auto [m, body, head] = start({{8, 7}});   // 3 away
    CHECK_EQ(explore_first(m, body, head, 1, N), N);
    auto s = pathfinding::bfs(m, head, 1, {}, 0);
    int mx = 0;
    for (const auto& kv : s->dist) mx = std::max(mx, kv.second);
    CHECK(mx <= 4);   // not EXPLORE_RADIUS deep
}

// --- enemy heads (safety.enemy_check) ---

PT_TEST(explore__test_step_next_to_an_enemy_head_is_rejected_for_the_next_candidate)
{
    // (8, 7) north at 3 starts N onto (8, 9), next to the enemy head (7, 9); (12, 10) east at 4
    auto [m, body, head] = start({{8, 7}, {12, 10}}, LONG_BODY);
    enemy_head(m, 7, 9);
    CHECK_EQ(explore_first(m, body, head, 1, N), E);
}

PT_TEST(explore__test_every_candidate_next_to_an_enemy_head_gives_minus_one)
{
    // (9, 9) is next to both first steps: (8, 9) north and (9, 10) east
    auto [m, body, head] = start({{8, 7}, {12, 10}}, LONG_BODY);
    enemy_head(m, 9, 9);
    CHECK_EQ(explore_first(m, body, head, 1, N), -1);
}

PT_TEST(explore__test_enemy_body_segment_or_old_sighting_is_not_a_head_threat)
{
    {
        auto [m, body, head] = start({{8, 7}, {12, 10}}, LONG_BODY);
        enemy_head(m, 9, 9, 1, 0);
        CHECK_EQ(explore_first(m, body, head, 1, N), N);
    }
    fresh_board();
    {
        auto [m, body, head] = start({{8, 7}, {12, 10}}, LONG_BODY);
        enemy_head(m, 9, 9, 0);
        CHECK_EQ(explore_first(m, body, head, 1, N), N);
    }
}

PT_TEST(explore__test_enemy_head_not_shorter_than_us_is_ignored)
{
    // #26: our turn-start length 7 counts, not the 4 of us the head sees (v22 ignored a head of 4 here)
    {
        auto [m, body, head] = start({{8, 7}, {12, 10}}, LONG_BODY);
        enemy_head(m, 9, 9, 1, 1, 7);   // a tie with us
        CHECK_EQ(explore_first(m, body, head, 1, N), N);
    }
    fresh_board();
    {
        auto [m, body, head] = start({{8, 7}, {12, 10}}, LONG_BODY);
        enemy_head(m, 9, 9, 1, 1, 4);   // sees 4 of us after either step, but 7 > 4
        CHECK_EQ(explore_first(m, body, head, 1, N), -1);
    }
}

PT_TEST(explore__test_short_snake_is_checked_too)
{
    // #26: our turn-start length 3 > enemy 2
    auto [m, body, head] = start({{8, 7}, {12, 10}}, XYs(LONG_BODY.begin() + 4, LONG_BODY.end()));   // 3 long: no length gate
    enemy_head(m, 9, 9, 1, 1, 2);
    CHECK_EQ(explore_first(m, body, head, 1, N), -1);
}

// --- unlinked portal under the head ---

PT_TEST(explore__test_on_an_unlinked_portal_tile_crosses)
{
    // Python: safe_check gave DEAD_END for everything; no_room() does it for real. A crossing is not checked.
    // #41: R1 lets fog pass, and the unlinked portal on N's own edge makes every room search from (8, 9) fog, so
    // that tile no longer proves a check would reject N. The tile a check on N would really get is nbr[head, N] =
    // -2, and a room check on a body whose head is negative is DEAD_END at every level.
    auto [m, body, head] = start();
    m.set_edge(head, N, PORTAL, 7);
    const policy::Policy& p = no_room();
    const int crossing = m.nbr[static_cast<std::size_t>(head * 4 + N)];
    CHECK_EQ(crossing, -2);
    // N, if it were checked
    CHECK_EQ(safety::safe_check(m, body, {crossing}, 1, false, checks::Room::R1, p), safety::DEAD_END);
    CHECK_EQ(explore_first(m, body, head, 1, N, p), N);   // no safety check on a crossing
}

PT_TEST(explore__test_head_portal_counts_as_one_step_and_ties_go_to_the_heading)
{
    // crossing E from the head is 1 step; the unknown tile north is 1 step too
    {
        auto [m, body, head] = start({{8, 9}});
        m.set_edge(head, E, PORTAL, 7);
        CHECK_EQ(explore_first(m, body, head, 1, N), N);
    }
    fresh_board();
    {
        auto [m, body, head] = start({{8, 7}});
        m.set_edge(head, E, PORTAL, 7);
        CHECK_EQ(explore_first(m, body, head, 1, N), E);
    }
}

// --- nothing to do ---

PT_TEST(explore__test_nothing_within_radius)
{
    auto [m, body, head] = start({{8, 7}});
    hp::EXPLORE_RADIUS = 2;
    CHECK_EQ(explore_first(m, body, head, 1, N), -1);
    hp::EXPLORE_RADIUS = 3;
    CHECK_EQ(explore_first(m, body, head, 2, N), N);
}

PT_TEST(explore__test_everything_seen_no_portals)
{
    auto [m, body, head] = start();
    CHECK_EQ(explore_first(m, body, head, 1, N), -1);
}

PT_TEST(explore__test_unknown_head_or_empty_body)
{
    auto [m, body, head] = start({{8, 7}});
    CHECK_EQ(explore_first(m, body, -1, 1, N), -1);
    CHECK_EQ(explore_first(m, {}, head, 1, N), -1);
}

// --- shared per-turn search ---

PT_TEST(explore__test_after_the_pearl_search_in_the_same_turn)
{
    // the pearl search stops at PEARL_RADIUS; the explorer carries the cached search on
    auto [m, body, head] = start({{8, 2}, {14, 10}});   // 8 north, 6 east
    put_spawn(m, 0, 0, 1000);                           // a pearl tile, so the pearl BFS runs
    CHECK(!pearls::find_nearest_pearl(m, head, 1, body, policy::NORMAL).has_value());
    auto s = pathfinding::bfs(m, head, 1, {}, 0);
    int mx = 0;
    for (const auto& kv : s->dist) mx = std::max(mx, kv.second);
    CHECK(mx <= hp::PEARL_RADIUS + 1);
    CHECK_EQ(explore_first(m, body, head, 1, N), E);
}

PT_TEST(explore__test_returns_the_whole_path_to_the_unseen_tile)
{
    auto [m, body, head] = start({{8, 7}});
    auto path = explorer::explore_dir(m, body, head, 1, N, policy::NORMAL);
    CHECK(path.has_value());
    if (!path) return;
    CHECK_EQ(static_cast<int>(path->size()), pathfinding::bfs(m, head, 1)->dist.get(m.idx(8, 7)));
    int t = head;
    for (int d : *path) t = m.nbr[static_cast<std::size_t>(t * 4 + d)];
    CHECK_EQ(t, m.idx(8, 7));
}

PT_TEST(explore__test_nothing_to_explore_is_none)
{
    auto [m, body, head] = start({});
    CHECK(!explorer::explore_dir(m, body, head, 1, N, policy::NORMAL).has_value());
}
