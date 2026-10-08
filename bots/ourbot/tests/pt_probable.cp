// Tests for probable.cpp (find_nearest_probable_pearl), spec docs/specs/2026-10-04-probable-pearl.md Part B.
#include "check.hh"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "actions.hpp"
#include "checks.hpp"
#include "config.hpp"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "pearls.hpp"
#include "probable.hpp"
#include "safety.hpp"
#include <string>
#include <tuple>
#include <vector>

using namespace pt;

namespace {

const int NOW = 100;

struct Board {
    FakeCt ct;            // only collects what act() sends
    mapping::Map m;
    std::vector<int> body;   // tail first
    int head;
};

// w x h board, every edge seen and open, all seen in round now, nothing spawning; our length-3 dragon with its
// head on (10, 10) facing north (neck (10, 11), tail (10, 12)). We are team 0, id 5.
Board board(int w = 30, int h = 30, int now = NOW)
{
    Board b{FakeCt(w, h, {10, 10}, 3, 5), see_all(blank(w, h, now)), {}, 0};
    b.m.my_id = 5;
    b.m.my_team = 0;
    b.body = tiles(b.m, {{10, 12}, {10, 11}, {10, 10}});
    stamp_self(b.m, b.body);
    b.head = b.m.idx(10, 10);
    return b;
}

// A pearl spawn tile at (x, y) not looked at for `age` rounds (rule ii when age >= PROBABLE_STALE_ROUNDS).
int stale(mapping::Map& m, int x, int y, int now = NOW, int age = 50)
{
    const int i = m.idx(x, y);
    m.pearl_tiles.insert(i);
    m.last_seen.at(static_cast<std::size_t>(i)) = now - age;
    return i;
}

// Kelp on side d of (x, y).
void kelp(mapping::Map& m, int x, int y, int d) { m.set_edge(m.idx(x, y), d, 2, -1); }

// An enemy body segment on (x, y), seen in round `seen`.
void dragon(mapping::Map& m, int x, int y, int seen = NOW)
{
    const int i = m.idx(x, y);
    m.occ.at(static_cast<std::size_t>(i)) = static_cast<int>(mapping::pack_occ(1, 0, 0, 9));
    m.last_seen.at(static_cast<std::size_t>(i)) = seen;
}

// An enemy dragon head (id 9, team B) on (x, y), seen this round, with `len` as its known length (the table E1 reads).
void enemy_head(Board& b, int x, int y, int len = 1, int now = NOW)
{
    const int i = b.m.idx(x, y);
    b.m.occ.at(static_cast<std::size_t>(i)) = static_cast<int>(mapping::pack_occ(1, 1, 3, 9));
    b.m.last_seen.at(static_cast<std::size_t>(i)) = now;
    b.m.enemy_view.push_back(i);
    enemy_length::enemies.table.set(9, std::make_tuple(now, true, len));
}

bool act(Board& b, int now = NOW) { return probable::act(b.ct, b.m, b.body, b.head, now); }

}  // namespace

// --- rule (i): spawns in time ---

PT_TEST(probable__rule_i_spawn_due_by_the_eat_round)
{
    auto b = board();
    const int i = put_spawn(b.m, 20, 10, NOW + 9);   // 10 steps, 1 free step: eat round NOW - 1 + 10
    CHECK_EQ(probable::rule(b.m, b.head, i, NOW, 3), probable::SPAWN);
    b.m.next_spawn.at(static_cast<std::size_t>(i)) = NOW + 10;   // eat + 1: too late
    CHECK_EQ(probable::rule(b.m, b.head, i, NOW, 3), probable::NO_RULE);
    // length 5: 2 free steps, eat round NOW - 1 + 5
    b.m.next_spawn.at(static_cast<std::size_t>(i)) = NOW + 4;
    CHECK_EQ(probable::rule(b.m, b.head, i, NOW, 5), probable::SPAWN);
    b.m.next_spawn.at(static_cast<std::size_t>(i)) = NOW + 5;
    CHECK_EQ(probable::rule(b.m, b.head, i, NOW, 5), probable::NO_RULE);
}

