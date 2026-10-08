// Certain trap checks: is a dragon on a tile sure to be trapped there? Spec docs/specs/2026-10-09-enoptl.md §2.
// tiles(): the queen's R0.5 per-tile mask (spec 2026-10-06-defense-r05 §2), moved here unchanged from
// safety::certain_death so callers find it in one place. Not movement::certain_death(m, head, now, pol), which is a
// different test ("this head has no legal step now"). timed(): the same peel on one end state, with other dragons'
// bodies blocking until they move out of our way and our own body transparent (ENOPTL's T1 only).
#pragma once
#include "mapping.hpp"
#include "pathfinding.hpp"
#include <vector>

namespace certaintrap {

// R0.5 certain death (spec 2026-10-06-defense-r05 §2), over the whole map, once per turn: dead[t] = 1 for a tile a
// dragon on it is sure to be trapped on by kelp and enemy dragons. Size m.n. A side of t (slot t*4+d) is a wall if
// it is kelp (edge 2), an open edge (1) into an enemy tile seen this round (m.is_enemy(n, now, 0)) or an open edge
// with nbr < 0; fog (edge 0) and portals (edge 3, exit known or not) are open for good; any other open edge is open
// until the tile across it dies. A tile with at most 1 open side dies, and each neighbour across one of its open
// edges loses that side (one queue pass, O(4n)). So 3- or 4-walled tiles, 1-wide corridors and tree-shaped pockets
// sealed by kelp / enemies die back to their mouth; a pocket holding a loop, or anything with a fog or portal side,
// never dies. Enemy tiles seen this round are walls: never dead themselves. Our own body, allies and stale enemy
// sightings are ordinary open tiles. Two open slots of t into the same neighbour (tiny wrapped maps) are two sides.
// Callers: queen defense (defense::defend) and the queen's fallback escape split (queen_turn::_fallback).
std::vector<char> tiles(const mapping::Map& m, int now);

// Spec 2026-10-09-enoptl §2.2, the timed trap check (ENOPTL only): true if a dragon whose body is end_body (tail
// first, head = end_body.back(), as checks::checks' `after`) at the end of this turn is sure to be trapped.
//   1. Timed reach: a pathfinding::Search from the head with timed_bodies on, max_age 0, an empty VirtualBody,
//      known_only (unseen edges are not walked; they count as open in step 2), portals crossed, run to exhaustion.
//      Depth t = our turn in round now + t. Our own body is transparent (user, round 3: "since u can split"): with
//      an empty VirtualBody no tile is ours to the Search (our cells have occ 0, and m.self_seq is read only for a
//      nullptr body), so every tile of end_body, and of our turn-start body, is open at every depth. Another
//      dragon's cell seen this round (ally or enemy) opens at depth t once now + t >= m.vacate + hp::BODY_VACATE_SLACK;
//      with no label (vacate 0) it is a wall at every depth. Kelp is a wall; stale sightings are open; m.reserved
//      (the ring round our queen's head) blocks, as in every Search.
//   2. Peel on what was reached, as tiles() but over the reached tiles only: a side of a reached tile is open if it
//      is fog (edge 0) or a portal (edge 3, exit known or not), for good, or an open edge (1) into another reached
//      tile, until that tile dies. Kelp, an open edge with nbr < 0 and an edge into a tile the search did not reach
//      (a dragon cell that opened too late or never) are walls. Every tile with at most 1 open side dies, the head
//      included, and its reached neighbours lose that side (one queue pass). Our neck is a reached tile, so a head
//      in a 1-wide corridor has 2 open sides (neck and the way ahead). One exception: the neck dying does not take
//      the head's neck side. A tile with <= 1 open side dies because a dragon coming in by one side has no other
//      way out; the head came in by its neck, so it is trapped exactly when no side other than the neck is left.
//      Whether the region behind the neck is itself a dead end doesn't matter (we don't go back there). Without
//      this, a head walking out of a dead-end corridor (the corridor behind it peels, then the head) would be a
//      trap, and a fog or portal side ahead of a head with a dead end behind it would not save it.
//   3. Certain trap = the head died.
// Behaviour: a pocket closed only by our own body is never a trap. One closed by a labelled dragon that opens
// before we get there is not a trap; one closed by a dragon with no label (its tail not confirmed) or a label that
// opens too late is, where tiles() (allies open) says it isn't. A pocket sealed by a labelled enemy that opens in
// time is not a trap, where tiles() (enemies seen this round are walls) says it is. A loop of reached tiles, or any
// reached fog or portal side that the head can get to without going back through its neck, is never a trap. A head
// walking out of a dead-end corridor is not a trap. A head on a dead end of walls (kelp, unreached dragon cells)
// whose only open side is its own neck has 1 open side and dies: trap, even though our body is transparent; so does
// a head whose every side but the neck leads only into dead ends.
// Edge cases: end_body empty or head < 0 (an unknown portal exit, or kelp, which the caller handles itself) ->
// false. The head is always reached (depth 0). Only the head and the neck (end_body[size - 2]) are read; -1
// entries elsewhere change nothing. No neck (a 1-tile body, or neck -1): the head has no exception and dies at
// <= 1 open side like any tile, so it errs toward trap. A neck across a portal is not a 1-edge neighbour: the
// exception never fires and the head's portal side counts as open for good. On a tiny wrapped map where the head
// and neck share two edges, the neck's death takes neither. A side between two reached tiles counts as open even if the search reached them at very different depths
// (as tiles()).
// Known limit (from #46): the BFS can't wait in place. A cell is tried only when the search expands one of its
// neighbours, so a cell that opens after the last of them was expanded is never retried and the check may say
// "trap" where waiting a round would get out. It errs toward trap, never away from it. Not cached: one Search +
// one peel per call.
bool timed(const mapping::Map& m, const std::vector<int>& end_body, int now);

}  // namespace certaintrap
