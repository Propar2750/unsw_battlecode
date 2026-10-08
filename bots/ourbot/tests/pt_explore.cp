// Port of v22 tests/test_explore.py (23 tests; 22 ported, 1 not ported: see NOT_PORTED).
// Tests that monkeypatched safety.safe_check / movement.can_move are rebuilt on real seams (see each comment).
#include "check.hh"
#include "enemy_length.hpp"
#include "explorer.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "movement.hpp"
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

// Every edge seen open (so safety checks find room), every tile seen except those unseen() marks. #41: seen in round 1,
// the round the tests call explore_dir in (was round 0): this turn's sprint plan walks only tiles seen this round
// (spec 2026-10-06-sprint-checks-41 §5, §6.3), as a dragon's neighbours always are in a game.
mapping::Map make(int w = 21, int h = 21)
{
    mapping::Map m(w, h);
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    m.last_seen.assign(static_cast<std::size_t>(m.n), 1);
    see_all(m);
    return m;
}

void unseen(mapping::Map& m, const XYs& xys)
{
    for (const auto& [x, y] : xys) m.last_seen[static_cast<std::size_t>(m.idx(x, y))] = -1;
}

// #41: the board seen again in round now, for a call in a later round: every tile seen before (last_seen >= 0) with no
// dragon on it. Never-seen tiles (-1) and dragon sightings keep theirs.
void see_round(mapping::Map& m, int now)
{
    for (std::size_t i = 0; i < m.last_seen.size(); ++i)
        if (m.last_seen[i] >= 0 && m.occ[i] == 0) m.last_seen[i] = now;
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
        see_round(m, 2);          // #41: the board too (this turn's plan walks only tiles seen this round)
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
        // #41: the tie still sorts (8, 9) first by the heading (the candidates in explore_dir's collection order) ...
        std::vector<explorer::Cand> c{{1, E, head, E}, {1, N, m.idx(8, 9), -1}};
        explorer::_sort(m, c, head, 1, N, policy::NORMAL);
        CHECK(c == (std::vector<explorer::Cand>{{1, N, m.idx(8, 9), -1}, {1, E, head, E}}));
        // ... but (8, 9) was never seen, so this turn's plan has no step onto it (stage A walks only tiles seen this
        // round; spec 2026-10-06-sprint-checks-41 §5, §6.3): it is skipped (RERANK explore ... no_step) and the
        // crossing, the probe's unchecked blind step, is taken (was N). In a game a never-seen tile is never next to
        // the head, so a plain candidate is never 1 step away.
        CHECK_EQ(explore_first(m, body, head, 1, N), E);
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
    see_round(m, 2);   // #41: seen again in the second call's round (this turn's plan walks only tiles seen this round)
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

// --- #41: this turn's sprint plan (spec 2026-10-06-sprint-checks-41 §6.3) ---

PT_TEST(explore__41_turn_plan_failure_skips_without_blacklist)
{
    // S8: a candidate whose first step is STEP_OK is returned only if this turn's sprint along its path has an end
    // that passes (plan_turn with fog_ok(NORMAL): E1 F1 R1). An empty plan skips it this turn: no blacklist, and its
    // first direction is not rejected, so the next candidate through it is planned too.
    // A plan can only be empty when stage A takes no step: its last end tried is k = 1, the first step, which
    // _refusal has already passed with the same checks on the same one-step body. Here the first step N's tile
    // (8, 9) was last seen in round 0, not this round: (8, 7) N at 3 and (8, 6) N at 4 are skipped, (12, 10) E at 4
    // is taken.
    config::DEBUG = true;
    auto [m, body, head] = start({{8, 7}, {8, 6}, {12, 10}});
    m.last_seen[static_cast<std::size_t>(m.idx(8, 9))] = 0;
    CHECK_EQ(explorer::_refusal(m, body, head, N, 1, policy::NORMAL), explorer::STEP_OK);
    movement::TurnPlan plan;
    const auto p = explorer::explore_dir(m, body, head, 1, N, policy::NORMAL, &plan);
    CHECK(p == std::optional<std::vector<int>>(std::vector<int>{E, E, E, E}));
    CHECK_EQ(plan.steps, std::vector<int>{E});   // length 3: one free step
    CHECK(explorer::blacklist.empty());
    CHECK(explorer::target == explorer::Key(m.idx(12, 10), -1));
    CHECK_EQ(explorer::target_round, 1);
    const std::vector<PyLogLine> rerank{
        {std::string("RERANK explore"), 1, std::string("8,7"), -1, std::string("no_step")},
        {std::string("RERANK explore"), 1, std::string("8,6"), -1, std::string("no_step")}};
    CHECK(explorer::ally_log == rerank);
    // An enemy head next to this turn's end (E1) only shortens the sprint; it can't empty the plan. LONG_BODY (7 long:
    // 2 free steps), (8, 7) N at 3; a length-1 enemy head on (7, 8) reaches only its 4 sides, so it flags the 2-step
    // end (8, 8), not the 1-step end (8, 9): the candidate is taken with 1 step this turn, nothing re-ranked.
    explorer::reset();
    explorer::ally_log.clear();
    fresh_board();
    auto [e, lbody, lhead] = start({{8, 7}, {12, 10}}, LONG_BODY);
    enemy_head(e, 7, 8, 1, 1, 1);
    std::vector<int> after1(lbody.begin() + 1, lbody.end());   // our body after the first step N
    after1.push_back(e.idx(8, 9));
    CHECK(safety::enemy_check(e, e.idx(8, 8), 1, after1, checks::Enemy::E1));
    CHECK(!safety::enemy_check(e, e.idx(8, 9), 1, lbody, checks::Enemy::E1));
    const auto q = explorer::explore_dir(e, lbody, lhead, 1, N, policy::NORMAL, &plan);
    CHECK(q == std::optional<std::vector<int>>(std::vector<int>{N, N, N}));
    CHECK_EQ(plan.steps, std::vector<int>{N});
    CHECK_EQ(plan.next_dir, N);
    CHECK(explorer::ally_log.empty());
    CHECK(explorer::target == explorer::Key(e.idx(8, 7), -1));
}

namespace {
// 16 x 16 seen in round 1 (as pt_pearl_veto's queen_chamber): the open rows 12-15, the 1-wide corridor (4,7)..(4,11)
// north from (4,12), and a chamber x 2..5 by y 1..6 entered only by its mouth (4,6) from the corridor. The chamber's
// (2,1) N edge is unseen (fog) and (2,0) past it was never seen: the explorer's only candidate, 11 steps from (4,9).
// `cut` leaves (5,1) out of the chamber.
mapping::Map queen_chamber(bool cut)
{
    fresh_board();   // a new Map in Python has a new identity; here it may reuse an address
    mapping::Map m = blank(16, 16);
    XYs open{{4, 7}, {4, 8}, {4, 9}, {4, 10}, {4, 11}};
    for (int x = 2; x <= 5; ++x)
        for (int y = 1; y <= 6; ++y)
            if (!(cut && x == 5 && y == 1)) open.push_back({x, y});
    for (int x = 0; x < 16; ++x)
        for (int y = 12; y < 16; ++y) open.push_back({x, y});
    carve(m, open, {{2, 1, N}});
    unseen(m, {{2, 0}});
    return m;
}
}  // namespace

PT_TEST(explore__41_queen_refusal_is_r2_as_today)
{
    hp::ROOM_TILES = 40;         // spec 2026-10-08-room20-queen-sprint2: this board is built for the old 40-tile
    hp::QUEEN_ROOM_TILES = 40;   // goal (both 20 now); pinned so the test still checks the same mechanism
    // P6 unchanged: _refusal judges a first step with checks(fog_ok(pol)), the queen's room level R2 (fog passes once
    // the room search reached QUEEN_FOG_TILES (25)+ tiles): her old rule, with its blacklist. S3: her turn plan uses
    // fog_ok(QUEEN) too (E4 F0 R2), so a first step _refusal passes isn't skipped by a stricter turn end (R3).
    // Her head (4,9) in the corridor, tail (4,10): the step N to (4,8) reaches (4,7) and the chamber, then the fog.
    const policy::Policy& Q = policy::QUEEN;
    {   // 24 chamber tiles: fog with 25 tiles, STEP_OK; explore goes N with a 1-step plan, nothing blacklisted
        mapping::Map m = queen_chamber(false);
        const std::vector<int> body = body_at(m, {{4, 10}, {4, 9}});
        const int head = m.idx(4, 9);
        CHECK_EQ(safety::_safety(m, tiles(m, XYs{{4, 9}, {4, 8}}), {}, 1, false, checks::Room::R2, Q),
                 std::make_tuple(safety::UNCERTAIN_DEAD_END, 25));
        CHECK_EQ(explorer::_refusal(m, body, head, N, 1, Q), explorer::STEP_OK);
        movement::TurnPlan plan;
        const auto p = explorer::explore_dir(m, body, head, 1, N, Q, &plan);
        CHECK(p.has_value() && p->size() == 11u && p->at(0) == N);
        CHECK_EQ(plan.steps, std::vector<int>{N});
        CHECK_EQ(plan.next_dir, N);
        CHECK(explorer::blacklist.empty());
        CHECK(explorer::target == explorer::Key(m.idx(2, 0), -1));
        if (p)   // full room (R3) would refuse this turn's end: the plan is fog_ok's
            CHECK(movement::plan_turn(m, body, head, *p, 1, {}, checks::full(Q), Q).steps.empty());
    }
    {   // 23 chamber tiles: fog with 24 tiles, STEP_DEAD_END, blacklisted as today (EXPLORE_BLACKLIST_ROUNDS)
        explorer::reset();
        config::DEBUG = true;
        mapping::Map m = queen_chamber(true);
        const std::vector<int> body = body_at(m, {{4, 10}, {4, 9}});
        const int head = m.idx(4, 9);
        CHECK_EQ(safety::_safety(m, tiles(m, XYs{{4, 9}, {4, 8}}), {}, 1, false, checks::Room::R2, Q),
                 std::make_tuple(safety::UNCERTAIN_DEAD_END, 24));
        CHECK_EQ(explorer::_refusal(m, body, head, N, 1, Q), explorer::STEP_DEAD_END);
        movement::TurnPlan plan;
        plan.steps = {W};
        CHECK(!explorer::explore_dir(m, body, head, 1, N, Q, &plan).has_value());
        CHECK_EQ(plan.steps, std::vector<int>{W});
        CHECK(explorer::blacklist == (std::map<explorer::Key, int>{{explorer::Key(m.idx(2, 0), -1), 21}}));
        const std::vector<PyLogLine> black{
            {std::string("EXPLORE black"), 1, std::string("2,0"), -1, 1, std::string("noway")}};
        CHECK(explorer::ally_log == black);
    }
}

PT_TEST(explore__41_out_param_only_on_success)
{
    // *turn is written only when a path is returned, with the plan of that path's turn check (fog_ok(pol)), as the
    // pearl searches' (the turn functions share one plan); _record (target, target_round) only then too.
    movement::TurnPlan preset;
    preset.steps = {W};
    {   // nothing to explore
        auto [m, body, head] = start();
        movement::TurnPlan plan = preset;
        CHECK(!explorer::explore_dir(m, body, head, 1, N, policy::NORMAL, &plan).has_value());
        CHECK_EQ(plan.steps, preset.steps);
    }
    {   // the only candidate's turn plan is empty (its first step (8, 9) is not in view this round): nothing recorded
        fresh_board();
        auto [m, body, head] = start({{8, 7}});
        m.last_seen[static_cast<std::size_t>(m.idx(8, 9))] = 0;
        movement::TurnPlan plan = preset;
        CHECK(!explorer::explore_dir(m, body, head, 1, N, policy::NORMAL, &plan).has_value());
        CHECK_EQ(plan.steps, preset.steps);
        CHECK(explorer::target == explorer::Key(-1, -1));
        CHECK_EQ(explorer::target_round, -1);
        CHECK(explorer::blacklist.empty());
    }
    {   // a path: the plan is this turn's prefix of it, exactly plan_turn's with fog_ok(NORMAL) (E1 F1 R1)
        fresh_board();
        auto [m, body, head] = start({{8, 7}}, LONG_BODY);   // 7 long: 2 free steps
        movement::TurnPlan plan = preset;
        const auto p = explorer::explore_dir(m, body, head, 1, N, policy::NORMAL, &plan);
        CHECK(p == std::optional<std::vector<int>>(std::vector<int>{N, N, N}));
        CHECK_EQ(plan.steps, (std::vector<int>{N, N}));
        CHECK_EQ(plan.next_dir, N);
        const movement::TurnPlan want = movement::plan_turn(m, body, head, {N, N, N}, 1, {},
                                                            checks::fog_ok(policy::NORMAL), policy::NORMAL);
        CHECK(plan.steps == want.steps && plan.next_dir == want.next_dir && plan.failed == want.failed);
        CHECK(explorer::target == explorer::Key(m.idx(8, 7), -1));
        CHECK(explorer::explore_dir(m, body, head, 1, N, policy::NORMAL) == p);   // no out-parameter: the same path
    }
    {   // this turn's end needs room (R1): in the corridor sealed past (8, 6) the 2-step end (8, 8) is a dead end, so
        // the plan stops after the 1 step to (8, 9), which has room (the old sprint, room_check on, stopped there too)
        fresh_board();
        auto [m, body, head] = start({{8, 7}}, LONG_BODY);
        for (int y = 6; y <= 8; ++y) {
            m.set_edge(m.idx(8, y), W, KELP, -1);
            m.set_edge(m.idx(8, y), E, KELP, -1);
        }
        m.set_edge(m.idx(8, 6), N, KELP, -1);
        movement::TurnPlan plan = preset;
        const auto p = explorer::explore_dir(m, body, head, 1, N, policy::NORMAL, &plan);
        CHECK(p == std::optional<std::vector<int>>(std::vector<int>{N, N, N}));
        CHECK_EQ(plan.steps, std::vector<int>{N});
        CHECK_EQ(plan.next_dir, N);
        const movement::TurnPlan r0 =
            movement::plan_turn(m, body, head, {N, N, N}, 1, {}, checks::no_room(policy::NORMAL), policy::NORMAL);
        CHECK_EQ(r0.steps, (std::vector<int>{N, N}));   // without the room check the turn would end in the dead end
    }
    {   // a crossing on the head tile: the probe's blind step, unchecked (spec §6.3)
        fresh_board();
        auto [m, body, head] = start();
        m.set_edge(head, E, PORTAL, 7);
        movement::TurnPlan plan = preset;
        CHECK(explorer::explore_dir(m, body, head, 1, N, policy::NORMAL, &plan)
              == std::optional<std::vector<int>>(std::vector<int>{E}));
        CHECK_EQ(plan.steps, std::vector<int>{E});
        CHECK_EQ(plan.next_dir, -1);
        CHECK(explorer::target == explorer::Key(head, E));
    }
    {   // every first step refused (no room anywhere): nothing written
        fresh_board();
        auto [m, body, head] = start({{8, 7}, {11, 10}});
        movement::TurnPlan plan = preset;
        CHECK(!explorer::explore_dir(m, body, head, 1, N, no_room(), &plan).has_value());
        CHECK_EQ(plan.steps, preset.steps);
    }
}

PT_TEST(explore__41_refusal_enemy_friendly_before_room_as_today)
{
    // P6 unchanged under "every check runs": a first step can now fail enemy or friendly and room together, and enemy
    // / friendly still decide first, as before (the room search ran only after they passed): STEP_REFUSED, never
    // blacklisted, its direction refused for the rest of the list.
    // Friendly: an ally head on (7, 9) walled N, W and S, whose last open side is N's (8, 9).
    auto boxed_ally = [](mapping::Map& m) {
        const int a = m.idx(7, 9);
        m.my_team = 0;
        m.occ[static_cast<std::size_t>(a)] = mapping::pack_occ(0, 1, 0, 4);
        m.ally_heads.push_back(a);
        for (int d : {N, W, S}) m.set_edge(a, d, KELP, -1);
    };
    {
        auto [m, body, head] = start({{8, 7}, {12, 10}}, LONG_BODY);
        boxed_ally(m);
        CHECK_EQ(checks::checks(m, checks::fog_ok(policy::NORMAL), body, head, N, 1, policy::NORMAL).failed,
                 checks::FAIL_FRIENDLY);
        CHECK_EQ(explorer::_refusal(m, body, head, N, 1, policy::NORMAL), explorer::STEP_REFUSED);
    }
    const policy::Policy& p = no_room();   // from here every step is a dead end on a fully seen board
    {
        fresh_board();
        auto [m, body, head] = start({{8, 7}, {12, 10}}, LONG_BODY);
        boxed_ally(m);
        CHECK_EQ(checks::checks(m, checks::fog_ok(p), body, head, N, 1, p).failed,
                 checks::FAIL_FRIENDLY | checks::FAIL_ROOM);
        CHECK_EQ(explorer::_refusal(m, body, head, N, 1, p), explorer::STEP_REFUSED);
    }
    // Enemy: the head (7, 9) (3 long; we are 7) reaches N's (8, 9), not E's (9, 10). (8, 7) N is refused, not
    // blacklisted; (12, 10) E is a dead end, blacklisted.
    fresh_board();
    auto [m, body, head] = start({{8, 7}, {12, 10}}, LONG_BODY);
    enemy_head(m, 7, 9);
    CHECK_EQ(checks::checks(m, checks::fog_ok(p), body, head, N, 1, p).failed, checks::FAIL_ENEMY | checks::FAIL_ROOM);
    CHECK_EQ(explorer::_refusal(m, body, head, N, 1, p), explorer::STEP_REFUSED);
    CHECK_EQ(explorer::_refusal(m, body, head, E, 1, p), explorer::STEP_DEAD_END);
    CHECK(!explorer::explore_dir(m, body, head, 1, N, p).has_value());
    CHECK(explorer::blacklist == (std::map<explorer::Key, int>{{explorer::Key(m.idx(12, 10), -1), 21}}));
}
