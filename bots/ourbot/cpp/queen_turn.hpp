// Port of queen_turn.py (state only so far): the per-process globals (queen_turn.py:78-79).
// POL (= policy::QUEEN), _CODE_RANK and the module references _load_rest binds are not state.
#pragma once

namespace queen_turn {

inline bool _first = true;       // this process hasn't played a turn yet
inline bool _rest = false;       // _load_rest has run

}  // namespace queen_turn
