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
// spec 2026-10-07-tail-attack §2: the child a split of k makes, tail first: tiles[k-1], ..., tiles[0] (its head is
// our old tail tiles[0]).
std::vector<int> child_body(const std::vector<int>& tiles, int k);
// spec 2026-10-07-tail-attack §2: sprint_attack_viable for the child a split of k makes, on its first turn: the BFS
// moves the child's body (not ours), and a sprint that enters a parent tile (tiles[k..], still there: the parent
// does not move on its split turn; our own tiles have occ 0) is skipped. None when k < 2, the parent would keep
// fewer than 2, or a child tile is unknown (-1).
std::optional<std::vector<int>> child_sprint(const mapping::Map& m, const std::vector<int>& tiles, int k, int target,
                                             int now);
// attacking.py:76. True if we survive every step before the last and can pay for it.
bool simulate(const mapping::Map& m, const std::vector<int>& body_tiles, const std::vector<int>& path_tiles);
// #37 (spec 2026-10-04-trade-attack-37 §1): simulate's walk, returning our length as the last step (into the
// target head) is about to run, or None where simulate is false. Pearls on earlier steps add one; a paid step
// (index >= max(1, ceil(L/4))) before the last removes one. The last step is paid for but removes nothing: both
// dragons die at the destination check. Empty path_tiles: len(body_tiles).
std::optional<int> hit_length(const mapping::Map& m, const std::vector<int>& body_tiles,
                              const std::vector<int>& path_tiles);
// attacking.py:103. A sprint into the head of a definitely longer enemy, or None.
std::optional<std::vector<int>> find_attack(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                            int now, int my_length);
// #37 (spec 2026-10-04-trade-attack-37 §4): a sprint into the head of an enemy no longer than us (est_length_min
// b <= my_length), or None. Only when an ally head is in view, every enemy tile in view is that one dragon (its
// head among them), no sonar report is in the 7x7 box round our head, and the drops pay: with a' = hit_length,
// b + ceil(b/2) + ceil(a'/2) - my_length > 0. TRADE_ATTACK false, head < 0, empty body, no length record: None.
std::optional<std::vector<int>> find_trade(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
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
