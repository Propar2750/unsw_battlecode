// The child's target (spec docs/specs/2026-10-06-child-task.md §2): k-means on the tiles we have never seen (every
// second column and row: stride 2), k = min(TASK_K, points), and the biggest cluster's centre snapped to one of its
// tiles (revision 2: a fixed k replaces the elbow). Pure functions on the Map: no state, no controller. Plain (x, y)
// coordinates: no wrap, so a fog area cut by the map edge counts as two. C++ only: no Python counterpart.
// Spec docs/specs/2026-10-07-child-task-memory.md: points inside excluded 8x8 boxes are dropped before k-means runs (the
// caller passes the box centres; this module keeps no state).
#pragma once
#include "mapping.hpp"
#include <vector>

namespace fogclusters {

// One k-means run: centre c is (cx[c], cy[c]) with sizes[c] points; assign[p] is the cluster of points[p]; sse is the
// sum of squared distances of every point to its cluster's centre.
struct Run {
    std::vector<double> cx, cy;
    std::vector<int> sizes;
    std::vector<int> assign;
    double sse = 0.0;
};

// The chosen target: tile (-1 none), the k used (0 when there are no points) and the run's cluster sizes (empty
// when there are no points; DEBUG logs only). before / after: the number of points before and after the excluded
// boxes dropped theirs (spec 2026-10-07-child-task-memory; DEBUG logs only).
struct Target {
    int tile = -1;
    int k = 0;
    std::vector<int> sizes;
    int before = 0, after = 0;
};

// spec 2026-10-07-child-task-memory §Boxes: the side of an excluded box, in tiles (half = TASK_BOX / 2 = 4).
inline constexpr int TASK_BOX = 8;

// Tile i is in box(c), c = (cx, cy): cx - 4 <= x <= cx + 3 and cy - 4 <= y <= cy + 3 (half = TASK_BOX / 2), plain
// coordinates: no wrap, so a box by the map edge is clipped there (it holds fewer tiles). c < 0 or i < 0: false.
bool in_box(const mapping::Map& m, int c, int i);

// pts without the tiles inside box(c) for any c in centres (spec 2026-10-07-child-task-memory: "weight 0"), order
// kept. Centres < 0 are skipped; no centres: pts unchanged. Overlapping or repeated boxes drop a point once.
std::vector<int> drop_boxed(const mapping::Map& m, const std::vector<int>& pts, const std::vector<int>& centres);

// Tile i is unexplored: last_seen == -1 and, with resolved >= 0, its mirror's last_seen == -1 too (any x, y).
bool unexplored(const mapping::Map& m, int resolved, int i);

// The unexplored tiles with even x and even y (stride 2: a quarter of the map), ascending: last_seen == -1 and, when
// resolved (a symmetry id 0..2, -1 = not resolved) is given, its mirror's last_seen == -1 too (a tile whose mirror we
// saw is known through the mirror). Mirror-filled tiles keep last_seen -1 (symmetry never writes it), so this second
// test is what drops them. Fog only on odd rows or columns, or an empty Map: none.
std::vector<int> points(const mapping::Map& m, int resolved);

// Deterministic k-means on pts (tile idxs, ascending; plain x = idx % w, y = idx / w). 1 <= k <= pts.size(), else
// an empty Run (no centres, sse 0).
// - Init by farthest point: centre 0 = the point nearest the map centre ((w-1)/2, (h-1)/2) in integers, i.e. the
//   centre tile rounded down on an even side (squared distance, ties to the lower tile index; revision 3, R3.4:
//   it was the point nearest the parent's head); each next centre = the point with the largest squared distance to its nearest
//   chosen centre (ties to the lower tile index). Points are distinct tiles, so k <= pts.size() gives k distinct
//   centres.
// - Lloyd: each pass assigns every point to its nearest centre (ties to the lower cluster index), stops if no
//   assignment changed (not on the first pass), else moves each centre to its points' mean (doubles; an empty
//   cluster keeps its old centre). At most hp::TASK_KMEANS_ITERS passes (< 1 counts as 1: one assignment, centres
//   moved once).
// - sse uses the final assignment and centres.
Run kmeans(const mapping::Map& m, const std::vector<int>& pts, int k);

// The member of cluster c of run r nearest its centre (squared distance, ties to the lower tile index); -1 if c is
// empty or out of range.
int snap(const mapping::Map& m, const std::vector<int>& pts, const Run& r, int c);

// The whole §2: points(m, resolved), then drop_boxed(boxes) (spec 2026-10-07-child-task-memory; no boxes: every
// point stays); none left: tile -1, k 0 (no fallback to the unfiltered points). k = min(hp::TASK_K, number of points)
// (TASK_K < 1 counts as 1); one k-means run (seeded at the map centre); the biggest cluster (most points, ties to the
// lower cluster index) snapped to its member nearest the centroid. The tile is always an unexplored tile with even x
// and y, outside every box. before / after are filled in every case.
Target target(const mapping::Map& m, int resolved, const std::vector<int>& boxes = {});

}  // namespace fogclusters
