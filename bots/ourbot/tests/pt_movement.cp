// Port of v22 tests/test_movement.py (33 tests; 32 ported, 1 replaced: see the #41 note below).
// Two tests monkeypatch safety functions (safe_check / enemy_check); they are ported on real boards that give
// the same outcome (see the comments on them).
// #41 (spec 2026-10-06-sprint-checks-41 §5, §12): the sprint tests run through movement::plan_turn / sprint(plan).
// test_sprint_with_no_passing_prefix_falls_back_to_step tested the step(dirs[0]) override, which is gone: it is
// movement__41_no_passing_end_sends_nothing. movement__41_* and movement__plan_turn_* are not in v22.
#include "check.hh"
#include "actions.hpp"
#include "checks.hpp"
#include "hyperparameters.hpp"
#include "movement.hpp"
#include "portalprobe.hpp"
#include "pseudoqueen.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"
using namespace pt;

namespace {
constexpr int NOW = 5;
using Ints = std::vector<int>;

mapping::Map make(int w = 10, int h = 10)
{
    mapping::Map m(w, h);
    m.last_seen.assign(static_cast<std::size_t>(m.n), 1);
    return m;
}

// tiles head first.
void set_body(mapping::Map& m, const std::vector<XY>& tl)
{
    const int L = static_cast<int>(tl.size());
    for (int k = 0; k < L; ++k) m.self_seq[static_cast<std::size_t>(m.idx(tl[k].first, tl[k].second))] = L - 1 - k;
    m.head_seq = L - 1;
    m.my_length = L;
}

const policy::Policy& NORMAL = policy::NORMAL;
const policy::Policy& QUEEN = policy::QUEEN;

// Kelp on E/S/W of (5, 5); a head of `team` (we are 0) on (5, 4), seen this round.
std::pair<mapping::Map, int> boxed_with_head(int team)
{
    mapping::Map m = make();
    m.my_team = 0;
    const int h = m.idx(5, 5);
    for (int d : {E, S, W}) m.set_edge(h, d, 2, -1);
    m.occ[static_cast<std::size_t>(m.idx(5, 4))] = static_cast<int>(mapping::pack_occ(team, 1, 2, 9));
    return {std::move(m), h};
}

mapping::Map open_board(int w = 20, int h = 20)
{
    mapping::Map m = see_all(blank(w, h, NOW));
    m.my_team = 0;
    safety::clear_cache();
    enemy_length::enemies.table.clear();
    return m;
}

// Our body, n long, straight south of head (facing north): tail first.
Ints column(const mapping::Map& m, int n, XY head = {5, 7})
{
    std::vector<XY> xs;
    for (int i = 0; i < n; ++i) xs.push_back({head.first, head.second + n - 1 - i});
    return tiles(m, xs);
}

// The levels the sprint tests ran with before #41: fog_ok(NORMAL)'s enemy and friendly (E1 F1), its room level (R1)
// only when room_check.
Ints steps(const mapping::Map& m, const Ints& body, const Ints& dirs, const std::set<int>& targets = {},
           bool room_check = false)
{
    const checks::Spec spec = room_check ? checks::fog_ok(NORMAL) : checks::no_room(NORMAL);
    return movement::plan_turn(m, body, body.back(), dirs, NOW, targets, spec, NORMAL).steps;
}
}  // namespace

PT_TEST(movement__test_open_move_is_fine)
{
    auto m = make();
    CHECK_EQ(movement::why_not(m, m.idx(5, 5), N, 1, NORMAL), std::string(""));
}

PT_TEST(movement__test_kelp_is_bad)
{
    auto m = make();
    m.set_edge(m.idx(5, 5), E, 2, -1);
    CHECK_EQ(movement::why_not(m, m.idx(5, 5), E, 1, NORMAL), std::string("kelp"));
}

PT_TEST(movement__test_unknown_portal_exit_is_allowed)
{
    auto m = make();
    m.set_edge(m.idx(5, 5), E, 3, 4);
    CHECK(movement::can_move(m, m.idx(5, 5), E, 1, NORMAL));
}

PT_TEST(movement__test_neck_and_tail_are_bad)
{
    auto m = make();
    set_body(m, {{5, 5}, {5, 6}, {6, 6}, {6, 5}});   // tail is east of the head
    CHECK_EQ(movement::why_not(m, m.idx(5, 5), S, 1, NORMAL), std::string("self"));
    CHECK_EQ(movement::why_not(m, m.idx(5, 5), E, 1, NORMAL), std::string("self"));
    CHECK(movement::can_move(m, m.idx(5, 5), N, 1, NORMAL));
}

PT_TEST(movement__test_other_dragon_seen_now_is_bad_but_old_sighting_is_not)
{
    auto m = make();
    m.occ[static_cast<std::size_t>(m.idx(5, 4))] = static_cast<int>(mapping::pack_occ(1, 0, 0, 9));
    CHECK_EQ(movement::why_not(m, m.idx(5, 5), N, 1, NORMAL), std::string("dragon"));
    CHECK(movement::can_move(m, m.idx(5, 5), N, 2, NORMAL));
}

PT_TEST(movement__test_step_sends_planned_direction_quietly)
{
    config::DEBUG = true;
    auto m = make();
    FakeCt ct(10, 10, {5, 5});
    CHECK_EQ(movement::step(ct, m, m.idx(5, 5), E, 1, NORMAL), E);
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
    CHECK_EQ(ct.logs, Strs{});
}

PT_TEST(movement__test_step_replaces_bad_move_and_logs)
{
    config::DEBUG = true;
    auto m = make();
    FakeCt ct(10, 10, {5, 5});
    set_body(m, {{5, 5}, {5, 6}, {5, 7}});
    CHECK_EQ(movement::step(ct, m, m.idx(5, 5), S, 1, NORMAL), W);   // right of S is W
    CHECK_EQ(ct.sent, (Strs{"MOVE W"}));
    CHECK_EQ(ct.logs, (Strs{"MOVE bad 1 dir 2 self NORMAL"}));
}

PT_TEST(movement__test_step_no_log_without_debug)
{
    config::DEBUG = false;
    auto m = make();
    FakeCt ct(10, 10, {5, 5});
    m.set_edge(m.idx(5, 5), N, 2, -1);
    CHECK_EQ(movement::step(ct, m, m.idx(5, 5), N, 1, NORMAL), E);
    CHECK_EQ(ct.logs, Strs{});
}

PT_TEST(movement__test_step_trapped_sends_nothing)
{
    config::DEBUG = true;
    auto m = make();
    FakeCt ct(10, 10, {5, 5});
    for (int d = 0; d < 4; ++d) m.set_edge(m.idx(5, 5), d, 2, -1);
    CHECK_EQ(movement::step(ct, m, m.idx(5, 5), N, 1, NORMAL), -1);
    CHECK_EQ(ct.sent, Strs{});
    CHECK_EQ(ct.logs, (Strs{"MOVE bad 1 dir 0 kelp NORMAL", "MOVE trapped 1 none -1"}));
}

PT_TEST(movement__test_step_trapped_splits_first_when_it_can)
{
    // boxed in on all four sides, length 5: split off all but 2 instead of dying
    config::DEBUG = true;
    auto m = make();
    FakeCt ct(10, 10, {5, 5}, 5, 5);
    for (int d = 0; d < 4; ++d) m.set_edge(m.idx(5, 5), d, 2, -1);
    CHECK_EQ(movement::step(ct, m, m.idx(5, 5), N, 1, NORMAL), -1);
    CHECK_EQ(ct.sent, (Strs{"SPLIT 3"}));
    CHECK(!ct.logs.empty());
    if (ct.logs.empty()) return;
    CHECK_EQ(ct.logs.back(), std::string("MOVE trapped 1 split -1"));
}

