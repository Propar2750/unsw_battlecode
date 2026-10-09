// Port of v22 tests/test_pearl_veto.py (13 tests; 13 ported, 0 not ported: see NOT_PORTED).
// pearls__41_*: not in v22, issue #41 (spec 2026-10-06-sprint-checks-41 §6.2, §12).
#include "check.hh"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "checks.hpp"
#include "config.hpp"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "movement.hpp"
#include "pearls.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "safety.hpp"
#include <cmath>
#include <string>
#include <vector>
using namespace pt;

namespace {

using Veto = std::map<int, int>;   // pearls.veto as a Python dict compares: order-insensitive

Veto veto_map()
{
    Veto v;
    for (const auto& kv : pearls::veto) v[kv.first] = kv.second;
    return v;
}

int R() { return hp::PEARL_VETO_ROUNDS; }

pearls::PearlResult near(const mapping::Map& m, int head, int now, const std::vector<int>& body)
{
    return pearls::find_nearest_pearl(m, head, now, body, policy::NORMAL);
}

pearls::PearlResult remembered(const mapping::Map& m, int head, int now, const std::vector<int>& body)
{
    return pearls::find_remembered_pearl(m, head, now, body, policy::NORMAL);
}

std::vector<int> body_at(mapping::Map& m, const std::vector<XY>& xys_tail_first)
{
    std::vector<int> b = tiles(m, xys_tail_first);
    stamp_self(m, b);
    return b;
}

int idx_of(const pearls::PearlResult& r)
{
    CHECK(r.has_value());
    return r ? std::get<0>(*r) : -999;
}

const std::vector<XY> POCKET{{6, 1}, {6, 2}, {6, 3}};         // 1-wide dead end, mouth at (6, 4)
const std::vector<XY> UP_TO_POCKET{{6, 8}, {6, 7}, {6, 6}};   // head (6, 6) facing north: (6, 2) is 4 away

// Open board, all seen in round now, with a kelp pocket at POCKET (as in test_pearls).
mapping::Map pocket_board(int w = 12, int h = 12, int now = 1)
{
    mapping::Map m = blank(w, h, now);
    see_all(m);
    for (const auto& [x, y] : POCKET) {
        m.set_edge(m.idx(x, y), E, 2, -1);
        m.set_edge(m.idx(x, y), W, 2, -1);
    }
    m.set_edge(m.idx(6, 1), N, 2, -1);
    return m;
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

const std::vector<XY> SOUTH_TAIL{{5, 7}, {5, 6}, {5, 5}};   // head (5, 5) facing north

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

struct Stripes {
    mapping::Map m;
    int trap, outside;
};

// 30x30 open board with the kelp pocket (pearl on (6, 2)) and an open-ground pearl on (13, 8). Built afresh per
// turn so each turn stamps its own body.
Stripes stripes_like(int now = 10)
{
    fresh_board();   // a new Map in Python has a new identity; here it may reuse an address
    mapping::Map m = pocket_board(30, 30, now);
    const int trap = put_pearl(m, 6, 2);
    const int outside = put_pearl(m, 13, 8);
    return Stripes{std::move(m), trap, outside};
}

const std::vector<XY> CORRIDOR = [] {   // 1-wide dead end like Portals' x=15, entrance (10, 10), 12 long
    std::vector<XY> v;
    for (int y = 10; y < 22; ++y) v.push_back({10, y});
    return v;
}();
const std::vector<XY> AT_MOUTH{{8, 9}, {9, 9}, {10, 9}};   // head (10, 9) facing east: first step S enters the corridor
const std::vector<XY> ONE_BACK{{7, 9}, {8, 9}, {9, 9}};    // head (9, 9): first step E to the mouth passes

// 30x30 open board, all seen in round now, with CORRIDOR walled by kelp on both sides and at its far end; it opens
// north only, onto (10, 9).
mapping::Map corridor_board(int now = 10)
{
    pathfinding::clear_cache();   // new Map identity in Python (see stripes_like)
    mapping::Map m = blank(30, 30, now);
    see_all(m);
    for (const auto& [x, y] : CORRIDOR) {
        m.set_edge(m.idx(x, y), E, 2, -1);
        m.set_edge(m.idx(x, y), W, 2, -1);
    }
    m.set_edge(m.idx(10, 21), S, 2, -1);
    return m;
}

// 30x30 kelp board: column x=5 open all round (wraps, a 30-tile loop), plus a side tile (4, 4) open only to (5, 4).
// If enemy, a 2-long enemy head stands on (4, 4).
mapping::Map ring_with_enemy_pocket(int now = 10, bool enemy = true)
{
    pathfinding::clear_cache();   // new Map identity in Python (see stripes_like)
    mapping::Map m = blank(30, 30, now);
    std::vector<XY> open;
    for (int y = 0; y < 30; ++y) open.push_back({5, y});
    open.push_back({4, 4});
    carve(m, open);
    m.my_team = 0;
    if (enemy) {
        const int i = m.idx(4, 4);
        m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(1, 1, 0, 9));   // team 1 head
        m.enemy_view.push_back(i);
        enemy_length::enemies.table.set(9, std::make_tuple(now, false, 2));
    }
    return m;
}

}  // namespace

// --- find_nearest_pearl records ---

PT_TEST(pearl_veto__test_no_way_back_candidate_is_vetoed_and_room_pick_is_not)
{
    mapping::Map m = pocket_board();
    const int trap = put_pearl(m, 6, 2);   // 4 away, inside the pocket: DEAD_END
    const int safe = put_pearl(m, 1, 6);   // 5 away, open ground: ROOM
    auto got = near(m, m.idx(6, 6), 1, body_at(m, UP_TO_POCKET));
    CHECK_EQ(idx_of(got), safe);
    CHECK_EQ(veto_map(), (Veto{{trap, 1 + R()}}));
}