PT_TEST(probable__rule_i_horizon_caps_a_far_spawn)
{
    auto b = board(80, 80);
    const int i = put_spawn(b.m, 50, 10, NOW + 35);   // 40 steps: eat round NOW + 39, horizon NOW + 35
    CHECK_EQ(probable::rule(b.m, b.head, i, NOW, 3), probable::SPAWN);
    b.m.next_spawn.at(static_cast<std::size_t>(i)) = NOW + 36;
    CHECK_EQ(probable::rule(b.m, b.head, i, NOW, 3), probable::NO_RULE);
}

PT_TEST(probable__rule_i_unknown_or_no_spawn_fails_and_a_past_unseen_spawn_passes)
{
    auto b = board();
    const int i = put_spawn(b.m, 20, 10, 0);   // 0: unknown
    CHECK_EQ(probable::rule(b.m, b.head, i, NOW, 3), probable::NO_RULE);
    b.m.next_spawn.at(static_cast<std::size_t>(i)) = -1;   // never
    CHECK_EQ(probable::rule(b.m, b.head, i, NOW, 3), probable::NO_RULE);
    b.m.next_spawn.at(static_cast<std::size_t>(i)) = NOW - 5;   // fired while nobody watched
    b.m.last_seen.at(static_cast<std::size_t>(i)) = NOW - 10;
    CHECK_EQ(probable::rule(b.m, b.head, i, NOW, 3), probable::SPAWN);
}

// --- rule (ii): stale ---

PT_TEST(probable__rule_ii_stale_after_50_rounds)
{
    auto b = board();
    const int i = stale(b.m, 20, 10, NOW, 49);
    CHECK_EQ(probable::rule(b.m, b.head, i, NOW, 3), probable::NO_RULE);
    b.m.last_seen.at(static_cast<std::size_t>(i)) = NOW - 50;
    CHECK_EQ(probable::rule(b.m, b.head, i, NOW, 3), probable::STALE);
}

PT_TEST(probable__rule_ii_never_seen_mirror_tile_is_never_stale)
{
    // A never-seen pearl tile only comes from symmetry's copied timer: it counts by that timer alone.
    auto b = board(30, 30, 1);
    const int i = put_spawn(b.m, 20, 10, 0);
    b.m.last_seen.at(static_cast<std::size_t>(i)) = -1;
    CHECK_EQ(probable::rule(b.m, b.head, i, 49, 3), probable::NO_RULE);
    CHECK_EQ(probable::rule(b.m, b.head, i, 500, 3), probable::NO_RULE);
    b.m.next_spawn.at(static_cast<std::size_t>(i)) = 400;   // the copied timer is due: rule (i)
    CHECK_EQ(probable::rule(b.m, b.head, i, 500, 3), probable::SPAWN);
}

// --- candidates and pick ---

PT_TEST(probable__in_view_is_the_7x7_window_with_torus_wrap)
{
    auto b = board();
    CHECK(probable::in_view(b.m, b.head, b.m.idx(13, 13)));
    CHECK(probable::in_view(b.m, b.head, b.m.idx(7, 7)));
    CHECK(!probable::in_view(b.m, b.head, b.m.idx(14, 10)));
    CHECK(!probable::in_view(b.m, b.head, b.m.idx(10, 6)));
    const int corner = b.m.idx(1, 1);
    CHECK(probable::in_view(b.m, corner, b.m.idx(28, 28)));    // 3 west, 3 north across the edges
    CHECK(!probable::in_view(b.m, corner, b.m.idx(27, 1)));    // 4 west across the edge
    CHECK(!probable::in_view(b.m, corner, b.m.idx(1, 27)));    // 4 north across the edge
}

PT_TEST(probable__pick_skips_tiles_in_view_including_across_the_edge)
{
    auto b = board();
    stale(b.m, 12, 11);   // in view
    const int far = stale(b.m, 20, 10);
    CHECK_EQ(probable::pick(b.m, b.head, NOW, 3), far);
    const int corner = b.m.idx(1, 1);
    stale(b.m, 28, 28);   // in view of (1, 1) across the edges
    CHECK_EQ(probable::pick(b.m, corner, NOW, 3), b.m.idx(20, 10));   // 11 + 9, nearer than (12, 11)'s 11 + 10
}

