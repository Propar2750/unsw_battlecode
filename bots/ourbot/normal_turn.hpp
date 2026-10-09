// Port of normal_turn.py (spec docs/specs/cpp-port/normal_turn.md): a normal dragon's whole turn, and the
// per-process globals (normal_turn.py:106-109). POL (= policy::NORMAL, never reassigned) is not state.
// Issue #9: no special first turn (first_turn, _first, _rest and _load_rest are gone); every turn, the first
// included, runs execute_turn's whole chain.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "routes.hpp"
#include "selfbody.hpp"
#include <optional>
#include <string>
#include <vector>

namespace normal_turn {

inline int pocket_left = 0;      // turns left on a pocket route, the split turn included; 0 = not in a pocket
inline int unit_limit = 0;       // the most dragons our team may have; main sets it once; 0 = no pocket routes

inline const policy::Policy& POL = policy::NORMAL;   // normal_turn.py:105

// normal_turn.py:131. "portal-suicide", "portal-aside" or "" (the turn goes on).
std::string _portal_yield(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                          int now, int heading);
// normal_turn.py:165. What the turn did ("attack", ..., "none"). First, a distress order naming us
// (intel::board.distress_order) runs distress::obey: "distress-clear" or "distress-die", or, when the square is not
// ours, the normal chain. Explore (hp::EXPLORE): hp::HEXPLORE on, heurexplore::explore (spec
// 2026-10-09-heuristic-explore; DEBUG "HEXPLORE <round> <end x,y or -2> <new> <stale> <progress> <spawn> <enoptl>
// <score> <candidates> <enoptl scored>"), its plan sent with movement::sprint; off, explorer::explore_dir as before.
// Either way "explore", and nothing found falls through to probable. After the remembered pearl and before explore,
// childtask::act ("task", spec 2026-10-06-child-task); after explore, probable::act ("probable", spec
// 2026-10-04-probable-pearl) before _fallback.
std::string execute_turn(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now);
// normal_turn.py:320. Step 2c: "route", "split", or "" with the tag cleared.
// Spec 2026-10-09-pseudo-queen §5: pol and allow_pocket go to routes::plan, and pol replaces POL inside (the early
// split's split_trapped and fog_ok level, the not-trapped safe_check); the explicit R1 of that safe_check stays. A
// pseudo queen passes policy::QUEEN and true; normal callers pass nothing (unchanged).
std::string _in_pocket(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                       int now, const policy::Policy& pol = POL, bool allow_pocket = false);
// Issue #36 (docs/specs/2026-10-04-pocket-early-split.md): split off L - 2 now while route r still has 2+ pearls
// ahead. True if the split was sent; sets the pocket tag from r.kind and the claims (issue #43) as _send_route would.
// pol (spec 2026-10-09-pseudo-queen §5): split_trapped's policy and fog_ok(pol)'s room level; default POL.
bool _pocket_early_split(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int now,
                         const routes::Route& r, const policy::Policy& pol = POL);
// normal_turn.py:369. True if route r (nullopt = None) was sent; sets the pocket tag from r.kind. #41 (spec
// 2026-10-06-sprint-checks-41 §7): sends r->turn as it is, the plan routes::plan verified with the levels its case
// needs (so no friendly flag here); plan never returns an empty one. nullopt, or a hand-built route with an empty
// turn: false, nothing is sent, claimed or tagged (pocket_left and the probe's next_dir stay as they were).
bool _send_route(unswbc::Controller& ct, int now, const std::optional<routes::Route>& r);
// normal_turn.py:401. intel::board.claims = {idx} if hp::PEARL_CLAIMS.
void _claim(int idx);
// Issue #43: if hp::PEARL_CLAIMS, claims every target of a POCKET route (hp::POCKET_CLAIM_ALL), else targets[0].
void _claim_route(const routes::Route& r);
// normal_turn.py:415. ct.get_unit_count() < unit_limit - 1: the last slot is the queen's
// (docs/specs/2026-10-04-queen-slot.md).
bool _below_limit(unswbc::Controller& ct);
// normal_turn.py:423. Step 5. fallback::fallback_dir (ENOPTL for a normal dragon, spec 2026-10-09-enoptl-fallback):
// a direction -> step it ("fallback"); SPLIT (the L - 2 split scores strictly below every step) -> split off
// ct.get_length() - 2 if actions::may_split ("split"), else fallback_dir again with avoid_heads false, which never
// splits: the lowest-ENOPTL step of the first call (the steps are scored a second time); -1 (no legal step) ->
// _trapped.
std::string _fallback(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                      int now, int heading);
// normal_turn.py:440. movement::trapped, logged under DEBUG.
std::string _trapped(unswbc::Controller& ct, const mapping::Map& m, int head, int now);

}  // namespace normal_turn
