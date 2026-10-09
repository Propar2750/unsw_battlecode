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
bool _split_safe(const mapping::Map& m, const std::vector<int>& tiles, int head, int k, int now);       // :166
bool _idle(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head, int now,
           int heading);                                                                                 // :217
// Spec 2026-10-08-queen-fallback-escape-split: if fallback_dir's step lands on a certaintrap::tiles tile and
// movement::escape_split gives a k > 0 that may_split allows (the last slot too), she splits k, calls distress and
// returns "split" (DEBUG "QUEEN fallback <round> escape <k> <L>"); otherwise she takes the step ("fallback").
// The stay (spec 2026-10-09-queen-stay §S3): if stay::can and _split_safe(m, tiles, head, stay::K, now), the adjacent
// allies (stay::allies_next_to) go to fallback_dir as the stay's candidates; on STAY she splits 2 with a distress call
// naming the ally on the chosen side (stay::act "fallback") and returns "stay". No stay possible (length < 4, a -1
// tile, the last slot, an enemy reaching her tile, no adjacent ally): fallback_dir is asked as before.
// Revision 3, the escape split first: on STAY, fallback_dir is asked again without the stay for the step d0 she would
// otherwise take; d0 >= 0 onto a certaintrap::tiles tile with an escape k > 0 that may_split allows: the escape split
// above ("split"). Else (d0 < 0: SPLIT / -1 without the stay; d0 not certain death; k == 0; no slot for k) she stays.
std::string _fallback(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                      int now, int heading);                                                             // :281
int _least_risky(const mapping::Map& m, const std::vector<int>& tiles, int head, int now);              // :300

}  // namespace queen_turn
