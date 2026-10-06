// Tests for fogclusters.cpp (spec docs/specs/2026-10-06-child-task.md §2). Boards are a Map whose last_seen is set
// directly: every tile seen (round 0) except the fog tiles a test leaves at -1.
#include "check.hh"
#include "fogclusters.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "pt_fake.hh"
#include "symmetry.hpp"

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
    const fogclusters::Target t = fogclusters::target(m, m.idx(5, 5), -1);
    CHECK_EQ(t.tile, -1);
    CHECK_EQ(t.k, 0);
}

PT_TEST(fogclusters__one_point_is_the_target)
{
    const mapping::Map m = board(10, 10, {{7, 2}});
    const fogclusters::Target t = fogclusters::target(m, m.idx(0, 0), -1);
    CHECK_EQ(t.tile, m.idx(7, 2));
    CHECK_EQ(t.k, 1);
}

PT_TEST(fogclusters__two_points_kmax_two_gives_k_one_and_the_lower_tile_on_a_tie)
{
    // kmax = 2 -> k = 1; the centroid (5, 2) is equally far from both: the lower tile index wins
    const mapping::Map m = board(10, 10, {{3, 2}, {7, 2}});
    const fogclusters::Target t = fogclusters::target(m, m.idx(9, 9), -1);
    CHECK_EQ(t.k, 1);
    CHECK_EQ(t.tile, m.idx(3, 2));
}

PT_TEST(fogclusters__two_far_blobs_k_two_target_in_the_bigger_one)
{
    // a 3x3 blob round (3, 3) and a 2x2 blob far away; start next to the small one (it gets centre 0)
    const mapping::Map m = board(20, 20, rect(2, 2, 4, 4) + rect(15, 15, 16, 16));
    const fogclusters::Target t = fogclusters::target(m, m.idx(16, 17), -1);
    CHECK_EQ(t.k, 2);
    CHECK_EQ(t.tile, m.idx(3, 3));
}

PT_TEST(fogclusters__three_blobs_k_three_target_in_the_biggest)
{
    const mapping::Map m = board(30, 30, rect(1, 1, 3, 3) + rect(25, 1, 27, 3) + rect(12, 22, 15, 25));
    const fogclusters::Target t = fogclusters::target(m, m.idx(0, 0), -1);
    CHECK_EQ(t.k, 3);
    // the 4x4 blob's centroid (13.5, 23.5) is equally far from 4 tiles: the lowest index (13, 23)
    CHECK_EQ(t.tile, m.idx(13, 23));
}

PT_TEST(fogclusters__snap_lands_on_a_member_when_the_centroid_is_not_one)
{
    // a hollow 5x5 ring: its centroid (5, 5) is a seen tile; the target is a ring tile, the nearest with the lowest
    // index: (5, 3)
    XYs ring;
    for (auto [x, y] : rect(3, 3, 7, 7))
        if (x == 3 || x == 7 || y == 3 || y == 7) ring.push_back({x, y});
    const mapping::Map m = board(12, 12, ring);
    hp::TASK_KMAX = 1;
    const fogclusters::Target t = fogclusters::target(m, m.idx(0, 0), -1);
    CHECK_EQ(t.k, 1);
    CHECK_EQ(t.tile, m.idx(5, 3));
    CHECK_EQ(m.last_seen[static_cast<std::size_t>(t.tile)], -1);
}

PT_TEST(fogclusters__mirror_seen_tiles_are_excluded_once_resolved)
{
    // fog at (1, 1) and (8, 1); under FLIP_LR (1, 1) mirrors to (8, 1) and both are fog, (2, 5) mirrors to (7, 5)
    // which we saw
    mapping::Map m = board(10, 10, {{1, 1}, {8, 1}, {2, 5}});
    CHECK_EQ(fogclusters::points(m, -1), (std::vector<int>{m.idx(1, 1), m.idx(8, 1), m.idx(2, 5)}));
    CHECK_EQ(fogclusters::points(m, symmetry::FLIP_LR), (std::vector<int>{m.idx(1, 1), m.idx(8, 1)}));
    // under FLIP_TB (2, 5) mirrors to (2, 4), seen; (1, 1) to (1, 8), seen; (8, 1) to (8, 8), seen
    CHECK(fogclusters::points(m, symmetry::FLIP_TB).empty());
    CHECK_EQ(fogclusters::target(m, 0, symmetry::FLIP_TB).tile, -1);
}

