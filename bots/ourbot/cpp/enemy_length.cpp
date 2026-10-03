// Port of enemy_length.py: length estimates for enemy dragons from the 7x7 window.
// Spec docs/specs/cpp-port/enemy_length.md.
#include "enemy_length.hpp"
#include <algorithm>

namespace enemy_length {

void EnemyLengths::update(unswbc::Controller&, mapping::Map& m)
{
    const std::vector<int>& enemy_view = m.enemy_view;
    if (enemy_view.empty()) return;                    // enemy_length.py:75
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    const std::vector<int>& nbr = m.nbr;
    const int now = last_seen[static_cast<std::size_t>(enemy_view[0])];

    // 1. enemy segments in view, grouped by id: id -> {idx: facing} (insertion order), id -> head idx
    PyDict<int, PyDict<int, int>> segs;
    PyDict<int, int> heads;
    for (int idx : enemy_view) {
        int v = occ[static_cast<std::size_t>(idx)];
        int did = v >> 5;
        if (!segs.contains(did)) segs.set(did, PyDict<int, int>{});
        segs.get(did).set(idx, (v >> 3) & 3);
        if ((v >> 2) & 1) heads.set(did, idx);
    }

    for (auto& kv : segs) {
        const int did = kv.first;
        PyDict<int, int>& facing = kv.second;
        const int seen = static_cast<int>(facing.size());
        const int head = heads.contains(did) ? heads.get(did) : -1;
        bool sure = false;
        if (head >= 0) {
            // 2. walk tail-ward from the head
            std::vector<int> visited{head};            // a set in Python; only membership and len are used
            auto in_visited = [&](int p) { return std::find(visited.begin(), visited.end(), p) != visited.end(); };
            int t = head;
            while (true) {
                int nxt = -1;
                const int tb = t * 4;
                for (int d = 0; d < 4; ++d) {
                    int p = nbr[static_cast<std::size_t>(tb + d)];
                    if (p >= 0 && facing.contains(p) && !in_visited(p) &&
                        nbr[static_cast<std::size_t>(p * 4 + facing.get(p))] == t) {
                        nxt = p;
                        break;
                    }
                }
                if (nxt < 0) break;
                visited.push_back(nxt);
                t = nxt;
            }
            // 3. one chain, and nothing unseen could follow the last tile
            if (static_cast<int>(visited.size()) == seen) {
                sure = true;
                const int tb = t * 4;
                for (int d = 0; d < 4; ++d) {
                    int q = nbr[static_cast<std::size_t>(tb + d)];
                    if (q == -1) continue;             // kelp
                    if (q < 0 || last_seen[static_cast<std::size_t>(q)] != now) {
                        sure = false;                  // unknown portal exit, or out of view
                        break;
                    }
                }
            }
        }
        // 4. overwrite this id's record
        table.set(did, std::make_tuple(now, sure, seen));
    }
}

}  // namespace enemy_length
