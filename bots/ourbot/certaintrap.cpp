// Certain trap checks. Spec docs/specs/2026-10-09-enoptl.md §2.
#include "certaintrap.hpp"
#include <cstddef>

namespace certaintrap {

// Spec 2026-10-06-defense-r05 §2 (R0.5). open[t] counts t's open sides; a tile with <= 1 is marked dead when pushed,
// so each tile is pushed at most once, and popping it takes one side from every live non-enemy tile across an open
// edge (one per slot: two slots into the same tile take two).
std::vector<char> tiles(const mapping::Map& m, int now)
{
    const std::vector<int>& edge = m.edge;
    const std::vector<int>& nbr = m.nbr;
    const std::size_t n = static_cast<std::size_t>(m.n);
    std::vector<char> dead(n, 0);
    std::vector<char> enemy(n, 0);                               // enemy tiles seen this round: walls
    for (std::size_t t = 0; t < n; ++t) enemy[t] = m.is_enemy(static_cast<int>(t), now, 0) ? 1 : 0;
    std::vector<int> open(n, 0);
    std::vector<int> queue;
    for (std::size_t t = 0; t < n; ++t) {
        if (enemy[t]) continue;
        int c = 0;
        for (std::size_t s = t * 4; s < t * 4 + 4; ++s) {
            const int e = edge[s];
            if (e == 0 || e == 3) c += 1;                        // fog or portal: open for good
            else if (e == 1 && nbr[s] >= 0 && !enemy[static_cast<std::size_t>(nbr[s])]) c += 1;
        }
        open[t] = c;
        if (c <= 1) {
            dead[t] = 1;
            queue.push_back(static_cast<int>(t));
        }
    }
    for (std::size_t i = 0; i < queue.size(); ++i) {
        const std::size_t t = static_cast<std::size_t>(queue[i]);
        for (std::size_t s = t * 4; s < t * 4 + 4; ++s) {
            if (edge[s] != 1 || nbr[s] < 0) continue;
            const std::size_t nb = static_cast<std::size_t>(nbr[s]);
            if (enemy[nb] || dead[nb]) continue;
            open[nb] -= 1;
            if (open[nb] <= 1) {
                dead[nb] = 1;
                queue.push_back(static_cast<int>(nb));
            }
        }
    }
    return dead;
}

// Spec 2026-10-09-enoptl §2.2 (rules in the header). reached[t] marks the Search's order; the peel is tiles()'s
// queue pass with "an open edge into a reached tile" in place of "an open edge into a non-enemy tile", and the
// neck's death never taking a side from the head. The empty VirtualBody makes our own body transparent: no tile is
// in its seg, our cells have occ 0, and m.self_seq (the turn-start body) is only read when body is nullptr.
bool timed(const mapping::Map& m, const std::vector<int>& end_body, int now)
{
    if (end_body.empty()) return false;
    const int head = end_body.back();
    if (head < 0) return false;
    const int neck = end_body.size() >= 2 ? end_body[end_body.size() - 2] : -1;   // -1: none known
    const pathfinding::VirtualBody none(std::vector<int>{});   // our own body blocks nothing
    pathfinding::Search search(m, head, now, 0, &none, true, nullptr, true, false, true);
    search.run();
    const std::vector<int>& edge = m.edge;
    const std::vector<int>& nbr = m.nbr;
    const std::size_t n = static_cast<std::size_t>(m.n);
    std::vector<char> reached(n, 0);
    for (int t : search.order) reached[static_cast<std::size_t>(t)] = 1;   // the head and every tile reached
    std::vector<char> dead(n, 0);
    std::vector<int> open(n, 0);
    std::vector<int> queue;
    for (int ti : search.order) {
        const std::size_t t = static_cast<std::size_t>(ti);
        int c = 0;
        for (std::size_t s = t * 4; s < t * 4 + 4; ++s) {
            const int e = edge[s];
            if (e == 0 || e == 3) c += 1;                        // fog or portal: open for good
            else if (e == 1 && nbr[s] >= 0 && reached[static_cast<std::size_t>(nbr[s])]) c += 1;
        }
        open[t] = c;
        if (c <= 1) {
            dead[t] = 1;
            queue.push_back(ti);
        }
    }
    for (std::size_t i = 0; i < queue.size(); ++i) {
        const std::size_t t = static_cast<std::size_t>(queue[i]);
        for (std::size_t s = t * 4; s < t * 4 + 4; ++s) {
            if (edge[s] != 1 || nbr[s] < 0) continue;
            const std::size_t nb = static_cast<std::size_t>(nbr[s]);
            if (!reached[nb] || dead[nb]) continue;
            if (static_cast<int>(nb) == head && static_cast<int>(t) == neck) continue;   // the way in stays
            open[nb] -= 1;
            if (open[nb] <= 1) {
                dead[nb] = 1;
                queue.push_back(static_cast<int>(nb));
            }
        }
    }
    return dead[static_cast<std::size_t>(head)] != 0;
}

}  // namespace certaintrap
