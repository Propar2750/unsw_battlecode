// Port of attacking.py (spec docs/specs/cpp-port/attacking.md): sprint attacks on enemy dragons.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include <optional>
#include <vector>

namespace attacking {

// attacking.py:31. Directions (N=0 E=1 S=2 W=3) of a sprint ending in target, or None.
std::optional<std::vector<int>> sprint_attack_viable(const mapping::Map& m, const std::vector<int>& body_tiles,
                                                     int head, int target, int now);
// attacking.py:76. True if we survive every step before the last and can pay for it.
bool simulate(const mapping::Map& m, const std::vector<int>& body_tiles, const std::vector<int>& path_tiles);
// attacking.py:103. A sprint into the head of a definitely longer enemy, or None.
std::optional<std::vector<int>> find_attack(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                            int now, int my_length);
// attacking.py:134. One move, or a sprint.
void attack(unswbc::Controller& ct, const std::vector<int>& dirs);
// attacking.py:143. The enemy queen's head tile in view this round, else -1.
int enemy_queen_head(const mapping::Map& m, int now);
// attacking.py:162. A sprint into the enemy queen's head, or None.
std::optional<std::vector<int>> kill_queen(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now);
// attacking.py:170. Directions to the nearest tile next to the queen's head q, or None.
std::optional<std::vector<int>> chase_path(const mapping::Map& m, int head, int now, int q);

}  // namespace attacking
