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
