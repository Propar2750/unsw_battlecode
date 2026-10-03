// Port of portalprobe.py (state only so far): the portal probe of this process.
#pragma once
#include "pyutil.hpp"
#include <set>
#include <tuple>
#include <vector>

namespace portalprobe {

// portalprobe.py:48-63. Fields in __slots__ order with reset() values.
class Probe {
public:
    std::vector<int> sent;                                // Python tuple of direction ints
    int sent_from = -1;
    int self_expected = 0;
    std::set<int> wall_dirs;                              // Python set
    std::set<int> avoid_dirs;                             // Python set
    std::vector<std::tuple<int, int, int, int>> peers;    // (d, length, stuck, intent)
    int next_dir = -1;
    std::vector<PyLogLine> log;                           // DEBUG lines main prints
};

inline Probe probe;   // portalprobe.py:185

}  // namespace portalprobe
