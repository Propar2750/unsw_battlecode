// Port of splitting.py. Spec docs/specs/cpp-port/splitting.md.
#include "splitting.hpp"
#include "actions.hpp"
#include "checks.hpp"
#include "childtask.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "pathfinding.hpp"
#include "safety.hpp"
#include <algorithm>
#include <string>

namespace splitting {

int decide(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now, const policy::Policy& pol)
{
    if (!pol.may_split) return 0;
    const int L = ct.get_length();
    if (!(now < hp::SPLIT_UNTIL_ROUND && L >= hp::SPLIT_MIN_LEN)) return 0;
    const int k = hp::SPLIT_CHILD_LEN;
    const std::vector<int>& tiles = body.tiles;
    const unswbc::Position pos = ct.get_position();
    const int head = m.idx(pos.x, pos.y);
    const int h = head_pearls(m, tiles, head, now, L);
    const int t = tail_pearls(m, tiles, now, k);
    if (h - t > hp::EAT_FIRST_MARGIN) {
        if (config::DEBUG) ct.output_log("SPLIT eat-first", now, h, t);
        return 0;
    }
    if (!actions::may_split(ct, k, false)) return 0;
    // issue #28: the child is sure to have no room
    if (safety::split_trapped(m, tiles, k, now, checks::fog_ok(pol).room, pol)) {
        if (config::DEBUG) ct.output_log("SPLIT trapped", now, k);
        return 0;
    }
    // spec 2026-10-06-child-task §3b: no unconditional split until a sure simulated ray reaches the child (the TASK
    // word must get through); asked again every turn the rule wants to split, no time limit
    if (hp::CHILD_TASK && childtask::ray_hits_child(m, tiles, k, now) == 0) {
        if (config::DEBUG) ct.output_log("SPLIT noray", now, k);
        return 0;
    }
    if (config::DEBUG) ct.output_log("SPLIT rule1", now, k, L, "H=" + std::to_string(h), "T=" + std::to_string(t));
    return k;
}

bool is_candidate(const mapping::Map& m, int idx, int now, int arrive)
{
    const std::size_t i = static_cast<std::size_t>(idx);
    if (m.pearl.at(i) && now - m.last_seen.at(i) <= hp::PAST_FEW_ROUNDS) return true;
    const int ns = m.next_spawn.at(i);
    return 0 < ns && ns <= arrive;
}

int head_pearls(const mapping::Map& m, const std::vector<int>& tiles, int head, int now, int length)
{
    if (head < 0 || tiles.empty()) return 0;
    const int depth = std::min(pathfinding::free_steps(length), hp::EAT_FIRST_MAX_STEPS);
    const std::vector<int>& pearl = m.pearl;
    const std::vector<int>& last_seen = m.last_seen;
    auto eats = [&](int idx) { return pearl[static_cast<std::size_t>(idx)] ? 1 : 0; };
    auto ok = [&](int idx, int step, int slot) {
        return last_seen[static_cast<std::size_t>(idx)] == now && (step == 0 || m.edge[static_cast<std::size_t>(slot)] != 0);
    };
    return _most_pearls(m, head, tiles, {}, depth, now, eats, ok);
}

int tail_pearls(const mapping::Map& m, const std::vector<int>& tiles, int now, int k)
{
    if (tiles.empty() || tiles[0] < 0) return 0;
    const int depth = std::min(pathfinding::free_steps(k), hp::EAT_FIRST_MAX_STEPS);
    const int n = static_cast<int>(tiles.size());
    // Python slice bounds (k can't be negative at the call site, but the slice rule is kept)
    const int cut = k < 0 ? std::max(0, n + k) : std::min(k, n);
    std::vector<int> child(tiles.begin(), tiles.begin() + cut);       // reversed(tiles[:k]): tail first, its head last
    std::reverse(child.begin(), child.end());
    std::set<int> parent;
    for (int i = cut; i < n; ++i)
        if (tiles[static_cast<std::size_t>(i)] >= 0) parent.insert(tiles[static_cast<std::size_t>(i)]);
    auto eats = [&](int idx) { return is_candidate(m, idx, now, now) ? 1 : 0; };
    return _most_pearls(m, tiles[0], child, parent, depth, now, eats, [](int, int, int) { return true; });
}

int _most_pearls(const mapping::Map& m, int start, const std::vector<int>& body, const std::set<int>& blocked, int depth,
                 int now, const std::function<int(int)>& eats, const std::function<bool(int, int, int)>& ok)
{
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    int best = 0;
    std::function<void(int, const std::vector<int>&, int, int)> walk = [&](int cur, const std::vector<int>& body, int step, int got) {
        if (got > best) best = got;
        if (step == depth) return;
        const int b = cur * 4;
        for (int e = 0; e < 4; ++e) {
            const int n = nbr[static_cast<std::size_t>(b + e)];
            if (n < 0 || blocked.count(n) || std::find(body.begin(), body.end(), n) != body.end() ||
                (occ[static_cast<std::size_t>(n)] && last_seen[static_cast<std::size_t>(n)] == now) || !ok(n, step, b + e))
                continue;
            const int g = eats(n);
            std::vector<int> nb = body;
            nb.push_back(n);
            if (!g) nb.erase(nb.begin());
            walk(n, nb, step + 1, got + g);
        }
    };
    walk(start, body, 0, 0);
    return best;
}

}  // namespace splitting
