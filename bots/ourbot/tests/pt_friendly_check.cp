// Port of v22 tests/test_friendly_check.py (34 tests; 34 ported, 0 not ported: see NOT_PORTED).
// safety.friendly_check: don't take an ally head's last free neighbour (Level 1).
// The ally head H sits on (5, 5) unless a test says otherwise; we are team 0, the round is 5.
#include "check.hh"
#include "enemy_length.hpp"
#include "explorer.hpp"
#include "fallback.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include "pearls.hpp"
#include "policy.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "routes.hpp"
#include "safety.hpp"
#include <optional>
#include <string>
#include <utility>
#include <vector>

using namespace pt;
using Dirs = std::vector<int>;
using XYs = std::vector<std::pair<int, int>>;

namespace {

const int NOW = 5;
const policy::Policy& NORMAL = policy::NORMAL;
const policy::Policy& QUEEN = policy::QUEEN;

void fresh_caches()
{
    pathfinding::clear_cache();
    safety::clear_cache();
}

// Open w x h board, every edge seen and open, seen this round; we are team 0, id 7.
mapping::Map board(int w = 16, int h = 16, int now = NOW)
{
    mapping::Map m = blank(w, h, now);
    XYs all;
    for (int x = 0; x < w; ++x)
        for (int y = 0; y < h; ++y) all.push_back({x, y});
    carve(m, all);
    m.my_team = 0;
    m.my_id = 7;
    return m;
}

// Kelp on side d of (x, y).
void kelp(mapping::Map& m, int x, int y, int d) { m.set_edge(m.idx(x, y), d, 2, -1); }

// A dragon segment on (x, y) seen in round `seen`, as Map.update writes it: an enemy's is listed in
// m.enemy_view, an ally head in m.ally_heads.
int put(mapping::Map& m, int x, int y, int team = 0, int is_head = 1, int did = 4, int seen = NOW)
{
    const int i = m.idx(x, y);
    m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(team, is_head, 0, did));
    m.last_seen[static_cast<std::size_t>(i)] = seen;
    if (team != m.my_team)
        m.enemy_view.push_back(i);
    else if (is_head)
        m.ally_heads.push_back(i);
    return i;
}

// Our body at the start of the turn, tail first: written to the self layer, returned as tiles.
std::vector<int> ours(mapping::Map& m, const XYs& xys)
{
    auto body = tiles(m, xys);
    stamp_self(m, body);
    return body;
}

// friendly_check from a clean cache (tests edit the board between calls).
bool fcheck(const mapping::Map& m, std::pair<int, int> xy, const std::vector<int>& body, int now = NOW,
           checks::Friendly level = checks::Friendly::F1)
{
    safety::clear_cache();
    return safety::friendly_check(m, m.idx(xy.first, xy.second), now, body, level);
}

// Ally head on (5, 5), its body on (5, 4), kelp on its east and west: (5, 6) is its last way out.
void cornered(mapping::Map& m, int did = 4)
{
    put(m, 5, 5, 0, 1, did);
    put(m, 5, 4, 0, 0, did);
    kelp(m, 5, 5, E);
    kelp(m, 5, 5, W);
}

const XYs SOUTH = {{5, 10}, {5, 9}, {5, 8}, {5, 7}};   // our body straight south of (5, 6), head (5, 7)

int pearl(mapping::Map& m, int x, int y) { return put_pearl(m, x, y); }

// (idx, first direction) or nullopt.
std::optional<std::pair<int, int>> first_dir(const pearls::PearlResult& got)
{
    if (!got) return std::nullopt;
    return std::pair<int, int>{std::get<0>(*got), std::get<2>(*got).at(0)};
}
using PD = std::optional<std::pair<int, int>>;

const XYs SOUTH5 = {{5, 11}, {5, 10}, {5, 9}, {5, 8}, {5, 7}};   // length 5: 2 free steps, head (5, 7)

// Ally head on (6, 5), its body on (6, 4), kelp east and west: (6, 6) is its last way out.
void east_ally(mapping::Map& m)
{
    put(m, 6, 5);
    put(m, 6, 4, 0, 0);
    kelp(m, 6, 5, E);
    kelp(m, 6, 5, W);
}

