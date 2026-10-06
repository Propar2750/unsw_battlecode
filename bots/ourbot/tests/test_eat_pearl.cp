// Hand tests for spec docs/specs/2026-10-05-eat-pearl-45.md (issue #45): every check that simulates our body after
// a move keeps the tail for every pearl the move eats. safety::body_after grows the body once per probable pearl on
// the path (arrival round now - 1 + step); explore's first-step check, fallback's _pick and probable's greedy step
// eat a pearl on the step; find_nearest_pearl counts every pearl on its path.
//
// Ring board (one-step checks): a 1-wide 12-tile loop carved out of kelp, our 10-long body on it clockwise, head
// (2, 5) with its only free step N onto (2, 4); two free tiles. A plain step leaves the tail free to follow round
// the loop (ROOM); eating on (2, 4) keeps the tail, leaving one free tile, too few to follow the trail (DEAD_END).
// Under ROOM_TILES (40), so the trail is the only way to ROOM.
#include "actions.hpp"
#include "check.hh"
#include "explorer.hpp"
#include "fallback.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "pearls.hpp"
#include "policy.hpp"
#include "probable.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"

using namespace pt;

namespace {
using V = std::vector<int>;
using XYs = std::vector<std::pair<int, int>>;

// Tiles on the border of a size x size square, clockwise from the top left (as pt_safety's ring).
XYs ring(int x0, int y0, int size)
{
    XYs out;
    for (int i = 0; i < size; ++i) out.push_back({x0 + i, y0});
    for (int i = 1; i < size; ++i) out.push_back({x0 + size - 1, y0 + i});
    for (int i = size - 2; i >= 0; --i) out.push_back({x0 + i, y0 + size - 1});
    for (int i = size - 2; i > 0; --i) out.push_back({x0, y0 + i});
    return out;
}

struct Ring {
    mapping::Map m;
    V body;   // tail first
    int head;
};

// The ring board on a w x h map seen in round now: ring(2, 2, 4), body r[0..9] (head r[9] = (2, 5)), free r[10] =
// (2, 4) (N of the head) and r[11]; a pearl on (2, 4) if pearl.
Ring ring_board(bool pearl, int w = 12, int h = 12, int now = 1)
{
    mapping::Map m = blank(w, h, now);
    const XYs r = ring(2, 2, 4);
    carve(m, r);
    V body = tiles(m, XYs(r.begin(), r.begin() + 10));
    stamp_self(m, body);
    if (pearl) put_pearl(m, 2, 4);
    const int head = m.idx(2, 5);
    return Ring{std::move(m), std::move(body), head};
}
}  // namespace

// --- safety::body_after ---

PT_TEST(eat_pearl__body_after_no_pearls_keeps_length)
{
    mapping::Map m = blank();
    const V body = tiles(m, {{1, 5}, {2, 5}, {3, 5}});
    const V path = tiles(m, {{4, 5}, {5, 5}});
    CHECK_EQ(safety::body_after(m, body, path, 1), tiles(m, {{3, 5}, {4, 5}, {5, 5}}));   // the tail moves
}

PT_TEST(eat_pearl__body_after_one_pearl_mid_path_grows_by_one)
{
    mapping::Map m = blank();
    put_pearl(m, 4, 5);
    const V body = tiles(m, {{1, 5}, {2, 5}, {3, 5}});
    const V path = tiles(m, {{4, 5}, {5, 5}, {6, 5}});
    CHECK_EQ(safety::body_after(m, body, path, 1), tiles(m, {{3, 5}, {4, 5}, {5, 5}, {6, 5}}));
}

PT_TEST(eat_pearl__body_after_two_pearls_grow_by_two)
{
    mapping::Map m = blank();
    put_pearl(m, 4, 5);
    put_pearl(m, 6, 5);
    const V body = tiles(m, {{1, 5}, {2, 5}, {3, 5}});
    const V path = tiles(m, {{4, 5}, {5, 5}, {6, 5}});
    CHECK_EQ(safety::body_after(m, body, path, 1), tiles(m, {{2, 5}, {3, 5}, {4, 5}, {5, 5}, {6, 5}}));
}

PT_TEST(eat_pearl__body_after_timer_pearl_counts_only_if_probable_at_arrival)
{
    // step 3 arrives on (6, 5) in round now - 1 + 3 = 7 (last_seen 5, before either spawn round)
    for (const auto& [spawn, grows] : std::vector<std::pair<int, bool>>{{7, true}, {6, true}, {8, false}}) {
        mapping::Map m = blank(12, 12, 5);
        put_spawn(m, 6, 5, spawn);
        const V body = tiles(m, {{1, 5}, {2, 5}, {3, 5}});
        const V path = tiles(m, {{4, 5}, {5, 5}, {6, 5}});
        const V want = grows ? tiles(m, {{3, 5}, {4, 5}, {5, 5}, {6, 5}}) : tiles(m, {{4, 5}, {5, 5}, {6, 5}});
        CHECK_EQ(safety::body_after(m, body, path, 5), want);
    }
}