PT_TEST(pearl_veto__test_veto_expiry_is_overwritten_while_still_no_way_back)
{
    mapping::Map m = pocket_board();
    const int trap = put_pearl(m, 6, 2);
    std::vector<int> body = body_at(m, UP_TO_POCKET);
    CHECK(near(m, m.idx(6, 6), 1, body) == std::nullopt);
    CHECK_EQ(veto_map(), (Veto{{trap, 1 + R()}}));
    // the board seen again in round 5 (spec 2026-10-09-pearl-enoptl: a normal dragon's candidate needs a stage-A
    // plan before it is scored, and stage A walks only tiles seen this round; the old search vetoed without one)
    m.last_seen.assign(m.last_seen.size(), 5);
    CHECK(near(m, m.idx(6, 6), 5, body) == std::nullopt);
    CHECK_EQ(veto_map(), (Veto{{trap, 5 + R()}}));
}

PT_TEST(pearl_veto__test_candidates_after_the_first_room_are_not_judged)
{
    mapping::Map m = pocket_board();
    put_pearl(m, 6, 2);   // 4 away, in the pocket, but never checked
    const int first = put_pearl(m, 5, 6);   // 1 west: ROOM, returned first
    auto got = near(m, m.idx(6, 6), 1, body_at(m, UP_TO_POCKET));
    CHECK_EQ(idx_of(got), first);
    CHECK_EQ(veto_map(), (Veto{}));
}

// Spec 2026-10-09-pearl-enoptl (was: the room pearl (5, 9) taken over the fog one): a 3-long dragon takes the fog
// candidate itself (stop 0.85, end 1.267: T3 with 1 tile reached), and nothing is vetoed.
PT_TEST(pearl_veto__test_unknown_no_path_candidate_is_not_vetoed)
{
    mapping::Map m = room_and_corridor();
    const int fog = put_pearl(m, 8, 5);   // 3 away, only exit unseen: UNCERTAIN_DEAD_END
    put_pearl(m, 5, 9);                   // 4 away, in the seen room
    auto got = near(m, m.idx(5, 5), 1, body_at(m, {{3, 5}, {4, 5}, {5, 5}}));
    CHECK_EQ(idx_of(got), fog);
    CHECK_EQ(veto_map(), (Veto{}));
}

PT_TEST(pearl_veto__test_unknown_first_step_check_never_vetoes)
{
    // taken by its first step, and (spec 2026-10-09-pearl-enoptl; was refused by its first step) taken past a fog
    // first step by ENOPTL (stop 0.85, end 1.267): neither writes the veto
    {
        mapping::Map m = room_and_corridor();
        put_pearl(m, 8, 5);
        CHECK_EQ(idx_of(near(m, m.idx(3, 5), 1, body_at(m, {{1, 5}, {2, 5}, {3, 5}}))), m.idx(8, 5));
        CHECK_EQ(veto_map(), (Veto{}));
    }
    fresh_board();   // a new Map in Python has a new identity; here it may reuse an address
    {
        mapping::Map m = room_and_corridor();
        put_pearl(m, 8, 5);
        CHECK_EQ(idx_of(near(m, m.idx(5, 5), 1, body_at(m, {{3, 5}, {4, 5}, {5, 5}}))), m.idx(8, 5));
        CHECK_EQ(veto_map(), (Veto{}));
    }
}

PT_TEST(pearl_veto__test_near_search_ignores_the_veto)
{
    mapping::Map m = pocket_board();
    const int i = put_pearl(m, 1, 6);   // 5 away, ROOM
    pearls::veto.set(i, 1 + R());
    CHECK_EQ(idx_of(near(m, m.idx(6, 6), 1, body_at(m, UP_TO_POCKET))), i);
}

// --- find_remembered_pearl skips ---

PT_TEST(pearl_veto__test_remembered_skips_vetoed_tile_through_expiry_round)
{
    auto [m, body] = big(10);
    const int i = put_pearl(m, 16, 5);   // 11 east (PEARL_RADIUS 8)
    pearls::veto.set(i, 12);
    // #41: the board is seen again in each call's round. The pearl comes with this turn's plan now, which walks only
    // tiles seen this round (spec 2026-10-06-sprint-checks-41 §5, §6.2): seen in round 10, a round-13 call has no step.
    m.last_seen.assign(static_cast<std::size_t>(m.n), 12);
    CHECK(remembered(m, m.idx(5, 5), 12, body) == std::nullopt);   // now == expiry: still vetoed
    m.last_seen.assign(static_cast<std::size_t>(m.n), 13);
    auto got = remembered(m, m.idx(5, 5), 13, body);               // expiry + 1: a candidate again
    CHECK(got.has_value() && std::get<0>(*got) == i && std::get<1>(*got) == 11);
}

PT_TEST(pearl_veto__test_remembered_takes_next_pearl_past_a_vetoed_one)
{
    auto [m, body] = big(10);
    const int vetoed = put_pearl(m, 16, 5);   // 11 east (PEARL_RADIUS 8)
    const int farther = put_pearl(m, 17, 5);   // 12 east
    CHECK_EQ(idx_of(remembered(m, m.idx(5, 5), 10, body)), vetoed);
    pearls::veto.set(vetoed, 10 + R());
    auto got = remembered(m, m.idx(5, 5), 10, body);
    CHECK(got.has_value() && std::get<0>(*got) == farther && std::get<1>(*got) == 12 && !std::get<2>(*got).empty() && std::get<2>(*got)[0] == E);
}

