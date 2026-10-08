// Heuristic explore (spec docs/specs/2026-10-09-heuristic-explore.md). The header has the rules and edge cases.
#include "heurexplore.hpp"
#include "checks.hpp"
#include "enoptl.hpp"
#include "helper.hpp"
#include "hyperparameters.hpp"
#include "pathfinding.hpp"
#include "portalprobe.hpp"
#include "pyutil.hpp"
#include "safety.hpp"
#include <algorithm>
#include <cstddef>
#include <memory>
#include <tuple>

namespace heurexplore {

namespace {
// True if some step of dirs from head uses a portal edge (m.edge 3, linked or not).
bool _crosses_portal(const mapping::Map& m, int head, const std::vector<int>& dirs)
{
    int cur = head;
    for (int d : dirs) {
        const std::size_t slot = static_cast<std::size_t>(cur * 4 + d);
        if (m.edge[slot] == 3) return true;
        cur = m.nbr[slot];
        if (cur < 0) return false;   // only a crossing's last step leaves the map's known tiles
    }
    return false;
}

// Spec §1.4: the probe's wall_dirs or avoid_dirs (safety::portal_check) has the first direction.
bool _vetoed(int d0)
{
    return portalprobe::probe.wall_dirs.count(d0) != 0 || safety::portal_check(d0);
}

// frontier[head] - frontier[end] (end -2 for a crossing: frontier 0); 0 when either side is -1.
int _progress(const std::vector<int>& fr, int head, int end)
{
    const int fh = fr.empty() ? -1 : fr[static_cast<std::size_t>(head)];
    const int fe = end == -2 ? 0 : fr.empty() ? -1 : fr[static_cast<std::size_t>(end)];
    return fh < 0 || fe < 0 ? 0 : fh - fe;
}
}  // namespace

std::vector<int> frontier(const mapping::Map& m, int now, const policy::Policy& pol)
{
    const int n = m.n;
    std::vector<int> f(static_cast<std::size_t>(n), -1);
    if (n <= 0) return f;
    // reverse adjacency (CSR): pred of v = every u with an edge u -> v
    std::vector<int> start(static_cast<std::size_t>(n) + 1, 0), pred;
    auto follows = [&](int slot) {
        const int v = m.nbr[static_cast<std::size_t>(slot)];
        if (v < 0) return false;
        return pol.cross_portals || m.edge[static_cast<std::size_t>(slot)] != 3 || m.portal_exit_seen(slot, now);
    };
    for (int slot = 0; slot < 4 * n; ++slot)
        if (follows(slot)) ++start[static_cast<std::size_t>(m.nbr[static_cast<std::size_t>(slot)]) + 1];
    for (int v = 0; v < n; ++v) start[static_cast<std::size_t>(v) + 1] += start[static_cast<std::size_t>(v)];
    pred.resize(static_cast<std::size_t>(start[static_cast<std::size_t>(n)]));
    std::vector<int> fill(start.begin(), start.end() - 1);
    for (int slot = 0; slot < 4 * n; ++slot)
        if (follows(slot)) {
            int& at = fill[static_cast<std::size_t>(m.nbr[static_cast<std::size_t>(slot)])];
            pred[static_cast<std::size_t>(at++)] = slot / 4;
        }
    // sources: never-seen tiles at 0, then tiles with an unlinked-portal side at 1 (queued after every 0)
    std::vector<int> queue;
    queue.reserve(static_cast<std::size_t>(n));
    for (int t = 0; t < n; ++t)
        if (m.last_seen[static_cast<std::size_t>(t)] == -1) {
            f[static_cast<std::size_t>(t)] = 0;
            queue.push_back(t);
        }
    for (int t = 0; t < n; ++t) {
        if (f[static_cast<std::size_t>(t)] == 0) continue;
        for (int d = 0; d < 4; ++d)
            if (m.nbr[static_cast<std::size_t>(t * 4 + d)] == -2) {
                f[static_cast<std::size_t>(t)] = 1;
                queue.push_back(t);
                break;
            }
    }
    for (std::size_t q = 0; q < queue.size(); ++q) {
        const int v = queue[q];
        const int dv = f[static_cast<std::size_t>(v)];
        for (int k = start[static_cast<std::size_t>(v)]; k < start[static_cast<std::size_t>(v) + 1]; ++k) {
            const int u = pred[static_cast<std::size_t>(k)];
            if (f[static_cast<std::size_t>(u)] >= 0) continue;
            f[static_cast<std::size_t>(u)] = dv + 1;
            queue.push_back(u);
        }
    }
    return f;
}

std::pair<int, int> discovery(const mapping::Map& m, int end, int now)
{
    if (end < 0 || end >= m.n || m.w <= 0 || m.h <= 0) return {0, 0};
    const int r = unswbc::Constants::VISION_RADIUS;
    const int x = end % m.w, y = end / m.w;
    std::vector<int> square;
    square.reserve(static_cast<std::size_t>((2 * r + 1) * (2 * r + 1)));
    for (int dy = -r; dy <= r; ++dy)
        for (int dx = -r; dx <= r; ++dx) {
            const int t = py_mod(y + dy, m.h) * m.w + py_mod(x + dx, m.w);
            if (std::find(square.begin(), square.end(), t) == square.end()) square.push_back(t);
        }
    int fresh = 0, stale = 0;
    for (int t : square) {
        const int ls = m.last_seen[static_cast<std::size_t>(t)];
        if (ls == -1) ++fresh;
        else if (ls >= 0 && now - ls > hp::HEXPLORE_STALE_ROUNDS) ++stale;
    }
    return {fresh, stale};
}

int spawn_sum(const mapping::Map& m, const std::vector<int>& tiles, int now)
{
    int sum = 0;
    for (std::size_t s = 1; s <= tiles.size(); ++s)
        if (tiles[s - 1] >= 0) sum += pathfinding::spawn_penalty(m, tiles[s - 1], static_cast<int>(s), now);
    return sum;
}

double upper(const Cand& c)
{
    return hp::HEXPLORE_W_NEW * c.fresh + hp::HEXPLORE_W_STALE * c.stale + hp::HEXPLORE_W_FRONTIER * c.progress -
           hp::HEXPLORE_W_SPAWN * c.spawn;
}

bool before(const Cand& a, const Cand& b, int heading)
{
    using Key = std::tuple<std::size_t, bool, int, int>;
    const Key ka(a.dirs.size(), a.dirs.empty() || a.dirs[0] != heading, a.from, a.cross);
    const Key kb(b.dirs.size(), b.dirs.empty() || b.dirs[0] != heading, b.from, b.cross);
    return ka < kb;
}

bool better(const Cand& a, const Cand& b, int heading)
{
    const double sa = a.score(), sb = b.score();
    if (sa > sb + TIE) return true;
    if (sa < sb - TIE) return false;
    return before(a, b, heading);
}

std::vector<Cand> candidates(const mapping::Map& m, const std::vector<int>& body, int head, int now,
                             const std::vector<int>& fr, const policy::Policy& pol)
{
    std::vector<Cand> out;
    if (head < 0 || body.empty()) return out;
    const int max_path = hp::HEXPLORE_MAX_PATH;
    const std::shared_ptr<pathfinding::Search> s =
        pathfinding::bfs(m, head, now, {}, max_path, 0, nullptr, false, {}, nullptr, pol.cross_portals);
    std::vector<char> seen(static_cast<std::size_t>(m.n), 0);
    seen[static_cast<std::size_t>(head)] = 1;   // the head is never a tile candidate
    std::vector<Cand> tile_cands;                // every reached window tile, vetoed or not (crossings start there)
    for (int t : m.window) {
        if (t < 0 || t >= m.n || seen[static_cast<std::size_t>(t)]) continue;
        seen[static_cast<std::size_t>(t)] = 1;
        if (!s->reached(t) || s->dist.get(t) > max_path) continue;
        Cand c;
        c.tiles = s->path_tiles(t).value();
        c.dirs = s->path(t).value();
        c.end = c.from = t;
        c.crossed_portal = _crosses_portal(m, head, c.dirs);
        c.end_body = safety::body_after(m, body, c.tiles, now);
        std::tie(c.fresh, c.stale) = discovery(m, t, now);
        c.progress = _progress(fr, head, t);
        c.spawn = spawn_sum(m, c.tiles, now);
        c.ub = upper(c);
        tile_cands.push_back(std::move(c));
    }
    for (const Cand& c : tile_cands)
        if (!_vetoed(c.dirs[0])) out.push_back(c);
    if (!pol.cross_unknown_portals) return out;
    // crossings: from the head (empty path), then from each tile candidate
    auto crossings = [&](int from, const std::vector<int>& tiles, const std::vector<int>& dirs) {
        for (int d = 0; d < 4; ++d) {
            if (m.nbr[static_cast<std::size_t>(from * 4 + d)] != -2) continue;
            Cand c;
            c.tiles = tiles;
            c.dirs = dirs;
            c.dirs.push_back(d);
            if (_vetoed(c.dirs[0])) continue;
            c.end = -2;
            c.from = from;
            c.cross = d;
            c.crossed_portal = true;
            c.end_body = safety::body_after(m, body, tiles, now);
            c.end_body.erase(c.end_body.begin());
            c.end_body.push_back(-2);
            c.progress = _progress(fr, head, -2);
            c.spawn = spawn_sum(m, tiles, now);
            c.ub = upper(c);
            out.push_back(std::move(c));
        }
    };
    crossings(head, {}, {});
    for (const Cand& t : tile_cands) crossings(t.end, t.tiles, t.dirs);
    return out;
}

void sort_ub(std::vector<Cand>& cands, int heading)
{
    std::stable_sort(cands.begin(), cands.end(), [heading](const Cand& a, const Cand& b) {
        if (a.ub != b.ub) return a.ub > b.ub;
        return before(a, b, heading);
    });
}

int pick(const mapping::Map& m, std::vector<Cand>& cands, const std::vector<char>& dropped, int heading, int now,
         bool bounded)
{
    int best = -1;
    for (std::size_t i = 0; i < cands.size(); ++i) {
        if (i < dropped.size() && dropped[i]) continue;
        Cand& c = cands[i];
        // sorted by ub: every later candidate's score <= its ub < the best score
        if (bounded && best >= 0 && c.ub < cands[static_cast<std::size_t>(best)].score() - TIE) break;
        if (!c.scored) {
            c.enoptl = enoptl::value(m, c.end_body, c.crossed_portal, now, policy::NORMAL);
            c.scored = true;
        }
        if (best < 0 || better(c, cands[static_cast<std::size_t>(best)], heading)) best = static_cast<int>(i);
    }
    return best;
}

int n_scored(const std::vector<Cand>& cands)
{
    return static_cast<int>(std::count_if(cands.begin(), cands.end(), [](const Cand& c) { return c.scored; }));
}

std::optional<Choice> explore(const mapping::Map& m, const std::vector<int>& body, int head, int now, int heading,
                              const policy::Policy& pol)
{
    if (head < 0 || body.empty()) return std::nullopt;
    std::vector<Cand> cands = candidates(m, body, head, now, frontier(m, now, pol), pol);
    sort_ub(cands, heading);
    std::vector<char> dropped(cands.size(), 0);
    for (;;) {
        const int i = pick(m, cands, dropped, heading, now, true);
        if (i < 0) return std::nullopt;
        Cand& c = cands[static_cast<std::size_t>(i)];
        movement::TurnPlan plan = movement::plan_turn(m, body, head, c.dirs, now, {}, checks::none(), pol);
        if (!plan.steps.empty()) {
            const int scored = n_scored(cands);
            return Choice{std::move(c), std::move(plan), static_cast<int>(cands.size()), scored};
        }
        dropped[static_cast<std::size_t>(i)] = 1;   // spec §4: the next best is chosen
    }
}

}  // namespace heurexplore
