// Port of explorer.py (module spec docs/specs/cpp-port/explorer.md): the step towards the nearest unexplored thing.
#pragma once
#include "mapping.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include <optional>
#include <tuple>
#include <vector>

namespace explorer {

inline std::vector<PyLogLine> ally_log;   // explorer.py:26: DEBUG lines normal_turn prints and empties

// explorer.py:96: (distance, first step, tile reached, crossing dir or -1)
using Cand = std::tuple<int, int, int, int>;

// explorer.py:29. The whole path of directions, or nullopt (Python None).
std::optional<std::vector<int>> explore_dir(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                            int now, int heading, const policy::Policy& pol);
// explorer.py:136. Sorts cands in place.
void _sort(const mapping::Map& m, std::vector<Cand>& cands, int head, int now, int heading, const policy::Policy& pol);

}  // namespace explorer
