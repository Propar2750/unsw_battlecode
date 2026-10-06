// Port of pearls.py. Spec docs/specs/cpp-port/pearls.md.
#include "pearls.hpp"
#include "checks.hpp"
#include "hyperparameters.hpp"
#include "pathfinding.hpp"
#include "safety.hpp"
#include <algorithm>
#include <cstdlib>
#include <set>

namespace pearls {

namespace {
// dict.get(idx, -1)
int get_or_m1(const PyDict<int, int>& d, int idx) { return d.contains(idx) ? d.get(idx) : -1; }

// {n for d, n in enumerate(m.nbr[hb:hb + 4]) if portal_check(d) or enemy_check(...) or friendly_check(...)}
// (pearls.py:95-97, 192-194): the or short-circuits in this order. n can be -1 / -2.
std::set<int> first_step_avoid(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                               const policy::Policy& pol)
{
    const int hb = head * 4;
    std::set<int> avoid;
    // enumerate(m.nbr[hb:hb + 4]): slice semantics, so only the in-range part is iterated (as routes::candidates)
    const int len = static_cast<int>(m.nbr.size());
    auto clamp = [len](int i) {
        if (i < 0) i += len;
        return i < 0 ? 0 : (i > len ? len : i);
    };
    const int lo = clamp(hb), hi = clamp(hb + 4);
    for (int k = lo; k < hi; ++k) {
        const int d = k - lo;
        const int n = m.nbr[static_cast<std::size_t>(k)];
        if (safety::portal_check(d) || safety::enemy_check(m, n, now, body_tiles, checks::fog_ok(pol).enemy)
            || safety::friendly_check(m, n, now, body_tiles, checks::fog_ok(pol).friendly))
            avoid.insert(n);
    }
    return avoid;
}
}  // namespace

PearlResult find_nearest_pearl(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                               const policy::Policy& pol)
{
    if (head < 0 || body_tiles.empty()) return std::nullopt;
    const std::set<int>& pearl_tiles = m.pearl_tiles;
    if (pearl_tiles.empty()) return std::nullopt;
    const checks::Room rl = checks::fog_ok(pol).room;   // the queen's R2 reads fog as ROOM / DEAD_END
    const std::set<int> avoid = first_step_avoid(m, head, now, body_tiles, pol);
    // no danger: this turn's shared search; else a fresh one without those first steps
    const std::shared_ptr<pathfinding::Search> s =
        pathfinding::bfs(m, head, now, {}, 0, 0, nullptr, false, {}, &avoid, pol.cross_portals);
    std::vector<int> cands;
    const int base = now - 1;
    auto is_candidate = [&](int idx, int t) {
        if (pearl_tiles.count(idx) && m.probable_pearl(idx, base + t) && get_or_m1(claimed, idx) < now)
            cands.push_back(idx);
        return false;
    };
    s->run(is_candidate, hp::PEARL_RADIUS);
    std::optional<std::pair<int, std::vector<int>>> unknown;
    const int until = now + hp::PEARL_VETO_ROUNDS;
    for (int idx : cands) {
        const std::vector<int> path = s->path_tiles(idx).value();
        // #45: every pearl on the path grows the body, not only the target
        const auto [raw, cnt] =
            safety::_safety(m, safety::body_after(m, body_tiles, path, now), {}, now, false, rl, pol);
        const int code = checks::level_code(rl, raw, cnt);
        if (code == safety::ROOM) return std::make_tuple(idx, s->dist.get(idx), s->path(idx).value());
        if (code == safety::DEAD_END)
            veto.set(idx, until);
        else if (code == safety::UNCERTAIN_DEAD_END && !unknown.has_value())
            unknown = std::make_pair(idx, path);
    }
    if (unknown.has_value()) {
        const int idx = unknown->first;
        const std::vector<int>& path = unknown->second;
        const std::vector<int> first(path.begin(), path.begin() + std::min<std::size_t>(1, path.size()));   // path[:1]
        const auto [raw, cnt] =
            safety::_safety(m, safety::body_after(m, body_tiles, first, now), {}, now, false, rl, pol);
        if (checks::level_code(rl, raw, cnt) == safety::ROOM)
            return std::make_tuple(idx, s->dist.get(idx), s->path(idx).value());
    }
    return std::nullopt;
}

PearlResult find_remembered_pearl(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                                  const policy::Policy& pol)
{
    if (head < 0 || body_tiles.empty()) return std::nullopt;
    const std::vector<int>& pearl = m.pearl;
    const std::vector<int>& last_seen = m.last_seen;
    const int near = hp::PEARL_RADIUS;
    const int budget = hp::MEMORY_PEARL_BUDGET - now;
    const int free = pathfinding::free_steps(static_cast<int>(body_tiles.size()));
    if (!_remembered_in_reach(m, head, now, free)) return std::nullopt;   // no BFS (spec cpu-cuts D1)
    const int hb = head * 4;
    const checks::Room rl = checks::fog_ok(pol).room;   // the queen's R2 reads fog as ROOM / DEAD_END
    const std::set<int> avoid = first_step_avoid(m, head, now, body_tiles, pol);
    const std::shared_ptr<pathfinding::Search> s =
        pathfinding::bfs(m, head, now, {}, 0, 0, nullptr, false, {}, &avoid, pol.cross_portals);
    std::vector<int> cands;
    auto is_candidate = [&](int idx, int t) {
        if (pearl.at(static_cast<std::size_t>(idx)) && t > near
            && -py_floordiv(-t, free) - last_seen.at(static_cast<std::size_t>(idx)) <= budget   // ceil(t / free) turns
            && get_or_m1(veto, idx) < now && get_or_m1(claimed, idx) < now)
            cands.push_back(idx);
        return false;
    };
    s->run(is_candidate, hp::MEMORY_PEARL_RADIUS);
    PyDict<int, bool> ok;   // first dir -> first step passes
    const int until = now + hp::PEARL_VETO_ROUNDS;
    for (int idx : cands) {
        const int d = s->first.get(idx);
        if (!ok.contains(d)) {
            const int step = m.nbr.at(static_cast<std::size_t>(hb + d));
            const auto [raw, cnt] = safety::_safety(m, body_tiles, {step}, now, py_at(pearl, step) != 0, rl, pol);
            ok.set(d, checks::level_code(rl, raw, cnt) != safety::DEAD_END);
        }
        if (ok.get(d)) return std::make_tuple(idx, s->dist.get(idx), s->path(idx).value());
        veto.set(idx, until);   // refused: don't circle back for it next turn
    }
    return std::nullopt;
}

bool _remembered_in_reach(const mapping::Map& m, int head, int now, int free)
{
    const std::vector<int>& pearl = m.pearl;
    const std::vector<int>& last_seen = m.last_seen;
    const int lo = -py_floordiv(-(hp::PEARL_RADIUS + 1), free) + now - hp::MEMORY_PEARL_BUDGET;
    const int R = hp::MEMORY_PEARL_RADIUS;
    const int w = m.w, h = m.h;
    const int hy = py_floordiv(head, w), hx = py_mod(head, w);
    bool far = false;
    for (int i : m.pearl_tiles) {
        if (pearl.at(static_cast<std::size_t>(i)) && last_seen.at(static_cast<std::size_t>(i)) >= lo
            && get_or_m1(veto, i) < now && get_or_m1(claimed, i) < now) {
            const int iy = py_floordiv(i, w), ix = py_mod(i, w);
            const int dx = std::abs(ix - hx);
            const int dy = std::abs(iy - hy);
            if (std::min(dx, w - dx) + std::min(dy, h - dy) <= R) return true;
            far = true;
        }
    }
    if (!far) return false;
    for (const auto& kv : m._portals) {
        const std::vector<int>& ends = kv.second;
        if (ends.size() == 2) {
            for (int c : ends) {
                if (pathfinding::torus_dist(m, head, c >> 2) < R || pathfinding::torus_dist(m, head, m.geo(c)) < R)
                    return true;
            }
        }
    }
    return false;
}

}  // namespace pearls