// --- issue #21: the pocket crossing the PEARL_RADIUS boundary (8/9 steps) ---

PT_TEST(pearl_veto__test_issue21_remembered_picks_outside_pearl_not_the_vetoed_pocket)
{
    // turn 1: head (6, 6), the pocket pearl is 4 away; the near search rates it DEAD_END
    {
        auto [m, trap, outside] = stripes_like();
        std::vector<int> body = body_at(m, UP_TO_POCKET);
        CHECK(near(m, m.idx(6, 6), 10, body) == std::nullopt);
        CHECK_EQ(veto_map(), (Veto{{trap, 10 + R()}}));
    }
    // turn 2: three steps back, head (6, 11): the pocket pearl is 9 away, the outside one 10
    // #41: turn 2's board is seen in its round, 11: the pearl comes with this turn's plan now, which walks only tiles
    // seen this round (spec 2026-10-06-sprint-checks-41 §5, §6.2)
    auto [m, trap, outside] = stripes_like(11);
    std::vector<int> body = body_at(m, {{6, 13}, {6, 12}, {6, 11}});
    const int head = m.idx(6, 11);
    CHECK(near(m, head, 11, body) == std::nullopt);   // nothing within PEARL_RADIUS
    auto got = remembered(m, head, 11, body);
    CHECK(got.has_value() && std::get<0>(*got) == outside && std::get<1>(*got) == 10);
    // without the veto it would walk back into the pocket (the circling in match 870468)
    pearls::veto.clear();
    CHECK_EQ(idx_of(remembered(m, head, 11, body)), trap);
}

// --- find_remembered_pearl refuses (spec docs/specs/2026-10-02-pearl-veto-mem.md) ---

PT_TEST(pearl_veto__test_remembered_refuses_and_vetoes_every_no_way_back_candidate)
{
    mapping::Map m = corridor_board();
    const int a = put_pearl(m, 10, 18);   // 9 in from the mouth (PEARL_RADIUS 8)
    const int b = put_pearl(m, 10, 20);   // 11 in: same first direction (cached ok[S] False)
    CHECK(remembered(m, m.idx(10, 9), 10, body_at(m, AT_MOUTH)) == std::nullopt);
    CHECK_EQ(veto_map(), (Veto{{a, 10 + R()}, {b, 10 + R()}}));
    CHECK(remembered(m, m.idx(10, 9), 13, body_at(m, AT_MOUTH)) == std::nullopt);   // vetoed: not judged again
    pearls::veto.clear();
    CHECK(remembered(m, m.idx(10, 9), 13, body_at(m, AT_MOUTH)) == std::nullopt);   // refused again: new expiry
    CHECK_EQ(veto_map(), (Veto{{a, 13 + R()}, {b, 13 + R()}}));
}

PT_TEST(pearl_veto__test_portals_circling_refused_pearl_is_skipped_one_step_back)
{
    // turn 1: at the mouth the first step S into the corridor is DEAD_END
    {
        mapping::Map m = corridor_board();
        const int trap = put_pearl(m, 10, 18);
        CHECK(near(m, m.idx(10, 9), 10, body_at(m, AT_MOUTH)) == std::nullopt);   // 9 away: never judged there
        CHECK(remembered(m, m.idx(10, 9), 10, body_at(m, AT_MOUTH)) == std::nullopt);
        CHECK_EQ(veto_map(), (Veto{{trap, 10 + R()}}));
    }
    // turn 2: one step back, head (9, 9): the first step E passes, but the pearl is vetoed
    // #41: turn 2's board is seen in its round, 11: the pearl comes with this turn's plan now, which walks only tiles
    // seen this round (spec 2026-10-06-sprint-checks-41 §5, §6.2)
    mapping::Map m = corridor_board(11);
    const int trap = put_pearl(m, 10, 18);
    std::vector<int> body = body_at(m, ONE_BACK);
    const int head = m.idx(9, 9);
    CHECK(remembered(m, head, 11, body) == std::nullopt);
    // without the veto it walks back to the mouth (the Portals circle)
    pearls::veto.clear();
    auto got = remembered(m, head, 11, body);
    CHECK(got.has_value() && std::get<0>(*got) == trap && std::get<1>(*got) == 10 && !std::get<2>(*got).empty() && std::get<2>(*got)[0] == E);
}

PT_TEST(pearl_veto__test_refused_candidate_vetoed_passing_one_returned_later_ones_untouched)
{
    mapping::Map m = corridor_board();
    const int trap = put_pearl(m, 10, 18);   // 9 away, first step S: refused
    const int good = put_pearl(m, 10, 29);   // 10 away (wraps), first step N: passes
    put_pearl(m, 10, 20);                    // 11 away, in the corridor, but never looked at
    auto got = remembered(m, m.idx(10, 9), 10, body_at(m, AT_MOUTH));
    CHECK(got.has_value() && std::get<0>(*got) == good && std::get<1>(*got) == 10 && !std::get<2>(*got).empty() && std::get<2>(*got)[0] == N);
    CHECK_EQ(veto_map(), (Veto{{trap, 10 + R()}}));
}