int fb(const mapping::Map& m, const std::vector<int>& body, bool avoid_heads = true,
       const policy::Policy& pol = NORMAL)
{
    safety::clear_cache();
    return fallback::fallback_dir(m, body, m.idx(5, 7), NOW, N, avoid_heads, pol);
}

}  // namespace

// --- the rule ---

PT_TEST(friendly_check__test_taking_the_last_free_neighbour_boxes_the_ally_in)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    auto body = ours(m, SOUTH);
    CHECK(fcheck(m, {5, 6}, body));
}

PT_TEST(friendly_check__test_a_second_free_neighbour_is_no_box)
{
    fresh_caches();
    auto m = board();
    put(m, 5, 5);
    put(m, 5, 4, 0, 0);
    kelp(m, 5, 5, W);   // east (6, 5) stays free
    auto body = ours(m, SOUTH);
    CHECK(!fcheck(m, {5, 6}, body));
}

PT_TEST(friendly_check__test_ally_already_boxed_in_before_the_move_is_not_flagged)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    auto body = ours(m, {{5, 7}, {5, 6}, {6, 6}});   // (5, 6) is our body now: H has 0 free neighbours
    CHECK(!fcheck(m, {7, 6}, body));   // it stays ours after the move: not our doing
    CHECK(!fcheck(m, {6, 7}, body));
}

PT_TEST(friendly_check__test_our_tail_leaving_the_allys_other_neighbour_keeps_a_way_out)
{
    fresh_caches();
    auto m = board();
    put(m, 5, 5);
    put(m, 5, 4, 0, 0);
    kelp(m, 5, 5, W);
    auto body = ours(m, {{6, 5}, {6, 6}, {6, 7}, {5, 7}});   // tail on (6, 5), H's east
    CHECK(!fcheck(m, {5, 6}, body));   // the tail moves off (6, 5): it is free after
}

PT_TEST(friendly_check__test_eating_on_the_move_keeps_the_tail_and_closes_the_ally_in)
{
    fresh_caches();
    auto m = board();
    put(m, 5, 5);
    put(m, 5, 4, 0, 0);
    kelp(m, 5, 5, W);
    auto body = ours(m, {{6, 5}, {6, 6}, {6, 7}, {5, 7}});
    m.pearl[static_cast<std::size_t>(m.idx(5, 6))] = 1;   // we eat on (5, 6): the tail stays on (6, 5)
    CHECK(fcheck(m, {5, 6}, body));
}

PT_TEST(friendly_check__test_before_is_the_turn_start_not_the_body_passed_in)
{
    // a sprint's last step: body_tiles is the simulated body after earlier steps, which
    // already stand on H's last free neighbour; at the turn start that tile was free
    fresh_caches();
    auto m = board();
    cornered(m);
    ours(m, {{4, 8}, {4, 7}, {5, 7}});   // real body at the turn start, head (5, 7)
    auto sim = tiles(m, {{4, 7}, {5, 7}, {5, 6}});   // after step 1 (onto (5, 6)); step 2 goes east
    CHECK(fcheck(m, {6, 6}, sim));
}

PT_TEST(friendly_check__test_another_dragon_seen_this_round_blocks_one_seen_earlier_does_not)
{
    fresh_caches();
    auto m = board();
    put(m, 5, 5);
    put(m, 5, 4, 0, 0);
    kelp(m, 5, 5, W);
    put(m, 6, 5, 1, 0, 9);   // an enemy segment on H's east, seen now
    auto body = ours(m, SOUTH);
    CHECK(fcheck(m, {5, 6}, body));
    m.last_seen[static_cast<std::size_t>(m.idx(6, 5))] = NOW - 1;   // seen last round: may have moved
    CHECK(!fcheck(m, {5, 6}, body));
}

PT_TEST(friendly_check__test_ring_tile_blocks_a_normal_ally_but_not_our_queen)
{
    fresh_caches();
    auto m = board();
    put(m, 5, 5);
    put(m, 5, 4, 0, 0);
    kelp(m, 5, 5, W);
    m.reserved = {m.idx(6, 5)};   // H's east is on our queen's ring
    auto body = ours(m, SOUTH);
    CHECK(fcheck(m, {5, 6}, body));   // a normal ally refuses the ring
    m = board();
    put(m, 5, 5, 0, 1, 0);   // H is our queen (id 0, our team)
    put(m, 5, 4, 0, 0, 0);
    kelp(m, 5, 5, W);
    m.reserved = {m.idx(6, 5)};
    body = ours(m, SOUTH);
    CHECK(!fcheck(m, {5, 6}, body));   // she may use her own ring
}

