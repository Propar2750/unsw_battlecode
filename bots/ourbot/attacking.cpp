// Port of attacking.py. Spec docs/specs/cpp-port/attacking.md.
#include "attacking.hpp"
#include "actions.hpp"
#include "childtask.hpp"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "pathfinding.hpp"
#include "pyutil.hpp"
#include <algorithm>
#include <functional>
#include <set>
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

// spec 2026-10-09-attack-near-3 §3: an ally head (each tile of m.ally_heads; the queen too) is near_collision target.
bool _ally_near(const mapping::Map& m, int target, int now)
{
    for (int a : m.ally_heads)
        if (near_collision(m, a, target, now)) return true;
    return false;
}

// spec 2026-10-09-attack-near-3 §3: another enemy is near_collision target: an enemy_view head of a dragon other than
// the target's (a body alone no longer counts: its head can't be measured), or a sonar report searched from its tile.
// A report on target, or on a tile seen this round holding the target dragon, is the target itself: skipped.
bool _other_enemy_near(const mapping::Map& m, int target, int now)
{
    const int id = m.occ.at(static_cast<std::size_t>(target)) >> 5;
    for (int t : m.enemy_view) {
        const int v = m.occ.at(static_cast<std::size_t>(t));
        if ((v & 4) && (v >> 5) != id && near_collision(m, t, target, now)) return true;
    }
    for (int r : intel::board.reported) {
        if (r < 0 || r == target) continue;
        if (m.is_enemy(r, now, 0) && (m.occ.at(static_cast<std::size_t>(r)) >> 5) == id) continue;   // the target's
        if (near_collision(m, r, target, now)) return true;
    }
    return false;
}