PT_TEST(pearl_veto__test_enemy_flagged_first_step_vetoes_nothing)
{
    // head (5, 5) facing north on the loop; the pearl 10 north is reached only by N (S is our body), and the enemy
    // head next to (5, 4) flags N: the pearl isn't a candidate, so nothing is vetoed
    int i;
    {
        mapping::Map m = ring_with_enemy_pocket();
        i = put_pearl(m, 5, 25);
        CHECK(remembered(m, m.idx(5, 5), 10, body_at(m, SOUTH_TAIL)) == std::nullopt);
        CHECK_EQ(veto_map(), (Veto{}));
    }
    mapping::Map m = ring_with_enemy_pocket(10, false);   // same board, no enemy: N passes, the pearl is taken
    put_pearl(m, 5, 25);
    auto got = remembered(m, m.idx(5, 5), 10, body_at(m, SOUTH_TAIL));
    CHECK(got.has_value() && std::get<0>(*got) == i && !std::get<2>(*got).empty() && std::get<2>(*got)[0] == N);
}

// --- #41: the first-step room rule with the veto as before, re-ranking (spec 2026-10-06-sprint-checks-41 §6.2) ---

namespace {
using XYs = std::vector<XY>;

// 16 x 16, seen in round 1: the open rows 12-15, the 1-wide corridor (4,7)..(4,11) north from (4,12), and a chamber
// x0..x1 by y 1..6 entered only by its mouth (4,6) from the corridor; the chamber's (x0, 1) N edge is unseen (fog).
mapping::Map queen_chamber(int x0, int x1)
{
    fresh_board();   // a new Map in Python has a new identity; here it may reuse an address
    mapping::Map m = blank(16, 16);
    XYs open{{4, 7}, {4, 8}, {4, 9}, {4, 10}, {4, 11}};
    for (int x = x0; x <= x1; ++x)
        for (int y = 1; y <= 6; ++y) open.push_back({x, y});
    for (int x = 0; x < 16; ++x)
        for (int y = 12; y < 16; ++y) open.push_back({x, y});
    carve(m, open, {{x0, 1, N}});
    return m;
}
}  // namespace

PT_TEST(pearls__41_nearest_vetoes_a_pearl_behind_a_dead_end_first_step)
{
    // P3. 12 x 12: a 3 x 3 room (2..4, 3..5) above our body, which lies along y=6 from its tail (9,6) to its head (2,6)
    // (length 8); the open rows 7-11 below. The room opens only onto our head ((2,5)) and onto our segment (4,6)
    // ((4,5)); (3,5) S is kelp. The pearl (4,3) is 5 steps: N, N, N, E, E. After the first step N the room search finds
    // the room's 8 other tiles and stops, (4,6) still ours when it gets there: DEAD_END, so the pearl is vetoed. The
    // whole path's end state has room ((4,6), then (5,6) free behind us: the trail): today's check took the pearl.
    mapping::Map m = blank();
    XYs open;
    for (int x = 2; x <= 4; ++x)
        for (int y = 3; y <= 5; ++y) open.push_back({x, y});
    for (int x = 2; x <= 9; ++x) open.push_back({x, 6});
    for (int x = 0; x < 12; ++x)
        for (int y = 7; y < 12; ++y) open.push_back({x, y});
    carve(m, open);
    m.set_edge(m.idx(3, 5), S, 2, -1);
    auto body = body_at(m, {{9, 6}, {8, 6}, {7, 6}, {6, 6}, {5, 6}, {4, 6}, {3, 6}, {2, 6}});
    const int p = put_pearl(m, 4, 3);
    CHECK_EQ(safety::_safety(m, tiles(m, XYs{{8, 6}, {7, 6}, {6, 6}, {5, 6}, {4, 6}, {3, 6}, {2, 6}, {2, 5}}), {}, 1,
                             false, checks::Room::R1, policy::NORMAL),
             std::make_tuple(safety::DEAD_END, 8));                                   // after the first step
    const std::vector<int> end = tiles(m, XYs{{5, 6}, {4, 6}, {3, 6}, {2, 6}, {2, 5}, {2, 4}, {2, 3}, {3, 3}, {4, 3}});
    CHECK_EQ(safety::safe_check(m, end, {}, 1, false, checks::Room::R1, policy::NORMAL), safety::ROOM);   // whole path
    CHECK(near(m, m.idx(2, 6), 1, body) == std::nullopt);
    CHECK_EQ(veto_map(), (Veto{{p, 1 + R()}}));
}

PT_TEST(pearls__41_remembered_veto_as_before)
{
    // P5: the remembered search's first-step check and its veto are today's, for both dragons, now with the turn plan
    // handed back. On corridor_board the pearl 9 in is refused (first step S: a dead end) and vetoed, the one 10 N is
    // taken with this turn's plan, the one 11 in is never looked at; with only the corridor's pearls both are vetoed
    // and the plan is left as it was.
    for (const policy::Policy* pol : {&policy::NORMAL, &policy::QUEEN}) {
        pt::reset();
        {
            mapping::Map m = corridor_board();
            const int trap = put_pearl(m, 10, 18);
            const int good = put_pearl(m, 10, 29);
            put_pearl(m, 10, 20);
            movement::TurnPlan plan;
            auto got = pearls::find_remembered_pearl(m, m.idx(10, 9), 10, body_at(m, AT_MOUTH), *pol, &plan);
            CHECK(got.has_value() && std::get<0>(*got) == good && std::get<1>(*got) == 10);
            CHECK_EQ(plan.steps, std::vector<int>{N});
            CHECK_EQ(veto_map(), (Veto{{trap, 10 + R()}}));
        }
        pt::reset();
        mapping::Map m = corridor_board();
        const int a = put_pearl(m, 10, 18);
        const int b = put_pearl(m, 10, 20);
        movement::TurnPlan plan;
        plan.steps = {W};
        CHECK(pearls::find_remembered_pearl(m, m.idx(10, 9), 10, body_at(m, AT_MOUTH), *pol, &plan) == std::nullopt);
        CHECK_EQ(veto_map(), (Veto{{a, 10 + R()}, {b, 10 + R()}}));
        CHECK_EQ(plan.steps, std::vector<int>{W});
    }
}

