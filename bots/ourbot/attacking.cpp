// Port of attacking.py. Spec docs/specs/cpp-port/attacking.md.
#include "attacking.hpp"
#include "actions.hpp"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "pathfinding.hpp"
#include "pyutil.hpp"
#include "safety.hpp"
#include <algorithm>
#include <tuple>
#include <vector>

namespace attacking {

namespace {
const std::vector<unswbc::Direction> _DIRS = {unswbc::Direction(unswbc::Direction::NORTH), unswbc::Direction(unswbc::Direction::EAST),
                                    unswbc::Direction(unswbc::Direction::SOUTH), unswbc::Direction(unswbc::Direction::WEST)};

// sprint_attack_viable's search. vb: the body the BFS moves (nullptr = our real body); forbidden: tiles no sprint
// may enter.
std::optional<std::vector<int>> _sprint(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                        int target, int now, const pathfinding::VirtualBody* vb,
                                        const std::vector<int>& forbidden)
{
    if (head < 0 || target < 0 || body_tiles.empty()) return std::nullopt;
    if (!(m.occ.at(static_cast<std::size_t>(target)) & 4 && m.is_enemy(target, now, 0))) return std::nullopt;   // bit 2: is_head
    const int max_steps = hp::SPRINT_ATTACK_MAX_STEPS;
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& edge = m.edge;
    std::shared_ptr<pathfinding::Search> s = pathfinding::bfs(m, head, now, {}, max_steps - 1, 0, vb, true);
    std::vector<std::tuple<int, std::vector<int>, std::vector<int>>> cands;   // (steps, path tiles, directions)
    for (int d = 0; d < 4; ++d) {
        const int nb = nbr[static_cast<std::size_t>(target * 4 + d)];
        if (nb < 0 || !s->dist.contains(nb)) continue;
        int d2 = 0;
        bool found = false;
        for (d2 = 0; d2 < 4; ++d2)
            if (nbr[static_cast<std::size_t>(nb * 4 + d2)] == target && edge[static_cast<std::size_t>(nb * 4 + d2)] != 0) {
                found = true;
                break;
            }
        if (!found) continue;
        std::vector<int> tiles = s->path_tiles(nb).value();
        tiles.push_back(target);
        bool crosses = false;
        for (int t : tiles) crosses |= std::find(forbidden.begin(), forbidden.end(), t) != forbidden.end();
        if (crosses) continue;
        std::vector<int> dirs = s->path(nb).value();
        dirs.push_back(d2);
        cands.emplace_back(static_cast<int>(tiles.size()), std::move(tiles), std::move(dirs));
    }
    std::stable_sort(cands.begin(), cands.end(), [](const auto& a, const auto& b) { return std::get<0>(a) < std::get<0>(b); });
    for (const auto& [n, tiles, dirs] : cands)
        if (n <= max_steps && simulate(m, body_tiles, tiles)) return dirs;
    return std::nullopt;
}
}  // namespace

std::optional<std::vector<int>> sprint_attack_viable(const mapping::Map& m, const std::vector<int>& body_tiles,
                                                     int head, int target, int now)
{
    return _sprint(m, body_tiles, head, target, now, nullptr, {});
}

std::vector<int> child_body(const std::vector<int>& tiles, int k)
{
    std::vector<int> c(tiles.begin(), tiles.begin() + k);
    std::reverse(c.begin(), c.end());
    return c;
}

std::optional<std::vector<int>> child_sprint(const mapping::Map& m, const std::vector<int>& tiles, int k, int target,
                                             int now)
{
    const int n = static_cast<int>(tiles.size());
    if (k < 2 || n - k < 2) return std::nullopt;
    const std::vector<int> child = child_body(tiles, k);
    for (int t : child)
        if (t < 0) return std::nullopt;
    const pathfinding::VirtualBody vb(child);
    const std::vector<int> parent(tiles.begin() + k, tiles.end());
    return _sprint(m, child, tiles[0], target, now, &vb, parent);
}

bool simulate(const mapping::Map& m, const std::vector<int>& body_tiles, const std::vector<int>& path_tiles)
{
    return hit_length(m, body_tiles, path_tiles).has_value();
}

std::optional<int> hit_length(const mapping::Map& m, const std::vector<int>& body_tiles,
                              const std::vector<int>& path_tiles)
{
    std::vector<int> body = body_tiles;
    const std::vector<int>& pearl = m.pearl;
    const int free = std::max(1, py_floordiv(static_cast<int>(body.size()) + 3, 4));
    const int last = static_cast<int>(path_tiles.size()) - 1;
    for (int i = 0; i < static_cast<int>(path_tiles.size()); ++i) {
        const int t = path_tiles[static_cast<std::size_t>(i)];
        const bool paid = i >= free;
        if (paid && body.size() <= 2) return std::nullopt;
        if (i == last) return static_cast<int>(body.size());
        if (std::find(body.begin(), body.end(), t) != body.end()) return std::nullopt;
        body.push_back(t);
        const std::size_t drop = (pearl.at(static_cast<std::size_t>(t)) ? 0 : 1) + (paid ? 1 : 0);
        body.erase(body.begin(), body.begin() + static_cast<std::ptrdiff_t>(std::min(drop, body.size())));
    }
    return static_cast<int>(body.size());
}

std::optional<std::vector<int>> find_attack(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                            int now, int my_length)
{
    const auto& table = enemy_length::enemies.table;
    std::vector<std::pair<int, int>> cands;
    for (int t : m.enemy_view) {
        const int v = m.occ.at(static_cast<std::size_t>(t));
        if (!(v & 4)) continue;
        const int id = v >> 5;
        if (table.contains(id)) {
            const int len_min = std::get<2>(table.get(id));
            if (len_min > my_length) cands.emplace_back(len_min, t);
        }
    }
    std::stable_sort(cands.begin(), cands.end(), [](const auto& a, const auto& b) { return a > b; });   // sort(reverse=True)
    for (const auto& c : cands) {
        auto dirs = sprint_attack_viable(m, body_tiles, head, c.second, now);
        if (dirs && !dirs->empty()) return dirs;
    }
    return std::nullopt;
}

std::optional<std::vector<int>> find_trade(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                           int now, int my_length)
{
    if (!hp::TRADE_ATTACK || head < 0 || body_tiles.empty()) return std::nullopt;
    if (m.ally_heads.empty()) return std::nullopt;   // an ally (the queen too) is near to eat the drops
    // no other enemy is near: every enemy tile in view is one dragon, and its head is in view
    std::optional<int> id;
    int target = -1;
    for (int t : m.enemy_view) {
        const int v = m.occ.at(static_cast<std::size_t>(t));
        if (id.has_value() && (v >> 5) != *id) return std::nullopt;
        id = v >> 5;
        if (v & 4) target = t;
    }
    if (target < 0) return std::nullopt;
    if (safety::_report_near(m, head)) return std::nullopt;   // nor one heard by sonar
    const auto& table = enemy_length::enemies.table;
    if (!table.contains(*id)) return std::nullopt;
    const int b = std::get<2>(table.get(*id));
    if (b > my_length) return std::nullopt;   // find_attack's
    auto dirs = sprint_attack_viable(m, body_tiles, head, target, now);
    if (!dirs || dirs->empty()) return std::nullopt;
    std::vector<int> path;
    int t = head;
    for (int d : *dirs) {
        t = m.nbr[static_cast<std::size_t>(t * 4 + d)];
        if (t < 0) return std::nullopt;
        path.push_back(t);
    }
    const std::optional<int> a = hit_length(m, body_tiles, path);
    if (!a) return std::nullopt;
    // lead change if our side eats every drop (a dead dragon of length L drops ceil(L/2))
    if (b + (b + 1) / 2 + (*a + 1) / 2 - my_length <= 0) return std::nullopt;
    return dirs;
}

void attack(unswbc::Controller& ct, const std::vector<int>& dirs)
{
    if (dirs.size() == 1) {
        actions::move(ct, py_at(_DIRS, dirs[0]));
    } else {
        std::vector<unswbc::Direction> ds;
        for (int d : dirs) ds.push_back(py_at(_DIRS, d));
        actions::moves(ct, ds);
    }
}

int enemy_queen_head(const mapping::Map& m, int now)
{
    for (int t : m.enemy_view) {
        const int v = m.occ.at(static_cast<std::size_t>(t));
        if ((v & 4) && (v >> 6) == 0 && m.last_seen.at(static_cast<std::size_t>(t)) == now) return t;
    }
    return -1;
}

std::optional<std::vector<int>> kill_queen(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now)
{
    const int q = enemy_queen_head(m, now);
    if (q < 0) return std::nullopt;
    return sprint_attack_viable(m, body_tiles, head, q, now);
}

std::optional<std::vector<int>> chase_path(const mapping::Map& m, int head, int now, int q)
{
    if (head < 0 || q < 0) return std::nullopt;
    const std::vector<int>& nbr = m.nbr;
    PySmallIntSet raw;
    for (int d = 0; d < 4; ++d) raw.add(nbr[static_cast<std::size_t>(q * 4 + d)]);
    const PySmallIntSet next_to = raw.difference({-1, -2});     // {...} - {-1, -2}, CPython set order (spec §6.1)
    if (next_to.empty()) return std::nullopt;
    std::shared_ptr<pathfinding::Search> s = pathfinding::bfs(
        m, head, now, [&](int idx, int) { return next_to.contains(idx); }, hp::CHASE_RADIUS);
    std::vector<int> tiles;
    for (int t : next_to.values())
        if (s->dist.contains(t) && t != head) tiles.push_back(t);
    int best = -1;
    auto it = py_min_by(tiles.begin(), tiles.end(), [&](int t) { return s->dist.get(t); });
    if (it != tiles.end()) best = *it;
    if (best < 0) return std::nullopt;
    return s->path(best);
}

}  // namespace attacking