PT_TEST(movement__test_last_resort_enemy_head_only)
{
    {
        auto [m, h] = boxed_with_head(1);
        CHECK_EQ(movement::last_resort(m, h, 1, NORMAL), N);
    }
    {
        auto [m, h] = boxed_with_head(0);
        CHECK_EQ(movement::last_resort(m, h, 1, NORMAL), -1);   // teammate's head: never
    }
    {
        auto [m, h] = boxed_with_head(1);
        m.last_seen[static_cast<std::size_t>(m.idx(5, 4))] = 0;
        CHECK_EQ(movement::last_resort(m, h, 1, NORMAL), -1);   // not seen this round
        CHECK_EQ(movement::last_resort(m, -1, 1, NORMAL), -1);
    }
}

PT_TEST(movement__test_step_trapped_trades_into_enemy_head_not_teammate)
{
    {
        auto [m, h] = boxed_with_head(1);
        FakeCt ct(10, 10, {5, 5});
        CHECK_EQ(movement::step(ct, m, h, E, 1, NORMAL), N);
        CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    }
    {
        auto [m, h] = boxed_with_head(0);
        FakeCt ct(10, 10, {5, 5});
        CHECK_EQ(movement::step(ct, m, h, N, 1, NORMAL), -1);
        CHECK_EQ(ct.sent, Strs{});
    }
}

PT_TEST(movement__test_trapped_splits_before_trading)
{
    auto [m, h] = boxed_with_head(1);
    FakeCt ct(10, 10, {5, 5}, 6, 5);
    CHECK_EQ(movement::trapped(ct, m, h, 1, NORMAL), std::string("split"));
    CHECK_EQ(ct.sent, (Strs{"SPLIT 4"}));
}

PT_TEST(movement__test_trapped_trades_when_it_cannot_split)
{
    auto [m, h] = boxed_with_head(1);
    {
        FakeCt ct(10, 10, {5, 5}, 3, 5);   // child 1: no split
        CHECK_EQ(movement::trapped(ct, m, h, 1, NORMAL), std::string("trapped"));
        CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    }
    {
        FakeCt ct(10, 10, {5, 5}, 6, 5);
        ct.unit_count = ct.unit_limit;   // team full: no split either
        CHECK_EQ(movement::trapped(ct, m, h, 1, NORMAL), std::string("trapped"));
        CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    }
}

PT_TEST(movement__test_trapped_never_moves_into_a_friendly)
{
    auto [m, h] = boxed_with_head(0);
    FakeCt ct(10, 10, {5, 5}, 3, 5);
    CHECK_EQ(movement::trapped(ct, m, h, 1, NORMAL), std::string("none"));
    CHECK_EQ(ct.sent, Strs{});
}

PT_TEST(movement__test_queen_trapped_splits_her_fallback_split_and_never_trades)
{
    auto [m, h] = boxed_with_head(1);
    {
        FakeCt ct(10, 10, {5, 5}, 6, 0);
        CHECK_EQ(movement::trapped(ct, m, h, 1, QUEEN), std::string("split"));
        CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));   // QUEEN_FALLBACK_SPLIT, not all but 2
    }
    {
        FakeCt ct(10, 10, {5, 5}, 3, 0);
        CHECK_EQ(movement::trapped(ct, m, h, 1, QUEEN), std::string("none"));   // can't split: dies, even next to an enemy head
        CHECK_EQ(ct.sent, Strs{});
    }
}

// C++ only (spec 2026-10-09-pseudo-queen §4): the last unit slot is the real queen's. A pseudo queen (active, playing
// QUEEN) boxed with one slot left is refused the split, as a normal dragon; the queen takes it.
PT_TEST(movement__pseudo_queen_trapped_is_refused_the_last_slot)
{
    auto [m, h] = boxed_with_head(1);
    {
        FakeCt ct(10, 10, {5, 5}, 6, 0);
        ct.unit_count = ct.unit_limit - 1;   // one slot left
        CHECK_EQ(movement::trapped(ct, m, h, 1, QUEEN), std::string("split"));
        CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    }
    {
        pseudoqueen::active = true;
        FakeCt ct(10, 10, {5, 5}, 40, 7);
        ct.unit_count = ct.unit_limit - 1;
        CHECK_EQ(movement::trapped(ct, m, h, 1, QUEEN), std::string("none"));
        CHECK_EQ(ct.sent, Strs{});
        ct.unit_count = ct.unit_limit - 2;   // two slots left: it splits as the queen would
        CHECK_EQ(movement::trapped(ct, m, h, 1, QUEEN), std::string("split"));
        CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
        pseudoqueen::active = false;
    }
}

PT_TEST(movement__test_trapped_with_head_unknown_still_splits)
{
    auto m = make();
    {
        FakeCt ct(10, 10, {5, 5}, 4, 5);
        CHECK_EQ(movement::trapped(ct, m, -1, 1, NORMAL), std::string("split"));
        CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    }
    {
        FakeCt ct(10, 10, {5, 5}, 3, 5);
        CHECK_EQ(movement::trapped(ct, m, -1, 1, NORMAL), std::string("none"));
        CHECK_EQ(ct.sent, Strs{});
    }
}

PT_TEST(movement__test_first_safe_order_and_none)
{
    auto m = make();
    const int h = m.idx(5, 5);
    CHECK_EQ(movement::first_safe(m, h, N, 1, NORMAL), N);
    m.set_edge(h, N, 2, -1);
    CHECK_EQ(movement::first_safe(m, h, N, 1, NORMAL), E);
    m.set_edge(h, E, 2, -1);
    CHECK_EQ(movement::first_safe(m, h, N, 1, NORMAL), W);
    m.set_edge(h, W, 2, -1);
    CHECK_EQ(movement::first_safe(m, h, N, 1, NORMAL), S);
    m.set_edge(h, S, 2, -1);
    CHECK_EQ(movement::first_safe(m, h, N, 1, NORMAL), -1);
}

// --- plan_turn / sprint: free-step sprints along a planned path ----------

PT_TEST(movement__test_sprint_takes_only_the_free_steps)
{
    auto m = open_board();
    CHECK_EQ(steps(m, column(m, 4), {N, N, N, N, N}), (Ints{N}));            // ceil(4/4) = 1
    CHECK_EQ(steps(m, column(m, 5), {N, N, N, N, N}), (Ints{N, N}));         // 2
    CHECK_EQ(steps(m, column(m, 9), {N, N, N, N, N}), (Ints{N, N, N}));      // 3
}

PT_TEST(movement__test_sprint_never_adds_steps_past_the_path)
{
    auto m = open_board();
    CHECK_EQ(steps(m, column(m, 9), {N}), (Ints{N}));
    CHECK_EQ(steps(m, column(m, 9), {}), Ints{});
    CHECK_EQ(movement::plan_turn(m, column(m, 9), -1, {N}, NOW, {}, checks::no_room(NORMAL), NORMAL).steps, Ints{});
}

PT_TEST(movement__test_sprint_stops_before_kelp)
{
    auto m = open_board();
    m.set_edge(m.idx(5, 6), N, 2, -1);   // kelp on the 2nd step
    CHECK_EQ(steps(m, column(m, 9), {N, N, N}), (Ints{N}));
}

