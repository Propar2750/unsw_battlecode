// Tests for fogclusters.cpp (spec docs/specs/2026-10-06-child-task.md §2, revision 2: fixed k = TASK_K on stride-2
// points; revision 3: the seed is the point nearest the map centre; spec 2026-10-07-child-task-memory: excluded
// boxes). Boards are a Map whose last_seen is set
// directly: every tile seen (round 0) except the fog tiles a test leaves at -1.
#include "check.hh"
#include "fogclusters.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "pt_fake.hh"
#include "symmetry.hpp"
#include <algorithm>

using namespace pt;

namespace {

using XYs = std::vector<std::pair<int, int>>;

// A w x h map, all seen except the tiles in fog.
mapping::Map board(int w, int h, const XYs& fog)
{
    mapping::Map m(w, h);
    std::fill(m.last_seen.begin(), m.last_seen.end(), 0);
    for (auto [x, y] : fog) m.last_seen[static_cast<std::size_t>(m.idx(x, y))] = -1;
    return m;
}

// The tiles of the rectangle x0..x1, y0..y1 (inclusive).
XYs rect(int x0, int y0, int x1, int y1)
{
    XYs r;
    for (int y = y0; y <= y1; ++y)
        for (int x = x0; x <= x1; ++x) r.push_back({x, y});
    return r;
}

XYs operator+(XYs a, const XYs& b)
{
    a.insert(a.end(), b.begin(), b.end());
    return a;
}

}  // namespace

PT_TEST(fogclusters__no_points_no_target)
{
    const mapping::Map m = board(10, 10, {});
    CHECK(fogclusters::points(m, -1).empty());
    const fogclusters::Target t = fogclusters::target(m, -1);
    CHECK_EQ(t.tile, -1);
    CHECK_EQ(t.k, 0);
}

PT_TEST(fogclusters__odd_x_or_odd_y_tiles_are_never_points)
{
    // fog on (1, 1), (3, 2), (2, 5): every one has an odd coordinate -> no points, no target
    const mapping::Map m = board(10, 10, {{1, 1}, {3, 2}, {2, 5}});
    CHECK(fogclusters::points(m, -1).empty());
    CHECK_EQ(fogclusters::target(m, -1).tile, -1);
    // a 3x3 fog block holds 4 stride-2 points only when it starts on even coordinates
    const mapping::Map b = board(10, 10, rect(2, 2, 4, 4));
    CHECK_EQ(fogclusters::points(b, -1), (std::vector<int>{b.idx(2, 2), b.idx(4, 2), b.idx(2, 4), b.idx(4, 4)}));
}

PT_TEST(fogclusters__one_point_is_the_target_with_k_one)
{
    const mapping::Map m = board(10, 10, {{6, 2}, {7, 2}});   // (7, 2) is odd: one point
    const fogclusters::Target t = fogclusters::target(m, -1);
    CHECK_EQ(t.tile, m.idx(6, 2));
    CHECK_EQ(t.k, 1);
}

PT_TEST(fogclusters__two_points_k_capped_at_two_and_the_tie_goes_to_cluster_zero)
{
    // k = min(3, 2) = 2: one point per cluster, sizes 1 and 1; cluster 0 is the point nearest the map centre (4, 4):
    // (2, 2) (8 away) beats (8, 2) (20 away)
    const mapping::Map m = board(10, 10, {{2, 2}, {8, 2}});
    const fogclusters::Target t = fogclusters::target(m, -1);
    CHECK_EQ(t.k, 2);
    CHECK_EQ(t.tile, m.idx(2, 2));
}

PT_TEST(fogclusters__three_blobs_target_in_the_biggest)
{
    // stride-2 points: 4 in each small blob, 9 in the big one (6x6 from (12, 20): x, y in {12, 14, 16} x {20, 22, 24})
    const mapping::Map m = board(30, 30, rect(0, 0, 3, 3) + rect(24, 0, 27, 3) + rect(12, 20, 17, 25));
    const fogclusters::Target t = fogclusters::target(m, -1);
    CHECK_EQ(t.k, 3);
    CHECK_EQ(t.tile, m.idx(14, 22));   // the big blob's centroid (14, 22) is a member
}