PT_TEST(friendly_check__test_unseen_neighbour_counts_as_free)
{
    fresh_caches();
    auto m = board();
    put(m, 5, 5);
    put(m, 5, 4, 0, 0);
    kelp(m, 5, 5, W);
    m.last_seen[static_cast<std::size_t>(m.idx(6, 5))] = NOW - 3;   // H's east not seen this round
    auto body = ours(m, SOUTH);
    CHECK(!fcheck(m, {5, 6}, body));
}

PT_TEST(friendly_check__test_unlinked_portal_neighbour_counts_as_free)
{
    fresh_caches();
    auto m = board();
    put(m, 5, 5);
    put(m, 5, 4, 0, 0);
    kelp(m, 5, 5, W);
    m.set_edge(m.idx(5, 5), E, 3, 11);   // a portal whose exit we've never seen
    CHECK_EQ(m.nbr[static_cast<std::size_t>(m.idx(5, 5) * 4 + E)], -2);
    auto body = ours(m, SOUTH);
    CHECK(!fcheck(m, {5, 6}, body));
}

PT_TEST(friendly_check__test_unbuilt_lazy_row_counts_as_blocked)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    m.nbr[static_cast<std::size_t>(m.idx(5, 5) * 4 + E)] = -1;   // as an unbuilt row reads: blocked
    auto body = ours(m, SOUTH);
    CHECK(fcheck(m, {5, 6}, body));
}

PT_TEST(friendly_check__test_several_allies_flagged_if_any_one_is_boxed_in)
{
    fresh_caches();
    auto m = board();
    put(m, 9, 9, 0, 1, 5);   // a free ally far away
    cornered(m);
    auto body = ours(m, SOUTH);
    CHECK(fcheck(m, {5, 6}, body));
}

PT_TEST(friendly_check__test_queen_policy_and_switch_off_are_always_false)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    auto body = ours(m, SOUTH);
    CHECK(!fcheck(m, {5, 6}, body, NOW, checks::Friendly::F0));
    hp::FRIENDLY_CHECK = false;
    CHECK(!fcheck(m, {5, 6}, body));
}

PT_TEST(friendly_check__test_boxing_in_an_enemy_is_never_flagged)
{
    fresh_caches();
    auto m = board();
    put(m, 5, 5, 1, 1, 9);   // an enemy head where the ally was
    put(m, 5, 4, 1, 0, 9);
    kelp(m, 5, 5, E);
    kelp(m, 5, 5, W);
    auto body = ours(m, SOUTH);
    CHECK(m.ally_heads.empty());
    CHECK(!fcheck(m, {5, 6}, body));
    m.ally_heads.push_back(m.idx(5, 5));   // even listed by mistake: its team bit says enemy
    CHECK(!fcheck(m, {5, 6}, body));
}

PT_TEST(friendly_check__test_unknown_tile_and_empty_body)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    ours(m, SOUTH);
    safety::clear_cache();
    CHECK(!safety::friendly_check(m, -1, NOW, tiles(m, SOUTH), checks::Friendly::F1));
    CHECK(fcheck(m, {5, 6}, {}));   // our body after the move is just (5, 6)
}

PT_TEST(friendly_check__test_unknown_body_tiles_are_ignored)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    ours(m, SOUTH);
    auto body = tiles(m, XYs(SOUTH.begin() + 1, SOUTH.end()));
    body.insert(body.begin(), -1);
    CHECK(fcheck(m, {5, 6}, body));
}

PT_TEST(friendly_check__test_cache_holds_for_the_turn_and_resets_on_a_new_round)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    auto body = ours(m, SOUTH);
    safety::clear_cache();
    CHECK(safety::friendly_check(m, m.idx(5, 6), NOW, body, checks::Friendly::F1));
    m.set_edge(m.idx(5, 5), E, 1, -1);   // H's east opens up mid-turn
    CHECK(safety::friendly_check(m, m.idx(5, 6), NOW, body, checks::Friendly::F1));   // same turn: cached
    m.last_seen.assign(static_cast<std::size_t>(m.n), NOW + 1);   // next round, everything seen again
    CHECK(!safety::friendly_check(m, m.idx(5, 6), NOW + 1, body, checks::Friendly::F1));
    safety::clear_cache();
    CHECK(safety::_friendly_cache.size() == 0u && safety::_friendly_heads.empty());
}

