// Port of pathfinding.py (module spec docs/specs/cpp-port/pathfinding.md). Functions in the Python file's
// order; every line mirrors its Python counterpart (file:line in the comments).
#include "pathfinding.hpp"
#include <algorithm>
#include <cstdlib>
#include <stdexcept>

namespace pathfinding {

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
