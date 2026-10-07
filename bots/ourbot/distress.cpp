// Spec docs/specs/2026-10-07-queen-room-tiers-distress.md A3-A4: the named ally clears the queen's square or dies.
#include "distress.hpp"
#include "attacking.hpp"
#include "checks.hpp"
#include "config.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include "safety.hpp"
#include <algorithm>

namespace distress {

namespace {
bool has(const std::vector<int>& v, int t) { return std::find(v.begin(), v.end(), t) != v.end(); }

struct Node {
    int tile;
    int parent;   // index into the node list, -1 for the start
    int dir;      // the step's direction from the parent
    int depth;
};
}  // namespace

Escape plan(const mapping::Map& m, const std::vector<int>& tiles, int length, const intel::DistressOrder& order,
            int now)
{
    Escape out;
    if (tiles.empty() || std::any_of(tiles.begin(), tiles.end(), [](int t) { return t < 0; })) {
        out.verdict = Verdict::DIE_UNSURE;
        return out;
    }
    const int q = m.idx(order.qx, order.qy);
    const int s = m.nbr[static_cast<std::size_t>(q * 4 + (order.side & 3))];
    if (s < 0 || !has(tiles, s)) return out;   // IGNORE: not our square

    const int f = std::max(1, py_floordiv(length + 3, 4));
    std::vector<char> forbidden(static_cast<std::size_t>(m.n), 0);   // her head and her sides
    forbidden[static_cast<std::size_t>(q)] = 1;
    for (int d = 0; d < 4; ++d) {
        const int t = m.nbr[static_cast<std::size_t>(q * 4 + d)];
        if (t >= 0) forbidden[static_cast<std::size_t>(t)] = 1;
    }

    // BFS over tiles up to f steps; nodes come out shortest first, then in BFS order
    const pathfinding::VirtualBody vb(tiles);
    const int head = tiles.back();
    std::vector<Node> nodes{{head, -1, -1, 0}};
    std::vector<char> seen(static_cast<std::size_t>(m.n), 0);
    seen[static_cast<std::size_t>(head)] = 1;
    for (std::size_t i = 0; i < nodes.size(); ++i) {
        const Node cur = nodes[i];
        if (cur.depth >= f) continue;
        for (int d = 0; d < 4; ++d) {
            const int nxt = m.nbr[static_cast<std::size_t>(cur.tile * 4 + d)];
            if (nxt < 0) continue;   // kelp, an unknown portal exit
            const std::size_t ni = static_cast<std::size_t>(nxt);
            if (seen[ni] || forbidden[ni]) continue;
            if (!pathfinding::can_enter(m, nxt, cur.depth + 1, now, 0, &vb)) continue;
            seen[ni] = 1;
            nodes.push_back({nxt, static_cast<int>(i), d, cur.depth + 1});
        }
    }

    checks::Spec e1;
    e1.enemy = checks::Enemy::E1;
    bool have_unsafe = false;
    for (std::size_t i = 1; i < nodes.size(); ++i) {
        std::vector<int> path, dirs;
        for (int j = static_cast<int>(i); j > 0; j = nodes[static_cast<std::size_t>(j)].parent) {
            path.push_back(nodes[static_cast<std::size_t>(j)].tile);
            dirs.push_back(nodes[static_cast<std::size_t>(j)].dir);
        }
        std::reverse(path.begin(), path.end());
        std::reverse(dirs.begin(), dirs.end());
        // the growth walk: no step into the body as it stands before it; pearls keep the tail
        std::vector<int> body = tiles, before = tiles;
        bool ok = true;
        for (std::size_t k = 0; k < path.size(); ++k) {
            if (has(body, path[k])) {
                ok = false;
                break;
            }
            before = body;
            body = safety::body_after(m, tiles, std::vector<int>(path.begin(), path.begin() + k + 1), now);
        }
        if (!ok || has(body, s)) continue;   // not walkable, or the square is still ours
        const bool safe = checks::checks(m, e1, path.back(), before, body, dirs[0], now, policy::NORMAL).ok();
        if (safe) return Escape{Verdict::CLEAR, dirs, true};
        if (!have_unsafe) {
            out = Escape{Verdict::CLEAR, dirs, false};
            have_unsafe = true;
        }
    }
    if (!have_unsafe) out.verdict = Verdict::DIE_NO_PATH;
    return out;
}

std::string obey(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles,
                 const intel::DistressOrder& order, int now)
{
    const Escape e = plan(m, tiles, ct.get_length(), order, now);
    switch (e.verdict) {
        case Verdict::IGNORE:
            return "";
        case Verdict::CLEAR:
            if (config::DEBUG) ct.output_log("DISTRESS clear", now, static_cast<int>(e.dirs.size()), e.safe ? 1 : 0);
            attacking::attack(ct, e.dirs);   // one step: move; more: a sprint
            return "distress-clear";
        case Verdict::DIE_UNSURE:
        case Verdict::DIE_NO_PATH:
            break;
    }
    if (config::DEBUG) ct.output_log("DISTRESS die", now, e.verdict == Verdict::DIE_UNSURE ? "unsure" : "no-path");
    return "distress-die";   // no action: we die and the square empties
}

}  // namespace distress
