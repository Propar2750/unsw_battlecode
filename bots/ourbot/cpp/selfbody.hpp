// Port of selfbody.py (state only so far): exact tracking of our own body.
// Fields in SelfBody.__slots__ order with SelfBody.__init__ defaults (selfbody.py:48-60).
#pragma once
#include "actions.hpp"
#include <optional>
#include <vector>

namespace selfbody {

class SelfBody {
public:
    std::vector<int> tiles;                        // tail first, head last; -1 unknown
    int length = 0;
    int head_seq = 0;
    std::optional<std::vector<int>> predicted;     // None (no prediction) differs from []
    int predicted_seq = 0;
    std::optional<actions::Action> last_action;    // actions.take()'s tuple, or None
    std::vector<int> eaten;
    int _added = 0;
    std::vector<int> _dropped;
};

}  // namespace selfbody
