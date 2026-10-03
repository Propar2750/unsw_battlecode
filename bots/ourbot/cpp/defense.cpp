// Port of defense.py. Spec docs/specs/cpp-port/defense.md.
#include "defense.hpp"
#include "actions.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include <algorithm>
#include <cstddef>
#include <optional>
#include <unordered_set>

namespace defense {

namespace {
// Python's `x in lst` on a list.
bool in_list(const std::vector<int>& v, int x) { return std::find(v.begin(), v.end(), x) != v.end(); }
}  // namespace

Ends end_tiles(const mapping::Map& m, const std::vector<int>& tiles, int head, int now, int length)
{
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& edge = m.edge;
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    const std::vector<int>& pearl = m.pearl;
    const int depth = std::min(pathfinding::free_steps(length), hp::DEFENSE_MAX_STEPS);
    Ends ends;
    // (cur, bd, path)
    std::vector<std::tuple<int, std::vector<int>, std::vector<int>>> layer;
    layer.emplace_back(head, tiles, std::vector<int>{});
    for (int step = 0; step < depth; ++step) {
        std::vector<std::tuple<int, std::vector<int>, std::vector<int>>> nxt_layer;
        for (const auto& [cur, bd, path] : layer) {
            const int b = cur * 4;
            for (int d = 0; d < 4; ++d) {
                const int n = py_at(nbr, b + d);
                const int e = py_at(edge, b + d);
                if (n < 0 || e == 3 || n == head || ends.contains(n) || (step != 0 && e == 0)
                    || last_seen[static_cast<std::size_t>(n)] != now || in_list(bd, n)
                    || occ[static_cast<std::size_t>(n)] != 0)
                    continue;
                std::vector<int> nb = bd;
                nb.push_back(n);
                if (!pearl[static_cast<std::size_t>(n)]) nb.erase(nb.begin());
                std::vector<int> p = path;
                p.push_back(d);
                ends.set(n, End{p, bd, nb});
                nxt_layer.emplace_back(n, nb, p);
            }
        }
        layer = std::move(nxt_layer);
    }
    return ends;
}

std::vector<int> threat_heads(const mapping::Map& m, const Ends& ends, int now,
                              const std::vector<safety::Reach>& reaches)
{
    std::vector<int> out;
    for (const auto& [h, length, reach] : reaches) {
        for (const auto& [e, end] : ends) {
            if (!reach.count(e)) continue;
            std::set<int> after;
            for (int t : std::get<2>(end))
                if (t >= 0) after.insert(t);
            if (safety::_can_reach(m, h, e, length, after, now)) {
                out.push_back(h);
                break;
            }
        }
    }
    return out;
}

Dist distances(const mapping::Map& m, const std::vector<int>& threats, const Ends& ends,
               const std::vector<int>& tiles, int now)
{
    const int cap = hp::DEFENSE_DIST_CAP;
    Dist dist;
    for (const auto& kv : ends) dist.set(kv.first, cap + 1);
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    std::unordered_set<int> ours;
    for (int t : tiles)
        if (t >= 0) ours.insert(t);
    for (int h : threats) {
        std::unordered_set<int> seen{h};
        std::vector<int> layer{h};
        int left = static_cast<int>(dist.size());   // end tiles this threat hasn't reached yet
        for (int d = 1; d < cap + 1; ++d) {
            std::vector<int> nxt;
            for (int t : layer) {
                const int b = t * 4;
                for (int e = 0; e < 4; ++e) {
                    const int n = py_at(nbr, b + e);
                    if (n < 0 || seen.count(n)) continue;
                    seen.insert(n);
                    if (dist.contains(n)) {
                        left -= 1;
                        if (d < dist.get(n)) dist.set(n, d);
                    } else if (ours.count(n)
                               || (occ[static_cast<std::size_t>(n)] != 0
                                   && last_seen[static_cast<std::size_t>(n)] == now)) {
                        continue;
                    }
                    nxt.push_back(n);
                }
            }
            if (nxt.empty() || left == 0) break;
            layer = std::move(nxt);
        }
    }
    return dist;
}

std::tuple<int, int, int, int> choose(const mapping::Map& m, const Ends& ends, const std::set<int>& flagged,
                                      const Dist& dist, int now)
{
    PyDict<int, int> order;
    {
        int i = 0;
        for (const auto& kv : ends) order.set(kv.first, i++);
    }
    // sorted(ends, key=(e in flagged, -dist[e], len(path), order[e])): every key is computed first, as
    // Python does; order[e] is unique, so the order is total.
    using SortKey = std::tuple<bool, int, int, int>;
    std::vector<std::pair<SortKey, int>> keyed;
    for (const auto& [e, end] : ends)
        keyed.emplace_back(SortKey{flagged.count(e) != 0, -dist.get(e), static_cast<int>(std::get<0>(end).size()),
                                   order.get(e)},
                           e);
    std::stable_sort(keyed.begin(), keyed.end(),
                     [](const auto& a, const auto& b) { return a.first < b.first; });
    // cands[:hp.DEFENSE_ROOM_CHECKS] with Python's slice rule (a negative stop counts from the end)
    const int n_cands = static_cast<int>(keyed.size());
    const int cap = hp::DEFENSE_ROOM_CHECKS;
    const int stop = cap >= 0 ? std::min(cap, n_cands) : std::max(n_cands + cap, 0);
    int best = -1, best_code = safety::NO_WAY_BACK, best_reached = 0;
    using Key = std::tuple<int, bool, int, int, int, int>;
    std::optional<Key> best_key;
    int checked = 0;
    for (int i = 0; i < stop; ++i) {
        const int e = keyed[static_cast<std::size_t>(i)].second;
        const End& end = ends.get(e);
        const auto [code, reached] = safety::trap_class(m, std::get<2>(end), now, POL);
        checked += 1;
        const bool bad = flagged.count(e) != 0;
        const Key key{code, bad, code == safety::ROOM ? 0 : -reached, -dist.get(e),
                      static_cast<int>(std::get<0>(end).size()), order.get(e)};
        if (!best_key.has_value() || key < *best_key) {
            best = e;
            best_key = key;
            best_code = code;
            best_reached = reached;
        }
        if (code == safety::ROOM && !bad) break;
    }
    return {best, best_code, best_reached, checked};
}

}  // namespace defense
