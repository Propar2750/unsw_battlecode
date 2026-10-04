// Port of v22 tests/test_pearl_veto.py (13 tests; 13 ported, 0 not ported: see NOT_PORTED).
#include "check.hh"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "pearls.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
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
    const int trap = put_pearl(m, 6, 2);   // 4 away, inside the pocket: NO_WAY_BACK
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

PT_TEST(pearl_veto__test_unknown_no_path_candidate_is_not_vetoed)
{
    mapping::Map m = room_and_corridor();
    put_pearl(m, 8, 5);   // 3 away, only exit unseen: UNKNOWN_NO_PATH
    const int room = put_pearl(m, 5, 9);   // 4 away, in the seen room
    auto got = near(m, m.idx(5, 5), 1, body_at(m, {{3, 5}, {4, 5}, {5, 5}}));
    CHECK_EQ(idx_of(got), room);
    CHECK_EQ(veto_map(), (Veto{}));
}

PT_TEST(pearl_veto__test_unknown_first_step_check_never_vetoes)
{
    // taken by its first step, and refused by its first step: neither writes the veto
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
        CHECK(near(m, m.idx(5, 5), 1, body_at(m, {{3, 5}, {4, 5}, {5, 5}})) == std::nullopt);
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
    CHECK(remembered(m, m.idx(5, 5), 12, body) == std::nullopt);   // now == expiry: still vetoed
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
    // turn 1: head (6, 6), the pocket pearl is 4 away; the near search rates it NO_WAY_BACK
    {
        auto [m, trap, outside] = stripes_like();
        std::vector<int> body = body_at(m, UP_TO_POCKET);
        CHECK(near(m, m.idx(6, 6), 10, body) == std::nullopt);
        CHECK_EQ(veto_map(), (Veto{{trap, 10 + R()}}));
    }
    // turn 2: three steps back, head (6, 11): the pocket pearl is 9 away, the outside one 10
    auto [m, trap, outside] = stripes_like();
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
    // turn 1: at the mouth the first step S into the corridor is NO_WAY_BACK
    {
        mapping::Map m = corridor_board();
        const int trap = put_pearl(m, 10, 18);
        CHECK(near(m, m.idx(10, 9), 10, body_at(m, AT_MOUTH)) == std::nullopt);   // 9 away: never judged there
        CHECK(remembered(m, m.idx(10, 9), 10, body_at(m, AT_MOUTH)) == std::nullopt);
        CHECK_EQ(veto_map(), (Veto{{trap, 10 + R()}}));
    }
    // turn 2: one step back, head (9, 9): the first step E passes, but the pearl is vetoed
    mapping::Map m = corridor_board();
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
