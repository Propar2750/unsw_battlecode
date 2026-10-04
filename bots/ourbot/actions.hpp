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

// actions.py:17. Records ("move", [d]) BEFORE the helper call; a later call overwrites it (last action wins).
void move(unswbc::Controller& ct, unswbc::Direction d);
// actions.py:24. Records ("move", copy of dirs), then ct.make_moves(copy).
void moves(unswbc::Controller& ct, const std::vector<unswbc::Direction>& dirs);
// actions.py:33. Records ("split", k), then ct.do_split(k).
void split(unswbc::Controller& ct, int k);
// actions.py:40. The recorded action (None if nothing was sent), and clear it.
std::optional<Action> take();

}  // namespace actions