PT_TEST(movement__test_sprint_stops_before_our_own_body)
{
    auto m = open_board();
    // length 9 heading north from (5, 7): E, S, then W into (5, 8), still our neck
    CHECK_EQ(steps(m, column(m, 9), {E, S, W}), (Ints{E, S}));
}

PT_TEST(movement__test_sprint_tail_stays_after_a_pearl)
{
    // tail (6,5), (6,6), (6,7), (5,7), head (5,6): N then E into the old tail tile
    auto body = [](const mapping::Map& m) { return tiles(m, {{6, 5}, {6, 6}, {6, 7}, {5, 7}, {5, 6}}); };
    auto m = open_board();
    CHECK_EQ(steps(m, body(m), {N, E}), (Ints{N, E}));   // the tail left (6, 5) on step 1
    m = open_board();
    put_pearl(m, 5, 5);   // eaten on step 1: the tail stays
    CHECK_EQ(steps(m, body(m), {N, E}), (Ints{N}));
}

PT_TEST(movement__test_sprint_stops_before_a_dragon_seen_this_round)
{
    auto m = open_board();
    const int i = m.idx(5, 5);
    m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(0, 0, 0, 7));   // a teammate's body segment
    m.last_seen[static_cast<std::size_t>(i)] = NOW;
    CHECK_EQ(steps(m, column(m, 9), {N, N, N}), (Ints{N}));
}

PT_TEST(movement__test_sprint_stays_inside_this_turns_view)
{
    // a tile not seen this round (out of the 7x7 view) may hold a dragon we can't see
    auto m = open_board();
    m.last_seen[static_cast<std::size_t>(m.idx(5, 5))] = NOW - 1;   // the 2nd step's tile, seen last round
    CHECK_EQ(steps(m, column(m, 9), {N, N, N}), (Ints{N}));
    m = open_board();
    m.last_seen[static_cast<std::size_t>(m.idx(5, 4))] = NOW - 1;   // the 3rd step's tile
    CHECK_EQ(steps(m, column(m, 9), {N, N, N}), (Ints{N, N}));
}

PT_TEST(movement__test_sprint_stops_before_an_unseen_edge_after_the_first_step)
{
    auto m = open_board();
    m.edge[static_cast<std::size_t>(m.idx(5, 6) * 4 + N)] = 0;   // the 2nd step's edge, unseen
    CHECK_EQ(steps(m, column(m, 9), {N, N, N}), (Ints{N}));
    m = open_board();
    m.edge[static_cast<std::size_t>(m.idx(5, 7) * 4 + N)] = 0;   // the 1st step's edge: one-step rules
    CHECK_EQ(steps(m, column(m, 9), {N, N, N}), (Ints{N, N, N}));
}

PT_TEST(movement__test_sprint_unlinked_portal_first_step_only)
{
    auto m = open_board();
    m.set_edge(m.idx(5, 7), N, 3, 4);   // first step: exit unknown
    CHECK_EQ(steps(m, column(m, 9), {N, N, N}), (Ints{N}));
    m = open_board();
    m.set_edge(m.idx(5, 6), N, 3, 4);   // second step: stop before it
    CHECK_EQ(steps(m, column(m, 9), {N, N, N}), (Ints{N}));
}

PT_TEST(movement__test_sprint_paces_onto_a_target_that_has_not_spawned)
{
    auto m = open_board();
    const int target = m.idx(5, 5);   // 2 steps ahead, no pearl yet
    CHECK_EQ(steps(m, column(m, 9), {N, N}, {target}), (Ints{N}));
    put_pearl(m, 5, 5);
    CHECK_EQ(steps(m, column(m, 9), {N, N}, {target}), (Ints{N, N}));
}

PT_TEST(movement__test_sprint_shortened_by_an_enemy_head_in_reach_of_the_end)
{
    // #26: our turn-start length 5 > enemy 2
    auto m = open_board();
    m.my_length = 5;             // column(m, 5)
    const int h = m.idx(6, 5);   // enemy head next to (5, 5), length 2
    m.occ[static_cast<std::size_t>(h)] = static_cast<int>(mapping::pack_occ(1, 1, 0, 9));
    m.last_seen[static_cast<std::size_t>(h)] = NOW;
    m.enemy_view.push_back(h);
    enemy_length::enemies.table.set(9, {NOW, true, 2});
    // 2 steps would end on (5, 5), next to its head; 1 step ends on (5, 6), out of its reach
    CHECK_EQ(steps(m, column(m, 5), {N, N}), (Ints{N}));
}

// Python stubs safe_check (DEAD_END when the end is (5, 5), else ROOM). Here (5, 5) is a real dead end
// (kelp on its N, E, W edges), so the real safe_check gives DEAD_END for the 2-step end only.
PT_TEST(movement__test_sprint_room_check_shortens)
{
    auto m = open_board();
    const int bad = m.idx(5, 5);
    for (int d : {N, E, W}) m.set_edge(bad, d, 2, -1);
    CHECK_EQ(steps(m, column(m, 9), {N, N}, {}, true), (Ints{N}));
    CHECK_EQ(steps(m, column(m, 9), {N, N}), (Ints{N, N}));   // no room check asked for
}

// Python records the enemy_check calls with a stub. Here real enemy heads (length 2) threaten the
// ends of k = 5, 4, 3 but not k = 2: with SPRINT_MAX_CHECKS = 3 the ends tried are 5, 4, 3 and then 1, which passes,
// so k = 2 (which would pass) was not tried; with 5 checks k = 2 passes and the answer is two steps.
PT_TEST(movement__test_sprint_checks_at_most_sprint_max_checks_then_one)
{
    auto build = [] {
        auto m = open_board(30, 30);
        for (int k = 0; k < 3; ++k) {   // heads at (6, 5), (6, 6), (6, 7), each length 2: reach (5, 5), (5, 6), (5, 7)
            const int h = m.idx(6, 5 + k);
            m.occ[static_cast<std::size_t>(h)] = static_cast<int>(mapping::pack_occ(1, 1, 0, 9 + k));
            m.last_seen[static_cast<std::size_t>(h)] = NOW;
            m.enemy_view.push_back(h);
            enemy_length::enemies.table.set(9 + k, {NOW, true, 2});
        }
        return m;
    };
    const checks::Spec spec = checks::no_room(NORMAL);   // E1 F1, no room check
    hp::SPRINT_MAX_CHECKS = 3;
    auto m = build();
    Ints body = column(m, 17, {5, 10});   // 5 free steps
    m.my_length = 17;                     // #26: our turn-start length 17 > the heads' 2
    CHECK_EQ(movement::plan_turn(m, body, body.back(), {N, N, N, N, N}, NOW, {}, spec, NORMAL).steps, (Ints{N}));
    hp::SPRINT_MAX_CHECKS = 5;
    safety::clear_cache();
    CHECK_EQ(movement::plan_turn(m, body, body.back(), {N, N, N, N, N}, NOW, {}, spec, NORMAL).steps, (Ints{N, N}));
}

PT_TEST(movement__test_sprint_sends_a_sprint_or_one_step)
{
    auto m = open_board();
    FakeCt ct(20, 20, {5, 7});
    actions::take();
    Ints body = column(m, 9);
    auto turn = [&](const Ints& dirs) {
        return movement::plan_turn(m, body, body.back(), dirs, NOW, {}, checks::no_room(NORMAL), NORMAL);
    };
    CHECK_EQ(movement::sprint(ct, turn({N, N, N}), NOW), (Ints{N, N, N}));
    auto a = actions::take();
    CHECK(a && a->kind == "move" && a->dirs.size() == 3u);
    body = column(m, 4);
    CHECK_EQ(movement::sprint(ct, turn({N, N, N}), NOW), (Ints{N}));
    a = actions::take();
    CHECK(a && a->kind == "move");
}

