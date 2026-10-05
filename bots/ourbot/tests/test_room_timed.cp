// Hand tests for the room check with timed bodies (docs/specs/2026-10-05-room-timed-bodies.md §4): with
// pathfinding::Search's timed_bodies on, another dragon's cell (a wall by the max_age rule) is enterable at depth t
// when vacate != 0 and now + t >= vacate + hp::BODY_VACATE_SLACK. safety::_room_search turns it on for max_age 0
// (_raw, safe_check). Boards: 16x16 seen at NOW, a 1-wide corridor on row 3 carved out of kelp (every edge
// written, so nothing is unseen), Map::vacate set by hand as bodytrack would (tail now + 1, segment k from the
// tail now + 1 + k).
#include "check.hh"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"
#include <utility>
#include <vector>

namespace {
constexpr int NOW = 300;
constexpr int OTHER = 7;                                    // the other dragon's id

std::size_t u(int i) { return static_cast<std::size_t>(i); }

// A fresh board: the turn caches cleared (they are keyed by Map address and round).
mapping::Map corridor(const std::vector<std::pair<int, int>>& extra = {})
{
    safety::clear_cache();
    pathfinding::clear_cache();
    std::vector<std::pair<int, int>> open;
    for (int x = 1; x <= 10; ++x) open.push_back({x, 3});
    open.insert(open.end(), extra.begin(), extra.end());
    return pt::carve(pt::blank(16, 16, NOW), open);
}
// A dragon part of OTHER at (x, y) seen this round, vacate round v (0 = no label).
void part(mapping::Map& m, int x, int y, int v, bool head = false)
{
    const int i = m.idx(x, y);
    m.occ[u(i)] = static_cast<int>(mapping::pack_occ(1, head ? 1 : 0, mapping::E, OTHER));
    m.vacate[u(i)] = v;
    m.vacate_id[u(i)] = v != 0 ? OTHER : 0;
}
// A Search from (x, 3) over our real body (none on the board: self_seq is all -1), run to the end.
pathfinding::Search run_from(const mapping::Map& m, int x, bool timed)
{
    pathfinding::Search s(m, m.idx(x, 3), NOW, 0, nullptr, false, nullptr, true, timed);
    s.run();
    return s;
}
// The depth a run Search reached idx at, -1 if it didn't.
int depth(const pathfinding::Search& s, int idx) { return s.reached(idx) ? s.dist.get(idx) : -1; }
}  // namespace

// The rule cell by cell: one labelled dragon cell X at (8, 3), the start t steps west of it, the label vacate =
// NOW + v. X is reached exactly when NOW + t >= vacate + 1 (slack 1), and then at depth t; the tile behind it too.
TEST(room_timed_search_opens_a_labelled_cell_at_vacate_plus_slack)
{
    pt::HpGuard g;
    CHECK_EQ(hp::BODY_VACATE_SLACK, 1);
    for (int v = 1; v <= 4; ++v) {
        for (int t = 1; t <= 6; ++t) {
            mapping::Map m = corridor();
            part(m, 8, 3, NOW + v);
            const pathfinding::Search s = run_from(m, 8 - t, true);
            const int x = m.idx(8, 3);
            const bool want = NOW + t >= NOW + v + 1;
            CHECK_EQ(s.reached(x), want);
            if (want) {
                CHECK_EQ(depth(s, x), t);
                CHECK(s.reached(m.idx(9, 3)));
            } else {
                CHECK(!s.reached(m.idx(9, 3)));
            }
        }
    }
}

// A whole body as bodytrack labels it: tail (5, 3) now + 1, then (6, 3) now + 2, head (7, 3) now + 3, heading
// away from us. From (3, 3) the tail is depth 2 (opens: NOW + 2 >= NOW + 1 + 1), segment k at depth k + 2
// (NOW + 2 + k >= NOW + 1 + k + 1): the corridor beyond is reached. From (4, 3) the tail is depth 1: a wall.
TEST(room_timed_search_tail_at_depth_two_segment_k_at_depth_k_plus_two)
{
    mapping::Map m = corridor();
    part(m, 5, 3, NOW + 1);
    part(m, 6, 3, NOW + 2);
    part(m, 7, 3, NOW + 3, true);
    const pathfinding::Search s = run_from(m, 3, true);
    CHECK_EQ(depth(s, m.idx(5, 3)), 2);
    CHECK_EQ(depth(s, m.idx(6, 3)), 3);
    CHECK_EQ(depth(s, m.idx(7, 3)), 4);
    CHECK(s.reached(m.idx(10, 3)));
    const pathfinding::Search s1 = run_from(m, 4, true);
    CHECK(!s1.reached(m.idx(5, 3)));
    CHECK_EQ(s1.order.size(), static_cast<std::size_t>(4));     // (4, 3) and the dead end (1..3, 3)
}