PT_TEST(fogclusters__snap_lands_on_a_member_when_the_centroid_is_not_one)
{
    // a hollow ring of stride-2 points round (6, 6): its centroid (6, 6) is seen; the nearest members are (6, 4),
    // (4, 6), (8, 6), (6, 8) at distance 4: the lowest index (6, 4)
    XYs ring;
    for (auto [x, y] : rect(4, 4, 8, 8))
        if (x == 4 || x == 8 || y == 4 || y == 8) ring.push_back({x, y});
    const mapping::Map m = board(14, 14, ring);
    hp::TASK_K = 1;
    const fogclusters::Target t = fogclusters::target(m, -1);
    CHECK_EQ(t.k, 1);
    CHECK_EQ(t.tile, m.idx(6, 4));
    CHECK_EQ(m.last_seen[static_cast<std::size_t>(t.tile)], -1);
}

PT_TEST(fogclusters__mirror_seen_tiles_are_excluded_once_resolved)
{
    // 11 wide: FLIP_LR maps x to 10 - x, so even stays even. Fog at (2, 2) and (8, 2) (mirrors of each other) and
    // (4, 6), whose mirror (6, 6) we saw.
    mapping::Map m = board(11, 11, {{2, 2}, {8, 2}, {4, 6}});
    CHECK_EQ(fogclusters::points(m, -1), (std::vector<int>{m.idx(2, 2), m.idx(8, 2), m.idx(4, 6)}));
    CHECK_EQ(fogclusters::points(m, symmetry::FLIP_LR), (std::vector<int>{m.idx(2, 2), m.idx(8, 2)}));
    // FLIP_TB maps y to 10 - y: (2, 2) -> (2, 8), (8, 2) -> (8, 8), (4, 6) -> (4, 4): all seen
    CHECK(fogclusters::points(m, symmetry::FLIP_TB).empty());
    CHECK_EQ(fogclusters::target(m, symmetry::FLIP_TB).tile, -1);
}

PT_TEST(fogclusters__kmeans_init_farthest_point_and_ties)
{
    // a row of 5 fog tiles x = 0..4 on y = 0 of a 10 x 3 map, called on all of them (kmeans takes any point list)
    const mapping::Map m = board(10, 3, rect(0, 0, 4, 0));
    const std::vector<int> pts{0, 1, 2, 3, 4};
    hp::TASK_KMEANS_ITERS = 1;   // one pass: centres are the means of the first assignment
    fogclusters::Run r = fogclusters::kmeans(m, pts, 2);
    // init: the point nearest the map centre (4, 1) is (4, 0); then the farthest from it, (0, 0). Assign: x = 0, 1 ->
    // cluster 1; x = 2 is a tie (4 vs 4): the lower cluster index 0
    CHECK_EQ(r.sizes, (std::vector<int>{3, 2}));
    CHECK_EQ(r.assign, (std::vector<int>{1, 1, 0, 0, 0}));
    CHECK(std::abs(r.cx[0] - 3.0) < 1e-9);
    CHECK(std::abs(r.cx[1] - 0.5) < 1e-9);
    r = fogclusters::kmeans(m, pts, 1);
    CHECK_EQ(r.sizes, (std::vector<int>{5}));
    CHECK(std::abs(r.sse - 10.0) < 1e-9);   // 4 + 1 + 0 + 1 + 4 round the mean x = 2
    // k out of range: an empty run
    CHECK(fogclusters::kmeans(m, pts, 0).cx.empty());
    CHECK(fogclusters::kmeans(m, pts, 6).cx.empty());
}

PT_TEST(fogclusters__lloyd_converges_from_a_bad_init)
{
    // two blobs of 3 on a row of a 20 x 3 map; the seed is the point nearest the centre (9, 1): (10, 0), so cluster 0
    // is the right blob
    const mapping::Map m = board(20, 3, rect(0, 0, 2, 0) + rect(10, 0, 12, 0));
    const std::vector<int> pts{0, 1, 2, 10, 11, 12};
    const fogclusters::Run r = fogclusters::kmeans(m, pts, 2);
    CHECK_EQ(r.assign, (std::vector<int>{1, 1, 1, 0, 0, 0}));
    CHECK(std::abs(r.cx[0] - 11.0) < 1e-9);
    CHECK(std::abs(r.cx[1] - 1.0) < 1e-9);
    CHECK(std::abs(r.sse - 4.0) < 1e-9);
}

