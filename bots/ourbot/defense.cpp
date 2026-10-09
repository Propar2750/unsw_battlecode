// Port of defense.py. Spec docs/specs/cpp-port/defense.md.
#include "defense.hpp"
#include "actions.hpp"
#include "certaintrap.hpp"
#include "checks.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include "stay.hpp"
#include <algorithm>
#include <cstddef>
#include <optional>
#include <utility>

namespace defense {

namespace {
// Python's `x in lst` on a list.
bool in_list(const std::vector<int>& v, int x) { return std::find(v.begin(), v.end(), x) != v.end(); }
}  // namespace

bool defend(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now)
{
    const unswbc::Position pos = ct.get_position();
    const int head = m.idx(pos.x, pos.y);
    const std::vector<int>& tiles = body.tiles;
    if (head < 0 || tiles.empty()) return false;
    const int length = ct.get_length();
    const Ends ends = end_tiles(m, tiles, head, now, length);
    if (ends.size() == 0) return false;
    auto [reached_by_head, flagged, dist] = flag_ends(m, ends, now);
    if (reached_by_head.empty()) return false;   // sonar reports and portal sides alone never trigger defense
    // R0.5 (spec 2026-10-06-defense-r05 §4.2): she never ends on a certain-death tile; a flagged dead end still
    // triggered defense above. Every end dead: pass, the queen chain goes on.
    const std::vector<char> dead = certaintrap::tiles(m, now);
    Ends alive;   // ends order kept
    int n_dead = 0;
    for (const auto& [t, end] : ends) {
        if (dead[static_cast<std::size_t>(t)]) n_dead += 1;
        else alive.set(t, end);
    }
    if (alive.size() == 0) return false;
    // spec 2026-10-09-queen-stay §S4: the stay end (her head, 0 steps, body after SPLIT 2) joins last, if she may
    // split 2, her tile is not certain death and staying is ROOM with allies as walls (no ally is asked to leave)
    if (stay::can(ct, tiles) && !dead[static_cast<std::size_t>(head)]) {
        const End still{{}, tiles, stay::body(tiles)};
        if (std::get<0>(safety::trap_class(m, std::get<2>(still), now, checks::Room::R3, POL)) == safety::ROOM) {
            Ends one;
            one.set(head, still);
            const Flags f = flag_ends(m, one, now);   // its own flag and dist, by the same rules
            if (f.flagged.count(head) != 0) flagged.insert(head);
            dist.set(head, f.dist.get(head));
            alive.set(head, still);
        }
    }
    const auto [e, code, reached, checked] = choose(m, alive, flagged, dist, now);
    const std::vector<int>& path = std::get<0>(alive.get(e));
    if (config::DEBUG)
        ct.output_log("DEFENSE", now, e, "safe=" + std::to_string(flagged.count(e) == 0 ? 1 : 0),
                      "trap=" + TRAP_NAMES[code], "reached=" + std::to_string(reached),
                      "dist=" + std::to_string(dist.get(e)), "steps=" + std::to_string(path.size()),
                      "checked=" + std::to_string(checked), "dead=" + std::to_string(n_dead));
    if (path.empty()) {
        stay::act(ct, m, head, now, "defense", -1);   // §S4: no distress in defense
    } else if (path.size() == 1) {
        movement::step(ct, m, head, path[0], now, POL);
    } else {
        std::vector<unswbc::Direction> dirs;
        for (int d : path) dirs.push_back(py_at(movement::DIRS, d));
        actions::moves(ct, dirs);
    }
    return true;
}

Ends end_tiles(const mapping::Map& m, const std::vector<int>& tiles, int head, int now, int length)
{
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& edge = m.edge;
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    const std::vector<int>& pearl = m.pearl;
    const int depth = pathfinding::free_steps(length);   // defense-r05 §1: free steps only, no other cap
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
                if (n < 0 || (e == 3 && !m.portal_exit_seen(b + d, now)) || n == head || ends.contains(n)
                    || (step != 0 && e == 0) || last_seen[static_cast<std::size_t>(n)] != now || in_list(bd, n)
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

Flags flag_ends(const mapping::Map& m, const Ends& ends, int now)
{
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    // (head, length): enemy heads seen this round, in enemy_view order without repeats; E4 sets every length
    std::vector<std::pair<int, int>> heads;
    for (int h : m.enemy_view) {
        if (!(occ[static_cast<std::size_t>(h)] & 4) || last_seen[static_cast<std::size_t>(h)] != now) continue;
        if (std::any_of(heads.begin(), heads.end(), [h](const auto& hl) { return hl.first == h; })) continue;
        const std::optional<int> length = safety::reach_length(m, h, checks::Enemy::E4);
        if (length) heads.emplace_back(h, *length);
    }
    const int no_reach = NO_REACH();
    Flags out;
    for (const auto& [e, end] : ends) {
        std::set<int> after;   // her simulated body after this end's path
        for (int t : std::get<2>(end))
            if (t >= 0) after.insert(t);
        int d = no_reach;
        for (const auto& [h, length] : heads) {
            if (!safety::in_view_box(m, h, e)) continue;   // it can't see her there
            const int s = safety::reach_steps(m, h, e, length, after, now);
            if (s > 0 && s < d) d = s;
        }
        if (d < no_reach) out.reached_by_head.insert(e);
        // E4: a tile a sonar-reported enemy could see and reach, or a portal-side tile (an enemy can come out next
        // to her unseen), counts as flagged too (spec §8 N1, queen-survival spec §1)
        if (d < no_reach || safety::reported_danger(m, e, after, now) || safety::portal_side(m, e, now))
            out.flagged.insert(e);
        out.dist.set(e, d);
    }
    return out;
}

std::tuple<int, int, int, int> choose(const mapping::Map& m, const Ends& ends, const std::set<int>& flagged,
                                      const Dist& dist, int now)
{
    // spec 2026-10-06-defense-r05 §4.3: every end is checked; key (flagged, code, code == ROOM ? 0 : -reached,
    // -dist, is_stay, len(path), order), smallest first. order (the BFS order) is unique, so the key is total.
    // is_stay (spec 2026-10-09-queen-stay §S4): an empty path; on a tie up to dist a move wins (it keeps her length).
    using Key = std::tuple<bool, int, int, int, bool, int, int>;
    int best = -1, best_code = safety::DEAD_END, best_reached = 0;
    std::optional<Key> best_key;
    int checked = 0;
    for (const auto& [e, end] : ends) {
        const auto [code, reached] = safety::trap_class(m, std::get<2>(end), now, checks::Room::R3, POL);   // raw codes
        const Key key{flagged.count(e) != 0, code, code == safety::ROOM ? 0 : -reached, -dist.get(e),
                      std::get<0>(end).empty(), static_cast<int>(std::get<0>(end).size()), checked};
        checked += 1;
        if (!best_key.has_value() || key < *best_key) {
            best = e;
            best_key = key;
            best_code = code;
            best_reached = reached;
        }
    }
    return {best, best_code, best_reached, checked};
}

}  // namespace defense