// vacate == 0 (no label) is a wall at every depth with the flag on, as today.
TEST(room_timed_search_unlabelled_dragon_cell_is_still_a_wall)
{
    mapping::Map m = corridor();
    part(m, 8, 3, 0);
    for (int t = 1; t <= 6; ++t) {
        const pathfinding::Search s = run_from(m, 8 - t, true);
        CHECK(!s.reached(m.idx(8, 3)));
        CHECK(!s.reached(m.idx(9, 3)));
    }
}

// Slack 0: the tail (now + 1) opens at depth 1; slack 2: only at depth 3. hp restored by the guard.
TEST(room_timed_search_slack_zero_one_two)
{
    pt::HpGuard g;
    mapping::Map m = corridor();
    part(m, 8, 3, NOW + 1);
    for (int slack = 0; slack <= 2; ++slack) {
        hp::BODY_VACATE_SLACK = slack;
        for (int t = 1; t <= 4; ++t) {
            const pathfinding::Search s = run_from(m, 8 - t, true);
            CHECK_EQ(s.reached(m.idx(8, 3)), t >= 1 + slack);
        }
    }
}

// Flag off (the default, and the constructor's default): labels change nothing, the cell is a wall. The cached
// bfs() never sets the flag. A dragon cell not seen this round never blocked and still doesn't (label or not).
TEST(room_timed_search_flag_off_is_the_old_result)
{
    mapping::Map m = corridor();
    part(m, 8, 3, NOW + 1);
    for (int t = 1; t <= 6; ++t) {
        CHECK(!run_from(m, 8 - t, false).reached(m.idx(8, 3)));
        pathfinding::Search d(m, m.idx(8 - t, 3), NOW);
        CHECK(!d.timed_bodies);
        d.run();
        CHECK(!d.reached(m.idx(8, 3)));
    }
    pathfinding::clear_cache();
    const auto c = pathfinding::bfs(m, m.idx(3, 3), NOW);
    CHECK(!c->timed_bodies);
    CHECK(!c->reached(m.idx(8, 3)));
    mapping::Map old = corridor();
    part(old, 8, 3, 0);
    old.last_seen[u(old.idx(8, 3))] = NOW - 1;             // out of view: max_age 0 never blocked it
    CHECK(run_from(old, 7, false).reached(old.idx(8, 3)));
    CHECK(run_from(old, 7, true).reached(old.idx(8, 3)));
}

// Opened cells count toward the room goal like any tile: a goal counting every call sees X and the tiles past it.
TEST(room_timed_search_opened_cells_count_toward_the_goal)
{
    mapping::Map m = corridor();
    part(m, 8, 3, NOW + 1);
    int calls = 0;
    pathfinding::Search s(m, m.idx(5, 3), NOW, 0, nullptr, false, nullptr, true, true);
    s.run([&calls](int, int) { return ++calls >= 100; });
    CHECK_EQ(calls, 9);                                     // (1..10, 3) minus the start
    CHECK_EQ(s.found, -1);
}

// --- safety: _raw / safe_check on a corridor whose way out another dragon boxes ---
// Corridor (1..10, 3) then the big area. Our final body (2, 3) -> (3, 3) heading E (tail first), the other dragon
// tail (5, 3), (6, 3), head (7, 3), heading E. Need = max(40, 2 + 10) = 40 tiles; the corridor alone gives 7.
namespace {
// The big open area east of the corridor's end (x 11..14, y 1..14: 56 tiles), joined at (10, 3).
std::vector<std::pair<int, int>> big_area()
{
    std::vector<std::pair<int, int>> a;
    for (int x = 11; x <= 14; ++x)
        for (int y = 1; y <= 14; ++y) a.push_back({x, y});
    return a;
}
mapping::Map boxed(int v_tail)
{
    mapping::Map m = corridor(big_area());
    part(m, 5, 3, v_tail == 0 ? 0 : v_tail);
    part(m, 6, 3, v_tail == 0 ? 0 : v_tail + 1);
    part(m, 7, 3, v_tail == 0 ? 0 : v_tail + 2, true);
    return m;
}
}  // namespace

