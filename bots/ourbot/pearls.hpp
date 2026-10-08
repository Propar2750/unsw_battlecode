// Port of pearls.py (state only so far).
#pragma once
#include "intel.hpp"
#include "mapping.hpp"
#include "movement.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include <optional>
#include <tuple>
#include <vector>

namespace pearls {

inline PyDict<int, int> veto;                     // pearls.py:17: tile idx -> last round find_remembered_pearl skips it
inline PyDict<int, int>& claimed = intel::claimed;   // pearls.py:18: the same dict as intel.claimed (always aliased)
inline PyDict<int, int> ally_rejected;            // tile idx -> last round an ally_closer test turned it down (spec 2026-10-09)

// (idx, dist, path) with path the directions N=0 E=1 S=2 W=3; nullopt = None.
using PearlResult = std::optional<std::tuple<int, int, std::vector<int>>>;

// Spec 2026-10-08-ally-closer-pearl §1 + amendment. True if an ally head in m.ally_heads (allies seen this round, the
// queen included) walks to pearl in fewer steps than we do from head, or in as many with a lower id
// (m.occ[ally] >> 5 < m.my_id). Both distances are plain walks measured the same way: pathfinding::bfs from the
// head with no avoid set, no virtual body, portals = the caller's pol.cross_portals, radius PEARL_RADIUS (never the
// caller's own search, whose flagged first steps can lengthen our way). Not ally-closer when the ally can't reach the
// pearl within PEARL_RADIUS, nor when our plain search can't (we keep it). No ally in view: false, no search. Each
// head (allies' and ours) is searched at most once per turn: the cache resets when the Map (by identity) or now
// changes. Our plain search is the shared bfs cache's (head, 0, portals) Search: a caller holding it (no avoid set)
// only sees it extended, never changed.
bool ally_closer(const mapping::Map& m, int head, int pearl, int now, bool portals = true);
// Empties ally_closer's per-turn cache (the tests' fresh boards).
void clear_ally_cache();
// Spec 2026-10-09-ally-rejected-memory §1. True if idx was turned down for an ally (ally_rejected) no earlier than
// the last round we saw it (m.last_seen[idx]): the rejection holds for the memory it was made on. False if idx was
// never turned down (also when last_seen is -1: a never-seen tile is listed only if it was rejected).
bool rejected_for_ally(const mapping::Map& m, int idx);

// Spec 2026-10-06-sprint-checks-41 §6.2. Both searches judge each candidate in BFS order. First the first-step room
// rule on the body after its first step (cached per first direction): full(pol).room passes, go on; today's rule
// (fog_ok(pol).room) refuses it, veto for PEARL_VETO_ROUNDS; only full room refuses it (the queen's fog with
// QUEEN_FOG_TILES+ tiles), skip it this turn, no veto. Then this turn's sprint, movement::plan_turn with full(pol)
// (the queen E4 F0 R3, a normal dragon E1 F1 R1): empty, skip it this turn, no veto (DEBUG "RERANK pearl" /
// "RERANK remembered" in checks::log). The plan of the pearl returned goes to *turn (if turn is not null); *turn is
// left alone when nothing is returned.
//
// pearls.py:46. Closest pearl we can walk to without sprinting, with room after eating it and every pearl on the
// way (#45). The whole path's end state, raw at full(pol).room: ROOM goes to the turn plan; DEAD_END is vetoed; the
// queen's fog is vetoed under QUEEN_FOG_TILES tiles and skipped from there (no veto); a normal dragon's fog is the
// fallback: the first fogged candidate whose turn plan passes, taken after the loop only if its first step is ROOM.
// A candidate the first-step rule skips is never taken this turn, but its whole path is still checked and vetoed
// as above, so every veto of the old search fires (spec §2).
// Spec 2026-10-08-ally-closer-pearl §2: a candidate an ally is closer to (ally_closer, plain distances) is
// skipped before all of that, as if it were claimed: no veto, no turn plan, never the fog fallback. The skip is
// recorded in ally_rejected (spec 2026-10-09-ally-rejected-memory §2); this search never reads that list.
PearlResult find_nearest_pearl(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                               const policy::Policy& pol, movement::TurnPlan* turn = nullptr);
// pearls.py:162. Closest remembered pearl beyond PEARL_RADIUS: the first-step room rule, then the turn plan. A tile
// rejected_for_ally is not a candidate (spec 2026-10-09-ally-rejected-memory §3).
PearlResult find_remembered_pearl(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                                  const policy::Policy& pol, movement::TurnPlan* turn = nullptr);
// pearls.py:226. False if find_remembered_pearl's BFS can't find a candidate (rejected_for_ally tiles left out too).
bool _remembered_in_reach(const mapping::Map& m, int head, int now, int free);

}  // namespace pearls
