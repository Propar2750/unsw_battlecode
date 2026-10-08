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

// (idx, dist, path) with path the directions N=0 E=1 S=2 W=3; nullopt = None.
using PearlResult = std::optional<std::tuple<int, int, std::vector<int>>>;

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
// Spec 2026-10-08-friendly-shared-exit (a soft rerank, normal dragons only: movement::plan_shared_exit is false for the
// queen and with FRIENDLY_CHECK off): the answer is the first ROOM pass whose plan does not end in a shared last exit;
// else the fog candidate if it is taken and not flagged; else the first flagged ROOM pass (today's answer); else the
// fog candidate as today. So the search never answers nothing where it answered before. While a flagged ROOM pass is
// held, later candidates set no veto (vetoes fire exactly for the candidates before today's answer), and the fog
// candidate may come from a candidate after it (the first fog candidate whose plan passes, as today). DEBUG
// "SHARED pearl <now> <x,y> skip|take" in checks::log: x,y = today's answer, passed over (skip) or taken (take).
PearlResult find_nearest_pearl(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                               const policy::Policy& pol, movement::TurnPlan* turn = nullptr);
// pearls.py:162. Closest remembered pearl beyond PEARL_RADIUS: the first-step room rule, then the turn plan.
// Spec 2026-10-08-friendly-shared-exit: the first candidate whose plan passes and does not end in a shared last exit;
// else the first flagged pass (today's answer). No veto while a flagged pass is held. DEBUG "SHARED remembered <now>
// <x,y> skip|take" in checks::log, as find_nearest_pearl's.
PearlResult find_remembered_pearl(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                                  const policy::Policy& pol, movement::TurnPlan* turn = nullptr);
// pearls.py:226. False if find_remembered_pearl's BFS can't find a candidate.
bool _remembered_in_reach(const mapping::Map& m, int head, int now, int free);

}  // namespace pearls
