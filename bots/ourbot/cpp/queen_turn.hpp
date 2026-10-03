// Port of queen_turn.py: the queen's whole turn. Spec docs/specs/cpp-port/queen_turn.md.
// State: the per-process globals (queen_turn.py:78-79). POL (= policy::QUEEN), _CODE_RANK and the module
// references _load_rest binds are not state.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "selfbody.hpp"
#include <string>
#include <vector>

namespace queen_turn {

inline bool _first = true;       // this process hasn't played a turn yet
inline bool _rest = false;       // _load_rest has run

void _load_rest();                                                                                       // :83
std::string execute_turn(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body,
                         int now);                                                                       // :102
bool _split_safe(const mapping::Map& m, const std::vector<int>& tiles, int head, int k, int now);       // :166
bool _patrol(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
             int now);                                                                                   // :199
bool _idle(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head, int now,
           int heading);                                                                                 // :217
std::string first_turn(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                       int now, int heading);                                                            // :254
std::string _fallback(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                      int now, int heading);                                                             // :281
int _least_risky(const mapping::Map& m, const std::vector<int>& tiles, int head, int now);              // :300

}  // namespace queen_turn
