// Port of actions.py (state only so far): the action sent this turn, for SelfBody.predict.
#pragma once
#include "helper.hpp"
#include <optional>
#include <string>
#include <vector>

namespace actions {

// Python's tuple ("move", [Direction, ...]) or ("split", k). kind "move" uses dirs (helper Directions,
// as Python stores them), kind "split" uses k; the other member stays empty / 0.
struct Action {
    std::string kind;
    std::vector<unswbc::Direction> dirs;
    int k = 0;
};

inline std::optional<Action> _sent;   // actions.py:14 (None until move / moves / split)

}  // namespace actions