PT_TEST(eat_pearl__body_after_empty_path_is_the_body)
{
    mapping::Map m = blank();
    put_pearl(m, 3, 5);   // the head's own tile: no step, nothing eaten
    const V body = tiles(m, {{1, 5}, {2, 5}, {3, 5}});
    CHECK_EQ(safety::body_after(m, body, {}, 1), body);
}

PT_TEST(eat_pearl__body_after_empty_body_keeps_one_tile_per_pearl)
{
    // no body: the result is the last (pearls eaten) path tiles
    mapping::Map m = blank();
    put_pearl(m, 5, 5);
    CHECK_EQ(safety::body_after(m, {}, tiles(m, {{4, 5}, {5, 5}, {6, 5}}), 1), tiles(m, {{6, 5}}));
    CHECK_EQ(safety::body_after(m, {}, {}, 1), V{});
}

// --- one-step room checks eat a pearl on the step ---

PT_TEST(eat_pearl__ring_board_room_hinges_on_the_pearl)
{
    // the board itself: plain step ROOM, eating DEAD_END
    Ring b = ring_board(false);
    const V step = tiles(b.m, {{2, 4}});
    CHECK_EQ(b.m.nbr[static_cast<std::size_t>(b.head * 4 + N)], step[0]);
    CHECK_EQ(safety::safe_check(b.m, b.body, step, 1, false, checks::Room::R1, policy::NORMAL), safety::ROOM);
    CHECK_EQ(safety::safe_check(b.m, b.body, step, 1, true, checks::Room::R1, policy::NORMAL), safety::DEAD_END);
}

PT_TEST(eat_pearl__explore_step_onto_a_pearl_is_a_dead_end)
{
    Ring b = ring_board(true);
    CHECK_EQ(explorer::_refusal(b.m, b.body, b.head, N, 1, policy::NORMAL), explorer::STEP_DEAD_END);
    Ring c = ring_board(false);
    CHECK_EQ(explorer::_refusal(c.m, c.body, c.head, N, 1, policy::NORMAL), explorer::STEP_OK);
}

PT_TEST(eat_pearl__fallback_step_onto_a_pearl_is_not_room)
{
    Ring b = ring_board(true);
    CHECK_EQ(fallback::_pick(b.m, b.body, b.head, 1, {N}, policy::NORMAL), std::make_tuple(N, safety::DEAD_END));
    Ring c = ring_board(false);
    CHECK_EQ(fallback::_pick(c.m, c.body, c.head, 1, {N}, policy::NORMAL), std::make_tuple(N, safety::ROOM));
}

PT_TEST(eat_pearl__probable_greedy_skips_a_step_onto_a_pearl)
{
    // a probable target at (2, 25) on a 30 x 30 map: N (2, 4) is the only step closer by torus distance; node_cap 1
    // makes A* TOO_COSTLY, so act() takes the greedy step
    const int now = 100;
    for (bool pearl : {true, false}) {
        pt::reset();
        Ring b = ring_board(pearl, 30, 30, now);
        FakeCt ct(30, 30, {2, 5}, 10, 5);
        probable::target = b.m.idx(2, 25);
        probable::node_cap = 1;
        const bool sent = probable::act(ct, b.m, b.body, b.head, now);
        CHECK_EQ(sent, !pearl);
        CHECK(actions::take() == (pearl ? std::nullopt : std::optional<actions::Action>(move_action({D::NORTH}))));
    }
}

// --- find_nearest_pearl counts every pearl on the path ---

PT_TEST(eat_pearl__nearest_pearl_path_through_a_claimed_pearl_is_vetoed)
{
    // ring(2, 2, 4) with a 9-long body r[0..8], head r[8] = (3, 5); free r[9] = (2, 5), r[10] = (2, 4), r[11]. The
    // target (2, 4) is 2 steps W, N, through (2, 5). Eating one pearl leaves 2 free tiles (ROOM, the trail); eating
    // both leaves 1 (DEAD_END).
    const int now = 1;
    for (bool skipped : {true, false}) {
        pt::reset();
        mapping::Map m = blank(12, 12, now);
        const XYs r = ring(2, 2, 4);
        carve(m, r);
        const V body = tiles(m, XYs(r.begin(), r.begin() + 9));
        stamp_self(m, body);
        const int head = m.idx(3, 5);
        const int target = put_pearl(m, 2, 4);
        if (skipped) {
            const int p = put_pearl(m, 2, 5);
            pearls::claimed.set(p, now);   // an ally's: never a candidate, but walking over it eats it
        }
        const pearls::PearlResult res = pearls::find_nearest_pearl(m, head, now, body, policy::NORMAL);
        if (skipped) {
            CHECK(res == std::nullopt);
            CHECK(pearls::veto.contains(target) && pearls::veto.get(target) == now + hp::PEARL_VETO_ROUNDS);
        } else {
            CHECK(res == std::make_optional(std::make_tuple(target, 2, std::vector<int>{W, N})));
            CHECK(!pearls::veto.contains(target));
        }
    }
}