PT_TEST(fogclusters__seed_is_the_point_nearest_the_map_centre_ties_to_the_lower_tile)
{
    // 22 x 22: centre (10, 10). Two equal blobs whose nearest points (8, 8) and (12, 12) are both 8 away: the seed is
    // the lower tile (8, 8), so cluster 0 is the upper-left blob and wins the size tie; its centroid (7, 7) snaps to
    // the lowest of its four equally near members, (6, 6)
    const mapping::Map m = board(22, 22, rect(6, 6, 9, 9) + rect(12, 12, 15, 15));
    hp::TASK_K = 2;
    const fogclusters::Target t = fogclusters::target(m, -1);
    CHECK_EQ(t.k, 2);
    CHECK_EQ(t.sizes, (std::vector<int>{4, 4}));
    CHECK_EQ(t.tile, m.idx(6, 6));
    // move the lower-right blob one step in: (12, 12) is no longer a point, (10, 10)... is: the seed is (10, 10)
    const mapping::Map n = board(22, 22, rect(6, 6, 9, 9) + rect(10, 10, 13, 13));
    const fogclusters::Run r = fogclusters::kmeans(n, fogclusters::points(n, -1), 2);
    CHECK(std::abs(r.cx[0] - 11.0) < 1e-9);   // cluster 0 grew round the centre seed
}

PT_TEST(fogclusters__biggest_cluster_tie_goes_to_the_lower_cluster_index)
{
    // two blobs of 4 stride-2 points; k = 2 (TASK_K 2); cluster 0 is the blob nearest the map centre (9, 9)
    const mapping::Map m = board(20, 20, rect(0, 0, 3, 3) + rect(14, 14, 17, 17));
    hp::TASK_K = 2;
    const std::vector<int> pts = fogclusters::points(m, -1);
    const fogclusters::Run r = fogclusters::kmeans(m, pts, 2);
    CHECK_EQ(r.sizes, (std::vector<int>{4, 4}));
    // centroid (15, 15): (14, 14), (16, 14), (14, 16), (16, 16) all 2 away: the lowest index (14, 14)
    CHECK_EQ(fogclusters::snap(m, pts, r, 0), m.idx(14, 14));
    CHECK_EQ(fogclusters::snap(m, pts, r, 1), m.idx(0, 0));
    CHECK_EQ(fogclusters::snap(m, pts, r, 2), -1);
    const fogclusters::Target t = fogclusters::target(m, -1);
    CHECK_EQ(t.k, 2);
    CHECK_EQ(t.tile, m.idx(14, 14));
}

PT_TEST(fogclusters__default_k_is_three_and_iters_ten)
{
    CHECK_EQ(hp::TASK_K, 3);
    CHECK_EQ(hp::TASK_KMEANS_ITERS, 10);
}

// ---- excluded boxes (spec 2026-10-07-child-task-memory §Boxes) ----

PT_TEST(fogclusters__box_is_eight_by_eight_from_minus_four_to_plus_three)
{
    CHECK_EQ(fogclusters::TASK_BOX, 8);
    const mapping::Map m = board(30, 30, {});
    const int c = m.idx(10, 12);
    int n = 0;
    for (int i = 0; i < m.n; ++i) n += fogclusters::in_box(m, c, i) ? 1 : 0;
    CHECK_EQ(n, 64);
    CHECK(fogclusters::in_box(m, c, m.idx(6, 8)));     // the top-left corner (cx - 4, cy - 4)
    CHECK(fogclusters::in_box(m, c, m.idx(13, 15)));   // the bottom-right corner (cx + 3, cy + 3)
    CHECK(!fogclusters::in_box(m, c, m.idx(5, 12)));   // cx - 5
    CHECK(!fogclusters::in_box(m, c, m.idx(14, 12)));  // cx + 4
    CHECK(!fogclusters::in_box(m, c, m.idx(10, 7)));   // cy - 5
    CHECK(!fogclusters::in_box(m, c, m.idx(10, 16)));  // cy + 4
    CHECK(!fogclusters::in_box(m, -1, c));             // no centre
    CHECK(!fogclusters::in_box(m, c, -1));
}

