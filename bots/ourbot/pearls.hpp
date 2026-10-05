// Port of pearls.py (state only so far).
#pragma once
#include "intel.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include <optional>
#include <tuple>
#include <vector>

namespace pearls {

inline PyDict<int, int> veto;                     // pearls.py:17: tile idx -> last round find_remembered_pearl skips it
inline PyDict<int, int>& claimed = intel::claimed;   // pearls.py:18: the same dict as intel.claimed (always aliased)

// (idx, dist, path) with path the directions N=0 E=1 S=2 W=3; nullopt = None.
using PearlResult = std::optional<std::tuple<int, int, std::vector<int>>>;

// pearls.py:46. Closest pearl we can walk to without sprinting, with room after eating it and every pearl on the
// way (#45); vetoes NO_WAY_BACK pearls.
PearlResult find_nearest_pearl(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                               const policy::Policy& pol);
// pearls.py:162. Closest remembered pearl beyond PEARL_RADIUS (first step checked only).
PearlResult find_remembered_pearl(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                                  const policy::Policy& pol);
// pearls.py:226. False if find_remembered_pearl's BFS can't find a candidate.
bool _remembered_in_reach(const mapping::Map& m, int head, int now, int free);

}  // namespace pearls
