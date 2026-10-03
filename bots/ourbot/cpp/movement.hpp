// Port of movement.py (module spec docs/specs/cpp-port/movement.md): the last check before a step is sent,
// the trapped ladder (split, portal, trade, nothing), and the free-step sprint. No state of its own.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include <array>
#include <set>
#include <string>
#include <tuple>
#include <vector>

namespace movement {

// movement.py:42. Index with py_at: Python's DIRS[d] wraps a negative d.
inline const std::array<unswbc::Direction, 4> DIRS = {
    unswbc::Direction(unswbc::Direction::NORTH), unswbc::Direction(unswbc::Direction::EAST),
    unswbc::Direction(unswbc::Direction::SOUTH), unswbc::Direction(unswbc::Direction::WEST)};

// movement.py:43. DIR_INT[direction] as in Python: N=0 E=1 S=2 W=3.
struct DirInt {
    int operator[](unswbc::Direction d) const
    {
        return d.value == unswbc::Direction::NORTH ? 0
             : d.value == unswbc::Direction::EAST  ? 1
             : d.value == unswbc::Direction::SOUTH ? 2
                                                   : 3;
    }
};
inline constexpr DirInt DIR_INT{};

std::string why_not(const mapping::Map& m, int head, int d, int now, const policy::Policy& pol);       // :46
bool can_move(const mapping::Map& m, int head, int d, int now, const policy::Policy& pol);             // :85
int first_safe(const mapping::Map& m, int head, int d, int now, const policy::Policy& pol);            // :90
int last_resort(const mapping::Map& m, int head, int now, const policy::Policy& pol);                 // :101
int portal_step(const mapping::Map& m, int head, int now);                                             // :120
// :155. "split", "portal", "trapped" or "none".
std::string trapped(unswbc::Controller& ct, const mapping::Map& m, int head, int now, const policy::Policy& pol);
// :190. (what, the direction moved or -1). The queen is &pol == &policy::QUEEN (Python's `is`).
std::tuple<std::string, int> _trapped(unswbc::Controller& ct, const mapping::Map& m, int head, int now,
                                      const policy::Policy& pol);
// :214. The direction sent, or -1.
int step(unswbc::Controller& ct, const mapping::Map& m, int head, int d, int now, const policy::Policy& pol);

}  // namespace movement