PT_TEST(fogclusters__box_is_clipped_at_the_map_edges_no_wrap)
{
    const mapping::Map m = board(12, 10, {});
    auto count = [&](int c) {
        int n = 0;
        for (int i = 0; i < m.n; ++i) n += fogclusters::in_box(m, c, i) ? 1 : 0;
        return n;
    };
    CHECK_EQ(count(m.idx(0, 0)), 4 * 4);     // x -4..3 -> 0..3, y -4..3 -> 0..3
    CHECK_EQ(count(m.idx(1, 1)), 5 * 5);     // x -3..4 -> 0..4, y -3..4 -> 0..4
    CHECK_EQ(count(m.idx(11, 9)), 5 * 5);    // x 7..14 -> 7..11, y 5..12 -> 5..9
    CHECK(!fogclusters::in_box(m, m.idx(1, 1), m.idx(11, 1)));   // x -3 would wrap to 9: no wrap
    CHECK(!fogclusters::in_box(m, m.idx(1, 1), m.idx(1, 9)));
    CHECK(!fogclusters::in_box(m, m.idx(11, 9), m.idx(0, 9)));   // x 12 would wrap to 0
}

PT_TEST(fogclusters__drop_boxed_removes_points_in_any_box)
{
    // points (stride 2) of a 20 x 20 fog-everywhere map: 100
    const mapping::Map m = board(20, 20, rect(0, 0, 19, 19));
    const std::vector<int> pts = fogclusters::points(m, -1);
    CHECK_EQ(pts.size(), std::size_t{100});
    CHECK_EQ(fogclusters::drop_boxed(m, pts, {}), pts);                 // no boxes: unchanged
    CHECK_EQ(fogclusters::drop_boxed(m, pts, {-1}), pts);               // a -1 centre is skipped
    // box((10, 10)) = x 6..13, y 6..13: even x, y in {6, 8, 10, 12}: 16 points gone
    const std::vector<int> one = fogclusters::drop_boxed(m, pts, {m.idx(10, 10)});
    CHECK_EQ(one.size(), std::size_t{84});
    for (int i : one) CHECK(!fogclusters::in_box(m, m.idx(10, 10), i));
    CHECK(std::is_sorted(one.begin(), one.end()));                      // order kept
    // the same box twice, and an overlapping box ((12, 10): x 8..15 adds x = 14 for 4 rows): a point drops once
    CHECK_EQ(fogclusters::drop_boxed(m, pts, {m.idx(10, 10), m.idx(10, 10)}).size(), std::size_t{84});
    CHECK_EQ(fogclusters::drop_boxed(m, pts, {m.idx(10, 10), m.idx(12, 10)}).size(), std::size_t{80});
}

PT_TEST(fogclusters__target_skips_boxed_fog_and_counts_points)
{
    // two fog blobs: 9 points round (14, 22) and 4 round (0, 0) .. (2, 2); boxing the big one sends the target
    // to the small one
    const mapping::Map m = board(30, 30, rect(0, 0, 3, 3) + rect(12, 20, 17, 25));
    fogclusters::Target t = fogclusters::target(m, -1);
    CHECK(fogclusters::in_box(m, m.idx(14, 22), t.tile));   // unboxed: in the big blob
    CHECK_EQ(t.before, 13);
    CHECK_EQ(t.after, 13);
    t = fogclusters::target(m, -1, {m.idx(14, 22)});   // box x 10..17, y 18..25: the whole big blob
    CHECK_EQ(t.before, 13);
    CHECK_EQ(t.after, 4);
    CHECK(t.tile >= 0);
    CHECK(!fogclusters::in_box(m, m.idx(14, 22), t.tile));
    CHECK(t.tile % m.w <= 2 && t.tile / m.w <= 2);
}

PT_TEST(fogclusters__every_point_boxed_no_target_and_no_fallback)
{
    const mapping::Map m = board(30, 30, rect(12, 20, 17, 25));
    const fogclusters::Target t = fogclusters::target(m, -1, {m.idx(14, 22)});
    CHECK_EQ(t.tile, -1);
    CHECK_EQ(t.k, 0);
    CHECK(t.sizes.empty());
    CHECK_EQ(t.before, 9);
    CHECK_EQ(t.after, 0);
    const fogclusters::Target none = fogclusters::target(board(10, 10, {}), -1, {0});   // no points at all
    CHECK_EQ(none.tile, -1);
    CHECK_EQ(none.before, 0);
    CHECK_EQ(none.after, 0);
}