PT_TEST(friendly_check__test_no_ally_in_view_never_touches_the_cache)
{
    fresh_caches();
    auto m = board();
    auto body = ours(m, SOUTH);
    safety::clear_cache();
    CHECK(!safety::friendly_check(m, m.idx(5, 6), NOW, body, checks::Friendly::F1));
    CHECK(safety::_friendly_m == nullptr && safety::_friendly_cache.size() == 0u);
}

PT_TEST(friendly_check__test_debug_log_only_under_debug)
{
    for (bool debug : {false, true}) {
        pt::reset();
        fresh_caches();
        config::DEBUG = debug;
        safety::friendly_log.clear();
        auto m = board();
        cornered(m);
        auto body = ours(m, SOUTH);
        CHECK(fcheck(m, {5, 6}, body));
        std::vector<PyLogLine> want;
        if (debug) want.push_back(PyLogLine{std::string("FRIENDLY"), NOW, m.idx(5, 6), std::string("5,5")});
        CHECK(safety::friendly_log == want);
        safety::friendly_log.clear();
    }
}

// --- callers: pearls and routes leave flagged first steps out of the search ---

PT_TEST(friendly_check__test_pearl_search_takes_another_first_step)
{
    fresh_caches();
    auto m = board();
    // ally id 9 > our 7: it reaches the pearl in as many steps as we do and keeps it only with a lower id
    // (spec 2026-10-08-ally-closer-pearl §1), so we keep it
    cornered(m, 9);
    auto body = ours(m, SOUTH);
    const int p = pearl(m, 4, 6);   // N then W, or W then N
    const int head = m.idx(5, 7);
    CHECK(first_dir(pearls::find_nearest_pearl(m, head, NOW, body, NORMAL)) == PD(std::pair<int, int>{p, W}));
    hp::FRIENDLY_CHECK = false;
    fresh_caches();
    CHECK(first_dir(pearls::find_nearest_pearl(m, head, NOW, body, NORMAL)) == PD(std::pair<int, int>{p, N}));
}

PT_TEST(friendly_check__test_pearl_search_takes_another_pearl_when_eating_next_to_us_boxes_the_ally_in)
{
    fresh_caches();
    auto m = board();
    // ally id 9 > our 7: it reaches the pearl in as many steps as we do and keeps it only with a lower id
    // (spec 2026-10-08-ally-closer-pearl §1), so we keep it
    cornered(m, 9);
    auto body = ours(m, SOUTH);
    const int nearp = pearl(m, 5, 6);   // H's last way out, one step N of us
    const int other = pearl(m, 7, 7);   // 2 east
    const int head = m.idx(5, 7);
    auto got = pearls::find_nearest_pearl(m, head, NOW, body, NORMAL);
    CHECK(first_dir(got) == PD(std::pair<int, int>{other, E}));
    hp::FRIENDLY_CHECK = false;
    fresh_caches();
    CHECK(first_dir(pearls::find_nearest_pearl(m, head, NOW, body, NORMAL)) == PD(std::pair<int, int>{nearp, N}));
}

PT_TEST(friendly_check__test_queen_pearl_search_ignores_the_flag)
{
    fresh_caches();
    auto m = board();
    // ally id 9 > our 7: it reaches the pearl in as many steps as we do and keeps it only with a lower id
    // (spec 2026-10-08-ally-closer-pearl §1), so we keep it
    cornered(m, 9);
    auto body = ours(m, SOUTH);
    const int p = pearl(m, 4, 6);
    CHECK(first_dir(pearls::find_nearest_pearl(m, m.idx(5, 7), NOW, body, QUEEN)) == PD(std::pair<int, int>{p, N}));
}