// v22's test_sprint_with_no_passing_prefix_falls_back_to_step: with no prefix to send, sprint called step(dirs[0]),
// which picked a safe replacement. #41 removes that override (spec 2026-10-06-sprint-checks-41 §5): a plan with no
// passing end is empty, and sprint sends nothing.
PT_TEST(movement__41_no_passing_end_sends_nothing)
{
    {   // stage A walks nothing: the first step is kelp (the v22 board). The step N was refused, so no other is tried.
        auto m = open_board();
        FakeCt ct(20, 20, {5, 7});
        actions::take();
        Ints body = column(m, 9);
        m.set_edge(m.idx(5, 7), N, 2, -1);
        const auto p = movement::plan_turn(m, body, body.back(), {N, N}, NOW, {}, checks::no_room(NORMAL), NORMAL);
        CHECK(p.steps.empty());
        CHECK_EQ(p.failed, checks::FAIL_NO_STEP);
        CHECK(movement::sprint(ct, p, NOW).empty());
        CHECK(!actions::take().has_value());
        CHECK_EQ(ct.sent, Strs{});
        CHECK_EQ(portalprobe::probe.next_dir, -1);   // untouched
    }
    {   // stage A walks, no end passes: an enemy head (length 1, ours 4) next to (5, 6), the one end of a 1-step sprint
        auto m = open_board();
        FakeCt ct(20, 20, {5, 7});
        actions::take();
        Ints body = column(m, 4);   // 1 free step
        m.occ[static_cast<std::size_t>(m.idx(4, 6))] = static_cast<int>(mapping::pack_occ(1, 1, 0, 9));
        m.enemy_view.push_back(m.idx(4, 6));
        enemy_length::enemies.table.set(9, {NOW, true, 1});
        m.my_length = 4;
        const auto p = movement::plan_turn(m, body, body.back(), {N, N}, NOW, {}, checks::no_room(NORMAL), NORMAL);
        CHECK(p.steps.empty());
        CHECK_EQ(p.failed, checks::FAIL_ENEMY);
        CHECK(movement::sprint(ct, p, NOW).empty());   // v22: step(dirs[0]) moved N anyway, onto the flagged tile
        CHECK(!actions::take().has_value());
        CHECK_EQ(ct.sent, Strs{});
        CHECK_EQ(portalprobe::probe.next_dir, -1);
    }
}

// --- #34: certain death, the queen's max tail split (spec docs/specs/2026-10-04-queen-death-34.md §3) ---

namespace {
// A 20x20 board: the queen (we are team 0), head (5, 5) facing N, n long straight south (neck S), kelp on N, E and W.
mapping::Map queen_box(int n)
{
    mapping::Map m = make(20, 20);
    m.my_team = 0;
    std::vector<XY> body;
    for (int i = 0; i < n; ++i) body.push_back({5, 5 + i});
    set_body(m, body);
    for (int d : {N, E, W}) m.set_edge(m.idx(5, 5), d, 2, -1);
    return m;
}
}  // namespace

PT_TEST(movement__test_certain_death_kelp_and_self_box)
{
    mapping::Map m = queen_box(6);
    CHECK(movement::certain_death(m, m.idx(5, 5), 1, QUEEN));
    CHECK(!movement::certain_death(m, -1, 1, QUEEN));   // head unknown: not sure
}

PT_TEST(movement__test_certain_death_a_side_she_will_not_cross_is_a_wall)
{
    mapping::Map m = queen_box(6);
    m.set_edge(m.idx(5, 5), N, 3, 4);   // a portal north instead of kelp: the queen never crosses it
    CHECK_EQ(movement::why_not(m, m.idx(5, 5), N, 1, QUEEN), std::string("portal"));
    CHECK(movement::certain_death(m, m.idx(5, 5), 1, QUEEN));
}

PT_TEST(movement__test_certain_death_false_with_a_dragon_on_one_side)
{
    for (int team : {0, 1}) {   // ally or enemy: it may move away
        auto [m, h] = boxed_with_head(team);
        set_body(m, {{5, 5}, {5, 6}});
        CHECK(!movement::certain_death(m, h, 1, QUEEN));
        m.last_seen[static_cast<std::size_t>(m.idx(5, 4))] = 0;   // seen last round: not a "dragon" side, open
        CHECK(!movement::certain_death(m, h, 1, QUEEN));
    }
    mapping::Map m = queen_box(6);
    m.set_edge(m.idx(5, 5), N, 1, -1);   // one open side
    CHECK(!movement::certain_death(m, m.idx(5, 5), 1, QUEEN));
}

PT_TEST(movement__test_queen_in_certain_death_splits_all_but_2)
{
    mapping::Map m = queen_box(6);
    FakeCt ct(20, 20, {5, 5}, 6, 0);
    CHECK_EQ(movement::trapped_split(ct, m, m.idx(5, 5), 1, QUEEN), 4);
    CHECK_EQ(movement::trapped(ct, m, m.idx(5, 5), 1, QUEEN), std::string("split"));
    CHECK_EQ(ct.sent, (Strs{"SPLIT 4"}));   // L - 2: the child keeps the most length that survives her
}

PT_TEST(movement__test_queen_boxed_by_a_dragon_still_splits_2)
{
    auto [m, h] = boxed_with_head(0);   // an ally's head north
    FakeCt ct(10, 10, {5, 5}, 6, 0);
    CHECK_EQ(movement::trapped_split(ct, m, h, 1, QUEEN), hp::QUEEN_FALLBACK_SPLIT);
    CHECK_EQ(movement::trapped(ct, m, h, 1, QUEEN), std::string("split"));
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
}

PT_TEST(movement__test_queen_in_certain_death_length_4_splits_2_and_length_3_cannot)
{
    {
        mapping::Map m = queen_box(4);
        FakeCt ct(20, 20, {5, 5}, 4, 0);
        CHECK_EQ(movement::trapped(ct, m, m.idx(5, 5), 1, QUEEN), std::string("split"));
        CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));   // both rules give 2
    }
    safety::clear_cache();
    {
        mapping::Map m = queen_box(3);
        FakeCt ct(20, 20, {5, 5}, 3, 0);
        CHECK_EQ(movement::trapped(ct, m, m.idx(5, 5), 1, QUEEN), std::string("none"));   // child 1: no split
        CHECK_EQ(ct.sent, Strs{});
    }
}

PT_TEST(movement__test_normal_trapped_split_unchanged_by_certain_death)
{
    mapping::Map m = queen_box(6);
    FakeCt ct(20, 20, {5, 5}, 6, 5);
    CHECK_EQ(movement::trapped_split(ct, m, m.idx(5, 5), 1, NORMAL), 4);
    auto [m2, h] = boxed_with_head(1);
    CHECK_EQ(movement::trapped_split(ct, m2, h, 1, NORMAL), 4);   // a dragon side changes nothing: all but 2
}

// --- A: only the neck is a permanent "self" side (spec docs/specs/2026-10-05-queen-escape-split.md §A) ---