PT_TEST(pearls__41_queen_big_fog_is_skipped_not_vetoed)
{
    hp::ROOM_TILES = 40;         // spec 2026-10-08-room20-queen-sprint2: this board is built for the old 40-tile
    hp::QUEEN_ROOM_TILES = 40;   // goal (both 20 now); pinned so the test still checks the same mechanism
    // The queen takes a pearl only with full room (R3). Fog her old rule (R2) took, QUEEN_FOG_TILES (25)+ tiles, is
    // skipped this turn without a veto; fog under 25 tiles is vetoed, as her old rule called it DEAD_END.
    // First step (P3, P5): her head (4,9) in the corridor, tail (4,10). The step N to (4,8) reaches (4,7) and the
    // chamber, then the fog. Pearl (4,3) is 6 N (the nearest search's); the far one is 9+ steps (the remembered one's).
    // Today the nearest search took (4,3): its whole path ends with room (her trail round the chamber).
    // DEBUG is on for the whole test: a candidate R3 alone refuses logs "RERANK <search> <now> <x,y> r3" (spec §11);
    // a vetoed one logs nothing.
    config::DEBUG = true;
    {
        mapping::Map m = queen_chamber(2, 7);   // 6 x 6 = 36 tiles
        auto body = body_at(m, {{4, 10}, {4, 9}});
        put_pearl(m, 4, 3);
        put_pearl(m, 7, 1);   // 11 steps
        CHECK_EQ(safety::_safety(m, tiles(m, XYs{{4, 9}, {4, 8}}), {}, 1, false, checks::Room::R3, policy::QUEEN),
                 std::make_tuple(safety::UNCERTAIN_DEAD_END, 37));
        CHECK(pearls::find_nearest_pearl(m, m.idx(4, 9), 1, body, policy::QUEEN) == std::nullopt);
        CHECK(pearls::find_remembered_pearl(m, m.idx(4, 9), 1, body, policy::QUEEN) == std::nullopt);
        CHECK_EQ(veto_map(), Veto{});
        // skipped by the first-step rule itself (R3 alone: no turn plan, no veto): one "r3" line per search
        // (spec §11), the nearest search's candidate whose whole path has room, the remembered search's far pearl
        const std::vector<PyLogLine> r3{{std::string("RERANK pearl"), 1, std::string("4,3"), std::string("r3")},
                                        {std::string("RERANK remembered"), 1, std::string("7,1"), std::string("r3")}};
        CHECK(checks::log == r3);
        checks::log.clear();
    }
    {   // fog under 25 tiles is vetoed, as before: no skip, so no RERANK line
        mapping::Map m = queen_chamber(3, 5);   // 3 x 6 = 18 tiles
        auto body = body_at(m, {{4, 10}, {4, 9}});
        const int nearp = put_pearl(m, 4, 3);
        const int farp = put_pearl(m, 3, 1);   // 9 steps
        CHECK_EQ(safety::_safety(m, tiles(m, XYs{{4, 9}, {4, 8}}), {}, 1, false, checks::Room::R3, policy::QUEEN),
                 std::make_tuple(safety::UNCERTAIN_DEAD_END, 19));
        CHECK(pearls::find_nearest_pearl(m, m.idx(4, 9), 1, body, policy::QUEEN) == std::nullopt);
        CHECK(pearls::find_remembered_pearl(m, m.idx(4, 9), 1, body, policy::QUEEN) == std::nullopt);
        CHECK_EQ(veto_map(), (Veto{{nearp, 1 + R()}, {farp, 1 + R()}}));
        CHECK(checks::log.empty());
    }
    // Whole path (P4): her head (3,12) in the open rows, tail (2,12); the pearl on the chamber's mouth (4,6) is 7
    // steps, E then N up the corridor. Her first step E has full room; the end state fills the corridor and reaches
    // only the chamber, then the fog.
    pearls::veto.clear();
    {
        mapping::Map m = queen_chamber(2, 7);
        auto body = body_at(m, {{2, 12}, {3, 12}});
        put_pearl(m, 4, 6);
        CHECK_EQ(safety::safe_check(m, tiles(m, XYs{{3, 12}, {4, 12}}), {}, 1, false, checks::Room::R3, policy::QUEEN),
                 safety::ROOM);
        CHECK_EQ(safety::_safety(m, tiles(m, XYs{{4, 8}, {4, 7}, {4, 6}}), {}, 1, false, checks::Room::R3,
                                 policy::QUEEN),
                 std::make_tuple(safety::UNCERTAIN_DEAD_END, 35));
        CHECK(pearls::find_nearest_pearl(m, m.idx(3, 12), 1, body, policy::QUEEN) == std::nullopt);
        CHECK_EQ(veto_map(), Veto{});
        // her whole path is the big fog, which R3 alone refuses: skipped, no veto, one "r3" line (spec §11)
        const std::vector<PyLogLine> r3{{std::string("RERANK pearl"), 1, std::string("4,6"), std::string("r3")}};
        CHECK(checks::log == r3);
        checks::log.clear();
    }
    {
        mapping::Map m = queen_chamber(3, 5);
        auto body = body_at(m, {{2, 12}, {3, 12}});
        const int p = put_pearl(m, 4, 6);
        CHECK_EQ(safety::_safety(m, tiles(m, XYs{{4, 8}, {4, 7}, {4, 6}}), {}, 1, false, checks::Room::R3,
                                 policy::QUEEN),
                 std::make_tuple(safety::UNCERTAIN_DEAD_END, 17));
        CHECK(pearls::find_nearest_pearl(m, m.idx(3, 12), 1, body, policy::QUEEN) == std::nullopt);
        CHECK_EQ(veto_map(), (Veto{{p, 1 + R()}}));
        CHECK(checks::log.empty());   // vetoed (fog under 25 tiles): no RERANK line
    }
    config::DEBUG = false;
}

