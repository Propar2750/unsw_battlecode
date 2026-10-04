// Port of defendqueen.py (spec docs/specs/cpp-port/defendqueen.md): normal dragons trading into enemy heads that threaten the queen.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "selfbody.hpp"
#include <vector>

namespace defendqueen {

// defendqueen.py:44. Enemy heads seen this round that can see tile qt and can (or might) reach it, closest first.
std::vector<int> threats(const mapping::Map& m, int qt, int now);
// defendqueen.py:75. Trade into a threatening head if our sprint reaches it; true if an action was sent.
bool defend(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now);

}  // namespace defendqueen