namespace {
// A 20x20 board, the queen L6 at head (5, 5): neck S (5, 6), then (4, 6), segment 3 on W (4, 5), (3, 5), tail
// (3, 6). Kelp N and E of her head; kelp W and S of the tail, so the child's head (old tail) has no free step.
mapping::Map queen_coil()
{
    mapping::Map m = make(20, 20);
    m.my_team = 0;
    set_body(m, {{5, 5}, {5, 6}, {4, 6}, {4, 5}, {3, 5}, {3, 6}});
    for (int d : {N, E}) m.set_edge(m.idx(5, 5), d, 2, -1);
    for (int d : {S, W}) m.set_edge(m.idx(3, 6), d, 2, -1);
    return m;
}
}  // namespace

PT_TEST(movement__test_certain_death_own_segment_3_is_not_a_wall)
{
    mapping::Map m = queen_coil();
    const int h = m.idx(5, 5);
    CHECK_EQ(movement::why_not(m, h, W, 1, QUEEN), std::string("self"));
    CHECK_EQ(m.self_index(m.idx(4, 5)), 3);
    CHECK(!movement::certain_death(m, h, 1, QUEEN));   // segment 3 frees as she splits
    FakeCt ct(20, 20, {5, 5}, 6, 0);
    CHECK_EQ(movement::trapped_split(ct, m, h, 1, QUEEN), hp::QUEEN_FALLBACK_SPLIT);
    CHECK_EQ(movement::trapped(ct, m, h, 1, QUEEN), std::string("split"));
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));   // v24's 2-split, not L - 2
}

PT_TEST(movement__test_certain_death_her_tail_on_a_side_is_not_a_wall)
{
    // L4 coiled: head (5, 5), neck S (5, 6), (4, 6), tail W (4, 5); kelp N and E
    mapping::Map m = make(20, 20);
    m.my_team = 0;
    set_body(m, {{5, 5}, {5, 6}, {4, 6}, {4, 5}});
    for (int d : {N, E}) m.set_edge(m.idx(5, 5), d, 2, -1);
    CHECK(!movement::certain_death(m, m.idx(5, 5), 1, QUEEN));
}

PT_TEST(movement__test_certain_death_portal_sides_and_neck)
{
    mapping::Map m = queen_box(6);
    const int h = m.idx(5, 5);
    m.set_edge(h, N, 3, 4);
    m.set_edge(h, E, 3, 5);   // two portals she won't cross, kelp W, neck S
    CHECK(movement::certain_death(m, h, 1, QUEEN));
    FakeCt ct(20, 20, {5, 5}, 6, 0);
    CHECK_EQ(movement::trapped_split(ct, m, h, 1, QUEEN), 4);   // L - 2, as in #34
}

PT_TEST(movement__test_certain_death_self_wall_slot_is_the_neck)
{
    mapping::Map m = queen_box(6);
    const int h = m.idx(5, 5);
    m.set_edge(h, W, 3, 4);   // an unlinked portal W with our unseen neck behind it (selfbody step 4b)
    m.self_wall = h * 4 + W;
    CHECK_EQ(movement::why_not(m, h, W, 1, QUEEN), std::string("self"));
    CHECK(movement::certain_death(m, h, 1, QUEEN));
}

// --- B: the escape split (spec docs/specs/2026-10-05-queen-escape-split.md §B) ---

namespace {
// queen_coil with the tail's kelp gone: the child's head (3, 6) has free steps W (2, 6) and S (3, 7).
mapping::Map queen_coil_open()
{
    mapping::Map m = queen_coil();
    for (int d : {S, W}) m.set_edge(m.idx(3, 6), d, 1, -1);
    return m;
}
}  // namespace

PT_TEST(movement__test_escape_split_own_segment_3_child_free)
{
    mapping::Map m = queen_coil_open();
    const int h = m.idx(5, 5);
    CHECK_EQ(movement::escape_split(m, h, 1, 6), 3);   // k = L - 3: she keeps 3, the child's tail is segment 3
    FakeCt ct(20, 20, {5, 5}, 6, 0);
    CHECK_EQ(movement::trapped_split(ct, m, h, 1, QUEEN), 3);
    CHECK_EQ(movement::trapped(ct, m, h, 1, QUEEN), std::string("split"));
    CHECK_EQ(ct.sent, (Strs{"SPLIT 3"}));
}

PT_TEST(movement__test_escape_split_two_own_segment_sides_keeps_the_largest)
{
    // L8: head (5, 5), neck S (5, 6), (4, 6), segment 3 W (4, 5), (4, 4), segment 5 N (5, 4), (6, 4), tail (6, 3);
    // kelp E. Both 3 and 5 are candidates; 5 wins: k = L - 5.
    mapping::Map m = make(20, 20);
    m.my_team = 0;
    set_body(m, {{5, 5}, {5, 6}, {4, 6}, {4, 5}, {4, 4}, {5, 4}, {6, 4}, {6, 3}});
    const int h = m.idx(5, 5);
    m.set_edge(h, E, 2, -1);
    CHECK_EQ(movement::escape_split(m, h, 1, 8), 3);
    FakeCt ct(20, 20, {5, 5}, 8, 0);
    CHECK_EQ(movement::trapped_split(ct, m, h, 1, QUEEN), 3);
}

PT_TEST(movement__test_escape_split_child_pearl_step_is_no_escape)
{
    {
        mapping::Map m = queen_coil();
        m.set_edge(m.idx(3, 6), S, 1, -1);   // the child's only free step S (3, 7) holds a pearl
        m.pearl[static_cast<std::size_t>(m.idx(3, 7))] = 1;
        const int h = m.idx(5, 5);
        CHECK_EQ(movement::escape_split(m, h, 1, 6), 0);
        FakeCt ct(20, 20, {5, 5}, 6, 0);
        CHECK_EQ(movement::trapped_split(ct, m, h, 1, QUEEN), hp::QUEEN_FALLBACK_SPLIT);   // falls to A: not certain
    }
    mapping::Map m = queen_coil_open();
    m.pearl[static_cast<std::size_t>(m.idx(2, 6))] = 1;   // one of two free steps has a pearl: strict says no
    CHECK_EQ(movement::escape_split(m, m.idx(5, 5), 1, 6), 0);
}

PT_TEST(movement__test_escape_split_child_boxed_is_no_escape)
{
    mapping::Map m = queen_coil();   // kelp W and S of the tail, her body N and E of it
    CHECK_EQ(movement::escape_split(m, m.idx(5, 5), 1, 6), 0);
    m = queen_coil();
    m.set_edge(m.idx(3, 6), S, 1, -1);   // S (3, 7) open but an enemy body seen this round is on it
    m.occ[static_cast<std::size_t>(m.idx(3, 7))] = static_cast<int>(mapping::pack_occ(1, 0, 0, 9));
    CHECK_EQ(movement::escape_split(m, m.idx(5, 5), 1, 6), 0);
    m.last_seen[static_cast<std::size_t>(m.idx(3, 7))] = 0;   // seen last round: a free step
    CHECK_EQ(movement::escape_split(m, m.idx(5, 5), 1, 6), 3);
}

