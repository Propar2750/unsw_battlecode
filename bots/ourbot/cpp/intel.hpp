// Port of intel.py (state only so far): this process's sonar memory and the heard pearl claims.
#pragma once
#include "pyutil.hpp"
#include <optional>
#include <tuple>
#include <vector>

namespace intel {

// intel.py:60. tile idx -> last round the pearl searches skip it. pearls::claimed is this same dict.
inline PyDict<int, int> claimed;

// intel.py:83-121. Fields in reset() order (a plain __dict__ class: Python's attribute order).
class Intel {
public:
    std::vector<std::tuple<int, int, int>> merge_msgs;            // (x, y, length)
    std::vector<std::tuple<int, int, int, int, int>> probes;      // PORTAL_PROBE (x, y, length, stuck, intent)
    std::optional<std::tuple<int, int, int>> queen;               // (x, y, round) or None
    std::vector<int> reported;                                    // tiles, first-heard order
    std::vector<int> distress;                                    // dragon ids
    bool doomed = false;
    int claim = -1;
    int last_claim = -1;
};

inline Intel board;   // intel.py:427

}  // namespace intel