PT_TEST(pearls__41_skipped_first_step_keeps_the_whole_path_veto)
{
    hp::ROOM_TILES = 40;         // spec 2026-10-08-room20-queen-sprint2: this board is built for the old 40-tile
    hp::QUEEN_ROOM_TILES = 40;   // goal (both 20 now); pinned so the test still checks the same mechanism
    // Vetoes fire as today (spec §2): a queen candidate whose first step is 25+ fog is never taken this turn, but its
    // whole path still vetoes it when today's rule (R2) refuses the end, as the old nearest search did.
    // queen_chamber(2, 7) plus a 1-tile dead end (5,8) off the corridor's (4,8). Her head (4,9), tail (4,10): the step
    // N to (4,8) reaches (4,7), (5,8) and the chamber, then the fog: 38 tiles. Three pearls, all behind that first step:
    // - (5,8), 2 steps: the end state can't leave the dead end past her neck: DEAD_END, vetoed;
    // - (4,6), the mouth, 3 steps: the end reaches the chamber, then the fog (35 tiles): skipped, no veto;
    // - (4,3), 6 steps: the end has room (her trail round the chamber): skipped, no veto.
    // DEBUG: the two skipped ones log "RERANK pearl <now> <x,y> r3" (spec §11), the vetoed one nothing.
    config::DEBUG = true;
    mapping::Map m = queen_chamber(2, 7);
    const int dead = m.idx(5, 8);
    for (int d : {N, E, S}) m.set_edge(dead, d, 2, -1);
    m.set_edge(m.idx(4, 8), E, 1, -1);
    auto body = body_at(m, {{4, 10}, {4, 9}});
    put_pearl(m, 5, 8);
    put_pearl(m, 4, 6);
    put_pearl(m, 4, 3);
    auto room = [&](const XYs& xys) {
        return safety::_safety(m, tiles(m, xys), {}, 1, false, checks::Room::R3, policy::QUEEN);
    };
    CHECK_EQ(room({{4, 9}, {4, 8}}), std::make_tuple(safety::UNCERTAIN_DEAD_END, 38));   // the first step
    CHECK_EQ(room({{4, 9}, {4, 8}, {5, 8}}), std::make_tuple(safety::DEAD_END, 0));
    CHECK_EQ(room({{4, 8}, {4, 7}, {4, 6}}), std::make_tuple(safety::UNCERTAIN_DEAD_END, 35));
    CHECK_EQ(std::get<0>(room({{4, 5}, {4, 4}, {4, 3}})), safety::ROOM);
    movement::TurnPlan plan;
    plan.steps = {W};
    CHECK(pearls::find_nearest_pearl(m, m.idx(4, 9), 1, body, policy::QUEEN, &plan) == std::nullopt);
    CHECK_EQ(veto_map(), (Veto{{dead, 1 + R()}}));
    CHECK_EQ(plan.steps, std::vector<int>{W});
    const std::vector<PyLogLine> r3{{std::string("RERANK pearl"), 1, std::string("4,6"), std::string("r3")},
                                    {std::string("RERANK pearl"), 1, std::string("4,3"), std::string("r3")}};
    CHECK(checks::log == r3);   // nearest first (BFS order)
}

