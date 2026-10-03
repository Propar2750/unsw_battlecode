// Port of defense.py. Spec docs/specs/cpp-port/defense.md.
#include "defense.hpp"
#include "actions.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include <algorithm>
#include <cstddef>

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

}  // namespace defense
