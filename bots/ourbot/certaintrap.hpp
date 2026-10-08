// Certain trap checks: is a dragon on a tile sure to be trapped there? Spec docs/specs/2026-10-09-enoptl.md §2.
// tiles(): the queen's R0.5 per-tile mask (spec 2026-10-06-defense-r05 §2), moved here unchanged from
// safety::certain_death so callers find it in one place. Not movement::certain_death(m, head, now, pol), which is a
// different test ("this head has no legal step now"). timed(): the same peel on one end state, with dragon bodies
// blocking until they move out of our way (ENOPTL's T1 only).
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
//   1. Timed reach: a pathfinding::Search from the head with timed_bodies on, max_age 0, end_body as the
//      VirtualBody, known_only (unseen edges are not walked; they count as open in step 2), portals crossed, run
//      to exhaustion. Depth t = our turn in round now + t. Our own segment k from the head (0 = head) blocks while
//      length - k > t - 1 (the Search's VirtualBody rule: the tail opens from depth 2, segment i from the tail from
//      depth i + 2). Another dragon's cell seen this round (ally or enemy) opens at depth t once
//      now + t >= m.vacate + hp::BODY_VACATE_SLACK; with no label (vacate 0) it is a wall at every depth. Kelp is a
//      wall; stale sightings are open; m.reserved (the ring round our queen's head) blocks, as in every Search.
//   2. Peel on what was reached, as tiles() but over the reached tiles only: a side of a reached tile is open if it
//      is fog (edge 0) or a portal (edge 3, exit known or not), for good, or an open edge (1) into another reached
//      tile, until that tile dies. Kelp, an open edge with nbr < 0 and an edge into a tile the search did not reach
//      (a dragon cell that opened too late or never, our own segment passed before it freed) are walls. A tile with
//      at most 1 open side dies and its reached neighbours lose that side (one queue pass). The head is the one
//      exception: it dies only at 0 open sides. A tile with one open side is a dead end for a dragon that comes in
//      through that side; the head is already there, its way in is its own neck (a wall here, unlike in tiles()
//      where our body is open), and its one open side is a way out. Without this, every head in a 1-wide corridor
//      would be a trap, and its death would run back down the corridor to the open ground.
//   3. Certain trap = the head died.
// Behaviour: a pocket closed only by our own body or by a labelled dragon that opens before we get there is not a
// trap; one closed by a dragon with no label (its tail not confirmed) or a label that opens too late is, where
// tiles() (allies and our own body open) says it isn't. A pocket sealed by a labelled enemy that opens in time is
// not a trap, where tiles() (enemies seen this round are walls) says it is. A loop of reached tiles, or any reached
// fog or portal side, is never a trap. Edge cases: end_body empty or head < 0 (an unknown portal exit, or kelp,
// which the caller handles itself) -> false. The head is always reached (depth 0). -1 entries are skipped as tiles
// (they block nothing) but still count toward the length, so every known segment keeps its true index. A side
// between two reached tiles counts as open even if the search reached them at very different depths (as tiles()).
// Known limit (from #46): the BFS can't wait in place. A cell is tried only when the search first reaches one of
// its neighbours, so a cell that opens later is never retried and the check may say "trap" where waiting a round
// would get out. It errs toward trap, never away from it. Not cached: one Search + one peel per call.
bool timed(const mapping::Map& m, const std::vector<int>& end_body, int now);

}  // namespace certaintrap
