// Port of normal_turn.py (state only so far): the per-process globals (normal_turn.py:106-109).
// POL (= policy::NORMAL, never reassigned) and the module references _load_rest binds are not state.
#pragma once

namespace normal_turn {

inline bool _first = true;       // this process hasn't played a turn yet
inline bool _rest = false;       // _load_rest has run
inline int pocket_left = 0;      // turns left on a pocket route, the split turn included; 0 = not in a pocket
inline int unit_limit = 0;       // the most dragons our team may have; main sets it once; 0 = no pocket routes

}  // namespace normal_turn
