// Spec docs/specs/2026-10-07-queen-room-tiers-distress.md A3-A4: the ally a queen's distress call names clears the
// square next to her head (her `side` neighbour), or dies so that the square empties.
#pragma once
#include "helper.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include <string>
#include <vector>

namespace distress {

enum class Verdict {
    IGNORE,        // the square is not one of our tiles (or is kelp / an unknown portal exit): play a normal turn
    CLEAR,         // move along dirs: the square is not in our body afterwards
    DIE_UNSURE,    // our body has an unknown (-1) tile, or none at all: no action
    DIE_NO_PATH,   // no path of up to f free steps frees the square: no action
};

struct Escape {
    Verdict verdict = Verdict::IGNORE;
    std::vector<int> dirs;   // CLEAR: the path's directions (N=0 E=1 S=2 W=3), 1..f of them
    bool safe = false;       // CLEAR: the path's end passes the E1 enemy check
};

// The escape search for order (the queen's head (qx, qy) and side). tiles = our body, tail first, head last;
// length = our length at turn start (ct.get_length()).
// 1. tiles empty or any tile < 0: DIE_UNSURE (checked first: an unsure body can't tell whether the square is ours).
// 2. s = m.nbr[queen head * 4 + side]. s < 0 or s not in tiles: IGNORE.
// 3. f = max(1, ceil(length / 4)) free sprint steps. A BFS from our head up to f steps, one path per tile (the
//    first found), in N, E, S, W order per tile. A step may enter a tile when pathfinding::can_enter allows it
//    with our body as a VirtualBody (own tiles free as we move; tail blocked on step 1) and max_age 0 (any dragon
//    seen this round blocks; m.reserved, the queen's ring, blocks); kelp and unknown portal exits (nbr < 0) are
//    never followed; unseen edges are. The queen's head tile and all 4 of her neighbours (s included) are never
//    entered; our own head may already be one of them.
// 4. Each reached tile's path is walked with growth: a step's tile must not be in the body as it stands before
//    that step (tail included, attacking::hit_length's rule), and the body after k steps is
//    safety::body_after(m, tiles, path[0..k], now), so a probable pearl eaten keeps the tail in place. A path
//    that fails the walk is dropped (a longer route to the same tile is not searched). A path frees the square
//    when s is not in the body after its last step.
// 5. Pick: the first freeing path (shortest first, then BFS order) whose end passes E1 (checks::checks with
//    Spec{E1}, before = the body before the last step, after = the final body): CLEAR, safe. If none passes, the
//    first freeing path: CLEAR, not safe. No freeing path: DIE_NO_PATH.
// Edge cases: s our head (or near it) never frees, since f < length: DIE_NO_PATH. s our tail: one step without a
// pearl clears it unless every step is blocked or forbidden. Off-map (qx, qy) never reach here (intel drops them).
Escape plan(const mapping::Map& m, const std::vector<int>& tiles, int length, const intel::DistressOrder& order,
            int now);

// Runs plan for this turn's order. CLEAR: sends the move (one step: move, more: a sprint; attacking::attack) and
// returns "distress-clear", DEBUG "DISTRESS clear <round> <steps> <safe 0/1>". DIE_*: sends nothing and returns
// "distress-die", DEBUG "DISTRESS die <round> <unsure|no-path>". IGNORE: sends nothing, logs nothing and returns ""
// (the caller plays a normal turn).
std::string obey(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles,
                 const intel::DistressOrder& order, int now);

}  // namespace distress
