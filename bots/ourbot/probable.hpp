// find_nearest_probable_pearl (spec docs/specs/2026-10-04-probable-pearl.md Part B): the step after explore. A far
// pearl tile that should hold a pearl by the time we get there (its spawn is due in time, or we haven't looked at
// it for PROBABLE_STALE_ROUNDS) becomes a sticky target we walk to until it is in our 7x7 view. Normal dragons
// only (the queen never calls it). C++ only: no Python counterpart.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "pyutil.hpp"
#include <vector>

namespace probable {

// Per dragon process (like normal_turn::pocket_left); pt::reset() puts them back.
inline int target = -1;            // the tile we walk to; -1 none
inline int blocked = 0;            // consecutive runs that sent nothing: dragons cut it off, or no end passed
inline PyDict<int, int> blacklist;   // tile -> last round it is skipped (pearls::veto's convention)

// Rule codes of a candidate: why it qualifies.
inline constexpr int NO_RULE = 0;
inline constexpr int SPAWN = 1;    // rule (i): its spawn is due by the round we'd step on it
inline constexpr int STALE = 2;    // rule (ii): not seen for PROBABLE_STALE_ROUNDS

// True if i is in the 7x7 view around head: torus |dx| <= 3 and |dy| <= 3. A map under 7 wide (or high) is
// all in view along that axis.
bool in_view(const mapping::Map& m, int head, int i);
// Why i is ruled out by a list: "black" (our blacklist), "veto" (pearls::veto), "claim" (pearls::claimed),
// "ally" (pearls::rejected_for_ally, spec 2026-10-09-ally-rejected-memory §3), or "" if none. The first three
// hold i through the round they map to (>= now); "ally" holds it until we see it again.
const char* excluded(const mapping::Map& m, int i, int now);
// Which rule makes pearl tile i a candidate from head for a dragon of `length` (SPAWN checked first), or
// NO_RULE. (i): 0 < next_spawn <= min(eat, now + PROBABLE_SPAWN_HORIZON), eat = now - 1 + ceil(d / free); a
// spawn already due (next_spawn <= now) while nobody watched passes. (ii): now - last_seen >=
// PROBABLE_STALE_ROUNDS; a never-seen tile (last_seen -1: a mirror tile from symmetry.cpp) never passes (ii). length
// < 1 counts as free_steps' minimum 1. Doesn't look at in_view or the lists.
int rule(const mapping::Map& m, int head, int i, int now, int length);
// The nearest candidate (torus distance from head, ties to the lower tile index) among m.pearl_tiles: out of
// view, not excluded, a rule holds. -1 if none (no pearl tiles, head < 0).
int pick(const mapping::Map& m, int head, int now, int length);
// One run of the step; true iff a move was sent. head < 0 or an empty body: false, state untouched. Drops a
// held target in view (returns false that turn) or excluded since it was picked (re-picks in this run). One A* per
// run, with no node cap (spec 2026-10-06-sprint-checks-41 §6.4: it closes each tile once, so it always finishes):
// - FOUND: this turn's sprint goes through movement::plan_turn with checks::full(NORMAL) (E1 F1 R1, pacing on the
//   target). A non-empty plan is sent and `blocked` resets. An empty plan (no end passes, or stage A walks nothing)
//   sends nothing and counts as blocked, like a dragon cut-off: false, so the turn falls to fallback (DEBUG: "RERANK
//   probable <now> <x,y> <failed checks>"), and the PROBABLE_BLOCKED_TURNS-th run in a row blacklists the target;
// - cut off by walls: the target is blacklisted at once;
// - cut off only by dragons: counts `blocked` the same way.
bool act(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now);

}  // namespace probable
