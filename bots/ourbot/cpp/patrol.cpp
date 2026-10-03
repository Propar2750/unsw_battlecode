// Port of patrol.py. Spec docs/specs/cpp-port/patrol.md.
#include "patrol.hpp"
#include "hyperparameters.hpp"
#include "pathfinding.hpp"
#include "pyutil.hpp"

namespace patrol {

std::optional<std::tuple<int, std::optional<std::vector<int>>>> target(const mapping::Map& m, const std::vector<int>& tiles,
                                                                        int head, int now, int length,
                                                                        const policy::Policy& pol)
{
    if (head < 0 || tiles.empty()) return std::nullopt;
    const int radius = hp::PATROL_RADIUS;
    std::shared_ptr<pathfinding::Search> s = pathfinding::bfs(m, head, now, {}, 0, 0, nullptr, false, {}, nullptr, pol.cross_portals);
    s->run({}, radius);
    const auto& dist = s->dist;
    const int free = pathfinding::free_steps(length);
    const std::vector<int>& pearl = m.pearl;
    const std::vector<int>& next_spawn = m.next_spawn;
    int best = -1;
    std::optional<std::tuple<int, int, int>> best_key;
    for (int t : m.pearl_tiles) {           // set order is irrelevant: the key (eat, d, t) breaks every tie
        if (!dist.contains(t)) continue;
        const int d = dist.get(t);
        if (!d || d > radius) continue;     // unreached, under her head, or beyond the radius
        const int spawn = pearl.at(static_cast<std::size_t>(t)) ? now : next_spawn.at(static_cast<std::size_t>(t));
        if (spawn <= 0 && !pearl[static_cast<std::size_t>(t)]) continue;
        const std::tuple<int, int, int> key{std::max(now + -py_floordiv(-d, free) - 1, spawn), d, t};
        if (!best_key || key < *best_key) {
            best = t;
            best_key = key;
        }
    }
    if (best < 0) return std::nullopt;
    return std::make_tuple(best, s->path(best));
}

}  // namespace patrol