PT_TEST(friendly_check__test_remembered_pearl_search_takes_another_first_step)
{
    fresh_caches();
    auto m = board(24, 24);
    cornered(m);
    auto body = ours(m, SOUTH);
    const int p = pearl(m, 13, 5);   // 10 steps: beyond PEARL_RADIUS 8
    const int head = m.idx(5, 7);
    CHECK(first_dir(pearls::find_remembered_pearl(m, head, NOW, body, NORMAL)) == PD(std::pair<int, int>{p, E}));
    hp::FRIENDLY_CHECK = false;
    fresh_caches();
    CHECK(first_dir(pearls::find_remembered_pearl(m, head, NOW, body, NORMAL)) == PD(std::pair<int, int>{p, N}));
}

PT_TEST(friendly_check__test_route_candidates_leave_the_flagged_first_step_out_with_or_without_the_portal_check)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    auto body = ours(m, SOUTH);
    const int p = pearl(m, 5, 6);
    const int head = m.idx(5, 7);
    {
        auto [s, cands] = routes::candidates(m, head, NOW, body, NORMAL);
        CHECK(cands == Dirs{p} && s->dist.get(p) == 3 && s->first.get(p) != N);   // round by (6, 7) or (4, 7)
    }
    // #41 P1 (spec 2026-10-06-sprint-checks-41 §6.1): the argument is `portal` now (it was `friendly`). It only
    // switches portal_check, which is off in a pocket; friendly is checked either way. The probe says E is a portal
    // side: with the check on the first step E is left out and the route goes round by W; with it off E is allowed
    // again (the BFS tries E before W). The go-round is 3 steps either way, not N in 1 (what the flag used to give
    // when it was off): friendly ran with the portal check off.
    portalprobe::probe.avoid_dirs = {E};
    {
        auto [s, cands] = routes::candidates(m, head, NOW, body, NORMAL);
        CHECK(cands == Dirs{p} && s->dist.get(p) == 3 && s->first.get(p) == W);
    }
    fresh_caches();
    {
        auto [s, cands] = routes::candidates(m, head, NOW, body, NORMAL, false);
        CHECK(cands == Dirs{p} && s->dist.get(p) == 3 && s->first.get(p) == E);
    }
}

PT_TEST(friendly_check__test_route_plan_checks_friendly_in_a_pocket_too)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    auto body = ours(m, SOUTH);
    const int p = pearl(m, 5, 6);
    const int head = m.idx(5, 7);
    // tagged (in a pocket): #41 P1: friendly is checked in a pocket too, so the tagged plan goes round as well (was N
    // in 1 step; the old comment here: "tagged: the check does not matter"). The ally rule never applies in a pocket
    // (spec 2026-10-08-ally-closer-pearl amendment rule 2).
    auto r = routes::plan(m, head, NOW, body, true, false, NORMAL);
    CHECK(r.has_value() && r->first_dir != N && r->steps == 3);
    // outside a pocket the plan would go round too, but the ally rule (spec 2026-10-08-ally-closer-pearl §3 +
    // amendment rule 1) skips it: plain walks to the pearl tie at 1 (our detour round the flagged step N doesn't
    // count) and the ally's id 4 is below our 7. Was a route going round (first_dir != N, 3 steps).
    {
        auto [s, cands] = routes::candidates(m, head, NOW, body, NORMAL);
        CHECK(cands == Dirs{p} && s->dist.get(p) == 3 && s->first.get(p) != N);   // the friendly check: not N
        CHECK(pearls::ally_closer(m, head, p, NOW));
    }
    fresh_caches();
    r = routes::plan(m, head, NOW, body, false, false, NORMAL);
    CHECK(!r.has_value());
    // with an ally id above ours (9) the tie is ours: the old result, going round
    pt::fresh_board();
    auto m2 = board();
    cornered(m2, 9);
    auto body2 = ours(m2, SOUTH);
    pearl(m2, 5, 6);
    r = routes::plan(m2, head, NOW, body2, false, false, NORMAL);
    CHECK(r.has_value() && r->first_dir != N && r->steps == 3);
}

// --- callers: the explorer rejects a flagged first step ---