PT_TEST(movement__test_escape_split_her_tail_on_a_side_is_not_a_candidate)
{
    // L6: head (5, 5), neck S (5, 6), (4, 6), (3, 6), (3, 5), tail W (4, 5); kelp N and E. k would be 1 < 2.
    mapping::Map m = make(20, 20);
    m.my_team = 0;
    set_body(m, {{5, 5}, {5, 6}, {4, 6}, {3, 6}, {3, 5}, {4, 5}});
    const int h = m.idx(5, 5);
    for (int d : {N, E}) m.set_edge(h, d, 2, -1);
    CHECK_EQ(m.self_index(m.idx(4, 5)), 5);
    CHECK_EQ(movement::escape_split(m, h, 1, 6), 0);
    FakeCt ct(20, 20, {5, 5}, 6, 0);
    CHECK_EQ(movement::trapped_split(ct, m, h, 1, QUEEN), hp::QUEEN_FALLBACK_SPLIT);   // the 2-split frees the tail
}

PT_TEST(movement__test_escape_split_none_for_length_3_or_head_unknown)
{
    mapping::Map m = queen_box(3);
    CHECK_EQ(movement::escape_split(m, m.idx(5, 5), 1, 3), 0);
    mapping::Map c = queen_coil_open();
    CHECK_EQ(movement::escape_split(c, -1, 1, 6), 0);
    CHECK_EQ(movement::escape_split(queen_box(6), queen_box(6).idx(5, 5), 1, 6), 0);   // neck only: no candidate
}

PT_TEST(movement__test_escape_split_applies_with_another_dragon_on_a_side)
{
    for (int team : {0, 1}) {   // ally or enemy north instead of kelp: waiting for it is not sure
        mapping::Map m = queen_coil_open();
        const int h = m.idx(5, 5);
        m.set_edge(h, N, 1, -1);
        m.occ[static_cast<std::size_t>(m.idx(5, 4))] = static_cast<int>(mapping::pack_occ(team, 1, 2, 9));
        CHECK_EQ(movement::why_not(m, h, N, 1, QUEEN), std::string("dragon"));
        CHECK_EQ(movement::escape_split(m, h, 1, 6), 3);
        FakeCt ct(20, 20, {5, 5}, 6, 0);
        CHECK_EQ(movement::trapped_split(ct, m, h, 1, QUEEN), 3);
    }
}

PT_TEST(movement__test_escape_split_968480_round_380)
{
    // 968480 round 380 shape: the queen L10 in a kelp corner (N and E kelp), neck S, own segment 3 W.
    // Body: head (10, 5), (10, 6), (9, 6), (9, 5), (9, 4), (8, 4), (7, 4), (7, 5), (7, 6), tail (7, 7).
    // The child's head (7, 7) has free steps E, S and W, no pearl. v25 split 8 (certain death); now 7, she keeps 3.
    mapping::Map m = make(20, 20);
    m.my_team = 0;
    set_body(m, {{10, 5}, {10, 6}, {9, 6}, {9, 5}, {9, 4}, {8, 4}, {7, 4}, {7, 5}, {7, 6}, {7, 7}});
    const int h = m.idx(10, 5);
    for (int d : {N, E}) m.set_edge(h, d, 2, -1);
    CHECK(!movement::certain_death(m, h, 1, QUEEN));
    FakeCt ct(20, 20, {10, 5}, 10, 0);
    CHECK_EQ(movement::trapped(ct, m, h, 1, QUEEN), std::string("split"));
    CHECK_EQ(ct.sent, (Strs{"SPLIT 7"}));
}

// --- boxed_after: her body after this turn's move (spec docs/specs/2026-10-05-queen-early-distress.md) ---

namespace {
// A 20x20 board in round 1 (make: every tile seen in round 1): post body (5, 7), (5, 6), head (5, 5), tail first,
// kelp on the given sides of the head.
std::pair<mapping::Map, Ints> after_move(std::initializer_list<int> kelp_dirs)
{
    mapping::Map m = make(20, 20);
    m.my_team = 0;
    const int h = m.idx(5, 5);
    for (int d : kelp_dirs) m.set_edge(h, d, 2, -1);
    Ints post = {m.idx(5, 7), m.idx(5, 6), h};
    return {std::move(m), post};
}
}  // namespace

PT_TEST(movement__test_boxed_after_kelp_and_body_box_and_open_side)
{
    {
        auto [m, post] = after_move({N, E, W});
        CHECK(movement::boxed_after(m, post, 1));    // kelp N, E, W; her neck S
    }
    {
        auto [m, post] = after_move({N, E});
        CHECK(!movement::boxed_after(m, post, 1));   // W open
    }
    auto [m, post] = after_move({N, E, W});
    CHECK(!movement::boxed_after(m, {}, 1));         // no body tiles
    CHECK(!movement::boxed_after(m, {m.idx(5, 6), -1}, 1));   // head unknown
}

PT_TEST(movement__test_boxed_after_portal_edge_and_unknown_exit_block)
{
    auto [m, post] = after_move({E});
    const int h = m.idx(5, 5);
    m.set_edge(h, N, 3, 7);                          // one endpoint seen: an unknown exit
    CHECK_EQ(m.nbr[static_cast<std::size_t>(h * 4 + N)], -2);
    m.edge[static_cast<std::size_t>(h * 4 + W)] = 3;   // a portal edge with a known landing (nbr >= 0)
    CHECK(m.nbr[static_cast<std::size_t>(h * 4 + W)] >= 0);
    CHECK(movement::boxed_after(m, post, 1));        // she never crosses a portal
}

PT_TEST(movement__test_boxed_after_a_dragon_seen_this_round_blocks)
{
    for (int team : {0, 1}) {                        // ally or enemy, even one about to move
        auto [m, post] = after_move({N, E});
        const std::size_t w = static_cast<std::size_t>(m.idx(4, 5));
        m.occ[w] = static_cast<int>(mapping::pack_occ(team, 0, 1, 9));
        CHECK(movement::boxed_after(m, post, 1));
        m.last_seen[w] = 0;                          // seen last round: an open side
        CHECK(!movement::boxed_after(m, post, 1));
    }
}

PT_TEST(movement__test_boxed_after_her_tail_blocks)
{
    // L4 coiled: tail (4, 5) W of the head, then (4, 6), (5, 6) S, head (5, 5); kelp N and E
    auto [m, post] = after_move({N, E});
    const Ints coil = {m.idx(4, 5), m.idx(4, 6), m.idx(5, 6), m.idx(5, 5)};
    CHECK(movement::boxed_after(m, coil, 1));
    CHECK(!movement::boxed_after(m, Ints(coil.begin() + 1, coil.end()), 1));   // tail moved off: W open
}

// --- #41 plan_turn / sprint(plan) (spec 2026-10-06-sprint-checks-41 §5) ---
namespace {
movement::TurnPlan plan(const mapping::Map& m, const Ints& body, const Ints& dirs,
                        const checks::Spec& spec = checks::none(), const std::set<int>& targets = {})
{
    return movement::plan_turn(m, body, body.back(), dirs, NOW, targets, spec, NORMAL);
}
}  // namespace

PT_TEST(movement__plan_turn_takes_the_free_steps_with_no_checks)
{
    auto m = open_board();
    const auto p = plan(m, column(m, 9), {N, N, N, N, N});
    CHECK_EQ(p.steps, (Ints{N, N, N}));
    CHECK_EQ(p.next_dir, N);
    CHECK_EQ(p.failed, 0u);
}