PT_TEST(fogclusters__kmeans_init_farthest_point_and_ties)
{
    // a row of 5 fog tiles x = 0..4 on y = 0; start at x = 2: centre 0 = (2, 0)
    const mapping::Map m = board(10, 3, rect(0, 0, 4, 0));
    const std::vector<int> pts = fogclusters::points(m, -1);
    hp::TASK_KMEANS_ITERS = 1;   // one pass: centres are the means of the first assignment
    fogclusters::Run r = fogclusters::kmeans(m, pts, 2, m.idx(2, 2));
    // init: (2, 0), then the farthest is x = 0 or 4 (both 4 away): the lower index (0, 0). Assign: x = 0, 1 ->
    // cluster 1 (x = 1 is a tie 1 vs 1: the lower cluster index 0 wins), so cluster 1 = {0}, cluster 0 = {1, 2, 3, 4}
    CHECK_EQ(r.sizes, (std::vector<int>{4, 1}));
    CHECK_EQ(r.assign, (std::vector<int>{1, 0, 0, 0, 0}));
    CHECK(std::abs(r.cx[0] - 2.5) < 1e-9);
    CHECK(std::abs(r.cx[1] - 0.0) < 1e-9);
    // start < 0: centre 0 is the first point
    r = fogclusters::kmeans(m, pts, 1, -1);
    CHECK_EQ(r.sizes, (std::vector<int>{5}));
    CHECK(std::abs(r.sse - 10.0) < 1e-9);   // 4 + 1 + 0 + 1 + 4 round the mean x = 2
    // k out of range: an empty run
    CHECK(fogclusters::kmeans(m, pts, 0, 0).cx.empty());
    CHECK(fogclusters::kmeans(m, pts, 6, 0).cx.empty());
}

PT_TEST(fogclusters__lloyd_converges_from_a_bad_init)
{
    // two blobs of 3 on a row; with enough passes the clusters are the blobs whatever the init
    const mapping::Map m = board(20, 3, rect(0, 0, 2, 0) + rect(10, 0, 12, 0));
    const fogclusters::Run r = fogclusters::kmeans(m, fogclusters::points(m, -1), 2, m.idx(1, 0));
    CHECK_EQ(r.assign, (std::vector<int>{0, 0, 0, 1, 1, 1}));
    CHECK(std::abs(r.cx[0] - 1.0) < 1e-9);
    CHECK(std::abs(r.cx[1] - 11.0) < 1e-9);
    CHECK(std::abs(r.sse - 4.0) < 1e-9);
}

PT_TEST(fogclusters__biggest_cluster_tie_goes_to_the_lower_cluster_index)
{
    // two blobs of 4: cluster 0 is the one nearest start
    const mapping::Map m = board(20, 20, rect(1, 1, 2, 2) + rect(15, 15, 16, 16));
    hp::TASK_KMAX = 2;   // kmax 2 -> k = 1 by the elbow: test the tie through kmeans + snap instead
    const std::vector<int> pts = fogclusters::points(m, -1);
    const fogclusters::Run r = fogclusters::kmeans(m, pts, 2, m.idx(19, 19));
    CHECK_EQ(r.sizes, (std::vector<int>{4, 4}));
    CHECK_EQ(fogclusters::snap(m, pts, r, 0), m.idx(15, 15));   // centre 0 = near start; snap tie: lowest index
    CHECK_EQ(fogclusters::snap(m, pts, r, 1), m.idx(1, 1));
    CHECK_EQ(fogclusters::snap(m, pts, r, 2), -1);
    // with kmax 5 the elbow picks 2 and the tie of sizes goes to cluster 0 (the blob nearest start)
    hp::TASK_KMAX = 5;
    const fogclusters::Target t = fogclusters::target(m, m.idx(19, 19), -1);
    CHECK_EQ(t.k, 2);
    CHECK_EQ(t.tile, m.idx(15, 15));
}

PT_TEST(fogclusters__elbow_rules)
{
    CHECK_EQ(fogclusters::elbow({}), 1);
    CHECK_EQ(fogclusters::elbow({10.0}), 1);
    CHECK_EQ(fogclusters::elbow({10.0, 1.0}), 1);                     // kmax 2
    CHECK_EQ(fogclusters::elbow({10.0, 10.0, 10.0}), 1);              // SSE(1) == SSE(kmax)
    CHECK_EQ(fogclusters::elbow({100.0, 10.0, 8.0, 7.0, 6.0}), 2);   // a clear elbow
    CHECK_EQ(fogclusters::elbow({100.0, 90.0, 80.0, 70.0, 60.0}), 1);   // a straight line: max y' - x' = 0
    CHECK_EQ(fogclusters::elbow({4.0, 2.0, 1.0, 0.5, 0.0}), 2);       // k 2 and 3 tie at 0.25: the smaller
    CHECK_EQ(fogclusters::elbow({4.0, 3.5, 1.0, 0.5, 0.0}), 3);
}
