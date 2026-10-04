// Port of selfbody.py: exact tracking of our own body.
// Fields in SelfBody.__slots__ order with SelfBody.__init__ defaults (selfbody.py:48-60).
#pragma once
#include "actions.hpp"
#include "mapping.hpp"
#include <optional>
#include <vector>

namespace unswbc { class Controller; }

namespace selfbody {

class SelfBody {
public:
    // selfbody.py:51. All defaults are the member initialisers below.
    SelfBody() = default;

    int head() const;                              // selfbody.py:64, tiles[-1]; IndexError when empty
    int tail() const;                              // selfbody.py:67, tiles[0]; IndexError when empty
    int known() const;                             // selfbody.py:70, tiles >= 0
    void predict(unswbc::Controller& ct, mapping::Map& m);   // selfbody.py:75
    void update(unswbc::Controller& ct, mapping::Map& m);    // selfbody.py:126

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