PT_TEST(probable__pick_skips_our_blacklist_the_veto_and_claims_through_their_round)
{
    auto b = board();
    const int i = stale(b.m, 20, 10);
    probable::blacklist.set(i, NOW);
    CHECK_EQ(probable::pick(b.m, b.head, NOW, 3), -1);
    CHECK_EQ(probable::pick(b.m, b.head, NOW + 1, 3), i);
    probable::blacklist.clear();
    pearls::veto.set(i, NOW);
    CHECK_EQ(probable::pick(b.m, b.head, NOW, 3), -1);
    CHECK_EQ(probable::pick(b.m, b.head, NOW + 1, 3), i);
    pearls::veto.clear();
    pearls::claimed.set(i, NOW);
    CHECK_EQ(probable::pick(b.m, b.head, NOW, 3), -1);
    CHECK_EQ(probable::pick(b.m, b.head, NOW + 1, 3), i);
    CHECK_EQ(std::string(probable::excluded(b.m, i, NOW)), "claim");
    probable::blacklist.set(i, NOW);
    CHECK_EQ(std::string(probable::excluded(b.m, i, NOW)), "black");   // our list is looked at first
}

PT_TEST(probable__pick_nearest_then_lower_index)
{
    auto b = board();
    CHECK_EQ(probable::pick(b.m, b.head, NOW, 3), -1);   // no pearl tiles
    stale(b.m, 10, 25);                                  // 15
    const int east = stale(b.m, 22, 10);                 // 12
    CHECK_EQ(probable::pick(b.m, b.head, NOW, 3), east);
    const int north = stale(b.m, 16, 4);                 // 6 + 6 = 12 too, a lower index
    CHECK(north < east);
    CHECK_EQ(probable::pick(b.m, b.head, NOW, 3), north);
    CHECK_EQ(probable::pick(b.m, -1, NOW, 3), -1);
}

PT_TEST(probable__a_remembered_present_pearl_needs_rule_ii)
{
    auto b = board();
    const int i = put_pearl(b.m, 20, 10);   // seen holding a pearl this round, no spawn known
    CHECK_EQ(probable::pick(b.m, b.head, NOW, 3), -1);
    b.m.last_seen.at(static_cast<std::size_t>(i)) = NOW - 50;
    CHECK_EQ(probable::pick(b.m, b.head, NOW, 3), i);
}

// --- act ---

PT_TEST(probable__act_without_head_or_body_touches_nothing)
{
    auto b = board();
    stale(b.m, 20, 10);
    probable::target = 123;
    probable::blocked = 2;
    CHECK(!probable::act(b.ct, b.m, b.body, -1, NOW));
    CHECK(!probable::act(b.ct, b.m, {}, b.head, NOW));
    CHECK_EQ(probable::target, 123);
    CHECK_EQ(probable::blocked, 2);
    CHECK(actions::take() == std::nullopt);
}

PT_TEST(probable__act_found_sprints_towards_the_target)
{
    auto b = board();
    const int i = stale(b.m, 20, 10);
    config::DEBUG = true;
    CHECK(act(b));
    CHECK_EQ(probable::target, i);
    CHECK_EQ(probable::blocked, 0);
    CHECK_EQ(actions::take(), move_action({D::EAST}));
    CHECK_EQ(b.ct.logs, (Strs{"PROBABLE target " + std::to_string(i) + " ii 10"}));
}

PT_TEST(probable__act_found_never_ends_on_the_target_tile)
{
    // length 13: 4 free steps, enough to reach a target 4 east (just out of view); the sprint stops one step
    // short, never standing on the spawn tile (it only enters tiles seen this round; pacing would also stop it)
    Board b{FakeCt(30, 30, {10, 10}, 13, 5), see_all(blank(30, 30, NOW)), {}, 0};
    b.m.my_id = 5;
    b.m.my_team = 0;
    std::vector<std::pair<int, int>> cells;
    for (int y = 22; y >= 10; --y) cells.push_back({10, y});
    b.body = tiles(b.m, cells);
    stamp_self(b.m, b.body);
    b.head = b.m.idx(10, 10);
    const int i = stale(b.m, 14, 10);
    CHECK(act(b));
    CHECK_EQ(probable::target, i);
    CHECK_EQ(actions::take(), move_action({D::EAST, D::EAST, D::EAST}));
}

PT_TEST(probable__act_no_candidate_returns_false)
{
    auto b = board();
    CHECK(!act(b));
    CHECK_EQ(probable::target, -1);
    CHECK(actions::take() == std::nullopt);
}

