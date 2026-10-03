// Port of patrol.py (spec docs/specs/cpp-port/patrol.md): the queen's pearl patrol.
#pragma once
#include "mapping.hpp"
#include "policy.hpp"
#include <optional>
#include <tuple>
#include <vector>

namespace patrol {

// patrol.py:16. (pearl tile, path) to patrol towards this turn, or None. The path is Search.path's (None never
// happens for a tile in dist with d > 0).
std::optional<std::tuple<int, std::optional<std::vector<int>>>> target(const mapping::Map& m, const std::vector<int>& tiles,
                                                                        int head, int now, int length,
                                                                        const policy::Policy& pol = policy::QUEEN);

}  // namespace patrol