PT_TEST(movement__plan_turn_degenerate_input_is_an_empty_plan)
{
    auto m = open_board();
    const Ints body = column(m, 9);
    CHECK(movement::plan_turn(m, body, -1, {N}, NOW, {}, checks::none(), NORMAL).steps.empty());
    CHECK_EQ(movement::plan_turn(m, body, -1, {N}, NOW, {}, checks::none(), NORMAL).failed, checks::FAIL_NO_STEP);
    CHECK_EQ(plan(m, body, {}).failed, checks::FAIL_NO_STEP);
    CHECK_EQ(movement::plan_turn(m, {}, body.back(), {N}, NOW, {}, checks::none(), NORMAL).failed,
             checks::FAIL_NO_STEP);
    m.set_edge(m.idx(5, 7), N, 2, -1);               // first step is kelp: stage A walks nothing
    CHECK_EQ(plan(m, body, {N, N}).failed, checks::FAIL_NO_STEP);
}

PT_TEST(movement__plan_turn_shortens_to_an_end_that_passes)
{
    auto m = open_board();
    const Ints body = column(m, 9);                  // head (5, 7), 3 free steps
    // an enemy head (length 1) at (4, 4), next to (5, 4), the 3-step end: E1 flags it; (5, 5), the 2-step end,
    // is diagonal to it and clear (a length-1 head reaches one tile)
    m.occ[static_cast<std::size_t>(m.idx(4, 4))] = static_cast<int>(mapping::pack_occ(1, 1, 0, 9));
    m.enemy_view.push_back(m.idx(4, 4));
    enemy_length::enemies.table.set(9, {NOW, true, 1});
    m.my_length = 9;
    const auto p = plan(m, body, {N, N, N}, checks::no_room(NORMAL));
    CHECK_EQ(p.steps, (Ints{N, N}));
    CHECK_EQ(p.next_dir, N);
}

PT_TEST(movement__plan_turn_no_end_passes_reports_every_reason)
{
    auto m = open_board();
    const Ints body = column(m, 4);                  // 1 free step
    hp::ROOM_TILES = 100000;                         // R1 fails everywhere on a fully seen board
    hp::TRAIL_GAP = 100000;
    const auto p = plan(m, body, {N}, checks::full(NORMAL));
    CHECK(p.steps.empty());
    CHECK_EQ(p.failed, checks::FAIL_ROOM);
    // two free steps, two ends ((5, 5), then (5, 6)): the mask is the OR of what each end failed. The enemy head
    // (length 1, ours 5) is next to (5, 5) only; the room fails at both; the probe avoids N; (5, 6) is a target
    // whose pearl has not spawned
    const Ints body5 = column(m, 5);
    m.occ[static_cast<std::size_t>(m.idx(4, 5))] = static_cast<int>(mapping::pack_occ(1, 1, 0, 9));
    m.enemy_view.push_back(m.idx(4, 5));
    enemy_length::enemies.table.set(9, {NOW, true, 1});
    m.my_length = 5;
    portalprobe::probe.avoid_dirs = {N};
    safety::clear_cache();                           // the board changed since the first plan
    const auto q = plan(m, body5, {N, N}, checks::with_portal(checks::full(NORMAL)), {m.idx(5, 6)});
    CHECK(q.steps.empty());
    CHECK_EQ(q.failed, checks::FAIL_ENEMY | checks::FAIL_PORTAL | checks::FAIL_ROOM | checks::FAIL_PACING);
}

namespace {
// An enemy head of the given length (id `id`) on (x, y), seen this round.
void enemy_head(mapping::Map& m, int x, int y, int id, int length)
{
    const int h = m.idx(x, y);
    m.occ[static_cast<std::size_t>(h)] = static_cast<int>(mapping::pack_occ(1, 1, 0, id));
    m.last_seen[static_cast<std::size_t>(h)] = NOW;
    m.enemy_view.push_back(h);
    enemy_length::enemies.table.set(id, {NOW, true, length});
}
}  // namespace

// Stage B tries the ends top .. max(top - SPRINT_MAX_CHECKS, 0) + 1, then 1 (spec §5): with SPRINT_MAX_CHECKS = 1 and
// three free steps the ends are 3 and 1, never 2.
PT_TEST(movement__41_plan_turn_ends_are_top_down_then_one)
{
    auto m = open_board();
    const Ints body = column(m, 9);                  // head (5, 7): ends (5, 6) k = 1, (5, 5) k = 2, (5, 4) k = 3
    m.my_length = 9;
    enemy_head(m, 4, 4, 9, 1);                       // length 1 reaches the tiles next to it: the k = 3 end only
    const checks::Spec spec = checks::no_room(NORMAL);
    hp::SPRINT_MAX_CHECKS = 1;                       // ends 3, 1
    CHECK_EQ(plan(m, body, {N, N, N}, spec).steps, (Ints{N}));        // end 2 would pass but is never tried
    hp::SPRINT_MAX_CHECKS = 2;                       // ends 3, 2, 1
    CHECK_EQ(plan(m, body, {N, N, N}, spec).steps, (Ints{N, N}));
    hp::SPRINT_MAX_CHECKS = 3;                       // top <= SPRINT_MAX_CHECKS: ends 3, 2, 1 (1 once)
    CHECK_EQ(plan(m, body, {N, N, N}, spec).steps, (Ints{N, N}));
    // no end passes: failed holds the bits of the ends tried and only those. A second head beside the k = 1 end, and a
    // target with no pearl on the k = 2 end (pacing)
    enemy_head(m, 4, 6, 10, 1);
    safety::clear_cache();                           // the board changed since the first plans
    const std::set<int> pace = {m.idx(5, 5)};
    hp::SPRINT_MAX_CHECKS = 1;                       // ends 3, 1: both enemy
    auto p = plan(m, body, {N, N, N}, spec, pace);
    CHECK(p.steps.empty());
    CHECK_EQ(p.failed, checks::FAIL_ENEMY);          // no FAIL_PACING: end 2 was not tried
    hp::SPRINT_MAX_CHECKS = 2;                       // ends 3, 2, 1
    p = plan(m, body, {N, N, N}, spec, pace);
    CHECK(p.steps.empty());
    CHECK_EQ(p.failed, checks::FAIL_ENEMY | checks::FAIL_PACING);
}

// An end's enemy check blocks the enemy with our body after the move, built on the body BEFORE the last step (spec
// §5): the body after step k - 1 for k >= 2, the start body for k = 1; not the start body for every k, nor the body
// after step k.
PT_TEST(movement__41_end_enemy_check_uses_the_body_before_the_last_step)
{
    {   // k = 2. A length-3 head (two steps) on (4, 6), beside the 1st step's tile (5, 6) and diagonal to the 2nd end
        // (5, 5); kelp on its north side shuts its way round by (4, 5). It reaches (5, 5) only through (5, 6), a tile
        // our body holds after step 1 but not at the turn start: a check on the start body flags (5, 5), then (5, 6).
        auto m = open_board();
        const Ints body = column(m, 9);              // head (5, 7)
        m.set_edge(m.idx(4, 6), N, 2, -1);
        enemy_head(m, 4, 6, 9, 3);
        m.my_length = 9;
        const auto p = plan(m, body, {N, N}, checks::no_room(NORMAL));
        CHECK_EQ(p.steps, (Ints{N, N}));
        CHECK_EQ(p.failed, 0u);
    }
    {   // k = 1. Body tail first (3, 5), (4, 5), (4, 6), head (5, 6): one free step, N onto (5, 5). A length-3 head on
        // (4, 4), kelp on its east side: its only way to (5, 5) is through (4, 5), our second segment, which stays
        // after the move. Built on the start body the check blocks (4, 5); built on the body after the step it would
        // drop that tail again and open the way.
        auto m = open_board();
        const Ints body = tiles(m, {{3, 5}, {4, 5}, {4, 6}, {5, 6}});
        m.set_edge(m.idx(4, 4), E, 2, -1);
        enemy_head(m, 4, 4, 9, 3);
        m.my_length = 4;
        const auto p = plan(m, body, {N}, checks::no_room(NORMAL));
        CHECK_EQ(p.steps, (Ints{N}));
        CHECK_EQ(p.failed, 0u);
        // the head is real: with our second segment gone from the board, (5, 5) is flagged (control)
        const Ints shorter = tiles(m, {{4, 6}, {5, 6}});
        safety::clear_cache();
        const auto q = plan(m, shorter, {N}, checks::no_room(NORMAL));
        CHECK(q.steps.empty());
        CHECK_EQ(q.failed, checks::FAIL_ENEMY);
    }
}