// spec 2026-10-09-attack-enemy-drops §2.1, "near" per spec 2026-10-09-attack-near-3 §4: find_attack's minus-term
// gate. On, no ally head near the collision tile (the queen too: find_trade's "friend near"), and another enemy head
// or a sonar report near it.
bool _enemy_eats_drops(const mapping::Map& m, int target, int now)
{
    if (!hp::ATTACK_ENEMY_DROPS || _ally_near(m, target, now)) return false;
    return _other_enemy_near(m, target, now);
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

bool near_collision(const mapping::Map& m, int from, int target, int now)
{
    if (from < 0 || target < 0 || from == target || hp::DROP_NEAR_STEPS < 1) return false;
    const int max_d = hp::DROP_NEAR_STEPS - 1;   // the last step (nb -> target) is the one more
    const std::shared_ptr<pathfinding::Search> s = pathfinding::bfs(m, from, now, {}, max_d);
    for (int d = 0; d < 4; ++d) {
        const int nb = m.nbr[static_cast<std::size_t>(target * 4 + d)];
        if (nb < 0 || !s->dist.contains(nb) || s->dist.get(nb) > max_d) continue;   // the shared search may run further
        for (int d2 = 0; d2 < 4; ++d2)
            if (m.nbr[static_cast<std::size_t>(nb * 4 + d2)] == target && m.edge[static_cast<std::size_t>(nb * 4 + d2)] != 0)
                return true;
    }
    return false;
}

std::optional<std::vector<int>> find_attack(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                            int now, int my_length)
{
    drop_vetoes = 0;
    const auto& table = enemy_length::enemies.table;
    std::vector<std::pair<int, int>> cands;
    for (int t : m.enemy_view) {
        const int v = m.occ.at(static_cast<std::size_t>(t));
        if (!(v & 4)) continue;
        const int id = v >> 5;
        if (table.contains(id)) {
            const int len_min = std::get<2>(table.get(id));
            if (len_min >= my_length) cands.emplace_back(len_min, t);   // payoff b - a >= 0: equal lengths too
        }
    }
    std::stable_sort(cands.begin(), cands.end(), [](const auto& a, const auto& b) { return a > b; });   // sort(reverse=True)
    for (const auto& c : cands) {
        auto dirs = sprint_attack_viable(m, body_tiles, head, c.second, now);
        if (!dirs || dirs->empty()) continue;
        if (!_enemy_eats_drops(m, c.second, now)) return dirs;
        // spec 2026-10-09-attack-enemy-drops §2: lead change if the enemy side eats every drop
        std::vector<int> path;
        int t = head;
        for (int d : *dirs) {
            t = m.nbr[static_cast<std::size_t>(t * 4 + d)];
            if (t < 0) break;
            path.push_back(t);
        }
        if (t < 0) continue;   // not for a BFS path
        const std::optional<int> a = hit_length(m, body_tiles, path);
        if (!a) continue;      // not once simulate passed
        const int b = c.first;
        if (b - my_length - (b + 1) / 2 - (*a + 1) / 2 >= 0) return dirs;
        ++drop_vetoes;
    }
    return std::nullopt;
}

std::optional<std::vector<int>> find_trade(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                           int now, int my_length)
{
    if (!hp::TRADE_ATTACK || head < 0 || body_tiles.empty()) return std::nullopt;
    // spec 2026-10-09-attack-near-3 §5: every enemy head in view with a length record and b <= my_length (find_attack's
    // is b >= L), (b, tile) descending as find_attack; a head listed twice (a map under 7 wide or high) is tried once
    const auto& table = enemy_length::enemies.table;
    std::vector<std::pair<int, int>> cands;
    for (int t : m.enemy_view) {
        const int v = m.occ.at(static_cast<std::size_t>(t));
        if (!(v & 4)) continue;
        const int id = v >> 5;
        if (!table.contains(id)) continue;
        const int b = std::get<2>(table.get(id));
        if (b <= my_length) cands.emplace_back(b, t);
    }
    std::sort(cands.begin(), cands.end(), std::greater<>());
    cands.erase(std::unique(cands.begin(), cands.end()), cands.end());
    for (const auto& [b, target] : cands) {
        if (!_ally_near(m, target, now)) continue;        // an ally (the queen too) is near the hit to eat the drops
        if (_other_enemy_near(m, target, now)) continue;  // and no other enemy head or sonar report is
        auto dirs = sprint_attack_viable(m, body_tiles, head, target, now);
        if (!dirs || dirs->empty()) continue;
        std::vector<int> path;
        int t = head;
        for (int d : *dirs) {
            t = m.nbr[static_cast<std::size_t>(t * 4 + d)];
            if (t < 0) break;
            path.push_back(t);
        }
        if (t < 0) continue;   // not for a BFS path
        const std::optional<int> a = hit_length(m, body_tiles, path);
        if (!a) continue;
        // lead change if our side eats every drop (a dead dragon of length L drops ceil(L/2))
        if (b + (b + 1) / 2 + (*a + 1) / 2 - my_length > 0) return dirs;
    }
    return std::nullopt;
}

bool child_sure(const mapping::Map& m, int child_head, int enemy_id, int k, int now)
{
    if (child_head < 0) return false;
    const auto [cx, cy] = m.xy(child_head);
    const int r = unswbc::Constants::VISION_RADIUS;
    std::set<int> window;
    for (int dy = -r; dy <= r; ++dy)
        for (int dx = -r; dx <= r; ++dx) window.insert(m.idx(py_mod(cx + dx, m.w), py_mod(cy + dy, m.h)));
    bool head_in = false;
    int segs = 0;
    for (int t : window) {
        const std::size_t i = static_cast<std::size_t>(t);
        if (m.last_seen[i] != now) continue;   // unseen by the parent: not counted (the child sees at least these)
        const int v = m.occ[i];
        if (v == 0 || (v >> 5) != enemy_id || !m.is_enemy(t, now, 0)) continue;
        ++segs;
        if (v & 4) head_in = true;
    }
    return head_in && segs > k;
}

std::optional<TailAttack> find_tail(const unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles,
                                    int now)
{
    if (!hp::TAIL_ATTACK || tiles.empty() || tiles.back() < 0) return std::nullopt;
    const auto& table = enemy_length::enemies.table;
    std::vector<std::tuple<int, int, int>> cands;   // (est_length_min, head tile, id)
    for (int t : m.enemy_view) {
        const int v = m.occ.at(static_cast<std::size_t>(t));
        if (!(v & 4)) continue;
        const int id = v >> 5;
        if (table.contains(id)) cands.emplace_back(std::get<2>(table.get(id)), t, id);
    }
    if (cands.empty()) return std::nullopt;
    // CPU, no change of result: one BFS from the old tail with no body (the child's own search can only be blocked
    // more) drops every E whose head has no neighbour within SPRINT_ATTACK_MAX_STEPS - 1 steps; _sprint needs one.
    {
        const pathfinding::VirtualBody empty_vb{std::vector<int>{}};
        const auto reach = pathfinding::bfs(m, tiles[0], now, {}, hp::SPRINT_ATTACK_MAX_STEPS - 1, 0, &empty_vb, true);
        std::erase_if(cands, [&](const std::tuple<int, int, int>& c) {
            for (int d = 0; d < 4; ++d) {
                const int n = m.nbr[static_cast<std::size_t>(std::get<1>(c) * 4 + d)];
                if (n >= 0 && reach->dist.contains(n)) return false;
            }
            return true;
        });
        if (cands.empty()) return std::nullopt;
    }
    std::sort(cands.begin(), cands.end(), std::greater<>());
    const int L = static_cast<int>(tiles.size());
    const int bmax = std::get<0>(cands.front());
    for (int k = 2; k <= L - 2; ++k) {
        // CPU, no change of result: a' <= k + SPRINT_ATTACK_MAX_STEPS - 1, so the payoff is at most
        // bmax + ceil(bmax/2) + (k + MAX) / 2 - k, which only shrinks as k grows: once <= 0 no later k pays either.
        if (bmax + (bmax + 1) / 2 + (k + hp::SPRINT_ATTACK_MAX_STEPS) / 2 - k <= 0) break;
        if (!actions::may_split(ct, k, false)) continue;
        int ray = -1;   // ray_hits_child for this k, once
        for (const auto& [b, target, id] : cands) {
            const auto dirs = child_sprint(m, tiles, k, target, now);
            if (!dirs || dirs->empty()) continue;
            std::vector<int> path;
            int t = tiles[0];
            for (int d : *dirs) {
                t = m.nbr[static_cast<std::size_t>(t * 4 + d)];
                if (t < 0) break;
                path.push_back(t);
            }
            if (t < 0) continue;
            const std::optional<int> a = hit_length(m, child_body(tiles, k), path);
            if (!a) continue;
            if (b + (b + 1) / 2 + (*a + 1) / 2 - k <= 0) continue;   // the drops don't pay for the child
            if (ray < 0) ray = childtask::ray_hits_child(m, tiles, k, now);
            const bool sure = child_sure(m, tiles[0], id, k, now);
            if (ray == 0 && !sure) continue;   // the child would neither hear the order nor attack on its own
            return TailAttack{k, target, id, ray, sure};
        }
    }
    return std::nullopt;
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

int enemy_head(const mapping::Map& m, int id, int now)
{
    for (int t : m.enemy_view) {
        const int v = m.occ.at(static_cast<std::size_t>(t));
        if ((v & 4) && (v >> 5) == id && m.last_seen.at(static_cast<std::size_t>(t)) == now) return t;
    }
    return -1;
}

}  // namespace attacking