PT_TEST(friendly_check__test_explore_rejects_a_flagged_direction)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    auto body = ours(m, SOUTH);
    m.last_seen[static_cast<std::size_t>(m.idx(4, 5))] = -1;   // 3 steps: N, W, N (or W, N, N)
    m.last_seen[static_cast<std::size_t>(m.idx(8, 7))] = -1;   // 3 steps east
    const int head = m.idx(5, 7);
    const policy::Policy& pol = NORMAL;
    auto path = explorer::explore_dir(m, body, head, NOW, N, pol);
    CHECK(path.has_value() && path->at(0) == E);   // N (onto (5, 6)) boxes the ally in
    hp::FRIENDLY_CHECK = false;
    fresh_caches();
    auto path2 = explorer::explore_dir(m, body, head, NOW, N, pol);
    CHECK(path2.has_value() && path2->at(0) == N);
}

PT_TEST(friendly_check__test_explore_gives_up_when_every_candidate_is_flagged)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    auto body = ours(m, SOUTH);
    m.last_seen[static_cast<std::size_t>(m.idx(5, 6))] = -1;   // the only candidate: H's last way out (unseen: still free)
    CHECK(explorer::explore_dir(m, body, m.idx(5, 7), NOW, N, NORMAL) == std::nullopt);   // the turn goes to the fallback
}

// --- callers: a sprint whose end boxes in an ally is cut shorter (movement::plan_turn, stage B) ---

PT_TEST(friendly_check__test_sprint_end_that_boxes_in_an_ally_is_cut_shorter)
{
    fresh_caches();
    auto m = board();
    east_ally(m);
    auto body = ours(m, SOUTH5);
    const int head = m.idx(5, 7);
    // the levels the pre-#41 sprint call used: fog_ok(pol)'s enemy and friendly, no room check
    const checks::Spec friendly_on = checks::no_room(NORMAL);   // E1 F1
    checks::Spec friendly_off = friendly_on;                    // the old friendly = false
    friendly_off.friendly = checks::Friendly::F0;
    // (6, 6) is its last way out
    CHECK(movement::plan_turn(m, body, head, {N, E}, NOW, {}, friendly_on, NORMAL).steps == Dirs{N});
    CHECK(movement::plan_turn(m, body, head, {N, E}, NOW, {}, friendly_off, NORMAL).steps == (Dirs{N, E}));
    CHECK(movement::plan_turn(m, body, head, {N, E}, NOW, {}, checks::no_room(QUEEN), QUEEN).steps
          == (Dirs{N, E}));   // the queen never checks
}

PT_TEST(friendly_check__test_sprint_with_every_end_flagged_sends_nothing_here)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    auto body = ours(m, SOUTH5);
    const auto p = movement::plan_turn(m, body, m.idx(5, 7), {N}, NOW, {}, checks::no_room(NORMAL), NORMAL);
    CHECK(p.steps.empty());   // #41: the one end boxes the ally in: an empty plan, and the step(dirs[0]) net is gone
    CHECK_EQ(p.failed, checks::FAIL_FRIENDLY);
    FakeCt ct(16, 16, {5, 7}, 5);
    CHECK(movement::sprint(ct, p, NOW).empty());
    CHECK_EQ(ct.sent, Strs{});
}

// An end's friendly check closes the ally in with our body after the move, built on the body BEFORE the last step (the
// body after step k - 1; the start body for k = 1). The ally head (6, 5) has two open sides, (5, 5) and (6, 6): the
// sprint E, S, E crosses both, so only the 3rd end closes the ally in, and only a check that sees the 1st step's tile
// (5, 5) in our body says so.
PT_TEST(friendly_check__test_sprint_end_checks_the_body_from_before_the_last_step)
{
    fresh_caches();
    auto m = board();
    put(m, 6, 5);                                    // ally head; its body on (6, 4) and kelp east leave (5, 5), (6, 6)
    put(m, 6, 4, 0, 0);
    kelp(m, 6, 5, E);
    // our body, 9 long, straight south of its head (4, 5)
    auto body = ours(m, XYs{{4, 13}, {4, 12}, {4, 11}, {4, 10}, {4, 9}, {4, 8}, {4, 7}, {4, 6}, {4, 5}});
    const int head = m.idx(4, 5);
    const checks::Spec on = checks::no_room(NORMAL);
    checks::Spec off = on;
    off.friendly = checks::Friendly::F0;
    CHECK(movement::plan_turn(m, body, head, {E, S, E}, NOW, {}, off, NORMAL).steps == (Dirs{E, S, E}));
    const auto p = movement::plan_turn(m, body, head, {E, S, E}, NOW, {}, on, NORMAL);
    CHECK(p.steps == (Dirs{E, S}));                  // the 3rd end (6, 6) closes the ally in; the 2nd (5, 6) does not
    CHECK_EQ(p.next_dir, E);
}

