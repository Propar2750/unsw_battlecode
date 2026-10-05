// Body tracking. Spec docs/specs/2026-10-05-body-tracking.md (§3: update steps 1-3, confirmed_tail, walk).
#include "bodytrack.hpp"
#include <algorithm>

namespace bodytrack {

namespace {

constexpr int WALK_CAP = 49;                             // spec §3: cycle guard (a 7x7 view holds 49 cells)

std::size_t u(int i) { return static_cast<std::size_t>(i); }
int id_of(int v) { return v >> 5; }
bool is_head(int v) { return ((v >> 2) & 1) != 0; }
int facing(int v) { return (v >> 3) & 3; }
bool in_view(const mapping::Map& m, int i, int now) { return m.last_seen[u(i)] == now; }
bool contains(const std::vector<int>& v, int i) { return std::find(v.begin(), v.end(), i) != v.end(); }

}  // namespace

bool confirmed_tail(const mapping::Map& m, int idx, int now)
{
    const int v = m.occ[u(idx)];
    if (v == 0 || is_head(v) || !in_view(m, idx, now)) return false;
    const int id = id_of(v);
    for (int d = 0; d < 4; ++d) {
        const int q = m.nbr[u(idx * 4 + d)];
        if (q == -1) continue;                           // kelp: nothing behind it
        if (q < 0) return false;                         // unknown portal exit: a predecessor may be behind it
        if (!in_view(m, q, now)) return false;           // not seen this turn: not sure
        const int vq = m.occ[u(q)];
        if (vq == 0 || id_of(vq) != id || is_head(vq)) continue;   // empty, another dragon, or its own head
        if (m.nbr[u(q * 4 + facing(vq))] == idx) return false;     // a segment of ours facing idx: idx is not the tail
    }
    return true;
}

void walk(mapping::Map& m, int idx, int label, int now, bool fresh, std::vector<int>& fresh_cells)
{
    const int v0 = m.occ[u(idx)];
    if (v0 == 0 || !in_view(m, idx, now)) return;
    const int id = id_of(v0);
    int c = idx, r = label;
    for (int step = 0;; ++step) {
        if (fresh) {
            m.vacate[u(c)] = r;
            m.vacate_id[u(c)] = id;
            if (!contains(fresh_cells, c)) fresh_cells.push_back(c);
        } else if (!contains(fresh_cells, c)) {          // a fresh label this turn wins over a carried walk
            m.vacate[u(c)] = r;
            m.vacate_id[u(c)] = id;
        }
        const int v = m.occ[u(c)];
        if (is_head(v) || step == WALK_CAP) return;
        const int nx = m.nbr[u(c * 4 + facing(v))];
        if (nx < 0 || !in_view(m, nx, now)) return;
        const int vn = m.occ[u(nx)];
        if (vn == 0 || id_of(vn) != id) return;
        c = nx;
        ++r;
    }
}

void update(mapping::Map& m, int now)
{
    // Step 1: carried labels against the view. The survivors are step 3's starts.
    std::vector<int> carried;
    for (int i : m.window) {
        const std::size_t ui = u(i);
        if (m.vacate[ui] == 0) continue;
        const int v = m.occ[ui];
        if (v == 0 || id_of(v) != m.vacate_id[ui] || m.vacate[ui] <= now) {
            m.vacate[ui] = 0;                            // empty, another id, or due and still held (ate / split)
            m.vacate_id[ui] = 0;
        } else {
            carried.push_back(i);
        }
    }
    // Step 2: fresh tails, labelled now + 1 and walked (overriding any label).
    std::vector<int> fresh_cells;
    for (int c : m.window)
        if (confirmed_tail(m, c, now)) walk(m, c, now + 1, now, true, fresh_cells);
    // Step 3: walks from the carried labels (from the label each start holds now), never over a fresh label.
    for (int c : carried)
        if (!contains(fresh_cells, c)) walk(m, c, m.vacate[u(c)], now, false, fresh_cells);
}

}  // namespace bodytrack