PT_TEST(probable__act_keeps_the_held_target_over_a_nearer_one)
{
    auto b = board();
    const int held = stale(b.m, 0, 10);   // 10 west
    stale(b.m, 18, 10);                    // 8 east, nearer
    probable::target = held;
    CHECK(act(b));
    CHECK_EQ(probable::target, held);
    CHECK_EQ(actions::take(), move_action({D::WEST}));
    // the held target no longer meets a rule (seen fresh): still held
    b.m.last_seen.at(static_cast<std::size_t>(held)) = NOW;
    fresh_board();
    CHECK(act(b));
    CHECK_EQ(probable::target, held);
}

PT_TEST(probable__act_drops_a_target_in_view_and_returns_false)
{
    auto b = board();
    stale(b.m, 20, 10);                    // another candidate, not taken this turn
    probable::target = b.m.idx(13, 10);    // 3 east: in view
    probable::blocked = 3;
    config::DEBUG = true;
    CHECK(!act(b));
    CHECK_EQ(probable::target, -1);
    CHECK_EQ(probable::blocked, 0);
    CHECK(actions::take() == std::nullopt);
    CHECK_EQ(b.ct.logs, (Strs{"PROBABLE drop view"}));
}

PT_TEST(probable__act_re_picks_when_the_held_target_was_vetoed_claimed_or_blacklisted)
{
    for (int which = 0; which < 3; ++which) {
        pt::reset();
        auto b = board();
        const int old = stale(b.m, 0, 10);     // 10 west
        const int next = stale(b.m, 22, 10);   // 12 east
        probable::target = old;
        probable::blocked = 2;
        (which == 0 ? pearls::veto : which == 1 ? pearls::claimed : probable::blacklist).set(old, NOW);
        CHECK(act(b));
        CHECK_EQ(probable::target, next);
        CHECK_EQ(probable::blocked, 0);
        CHECK_EQ(actions::take(), move_action({D::EAST}));
    }
}

PT_TEST(probable__ally_rejected_pick_skips_a_listed_tile_until_seen_again)
{
    // spec 2026-10-09-ally-rejected-memory §3: a tile rejected for an ally no earlier than we last saw it is
    // excluded ("ally", after the other lists), rule (ii) staleness doesn't bring it back; a rejection older than
    // the last look doesn't list it
    auto b = board();
    const int i = stale(b.m, 20, 10);   // last seen NOW - 50
    pearls::ally_rejected.set(i, NOW - 50);
    CHECK_EQ(std::string(probable::excluded(b.m, i, NOW)), "ally");
    CHECK_EQ(probable::pick(b.m, b.head, NOW, 3), -1);
    pearls::claimed.set(i, NOW);
    CHECK_EQ(std::string(probable::excluded(b.m, i, NOW)), "claim");
    pearls::claimed.clear();
    pearls::ally_rejected.set(i, NOW - 51);   // seen since
    CHECK_EQ(std::string(probable::excluded(b.m, i, NOW)), "");
    CHECK_EQ(probable::pick(b.m, b.head, NOW, 3), i);
}

PT_TEST(probable__ally_rejected_act_drops_a_listed_sticky_target_and_re_picks)
{
    auto b = board();
    const int old = stale(b.m, 0, 10);     // 10 west
    const int next = stale(b.m, 22, 10);   // 12 east
    probable::target = old;
    probable::blocked = 2;
    pearls::ally_rejected.set(old, NOW);
    config::DEBUG = true;
    CHECK(act(b));
    CHECK_EQ(probable::target, next);
    CHECK_EQ(probable::blocked, 0);
    CHECK_EQ(actions::take(), move_action({D::EAST}));
    CHECK(!b.ct.logs.empty() && b.ct.logs.front() == "PROBABLE drop ally");
}

PT_TEST(probable__act_blacklists_a_walled_off_target_at_once)
{
    auto b = board();
    const int t = stale(b.m, 20, 10);
    for (int d = 0; d < 4; ++d) kelp(b.m, 20, 10, d);
    const int next = stale(b.m, 10, 25);   // 15: the next pick
    config::DEBUG = true;
    CHECK(!act(b));
    CHECK_EQ(probable::target, -1);
    CHECK_EQ(probable::blocked, 0);
    CHECK_EQ(probable::blacklist.get(t), NOW + 20);
    CHECK(actions::take() == std::nullopt);
    CHECK_EQ(b.ct.logs, (Strs{"PROBABLE target " + std::to_string(t) + " ii 10", "PROBABLE wall " + std::to_string(t),
                              "PROBABLE blacklist " + std::to_string(t)}));
    CHECK(act(b));   // next run: the next tile
    CHECK_EQ(probable::target, next);
}