PT_TEST(pearls__41_turn_check_failure_skips_without_veto)
{
    // A candidate whose turn plan is empty is skipped this turn, not vetoed, and the next one is taken (spec §6.2;
    // spec 2026-10-09-pearl-enoptl step 3 for a normal dragon's nearest search, whose plan is stage A only). The plan
    // can only be empty when stage A takes no step (or pacing refuses every end). Here the nearer pearl's first step
    // (5,4) is not in view this round. DEBUG: no line for the skipped one (it is not scored), one PEARL enoptl line
    // for the one taken (was a "RERANK pearl ... no_step" line).
    config::DEBUG = true;
    mapping::Map m = see_all(blank());
    auto body = body_at(m, SOUTH_TAIL);
    const int nearer = put_pearl(m, 5, 3);   // 2 N
    const int farther = put_pearl(m, 8, 5);  // 3 E
    m.last_seen[static_cast<std::size_t>(m.idx(5, 4))] = 0;
    movement::TurnPlan plan;
    auto got = pearls::find_nearest_pearl(m, m.idx(5, 5), 1, body, policy::NORMAL, &plan);
    CHECK_EQ(idx_of(got), farther);
    CHECK_EQ(plan.steps, std::vector<int>{E});
    CHECK_EQ(veto_map(), Veto{});
    CHECK(!pearls::veto.contains(nearer));
    const std::vector<PyLogLine> scored{{std::string("PEARL enoptl"), 1, std::string("8,5"), std::string("now=0.000"),
                                         std::string("end=0.000"), std::string("take")}};
    CHECK(checks::log == scored);
    // The remembered search the same: (16,5) 11 E is skipped (its first step (6,5) is out of view this round), not
    // vetoed, and (5,23) 12 N is taken.
    checks::log.clear();
    {
        fresh_board();
        auto [r, rbody] = big(10);
        const int east = put_pearl(r, 16, 5);
        const int north = put_pearl(r, 5, 23);
        r.last_seen[static_cast<std::size_t>(r.idx(6, 5))] = 0;
        got = pearls::find_remembered_pearl(r, r.idx(5, 5), 10, rbody, policy::NORMAL, &plan);
        CHECK(got.has_value() && std::get<0>(*got) == north && std::get<1>(*got) == 12);
        CHECK_EQ(plan.steps, std::vector<int>{N});
        CHECK(!pearls::veto.contains(east));
        const std::vector<PyLogLine> remembered_rerank{
            {std::string("RERANK remembered"), 10, std::string("16,5"), std::string("no_step")}};
        CHECK(checks::log == remembered_rerank);
    }
    // A length-1 enemy head next to this turn's end alone: E1 flags the 2-step end (5,3) (the head (6,3) reaches its
    // 4 sides), not the 1-step end (5,4). Spec 2026-10-09-pearl-enoptl (was: taken with 1 step, E1 shortening the
    // sprint): no E1 in the nearest search; stage A sends N, N, and the stop (5,3) is next to the unsure 1-long head
    // (req 2, add 1, est 2): now_v = (5 - 2) * 2/3 = 2.000 >= 2; the end (5,2) (L 6, req 3, add 2) costs 1: only this
    // turn's stop fails, so the pearl is skipped this turn with no veto.
    checks::log.clear();
    fresh_board();
    mapping::Map e = see_all(blank());
    e.my_team = 0;
    auto lbody = body_at(e, {{5, 9}, {5, 8}, {5, 7}, {5, 6}, {5, 5}});   // length 5: 2 free steps
    const int p = put_pearl(e, 5, 2);                                    // 3 N
    const int h = e.idx(6, 3);
    e.occ[static_cast<std::size_t>(h)] = static_cast<int>(mapping::pack_occ(1, 1, 0, 9));   // team 1 head, seen now
    e.enemy_view.push_back(h);
    enemy_length::enemies.table.set(9, std::make_tuple(1, false, 1));
    CHECK(safety::enemy_check(e, e.idx(5, 3), 1, tiles(e, XYs{{5, 8}, {5, 7}, {5, 6}, {5, 5}, {5, 4}}),
                              checks::Enemy::E1));
    CHECK(!safety::enemy_check(e, e.idx(5, 4), 1, lbody, checks::Enemy::E1));
    plan = movement::TurnPlan{};
    got = pearls::find_nearest_pearl(e, e.idx(5, 5), 1, lbody, policy::NORMAL, &plan);
    CHECK(got == std::nullopt);
    CHECK(plan.steps.empty());
    CHECK(!pearls::veto.contains(p));
    const std::vector<PyLogLine> skipped{{std::string("PEARL enoptl"), 1, std::string("5,2"), std::string("now=2.000"),
                                          std::string("end=1.000"), std::string("skip")}};
    CHECK(checks::log == skipped);
}

// --- spec 2026-10-09-pearl-enoptl: a normal dragon's nearest pearl, judged by ENOPTL alone ---

namespace {
// A sure (exact) enemy head of `length`, team 1 id 9, on (x, y), seen in round now and listed in m.enemy_view.
int sure_enemy(mapping::Map& m, int x, int y, int length, int now = 1)
{
    const int i = m.idx(x, y);
    m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(1, 1, 0, 9));
    m.last_seen[static_cast<std::size_t>(i)] = now;
    m.enemy_view.push_back(i);
    enemy_length::enemies.table.set(9, std::make_tuple(now, true, length));
    return i;
}

PyLogLine pearl_line(int now, const std::string& xy, const std::string& v_now, const std::string& v_end,
                     const std::string& what)
{
    return PyLogLine{std::string("PEARL enoptl"), now, xy, "now=" + v_now, "end=" + v_end, what};
}
}  // namespace

// The kelp pocket's pearl (6, 2), 4 away: its end is a certain trap, T1 = L = 4 (this turn's stop (6, 5) costs 0):
// vetoed. The open pearl (1, 6), 5 away, no enemy in view: 0 at both ends, taken. One DEBUG line per candidate
// scored, nearest first.
PT_TEST(pearl_enoptl__kelp_dead_end_is_vetoed_and_the_open_pearl_taken)
{
    config::DEBUG = true;
    mapping::Map m = pocket_board();
    const int trap = put_pearl(m, 6, 2);
    const int open = put_pearl(m, 1, 6);
    movement::TurnPlan plan;
    auto got = pearls::find_nearest_pearl(m, m.idx(6, 6), 1, body_at(m, UP_TO_POCKET), policy::NORMAL, &plan);
    CHECK_EQ(idx_of(got), open);
    CHECK_EQ(plan.steps.size(), 1u);
    CHECK_EQ(veto_map(), (Veto{{trap, 1 + R()}}));
    const std::vector<PyLogLine> want{pearl_line(1, "6,2", "0.000", "4.000", "veto"),
                                      pearl_line(1, "1,6", "0.000", "0.000", "take")};
    CHECK(checks::log == want);
}

