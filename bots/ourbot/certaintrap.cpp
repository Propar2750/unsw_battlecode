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

}  // namespace certaintrap
