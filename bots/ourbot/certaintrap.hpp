// Certain trap checks: is a dragon on a tile sure to be trapped there? Spec docs/specs/2026-10-09-enoptl.md §2.
// tiles(): the queen's R0.5 per-tile mask (spec 2026-10-06-defense-r05 §2), moved here unchanged from
// safety::certain_death so callers find it in one place. Not movement::certain_death(m, head, now, pol), which is a
// different test ("this head has no legal step now").
#pragma once
#include "mapping.hpp"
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

}  // namespace certaintrap
