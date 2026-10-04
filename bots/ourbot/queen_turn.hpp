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
bool _split_safe(const mapping::Map& m, const std::vector<int>& tiles, int head, int k, int now);       // :166
bool _patrol(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
             int now);                                                                                   // :199
bool _idle(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head, int now,
           int heading);                                                                                 // :217
std::string _fallback(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                      int now, int heading);                                                             // :281
int _least_risky(const mapping::Map& m, const std::vector<int>& tiles, int head, int now);              // :300

}  // namespace queen_turn
