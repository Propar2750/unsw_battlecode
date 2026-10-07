// Port of queen_turn.py: the queen's whole turn. Spec docs/specs/cpp-port/queen_turn.md.
// No state: POL (= policy::QUEEN) and _CODE_RANK are constants. Issue #9: no special first turn (first_turn,
// _first, _rest and _load_rest are gone); every turn, the first included, runs execute_turn's whole chain.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "selfbody.hpp"
#include <string>
#include <vector>

namespace queen_turn {

std::string execute_turn(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body,
                         int now);                                                                       // :102
// Spec docs/specs/2026-10-05-queen-early-distress.md, run by execute_turn after its chain. If the action sent this
// turn (actions::_sent, not cleared) is a move: her body after it (each step through m.nbr from head, the tail kept
// on a step whose tile has a pearl) and, if movement::boxed_after, intel::board.call_distress at the new head. No
// call: a split or no action, head < 0, no tiles, or a step onto an unknown tile (nbr < 0, e.g. an unknown portal).
// DEBUG after a call: "QUEEN early distress <round> <id> <side>", or "... <round> none" when no ally is next to her.
void _early_distress(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head, int now);
// Spec docs/specs/2026-10-08-queen-split-gate.md: may step 1b (splitting::decide + _split_safe) run this turn?
// now < QUEEN_SPLIT_UNTIL_ROUND and length >= SPLIT_MIN_LEN before round QUEEN_SPLIT_EARLY_ROUND, else
// >= QUEEN_SPLIT_MIN_LEN. length = her length at the start of the turn. The trapped/fallback split doesn't use it.
bool queen_may_split(int now, int length);
bool _split_safe(const mapping::Map& m, const std::vector<int>& tiles, int head, int k, int now);       // :166
bool _idle(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head, int now,
           int heading);                                                                                 // :217
std::string _fallback(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                      int now, int heading);                                                             // :281
int _least_risky(const mapping::Map& m, const std::vector<int>& tiles, int head, int now);              // :300

}  // namespace queen_turn
