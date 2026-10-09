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
// spec 2026-10-09-attack-near-3 §2: a dragon whose head is at `from` can walk onto the collision tile `target` (an
// enemy head) in at most hp::DROP_NEAR_STEPS steps. The target tile is occupied, so the walk is measured to a
// neighbour nb of target with an edge back into it (as _sprint), reached by the plain search (pearls::plain_dist's:
// pathfinding::bfs from `from`, portals on, bodies block time-aware) at dist <= DROP_NEAR_STEPS - 1 (checked
// explicitly: the shared per-turn search may have run further for another caller). `from` next to target: true (1
// step). from < 0, target < 0, from == target, DROP_NEAR_STEPS < 1: false. The dying enemy's body blocks like any
// body, so a dragon behind it reads as farther than it will be (errs towards "not near"). Unseen tiles and unlinked
// portals: as the plain BFS treats them.
bool near_collision(const mapping::Map& m, int from, int target, int now);
// attacking.py:103. A sprint into the head of an enemy at least as long as us (est_length_min >= my_length), or None.
// Spec 2026-10-09-attack-enemy-drops §2: when ATTACK_ENEMY_DROPS is on, no ally is near and another enemy is near,
// the enemy side eats the drops: a candidate is taken only if b - my_length - ceil(b/2) - ceil(a'/2) >= 0
// (a' = hit_length), else the next one is tried. Ally "near" (spec 2026-10-09-attack-near-3 §3, §4): an ally head
// (any of m.ally_heads, the queen too) near_collision the candidate's head tile; an ally in view but 4+ steps away
// does not count. Enemy "near" (spec 2026-10-09-near3-enemy-view, back to v60): any enemy_view tile of a dragon other
// than the candidate's (a body alone counts, at any distance in view; the candidate's own tiles never do), or a sonar
// report in the 7x7 box round our head (_report_near; it may be the candidate's own, which it can't tell).
std::optional<std::vector<int>> find_attack(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                            int now, int my_length);
// spec 2026-10-09-attack-enemy-drops §3: candidates the last find_attack call refused on the drops payoff.
inline int drop_vetoes = 0;
// #37 (spec 2026-10-04-trade-attack-37 §4, spec 2026-10-09-attack-near-3 §5, spec 2026-10-09-near3-enemy-view): a
// sprint into the head of an enemy no longer than us (est_length_min b <= my_length), or None. Candidates: every enemy
// head in view with a length record and b <= my_length, (b, tile) descending (find_attack's order; a head listed twice
// is tried once). The first is taken where an ally head is near_collision it (an ally in view 4+ steps away does not
// enable it), no other enemy is near by find_attack's enemy test (no enemy_view tile of another dragon, a body alone
// counting, and no sonar report in the 7x7 box round our head, which may be the target's own), sprint_attack_viable
// finds a sprint, and the drops pay: with a' = hit_length, b + ceil(b/2) + ceil(a'/2) - my_length > 0. So with two
// enemy dragons in view every candidate is blocked (as in v60). TRADE_ATTACK false, head < 0, empty body, no
// candidate taken: None.
std::optional<std::vector<int>> find_trade(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                           int now, int my_length);
// spec 2026-10-07-tail-attack §2: the split find_tail chose. route_mask: the sonar slots whose ray reaches the child
// (childtask::ray_hits_child; 0 = none); sure: the child's own find_attack will fire (child_sure).
struct TailAttack {
    int k;
    int target;      // E's head tile
    int enemy_id;
    int route_mask;
    bool sure;
};
// spec 2026-10-07-tail-attack §2.4: a new child's first turn sees E as longer than itself, so its find_attack fires:
// E's head is in the 7x7 window round child_head (wrapped; each tile once, also on maps under 7 wide or high) and
// seen this turn, and E's tiles there (enemy, occ id == enemy_id) seen this turn number more than k. Tiles the
// parent did not see are not counted and do not make it false: the child sees at least the counted ones, and the rest
// can only add E segments (or show a longer enemy / the queen, which it attacks first). child_head < 0: false.
bool child_sure(const mapping::Map& m, int child_head, int enemy_id, int k, int now);
// spec 2026-10-07-tail-attack §2: the smallest split k (2 .. L-2) whose child can ram an enemy head in view. Within a
// k the enemies go longest first (est_length_min, then tile, descending: find_attack's order); no length record:
// skipped. Accepted when may_split(ct, k, false), child_sprint finds a sprint, the drops pay (b + ceil(b/2) +
// ceil(a/2) - k > 0, a = hit_length of the child's sprint) and the child will act: ray_hits_child != 0 or child_sure.
// (child_sure counts only the window tiles seen this turn.)
// No length gate against E: the child may be longer. None: TAIL_ATTACK off, an empty body, an unknown head, L < 4,
// or nothing accepted.
std::optional<TailAttack> find_tail(const unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles,
                                    int now);
// attacking.py:134. One move, or a sprint.
void attack(unswbc::Controller& ct, const std::vector<int>& dirs);
// attacking.py:143. The enemy queen's head tile in view this round, else -1.
int enemy_queen_head(const mapping::Map& m, int now);
// spec 2026-10-07-tail-attack §5: enemy `id`'s head tile in view this round, else -1.
int enemy_head(const mapping::Map& m, int id, int now);
// attacking.py:162. A sprint into the enemy queen's head, or None.
std::optional<std::vector<int>> kill_queen(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now);
// attacking.py:170. Directions to the nearest tile next to the queen's head q, or None.
std::optional<std::vector<int>> chase_path(const mapping::Map& m, int head, int now, int q);

}  // namespace attacking
