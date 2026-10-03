// Port of communication.py (state only so far): the endgame merge target memory.
#pragma once
#include <optional>
#include <tuple>

namespace communication {

// communication.py:226-263. best is (x, y, length, round heard), or None.
class MergeTarget {
public:
    std::optional<std::tuple<int, int, int, int>> best;
};

inline MergeTarget merge_target;   // communication.py:267

}  // namespace communication
