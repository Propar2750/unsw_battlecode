// Port of pearls.py (state only so far).
#pragma once
#include "intel.hpp"
#include "mapping.hpp"
#include "movement.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include <cstddef>
#include <optional>
#include <tuple>
#include <utility>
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

// pearls.py:46. The closest pearl we can walk to without sprinting. Candidates (both branches): the first steps
// first_step_avoid leaves out (a first step failing with_portal(no_room(pol)): enemy, friendly, the probe's
// avoid_dirs), then the shared BFS (a fresh one if a first step is left out) within PEARL_RADIUS; a candidate is a
// pearl tile, probable when reached (m.probable_pearl), not claimed by another dragon this round. They are judged in
// BFS order (nearest first); the first one taken is returned as (idx, dist, dirs) and its plan goes to *turn (if
// turn is not null); *turn is left alone when nothing is returned (nullopt: the caller goes on to
// find_remembered_pearl). This search never reads `veto` (only find_remembered_pearl and _remembered_in_reach do), so
// a vetoed pearl inside the radius is judged again every turn. In both branches a candidate an ally is closer to
// (ally_closer, plain distances) is skipped first, as if it were claimed: no veto, no turn plan (spec
// 2026-10-08-ally-closer-pearl §2); the skip is recorded in ally_rejected (spec 2026-10-09-ally-rejected-memory §2).
//
// A normal dragon (&pol != &policy::QUEEN; spec 2026-10-09-pearl-enoptl §Part 2): ENOPTL is the entire check.
// Per candidate idx, path = its tiles, dirs = its directions:
//   1. ally_closer: skipped, recorded (above).
//   2. (no veto read, above).
//   3. plan = movement::plan_turn(..., dirs, now, {idx}, checks::none(), pol): stage A only (every end passes but
//      for pacing). plan.steps empty (no legal first step, or pacing on an unspawned target): skip this turn, no
//      veto, no log line.
//   4-5. (now_v, end_v) = _enoptl_values(..., path, dirs, plan.steps.size(), ...): end_v on the whole path's end
//      body, now_v on this turn's stop (the same value when the plan reaches the pearl).
//   6. max(now_v, end_v) < hp::PEARL_ENOPTL_MAX: taken (*turn = plan, return).
//   7. Else refused: end_v >= PEARL_ENOPTL_MAX: veto[idx] = now + PEARL_VETO_ROUNDS (find_remembered_pearl skips it
//      once out of the radius); only now_v >= it: skipped this turn, no veto. The threshold is >= (exactly 2.0 is
//      refused).
// DEBUG (config::DEBUG): one checks::log line per candidate judged at steps 4-7, printed by the caller's flush_log:
// "PEARL enoptl <now> <x,y> now=<v> end=<v> <take|skip|veto>" (values %.3f).
// No first-step room rule, no whole-path room code, no fog fallback, no E1 F1 R1 checks on this turn's stop: ENOPTL
// prices them (T1 a certain trap, T2 a shorter enemy that can reach the end, T3 room by tiles reached, so a small
// foggy pocket pays by its size and fog is never a certain trap, T4 allies boxed in, T6 portals). What 2.0 refuses:
// every certain trap from L = 2; a shorter enemy reaching the end with add 0 from L = 4 (add 1 from L = 5); room 0
// from L = 6. Small dragons (L 2-3) are refused only by traps, boxed allies or large portal / room sums. No enemy in
// view: T2 = 0 at both ends. A probable pearl on the path that isn't there still grows both bodies. Stage A stopping
// early (a tile not seen this round, the bubble) scores now_v on the shorter stop, end_v on the whole path. The
// search never walks an unknown portal exit (nbr -2), so neither end body has a -2 head.
//
// The queen (spec 2026-10-06-sprint-checks-41 §6.2, unchanged): first the first-step room rule on the body after
// the first step (cached per first direction): full(pol).room (R3) passes, go on; today's rule (fog_ok(pol).room, R2)
// refuses it, veto for PEARL_VETO_ROUNDS; only R3 refuses it (fog with QUEEN_FOG_TILES+ tiles), skip it this turn
// (DEBUG "RERANK pearl <now> <x,y> r3"), but its whole path is still checked and vetoed as below. Then the whole
// path's end state (every pearl on the way grows the body, #45), raw at R3: ROOM -> this turn's sprint,
// movement::plan_turn with full(pol) (E4 F0 R3): empty, skip it this turn, no veto (DEBUG "RERANK pearl" with the
// failed checks), else taken; any other code: vetoed if R2 refuses it (DEAD_END, or fog under QUEEN_FOG_TILES
// tiles), else skipped (DEBUG "RERANK pearl ... r3"). No fog fallback.
PearlResult find_nearest_pearl(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                               const policy::Policy& pol, movement::TurnPlan* turn = nullptr);
// pearls.py:162. Closest remembered pearl beyond PEARL_RADIUS, the queen and normal dragons alike (spec
// 2026-10-09-pearl-enoptl leaves it unchanged). A tile vetoed until now or later, claimed, or rejected_for_ally is
// not a candidate (spec 2026-10-09-ally-rejected-memory §3). Spec 2026-10-06-sprint-checks-41 §6.2: each candidate
// in BFS order gets the first-step room rule on the body after its first step (cached per first direction):
// full(pol).room passes, go on; today's rule (fog_ok(pol).room) refuses it, veto for PEARL_VETO_ROUNDS; only full
// room refuses it (the queen's fog with QUEEN_FOG_TILES+ tiles), skip it this turn, no veto (DEBUG "RERANK
// remembered ... r3"). Then this turn's sprint, movement::plan_turn with full(pol) (the queen E4 F0 R3, a normal
// dragon E1 F1 R1): empty, skip it this turn, no veto (DEBUG "RERANK remembered" with the failed checks); else taken,
// its plan to *turn (left alone when nothing is returned).
PearlResult find_remembered_pearl(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                                  const policy::Policy& pol, movement::TurnPlan* turn = nullptr);
// Spec 2026-10-09-pearl-enoptl §Part 2 steps 4-5 (a normal dragon's nearest pearl): (now_v, end_v) for a candidate
// whose path (tiles, head left out) and dirs walk from head, k = the steps this turn's plan sends. end_v =
// enoptl::value(body_after(m, body_tiles, path, now), crosses_portal(head, dirs)): the whole path's end, every
// probable pearl on it eaten (#45). k >= path.size() (the pearl is reached this turn): now_v = end_v, one ENOPTL
// call. Else now_v = enoptl::value(body_after(path[:k]), crosses_portal(head, dirs[:k])): this turn's stop.
// k = 0 (never from find_nearest_pearl, whose empty plans are skipped first): now_v scores body_tiles as it is.
// pol as enoptl::value's (the queen: R3 room goal and sonar reports in T2).
std::pair<double, double> _enoptl_values(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                         const std::vector<int>& path, const std::vector<int>& dirs, std::size_t k,
                                         int now, const policy::Policy& pol);
// pearls.py:226. False if find_remembered_pearl's BFS can't find a candidate (rejected_for_ally tiles left out too).
bool _remembered_in_reach(const mapping::Map& m, int head, int now, int free);

}  // namespace pearls