// No labels: the body is a wall, NO_WAY_BACK. Labels (tail NOW + 1): the tail is depth 2 from (3, 3), every
// segment opens in time, ROOM. Labels one round later (tail NOW + 2): the tail is still a wall when the search
// passes it at depth 2, NO_WAY_BACK.
TEST(room_timed_raw_no_labels_labels_in_time_labels_too_late)
{
    const std::vector<int> body = pt::tiles(boxed(0), {{2, 3}, {3, 3}});
    {
        mapping::Map m = boxed(0);
        CHECK_EQ(std::get<0>(safety::_raw(m, body, NOW, policy::NORMAL)), safety::NO_WAY_BACK);
        CHECK_EQ(std::get<0>(safety::_raw(m, body, NOW, policy::QUEEN)), safety::NO_WAY_BACK);
    }
    {
        mapping::Map m = boxed(NOW + 1);
        const auto [code, count] = safety::_raw(m, body, NOW, policy::NORMAL);
        CHECK_EQ(code, safety::ROOM);
        CHECK_EQ(count, 40);
        CHECK_EQ(std::get<0>(safety::_raw(m, body, NOW, policy::QUEEN)), safety::ROOM);
    }
    {
        mapping::Map m = boxed(NOW + 2);
        CHECK_EQ(std::get<0>(safety::_raw(m, body, NOW, policy::NORMAL)), safety::NO_WAY_BACK);
    }
}

// The same through safe_check (body + path): body (1, 3) -> (2, 3), path (3, 3), no eat: the final body is
// (2, 3) -> (3, 3) as above. Slack 2 makes the in-time labels too late (tail opens at depth 3, passed at 2).
TEST(room_timed_safe_check_follows_the_labels_and_the_slack)
{
    pt::HpGuard g;
    const std::vector<int> body = pt::tiles(boxed(0), {{1, 3}, {2, 3}});
    const std::vector<int> path = pt::tiles(boxed(0), {{3, 3}});
    {
        mapping::Map m = boxed(0);
        CHECK_EQ(safety::safe_check(m, body, path, NOW, false, policy::NORMAL), safety::NO_WAY_BACK);
    }
    {
        mapping::Map m = boxed(NOW + 1);
        CHECK_EQ(safety::safe_check(m, body, path, NOW, false, policy::NORMAL), safety::ROOM);
    }
    hp::BODY_VACATE_SLACK = 2;
    {
        mapping::Map m = boxed(NOW + 1);
        CHECK_EQ(safety::safe_check(m, body, path, NOW, false, policy::NORMAL), safety::NO_WAY_BACK);
    }
}

// escape_check (max_age -1: other dragons never block) is unchanged by labels: the child's first step is the
// other dragon's tail (5, 3) and the room beyond is reached either way.
TEST(room_timed_escape_check_unchanged)
{
    const std::vector<int> fin = pt::tiles(boxed(0), {{4, 3}, {3, 3}, {2, 3}, {1, 3}});
    mapping::Map a = boxed(0);
    const bool without = safety::escape_check(a, fin, NOW, policy::NORMAL);
    mapping::Map b = boxed(NOW + 1);
    const bool with = safety::escape_check(b, fin, NOW, policy::NORMAL);
    CHECK(without);
    CHECK_EQ(with, without);
    mapping::Map c = boxed(0);                              // _room_search at max_age -1 directly, labels or not
    const pathfinding::VirtualBody vb(pt::tiles(c, {{2, 3}, {3, 3}}));
    const auto r0 = safety::_room_search(c, vb, c.idx(3, 3), NOW, -1, 40, true);
    mapping::Map d = boxed(NOW + 5);
    safety::clear_cache();
    const auto r1 = safety::_room_search(d, vb, d.idx(3, 3), NOW, -1, 40, true);
    CHECK(r0 == r1);
    CHECK_EQ(std::get<0>(r0), safety::ROOM);
}