PT_TEST(movement__plan_turn_known_portal_onto_an_unseen_exit_is_a_checked_one_step_end)
{
    auto m = open_board();
    const Ints body = column(m, 9);                  // head (5, 7)
    const int exit = m.idx(15, 15);
    m.set_edge(m.idx(5, 7), N, 3, 4);                // a known portal north of the head ...
    m.nbr[static_cast<std::size_t>(m.idx(5, 7) * 4 + N)] = exit;
    m.last_seen[static_cast<std::size_t>(exit)] = NOW - 3;   // ... onto an exit not seen this round
    CHECK_EQ(plan(m, body, {N, N, N}).steps, (Ints{N}));
    // the probe walls it: not taken
    portalprobe::probe.wall_dirs = {N};
    CHECK_EQ(plan(m, body, {N, N, N}).failed, checks::FAIL_NO_STEP);
    portalprobe::probe.wall_dirs.clear();
    // reserved exit: not taken
    m.reserved = {exit};
    CHECK_EQ(plan(m, body, {N, N, N}).failed, checks::FAIL_NO_STEP);
    m.reserved.clear();
    // a dragon remembered on the exit does not block it (only one seen this round does, as in why_not)
    m.occ[static_cast<std::size_t>(exit)] = static_cast<int>(mapping::pack_occ(1, 0, 0, 9));
    CHECK_EQ(plan(m, body, {N, N, N}).steps, (Ints{N}));
    m.occ[static_cast<std::size_t>(exit)] = 0;
    // the exit is an end like any other: an enemy head (length 1, ours 9) seen next to it flags it
    m.occ[static_cast<std::size_t>(m.idx(16, 15))] = static_cast<int>(mapping::pack_occ(1, 1, 0, 9));
    m.enemy_view.push_back(m.idx(16, 15));
    enemy_length::enemies.table.set(9, {NOW, true, 1});
    m.my_length = 9;
    safety::clear_cache();                           // the board changed since the first plans
    const auto flagged = plan(m, body, {N, N, N}, checks::no_room(NORMAL));
    CHECK(flagged.steps.empty());
    CHECK_EQ(flagged.failed, checks::FAIL_ENEMY);
    CHECK_EQ(plan(m, body, {N, N, N}, checks::none()).steps, (Ints{N}));   // E0: the same step passes
    // our own body on the exit (the tail, out of view this round): not taken
    m.nbr[static_cast<std::size_t>(m.idx(5, 7) * 4 + N)] = body.front();
    m.last_seen[static_cast<std::size_t>(body.front())] = NOW - 3;
    CHECK_EQ(plan(m, body, {N, N, N}).failed, checks::FAIL_NO_STEP);
    m.nbr[static_cast<std::size_t>(m.idx(5, 7) * 4 + N)] = exit;
    // the queen never crosses a portal whose exit is not seen this round
    CHECK(movement::plan_turn(m, body, body.back(), {N}, NOW, {}, checks::none(), QUEEN).steps.empty());
    // ... not even one that exits inside her bubble (the far exit above is also out of the bubble)
    m.nbr[static_cast<std::size_t>(m.idx(5, 7) * 4 + N)] = m.idx(6, 6);
    m.last_seen[static_cast<std::size_t>(m.idx(6, 6))] = NOW - 1;
    CHECK(movement::plan_turn(m, body, body.back(), {N}, NOW, {}, checks::none(), QUEEN).steps.empty());
    CHECK_EQ(plan(m, body, {N}).steps, (Ints{N}));   // a normal dragon takes it (a one-step blind end)
    // spec 2026-10-09-queen-seen-portals (was: not even an exit in view): with the exit seen this round she takes it
    m.last_seen[static_cast<std::size_t>(m.idx(6, 6))] = NOW;
    CHECK_EQ(movement::plan_turn(m, body, body.back(), {N}, NOW, {}, checks::none(), QUEEN).steps, (Ints{N}));
}

PT_TEST(movement__plan_turn_unlinked_portal_first_step_is_unchecked)
{
    auto m = open_board();
    const Ints body = column(m, 9);
    m.set_edge(m.idx(5, 7), N, 3, 4);
    m.nbr[static_cast<std::size_t>(m.idx(5, 7) * 4 + N)] = -2;
    hp::ROOM_TILES = 100000;                         // a room check would fail; the blind step has none
    const auto p = plan(m, body, {N, E}, checks::full(NORMAL));
    CHECK_EQ(p.steps, (Ints{N}));
    CHECK_EQ(p.next_dir, E);
    // refused (FAIL_NO_STEP) when the probe walls that side, when our unseen neck lies behind it, and for the queen
    portalprobe::probe.wall_dirs = {N};
    CHECK_EQ(plan(m, body, {N, E}, checks::full(NORMAL)).failed, checks::FAIL_NO_STEP);
    portalprobe::probe.wall_dirs.clear();
    m.self_wall = m.idx(5, 7) * 4 + N;
    CHECK_EQ(plan(m, body, {N, E}, checks::full(NORMAL)).failed, checks::FAIL_NO_STEP);
    m.self_wall = -1;
    const auto qp = movement::plan_turn(m, body, body.back(), {N, E}, NOW, {}, checks::none(), QUEEN);
    CHECK(qp.steps.empty());
    CHECK_EQ(qp.failed, checks::FAIL_NO_STEP);
}

PT_TEST(movement__sprint_plan_sends_the_steps_or_nothing)
{
    config::DEBUG = true;
    FakeCt ct(20, 20, {5, 7});
    actions::take();
    movement::TurnPlan p;
    p.steps = {N, N};
    p.next_dir = E;
    CHECK_EQ(movement::sprint(ct, p, NOW), (Ints{N, N}));
    auto a = actions::take();
    CHECK(a && a->kind == "move" && a->dirs.size() == 2u);
    CHECK_EQ(portalprobe::probe.next_dir, E);
    p.steps = {W};                                   // one step: sent as it is, never redirected
    p.next_dir = -1;
    CHECK_EQ(movement::sprint(ct, p, NOW), (Ints{W}));
    a = actions::take();
    CHECK(a && a->kind == "move" && a->dirs.size() == 1u);
    CHECK_EQ(portalprobe::probe.next_dir, -1);
    portalprobe::probe.next_dir = S;
    CHECK(movement::sprint(ct, movement::TurnPlan{}, NOW).empty());   // empty plan: nothing sent
    CHECK(!actions::take().has_value());
    CHECK_EQ(portalprobe::probe.next_dir, S);        // and next_dir is left as it was
    CHECK_EQ(ct.sent, (Strs{"MOVE NN", "MOVE W"}));
    CHECK_EQ(ct.logs, (Strs{"SPRINT 5 [0, 0]"}));    // the DEBUG line is for a 2+ step sprint only
}
