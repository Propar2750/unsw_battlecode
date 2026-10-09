// Port of fallback.py (module spec docs/specs/cpp-port/fallback.md): the direction to step in when there is
// no pearl target and no exploring step. No state of its own.
#pragma once
#include "mapping.hpp"
#include "policy.hpp"
#include <tuple>
#include <vector>

namespace fallback {

inline constexpr int SPLIT = -2;   // fallback.py:12

// fallback.py:15. (direction, code); code -1 = nothing checked. dirs is non-empty. The queen's pick, and a normal
// dragon's tie-break among its lowest-ENOPTL dirs (fallback_dir step 3). Room checks at the pol's
// fog_ok level (the queen's R2 turns fog into ROOM / DEAD_END): the first ROOM dir, else the first fog dir, else
// the DEAD_END dir with the most tiles counted (first of equals). The queen (spec 2026-10-07-queen-room-tiers-distress
// B3.7, revision 4: no tier 3): the first ROOM dir at room tier 1, else tier 2's whole pick (its first ROOM dir, else
// its first fog dir, else the DEAD_END dir with the most tiles counted at tier 2); so _decide's SPLIT only follows
// when both tiers fail.
std::tuple<int, int> _pick(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now,
                           const std::vector<int>& dirs, const policy::Policy& pol);
// fallback.py:42. A direction, SPLIT, or -1. Python's heading=0 and avoid_heads=True come before the
// keyword-only pol, so they have no C++ default. Legal directions (movement::can_move) in the order heading, right,
// left, back; none (or head < 0) -> -1, for both kinds of dragon.
// The queen (&pol == &policy::QUEEN): today's rule, unchanged. F1 (friendly_check / portal_check filter, if her
// level had F1), then _decide (enemy filter if avoid_heads, then _pick; SPLIT when every dir is flagged, or the
// clear pick is a DEAD_END and no clear dir is an unknown portal exit).
// A normal dragon (any other pol; spec docs/specs/2026-10-09-enoptl-fallback.md §2), avoid_heads = "may answer
// SPLIT":
//   1. Portalprobe's avoid-dirs (safety::portal_check) are dropped if at least one dir is left; if every legal dir
//      is one, all are kept.
//   2. Each dir left gets enoptl::step_value (clamped at 0; its pearl growth, kelp and unknown-portal rules).
//   3. The lowest value wins. Values within 1e-9 of the lowest tie, and the tie goes to _pick over the tied dirs
//      (kept in the heading / right / left / back order): the first ROOM, else the first fog, else the DEAD_END
//      with the most room tiles (first of equals); a lone lowest dir is taken without room checks.
//   4. Split: if avoid_heads and L - 2 >= MIN_SIZE (L = body_tiles.size()), SPLIT when
//      enoptl::split_value(L - 2) < lowest - 1e-9 (strictly lower; equal steps: a split can't be undone).
//      avoid_heads false: never SPLIT, the dir of 3 (normal_turn::_fallback's ask when may_split says no).
//   No F1 filter, no enemy filter, no DEAD_END -> SPLIT rule: ENOPTL's T4 (an ally boxed in costs friend_loss of
//   its length instead of a veto), T2 (an enemy shorter than us that can reach the end tile; one as long or longer
//   costs 0), T1 / T3 (trap, room) replace them.
// Behaviour: in open ground every step scores 0 and the dragon moves as _pick would (heading first, ROOM first).
// A step that boxes in an ally is taken only when every other step costs more (e.g. a certain trap, T1 = L). Allies
// in view no longer lower any step's value (ENOPTL has no crowd term since spec 2026-10-09-pearl-enoptl Part 1), so a
// crowded area scores like any other: the lowest real value wins, and SPLIT fires when the L - 2 split is strictly
// lower. An unknown portal exit scores L/3 (room 0) + 0.093 L (crossing), plus T4: it beats a trap (L) but loses to
// a roomy step. Body empty: every step scores 0, the first dir, no split.
int fallback_dir(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now, int heading,
                 bool avoid_heads, const policy::Policy& pol);
// fallback.py:99. (answer, code). The queen's path only (fallback_dir).
std::tuple<int, int> _decide(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now,
                             const std::vector<int>& dirs, bool avoid_heads, const policy::Policy& pol);

}  // namespace fallback
