// k-means on unexplored tiles. Spec docs/specs/2026-10-06-child-task.md §2.
#include "fogclusters.hpp"
#include "hyperparameters.hpp"
#include "symmetry.hpp"
#include <algorithm>
#include <cstddef>

namespace fogclusters {

namespace {
// Squared plain distance from tile i to (x, y).
double sq(const mapping::Map& m, int i, double x, double y)
{
    const double dx = i % m.w - x, dy = i / m.w - y;
    return dx * dx + dy * dy;
}
}  // namespace

std::vector<int> points(const mapping::Map& m, int resolved)
{
    std::vector<int> pts;
    for (int i = 0; i < m.n; ++i) {
        if (m.last_seen[static_cast<std::size_t>(i)] != -1) continue;
        if (resolved >= 0 && m.last_seen[static_cast<std::size_t>(symmetry::mirror_idx(m, resolved, i))] != -1)
            continue;
        pts.push_back(i);
    }
    return pts;
}

Run kmeans(const mapping::Map& m, const std::vector<int>& pts, int k, int start)
{
    Run r;
    const int n = static_cast<int>(pts.size());
    if (k < 1 || k > n) return r;
    // farthest-point init
    std::vector<int> centres;
    int first = 0;
    if (start >= 0) {
        const double sx = start % m.w, sy = start / m.w;
        double best = sq(m, pts[0], sx, sy);
        for (int p = 1; p < n; ++p) {   // ascending tiles: a strict < keeps the lower index
            const double d = sq(m, pts[static_cast<std::size_t>(p)], sx, sy);
            if (d < best) {
                best = d;
                first = p;
            }
        }
    }
    centres.push_back(first);
    std::vector<double> near(static_cast<std::size_t>(n));   // squared distance to the nearest chosen centre
    for (int p = 0; p < n; ++p) {
        const int c = pts[static_cast<std::size_t>(first)];
        near[static_cast<std::size_t>(p)] = sq(m, pts[static_cast<std::size_t>(p)], c % m.w, c / m.w);
    }
    while (static_cast<int>(centres.size()) < k) {
        int far = 0;
        for (int p = 1; p < n; ++p)   // strict >: the lower index on a tie
            if (near[static_cast<std::size_t>(p)] > near[static_cast<std::size_t>(far)]) far = p;
        centres.push_back(far);
        const int c = pts[static_cast<std::size_t>(far)];
        for (int p = 0; p < n; ++p)
            near[static_cast<std::size_t>(p)] =
                std::min(near[static_cast<std::size_t>(p)], sq(m, pts[static_cast<std::size_t>(p)], c % m.w, c / m.w));
    }
    for (int p : centres) {
        r.cx.push_back(pts[static_cast<std::size_t>(p)] % m.w);
        r.cy.push_back(pts[static_cast<std::size_t>(p)] / m.w);
    }
    // Lloyd
    r.assign.assign(static_cast<std::size_t>(n), -1);
    r.sizes.assign(static_cast<std::size_t>(k), 0);
    const int iters = std::max(1, hp::TASK_KMEANS_ITERS);
    for (int pass = 0; pass < iters; ++pass) {
        bool changed = false;
        for (int p = 0; p < n; ++p) {
            int best = 0;
            double bd = sq(m, pts[static_cast<std::size_t>(p)], r.cx[0], r.cy[0]);
            for (int c = 1; c < k; ++c) {   // strict <: the lower cluster index on a tie
                const double d = sq(m, pts[static_cast<std::size_t>(p)], r.cx[static_cast<std::size_t>(c)],
                                    r.cy[static_cast<std::size_t>(c)]);
                if (d < bd) {
                    bd = d;
                    best = c;
                }
            }
            if (r.assign[static_cast<std::size_t>(p)] != best) changed = true;
            r.assign[static_cast<std::size_t>(p)] = best;
        }
        if (!changed) break;   // the first pass always changes (every point starts at -1)
        std::vector<double> sx(static_cast<std::size_t>(k), 0.0), sy(static_cast<std::size_t>(k), 0.0);
        std::fill(r.sizes.begin(), r.sizes.end(), 0);
        for (int p = 0; p < n; ++p) {
            const std::size_t c = static_cast<std::size_t>(r.assign[static_cast<std::size_t>(p)]);
            sx[c] += pts[static_cast<std::size_t>(p)] % m.w;
            sy[c] += pts[static_cast<std::size_t>(p)] / m.w;
            r.sizes[c] += 1;
        }
        for (std::size_t c = 0; c < static_cast<std::size_t>(k); ++c)
            if (r.sizes[c] > 0) {   // an empty cluster keeps its old centre
                r.cx[c] = sx[c] / r.sizes[c];
                r.cy[c] = sy[c] / r.sizes[c];
            }
    }
    std::fill(r.sizes.begin(), r.sizes.end(), 0);
    r.sse = 0.0;
    for (int p = 0; p < n; ++p) {
        const std::size_t c = static_cast<std::size_t>(r.assign[static_cast<std::size_t>(p)]);
        r.sizes[c] += 1;
        r.sse += sq(m, pts[static_cast<std::size_t>(p)], r.cx[c], r.cy[c]);
    }
    return r;
}

int elbow(const std::vector<double>& sse)
{
    const int kmax = static_cast<int>(sse.size());
    if (kmax <= 2) return 1;
    const double s1 = sse.front(), sk = sse.back();
    if (s1 == sk) return 1;
    int best_k = 1;
    double best = 0.0;
    for (int k = 1; k <= kmax; ++k) {
        const double x = static_cast<double>(k - 1) / (kmax - 1);
        const double y = (s1 - sse[static_cast<std::size_t>(k - 1)]) / (s1 - sk);
        if (y - x > best) {   // strict: the smaller k on a tie; a maximum <= 0 leaves k = 1
            best = y - x;
            best_k = k;
        }
    }
    return best_k;
}

int snap(const mapping::Map& m, const std::vector<int>& pts, const Run& r, int c)
{
    if (c < 0 || c >= static_cast<int>(r.cx.size())) return -1;
    int best = -1;
    double bd = 0.0;
    for (std::size_t p = 0; p < pts.size() && p < r.assign.size(); ++p) {
        if (r.assign[p] != c) continue;
        const double d = sq(m, pts[p], r.cx[static_cast<std::size_t>(c)], r.cy[static_cast<std::size_t>(c)]);
        if (best < 0 || d < bd) {   // ascending tiles: a strict < keeps the lower index
            best = pts[p];
            bd = d;
        }
    }
    return best;
}

Target target(const mapping::Map& m, int start, int resolved)
{
    const std::vector<int> pts = points(m, resolved);
    if (pts.empty()) return {};
    const int kmax = std::min(std::max(1, hp::TASK_KMAX), static_cast<int>(pts.size()));
    std::vector<Run> runs;
    std::vector<double> sse;
    for (int k = 1; k <= kmax; ++k) {
        runs.push_back(kmeans(m, pts, k, start));
        sse.push_back(runs.back().sse);
    }
    const int k = elbow(sse);
    const Run& r = runs[static_cast<std::size_t>(k - 1)];
    int big = 0;
    for (int c = 1; c < k; ++c)   // strict >: the lower cluster index on a tie
        if (r.sizes[static_cast<std::size_t>(c)] > r.sizes[static_cast<std::size_t>(big)]) big = c;
    return {snap(m, pts, r, big), k};
}

}  // namespace fogclusters
