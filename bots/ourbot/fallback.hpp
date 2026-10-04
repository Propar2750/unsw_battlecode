// Port of fallback.py (module spec docs/specs/cpp-port/fallback.md): the direction to step in when there is
// no pearl target and no exploring step. No state of its own.
#pragma once
#include "mapping.hpp"
#include "policy.hpp"
#include <tuple>
#include <vector>

namespace fallback {

inline constexpr int SPLIT = -2;   // fallback.py:12

// fallback.py:15. (direction, code); code -1 = nothing checked. dirs is non-empty.
std::tuple<int, int> _pick(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now,
                           const std::vector<int>& dirs, const policy::Policy& pol);
// fallback.py:42. A direction, SPLIT, or -1. Python's heading=0 and avoid_heads=True come before the
// keyword-only pol, so they have no C++ default.
int fallback_dir(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now, int heading,
                 bool avoid_heads, const policy::Policy& pol);
// fallback.py:99. (answer, code).
std::tuple<int, int> _decide(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now,
                             const std::vector<int>& dirs, bool avoid_heads, const policy::Policy& pol);
// fallback.py:120. A direction, SPLIT, or -1.
int first_turn_dir(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now, int heading,
                   const policy::Policy& pol);

}  // namespace fallback
