// Port of merge.py: the endgame merge. Spec docs/specs/cpp-port/merge.md.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include <vector>

namespace merge {

// merge.py:29. In the last MERGE_ROUNDS rounds of the game.
bool merging(int now);
// merge.py:34. Hears this turn's ally messages; true if a longer ally's head is within vision (send nothing).
bool suicide_now(unswbc::Controller& ct, const mapping::Map& m, int now);
// merge.py:53. One step towards the longer ally heard lately; true if sent.
bool walk(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head, int now);
// merge.py:67. First direction of a capped A* walk towards (tx, ty), or -1.
int walk_dir(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now, int tx, int ty);

}  // namespace merge