// A 3-long dragon, head (5, 5); the pearl (5, 4) has a sure 2-long enemy head on its E side (6, 4). The end (L 4)
// is reached by that head at its own length (req 2, add 0): T2 = 4 - 2 = 2 exactly, and the threshold is >=: vetoed
// (only the end decides: this turn's stop is 0 here). Just above 2 the same pearl is taken.
PT_TEST(pearl_enoptl__end_a_shorter_enemy_reaches_is_vetoed_at_exactly_the_threshold)
{
    config::DEBUG = true;
    mapping::Map m = see_all(blank());
    m.my_team = 0;
    auto body = body_at(m, SOUTH_TAIL);
    const int p = put_pearl(m, 5, 4);
    sure_enemy(m, 6, 4, 2);
    CHECK(pearls::find_nearest_pearl(m, m.idx(5, 5), 1, body, policy::NORMAL) == std::nullopt);
    CHECK_EQ(veto_map(), (Veto{{p, 1 + R()}}));
    CHECK_EQ(checks::log.size(), 1u);
    if (!checks::log.empty()) {
        CHECK(checks::log[0][4] == PyLogItem{std::string("end=2.000")});
        CHECK(checks::log[0][5] == PyLogItem{std::string("veto")});
    }
    pearls::veto.clear();
    hp::PEARL_ENOPTL_MAX = std::nextafter(2.0, 3.0);
    CHECK_EQ(idx_of(pearls::find_nearest_pearl(m, m.idx(5, 5), 1, body, policy::NORMAL)), p);
    CHECK_EQ(veto_map(), Veto{});
}

namespace {
// 20 x 20 open board seen at round 1; a 5-long dragon (2 free steps) heading north, head (5, 10); the pearl (5, 6) 4
// steps N; a sure 2-long enemy head on (6, 8), next to (5, 8), this turn's stop. The end (5, 6) (L 6) is 3 steps
// from that head: req 4 > 2, sure: no threat.
struct StopBoard {
    mapping::Map m;
    std::vector<int> body;
    int head, pearl;
};
StopBoard stop_board()
{
    fresh_board();
    StopBoard b{see_all(blank(20, 20)), {}, 0, 0};
    b.m.my_team = 0;
    b.body = body_at(b.m, {{5, 14}, {5, 13}, {5, 12}, {5, 11}, {5, 10}});
    b.head = b.m.idx(5, 10);
    b.pearl = put_pearl(b.m, 5, 6);
    sure_enemy(b.m, 6, 8, 2);
    return b;
}
}  // namespace

// A multi-turn path whose stop this turn is next to a shorter enemy but whose end is safe: now_v = 5 - 2 = 3 >= 2,
// end_v = 0: skipped this turn, no veto, no plan.
PT_TEST(pearl_enoptl__stop_next_to_a_shorter_enemy_with_a_safe_end_is_skipped_not_vetoed)
{
    config::DEBUG = true;
    StopBoard b = stop_board();
    movement::TurnPlan plan;
    plan.steps = {W};
    CHECK(pearls::find_nearest_pearl(b.m, b.head, 1, b.body, policy::NORMAL, &plan) == std::nullopt);
    CHECK_EQ(plan.steps, std::vector<int>{W});
    CHECK_EQ(veto_map(), Veto{});
    const std::vector<PyLogLine> want{pearl_line(1, "5,6", "3.000", "0.000", "skip")};
    CHECK(checks::log == want);
}

// _enoptl_values on the same board: k = 2 (this turn's stop (5, 8)) gives (3, 0); k = 4 = the path's length (the
// pearl reached this turn) gives the end's value twice; k past the path the same.
PT_TEST(pearl_enoptl__values_now_and_end_and_one_state_when_reached)
{
    StopBoard b = stop_board();
    const std::vector<int> dirs{N, N, N, N};
    const std::vector<int> path = tiles(b.m, XYs{{5, 9}, {5, 8}, {5, 7}, {5, 6}});
    const auto two = pearls::_enoptl_values(b.m, b.body, b.head, path, dirs, 2, 1, policy::NORMAL);
    CHECK(std::abs(two.first - 3.0) < 1e-9 && std::abs(two.second) < 1e-9);
    const auto all = pearls::_enoptl_values(b.m, b.body, b.head, path, dirs, 4, 1, policy::NORMAL);
    CHECK(all.first == all.second && std::abs(all.second) < 1e-9);
    const auto past = pearls::_enoptl_values(b.m, b.body, b.head, path, dirs, 9, 1, policy::NORMAL);
    CHECK(past == all);
}

// The queen keeps today's rules: on the board where a 3-long normal dragon takes the corridor pearl (8, 5) by ENOPTL
// (stop 0.85, end 1.267), her first step into the unseen corridor fails R2 (fog under QUEEN_FOG_TILES): vetoed, and
// no PEARL enoptl line is written.
PT_TEST(pearl_enoptl__queen_keeps_todays_rules)
{
    config::DEBUG = true;
    mapping::Map m = room_and_corridor();
    const int fog = put_pearl(m, 8, 5);
    CHECK_EQ(idx_of(near(m, m.idx(5, 5), 1, body_at(m, {{3, 5}, {4, 5}, {5, 5}}))), fog);
    CHECK_EQ(veto_map(), Veto{});
    checks::log.clear();
    fresh_board();
    mapping::Map q = room_and_corridor();
    put_pearl(q, 8, 5);
    CHECK(pearls::find_nearest_pearl(q, q.idx(5, 5), 1, body_at(q, {{3, 5}, {4, 5}, {5, 5}}), policy::QUEEN)
          == std::nullopt);
    CHECK_EQ(veto_map(), (Veto{{fog, 1 + R()}}));
    CHECK(checks::log.empty());
}