// --- callers: the fallback prefers an unflagged ROOM / UNCERTAIN_DEAD_END step, survival first ---

PT_TEST(friendly_check__test_fallback_prefers_an_unflagged_step)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    auto body = ours(m, SOUTH);
    // ENOPTL (spec 2026-10-09-enoptl-fallback §2b): N (first in order) boxes the ally in and pays T4 =
    // friend_loss(2) = 1.021 in full: the boxed ally is left out of the crowd count, so N's end state sees 0 allies
    // vs 0 enemies (no T5). E and W don't box it: 1 ally > 0 enemies, T5 = -0.979 * 2 clamps their small room
    // terms (0.133, 0.4) to 0. E wins the tie at 0 (room order).
    CHECK_EQ(fb(m, body), E);
    CHECK_EQ(fb(m, body, false), E);
    CHECK_EQ(fb(m, body, true, QUEEN), N);   // the queen: today's answer
    hp::FRIENDLY_CHECK = false;
    // ENOPTL, was N: T4. The friend term doesn't read hp::FRIENDLY_CHECK (spec 2026-10-09-enoptl §5): N still pays.
    CHECK_EQ(fb(m, body), E);
}

PT_TEST(friendly_check__test_fallback_takes_the_flagged_step_when_it_is_the_only_legal_one)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    kelp(m, 5, 7, E);
    kelp(m, 5, 7, W);
    auto body = ours(m, SOUTH);
    // ENOPTL (§2b), was N: T4 against the split. N, the only legal step, pays T4 = 1.021 (the boxed ally is out of the
    // crowd count). The split L - 2 = 2 boxes nobody in: both 2-long halves see 1 ally > 0 enemies, T5 = -0.979
    // clamps each (T3 0.233, 0) to 0, so the split scores 0 < 1.021: SPLIT. Not allowed to split: N, still taken.
    CHECK_EQ(fb(m, body), fallback::SPLIT);
    CHECK_EQ(fb(m, body, false), N);
}

PT_TEST(friendly_check__test_fallback_takes_a_flagged_room_step_over_unflagged_dead_ends)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    for (int d : {N, E, S}) kelp(m, 6, 7, d);   // (6, 7) and (4, 7): 1-tile dead ends
    for (int d : {N, W, S}) kelp(m, 4, 7, d);
    auto body = ours(m, SOUTH);
    CHECK_EQ(safety::safe_check(m, body, {m.idx(6, 7)}, NOW, false, checks::Room::R1, NORMAL), safety::DEAD_END);
    // ENOPTL (§2b), was N: T4 against the split. N pays T4 = 1.021; E and W are certain traps (T1 = 4, with T5 -1.958:
    // 2.042). The split boxes nobody in and both halves clamp to 0 (T5 -0.979 each): 0 < 1.021, SPLIT. Not allowed
    // to split: N (1.021 < 2.042), the flagged room step over the dead ends.
    CHECK_EQ(fb(m, body), fallback::SPLIT);
    CHECK_EQ(fb(m, body, false), N);
}

PT_TEST(friendly_check__test_fallback_never_turns_a_room_step_into_a_split_because_of_the_flag)
{
    fresh_caches();
    auto m = board();
    cornered(m);
    put(m, 7, 7, 1, 1, 9);   // enemy heads next to our E and W steps,
    put(m, 3, 7, 1, 1, 10);   // 2 long: shorter than us
    enemy_length::enemies.table.set(9, {NOW, true, 2});
    enemy_length::enemies.table.set(10, {NOW, true, 2});
    auto body = ours(m, SOUTH);
    // ENOPTL, was N (unflagged E, W were both in reach: not SPLIT): T4 on N against the split. N boxes the ally in:
    // T4 = 1.021 (1 ally vs 2 enemies: T5 0). E and W are next to a sure 2-long head: T2 = 4 - 2 = 2, plus T3 0.333 /
    // 0.533. The split L - 2 = 2 scores 0.433 (two 2-long halves, T3 0.233 + 0.2), strictly lower than 1.021: SPLIT.
    CHECK_EQ(fb(m, body), fallback::SPLIT);
}
