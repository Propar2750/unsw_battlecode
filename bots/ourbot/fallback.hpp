// Port of fallback.py (module spec docs/specs/cpp-port/fallback.md): the direction to step in when there is
// no pearl target and no exploring step. No state of its own.
#pragma once
#include "mapping.hpp"
#include "policy.hpp"
#include <tuple>
#include <vector>

namespace fallback {

inline constexpr int SPLIT = -2;   // fallback.py:12

// fallback.py:15. (direction, code); code -1 = nothing checked. dirs is non-empty. Room checks at the pol's
// fog_ok level (the queen's R2 turns fog into ROOM / DEAD_END): the first ROOM dir, else the first fog dir, else
// the DEAD_END dir with the most tiles counted (first of equals). The queen (spec 2026-10-07-queen-room-tiers-distress
// B3.7, revision 4: no tier 3): the first ROOM dir at room tier 1, else tier 2's whole pick (its first ROOM dir, else
// its first fog dir, else the DEAD_END dir with the most tiles counted at tier 2); so _decide's SPLIT only follows
// when both tiers fail.
std::tuple<int, int> _pick(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now,
                           const std::vector<int>& dirs, const policy::Policy& pol);
// fallback.py:42. A direction, SPLIT, or -1. Python's heading=0 and avoid_heads=True come before the
// keyword-only pol, so they have no C++ default.
int fallback_dir(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now, int heading,
                 bool avoid_heads, const policy::Policy& pol);
// fallback.py:99. (answer, code).
std::tuple<int, int> _decide(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now,
                             const std::vector<int>& dirs, bool avoid_heads, const policy::Policy& pol);

}  // namespace fallback
