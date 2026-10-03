// Port of pathfinding.py (module spec docs/specs/cpp-port/pathfinding.md). Functions in the Python file's
// order; every line mirrors its Python counterpart (file:line in the comments).
#include "pathfinding.hpp"
#include <algorithm>
#include <cstddef>
#include <cstdlib>
#include <stdexcept>
#include <utility>

namespace pathfinding {

// pathfinding.py:57-74. idx >= 0 at every call (a tile from nbr), as in mapping's readers.
bool can_enter(const mapping::Map& m, int idx, int t, int now, int max_age, const VirtualBody* body)
{
    if (body == nullptr) {
        if (m.is_self(idx) && m.my_length - m.self_index(idx) > t - 1) return false;
    } else {
        if (body->seg.contains(idx)) {
            const int k = body->seg.get(idx);
            if (body->length - k > t - 1) return false;
        }
    }
    const std::size_t i = static_cast<std::size_t>(idx);
    return !(m.occ[i] != 0 && now - m.last_seen[i] <= max_age) && m.reserved.count(idx) == 0;
}

// pathfinding.py:94-104. dict(zip(tiles, range(L - 1, -1, -1))): a repeated tile keeps its first slot and
// takes its last (head-side) index, as PyDict::set overwrites in place. -1 is a key exactly when -1 is in
// tiles, so tiles[::-1].index(-1) always finds one (Python's ValueError path can't be reached).
VirtualBody::VirtualBody(std::vector<int> tiles) : tiles(std::move(tiles))
{
    const int L = length = static_cast<int>(this->tiles.size());
    for (int i = 0; i < L; ++i) seg.set(this->tiles[static_cast<std::size_t>(i)], L - 1 - i);
    if (seg.contains(-1)) {
        seg.erase(-1);
        int k = 0;                                   // tiles[::-1].index(-1)
        while (this->tiles[static_cast<std::size_t>(L - 1 - k)] != -1) ++k;
        known_prefix = k;
    } else {
        known_prefix = L;
    }
}

namespace {
// pathfinding.py:320-321, _SKIP: the edge codes Search does not follow, by (known_only, portals). `any`
// false is Python's None ((False, True)): no edge is read at all. Codes: 0 unseen, 3 portal.
struct Skip {
    bool any;
    bool unseen;     // 0 in the tuple: known_only
    bool portal;     // 3 in the tuple: not portals
};
Skip _SKIP(bool known_only, bool portals) { return Skip{known_only || !portals, known_only, !portals}; }
// edge[base + d] in skip
bool in_skip(const Skip& skip, int code) { return (code == 0 && skip.unseen) || (code == 3 && skip.portal); }
}  // namespace

// pathfinding.py:135-152. start = -1 still writes key -1 into dist / parent / first / order; the queue
// stays empty. avoid_first is used only if truthy (non-empty) and start >= 0.
Search::Search(const mapping::Map& m, int start, int now, int max_age, const VirtualBody* body, bool known_only,
               const std::set<int>* avoid_first, bool portals)
    : m(&m), start(start), now(now), max_age(max_age), body(body), known_only(known_only), portals(portals)
{
    dist.set(start, 0);
    parent.set(start, std::tuple<int, int>(-1, -1));
    first.set(start, -1);
    order.push_back(start);
    if (start >= 0) queue.push_back(start);
    if (avoid_first != nullptr && !avoid_first->empty() && start >= 0) _expand_start(*avoid_first);
}

// pathfinding.py:154-183
void Search::_expand_start(const std::set<int>& avoid)
{
    const mapping::Map& mm = *m;
    const std::vector<int>& nbr = mm.nbr;
    const Skip skip = _SKIP(known_only, portals);
    const std::vector<int>* edge = skip.any ? &mm.edge : nullptr;
    const bool unlinked_unseen = known_only && portals;    // without portals an unlinked portal is kelp
    const int base = start * 4;
    if (queue.empty()) throw std::out_of_range("pop from an empty deque");
    queue.pop_front();
    for (int d = 0; d < 4; ++d) {
        const int nxt = py_at(nbr, base + d);
        if (nxt < 0) {
            if (nxt == -2 && unlinked_unseen) unseen_skipped = true;
            continue;
        }
        if (edge != nullptr && in_skip(skip, py_at(*edge, base + d))) {
            if (py_at(*edge, base + d) == 0) unseen_skipped = true;    // only known_only skips code 0
            continue;
        }
        if (avoid.count(nxt) != 0 || dist.contains(nxt) || !can_enter(mm, nxt, 1, now, max_age, body)) continue;
        dist.set(nxt, 1);
        parent.set(nxt, std::tuple<int, int>(start, d));
        first.set(nxt, d);
        order.push_back(nxt);
        queue.push_back(nxt);
    }
}

// pathfinding.py:185-186
bool Search::reached(int idx) const { return dist.contains(idx); }

// pathfinding.py:188-190
bool Search::complete() const { return queue.empty(); }

// pathfinding.py:205-214. parent.get throws on a missing key (Python's KeyError); the chain always ends
// at start, so it can't.
std::optional<std::vector<int>> Search::path_tiles(int idx) const
{
    if (!parent.contains(idx)) return std::nullopt;
    std::vector<int> tiles;
    while (idx != start) {
        tiles.push_back(idx);
        idx = std::get<0>(parent.get(idx));
    }
    std::reverse(tiles.begin(), tiles.end());
    return tiles;
}

// pathfinding.py:216-225
std::optional<std::vector<int>> Search::path(int idx) const
{
    if (!parent.contains(idx)) return std::nullopt;
    std::vector<int> dirs;
    while (idx != start) {
        const auto [p, d] = parent.get(idx);
        idx = p;
        dirs.push_back(d);
    }
    std::reverse(dirs.begin(), dirs.end());
    return dirs;
}

// pathfinding.py:378-385. length + 3 can be negative (a nonsense length), so floor division.
int free_steps(int length)
{
    return std::max(1, py_floordiv(length + 3, 4));
}

// pathfinding.py:388-406. The for/else: no direction leads to t -> None. A start of -1 would index nbr from
// the end in Python, so nbr goes through py_at.
std::optional<std::vector<int>> tiles_to_dirs(const mapping::Map& m, int start, const std::vector<int>& tiles)
{
    const std::vector<int>& nbr = m.nbr;
    std::vector<int> dirs;
    int cur = start;
    for (int t : tiles) {
        const int b = cur * 4;
        bool hit = false;
        for (int d = 0; d < 4; ++d) {
            if (py_at(nbr, b + d) == t) {
                dirs.push_back(d);
                hit = true;
                break;
            }
        }
        if (!hit) return std::nullopt;
        cur = t;
    }
    return dirs;
}

// pathfinding.py:409-414. a, b may be negative: Python's % and //. w == 0 raises ZeroDivisionError there.
int torus_dist(const mapping::Map& m, int a, int b)
{
    const int w = m.w, h = m.h;
    if (w == 0) throw std::domain_error("torus_dist: integer division or modulo by zero");
    const int dx = std::abs(py_mod(a, w) - py_mod(b, w));
    const int dy = std::abs(py_floordiv(a, w) - py_floordiv(b, w));
    return std::min(dx, w - dx) + std::min(dy, h - dy);
}

}  // namespace pathfinding