PT_TEST(probable__act_waits_out_a_dragon_then_blacklists_on_the_fifth_run)
{
    auto b = board();
    const int t = stale(b.m, 20, 10);
    kelp(b.m, 20, 10, N);
    kelp(b.m, 20, 10, E);
    kelp(b.m, 20, 10, S);
    dragon(b.m, 19, 10);   // the only way in
    for (int run = 1; run <= 4; ++run) {
        CHECK(!act(b));
        CHECK_EQ(probable::target, t);
        CHECK_EQ(probable::blocked, run);
    }
    CHECK(actions::take() == std::nullopt);
    CHECK(!act(b));
    CHECK_EQ(probable::target, -1);
    CHECK_EQ(probable::blocked, 0);
    CHECK_EQ(probable::blacklist.get(t), NOW + 20);
}

PT_TEST(probable__act_found_resets_blocked)
{
    auto b = board();
    const int t = stale(b.m, 20, 10);
    kelp(b.m, 20, 10, N);
    kelp(b.m, 20, 10, E);
    kelp(b.m, 20, 10, S);
    dragon(b.m, 19, 10);
    for (int run = 1; run <= 3; ++run) CHECK(!act(b));
    CHECK_EQ(probable::blocked, 3);
    b.m.occ.at(static_cast<std::size_t>(b.m.idx(19, 10))) = 0;   // it moved away
    CHECK(act(b));
    CHECK_EQ(probable::target, t);
    CHECK_EQ(probable::blocked, 0);
}

PT_TEST(probable__act_dragon_next_to_the_head_counts_as_blocked_not_walled)
{
    auto b = board();
    // a 1-wide corridor east from the head: (11..20, 10), kelp north and south of it, the target at its end
    for (int x = 11; x <= 20; ++x) {
        kelp(b.m, x, 10, N);
        kelp(b.m, x, 10, S);
    }
    kelp(b.m, 20, 10, E);
    const int t = stale(b.m, 20, 10);
    // our other ways out (N, W) lead round the board, but the corridor's only mouth is (11, 10), next to us
    dragon(b.m, 11, 10);
    CHECK(!act(b));
    CHECK_EQ(probable::target, t);
    CHECK_EQ(probable::blocked, 1);
    CHECK(!probable::blacklist.contains(t));
}

// --- #41: the turn plan on the A* path (spec 2026-10-06-sprint-checks-41 §6.4, S9: full(NORMAL) = E1 F1 R1) ---

PT_TEST(probable__41_empty_plan_counts_as_blocked)
{
    // The path east is found, but the length-3 dragon's one free step ends on (11, 10), next to a length-1 enemy head
    // on (11, 9) that we outsize (E1). The plan is empty: nothing is sent (the old step(dirs[0]) override walked on
    // anyway), the run counts as blocked like a dragon cut-off, and the PROBABLE_BLOCKED_TURNS-th run in a row
    // blacklists the target.
    auto b = board();
    const int t = stale(b.m, 20, 10);
    enemy_head(b, 11, 9);
    CHECK(safety::enemy_check(b.m, b.m.idx(11, 10), NOW, b.body, checks::Enemy::E1));   // the end the sprint would take
    config::DEBUG = true;
    CHECK(!act(b));
    CHECK_EQ(probable::target, t);
    CHECK_EQ(probable::blocked, 1);
    CHECK(actions::take() == std::nullopt);
    CHECK(!probable::blacklist.contains(t));
    CHECK_EQ(b.ct.logs, (Strs{"PROBABLE target " + std::to_string(t) + " ii 10",
                              "RERANK probable " + std::to_string(NOW) + " 20,10 enemy",
                              "PROBABLE blocked " + std::to_string(t) + " 1"}));
    for (int run = 2; run < hp::PROBABLE_BLOCKED_TURNS; ++run) {
        CHECK(!act(b));
        CHECK_EQ(probable::target, t);
        CHECK_EQ(probable::blocked, run);
    }
    CHECK(actions::take() == std::nullopt);
    CHECK(!act(b));   // the PROBABLE_BLOCKED_TURNS-th run in a row: blacklisted, forgotten
    CHECK_EQ(probable::target, -1);
    CHECK_EQ(probable::blocked, 0);
    CHECK(probable::blacklist.contains(t) && probable::blacklist.get(t) == NOW + hp::PROBABLE_BLACKLIST_ROUNDS);
    CHECK(actions::take() == std::nullopt);
}

PT_TEST(probable__41_found_and_plan_ok_sends_and_resets_blocked)
{
    // The same board with nobody next to the end: the plan passes, the move is sent and `blocked` goes back to 0.
    auto b = board();
    const int t = stale(b.m, 20, 10);
    probable::target = t;   // held, so picking doesn't reset `blocked` on its own
    probable::blocked = 2;
    CHECK(act(b));
    CHECK_EQ(probable::target, t);
    CHECK_EQ(probable::blocked, 0);
    CHECK_EQ(actions::take(), move_action({D::EAST}));
}

PT_TEST(probable__41_each_check_of_full_normal_can_refuse_the_end)
{
    // S9 is full(NORMAL) = E1 F1 R1: an enemy next to the end (E1), an ally head the end would box in (F1) and a
    // dead-end corridor (R1) each leave an empty plan, and `blocked` counts the run.
    const char* const name[3] = {"enemy", "friendly", "room"};
    for (int cause = 0; cause < 3; ++cause) {
        pt::reset();
        auto b = board();
        const int t = stale(b.m, 20, 10);
        if (cause == 0) {
            enemy_head(b, 11, 9);
        } else if (cause == 1) {
            // our team's head on (11, 9) whose only open side is (11, 10), the end of our step
            const int a = b.m.idx(11, 9);
            b.m.occ.at(static_cast<std::size_t>(a)) = static_cast<int>(mapping::pack_occ(0, 1, 0, 4));
            b.m.ally_heads.push_back(a);
            kelp(b.m, 11, 9, N);
            kelp(b.m, 11, 9, E);
            kelp(b.m, 11, 9, W);
        } else {
            // a sealed corridor east of us: (11..20, 10), kelp on its sides and its far end
            for (int x = 11; x <= 20; ++x) {
                kelp(b.m, x, 10, N);
                kelp(b.m, x, 10, S);
            }
            kelp(b.m, 20, 10, E);
        }
        config::DEBUG = true;
        CHECK(!act(b));
        CHECK_EQ(probable::target, t);
        CHECK_EQ(probable::blocked, 1);
        CHECK(actions::take() == std::nullopt);
        CHECK_EQ(b.ct.logs.size(), 3u);
        if (b.ct.logs.size() == 3u)
            CHECK_EQ(b.ct.logs[1], "RERANK probable " + std::to_string(NOW) + " 20,10 " + name[cause]);
    }
}

PT_TEST(probable__41_pacing_holds_a_portal_exit_that_is_the_unspawned_target)
{
    // The target (15, 15) is out of view and is the exit of a known portal north of the head. The turn plan's one
    // step ends on it, and pacing ({target}) never ends a sprint on a target tile whose pearl is not there: the plan
    // is empty, so the run counts as blocked (the old step(dirs[0]) override sent the move). With a pearl known on
    // the tile the same step is sent.
    auto b = board();
    const int t = stale(b.m, 15, 15);
    b.m.set_edge(b.head, N, 3, 4);
    b.m.nbr.at(static_cast<std::size_t>(b.head * 4 + N)) = t;
    config::DEBUG = true;
    CHECK(!act(b));
    CHECK_EQ(probable::target, t);
    CHECK_EQ(probable::blocked, 1);
    CHECK(actions::take() == std::nullopt);
    CHECK_EQ(b.ct.logs, (Strs{"PROBABLE target " + std::to_string(t) + " ii 10",
                              "RERANK probable " + std::to_string(NOW) + " 15,15 pacing",
                              "PROBABLE blocked " + std::to_string(t) + " 1"}));
    b.m.pearl.at(static_cast<std::size_t>(t)) = 1;
    fresh_board();
    CHECK(act(b));
    CHECK_EQ(probable::blocked, 0);
    CHECK_EQ(actions::take(), move_action({D::NORTH}));
}
