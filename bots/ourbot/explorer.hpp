// Port of explorer.py (module spec docs/specs/cpp-port/explorer.md): the step towards the nearest unexplored thing.
#pragma once
#include "mapping.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include <map>
#include <memory>
#include <optional>
#include <tuple>
#include <utility>
#include <vector>

namespace explorer {

inline std::vector<PyLogLine> ally_log;   // explorer.py:26: DEBUG lines normal_turn prints and empties
                                          // (also EXPLORE black, spec 2026-10-05-explore-target; RERANK explore,
                                          // spec 2026-10-06-sprint-checks-41 §11)

// explorer.py:96: (distance, first step, tile reached, crossing dir or -1)
using Cand = std::tuple<int, int, int, int>;

// Spec 2026-10-05-explore-target. A candidate's key: (tile idx, crossing dir or -1), so a portal crossing and the
// plain candidate on the same tile are different keys.
using Key = std::pair<int, int>;
// Per dragon (each dragon is its own process); reset() clears it, pt::reset() calls that.
// key -> `until`, the first round it is a candidate again (spec 2026-10-05-explore-probe-blacklist, Storage):
// dead-end refusals (EXPLORE_BLACKLIST_ROUNDS) and portal probe refusals (EXPLORE_PROBE_BLACKLIST_ROUNDS).
inline std::map<Key, int> blacklist;
inline Key target{-1, -1};            // the candidate explore returned last (tile -1: none)
inline int target_round = -1;         // the round it was returned

// The first step d from the head: taken, or why it is refused.
inline constexpr int STEP_OK = 0;
inline constexpr int STEP_REFUSED = 1;    // can_move (not the probe's wall_dirs), an enemy or an ally head
inline constexpr int STEP_DEAD_END = 2;   // all those pass but the room check at fog_ok(pol).room fails
inline constexpr int STEP_PROBE = 3;      // the portal probe: wall_dirs (why_not's "portal") or avoid_dirs

// Clears the per-dragon state above.
void reset();
// Prints ally_log as "LOG ..." lines (normal_turn's _print_log format) and empties it. The queen's turn calls it
// under DEBUG (normal_turn prints the log itself).
void flush_log();
// True while key is blacklisted: now < its until. A dead-end key added at round r is skipped through r + 19 and is a
// candidate again from r + 20; a probe key added at r through r + 9, again from r + 10. Each switch only stops new
// keys being added; a key already stored stays until its round. A round before the one it was added in (only a test
// goes back in time) is inside the window.
bool _blacklisted(const Key& key, int now);
// Spec 2026-10-05-explore-probe-blacklist.3: blacklists key until round `until`, keeping the later until when the
// key is already there (a 10-round probe entry never shortens a 20-round dead-end one).
void _blacklist(const Key& key, int until);
// explore_dir's first-step check on d (spec 2026-10-05-explore-probe-blacklist.1): wall_dirs has d -> STEP_PROBE;
// !can_move -> STEP_REFUSED; portal_check(d) -> STEP_PROBE; then for a step onto a tile one checks::checks(fog_ok(pol))
// on the body after it (spec 2026-10-06-sprint-checks-41 §6.3, P6; a pearl on the tile keeps the tail, #45): an enemy
// or friendly failure -> STEP_REFUSED, else a room failure -> STEP_DEAD_END (R1: DEAD_END; the queen's R2: DEAD_END or
// fog under QUEEN_FOG_TILES, her old rule). Every check runs (a room search also after an enemy / friendly failure).
// The step is taken or refused exactly as before the probe kind (wall_dirs having d makes can_move false anyway). A
// step into an unlinked portal (nbr -2) gets no safety checks, so it is never STEP_DEAD_END.
int _refusal(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int d, int now,
             const policy::Policy& pol);

// Spec B.1: last round's target as a candidate (distance, first step, tile, crossing dir), or nullopt if there is none
// to keep: none recorded, target_round != now - 1, EXPLORE_STICKY_MARGIN <= 0 (off), no longer a candidate (its
// tile seen; a crossing whose portal got linked, or pol not crossing unknown portals; a plain key on the head
// tile), blacklisted, or not within EXPLORE_RADIUS steps. The distance is BFS steps (+1 for a crossing; a crossing
// on the head tile is 1, first step its dir). s is this turn's search: made if explore made none, run on to
// EXPLORE_RADIUS if it stopped before the target. A tile index outside m (a test's other Map) is none.
std::optional<Cand> _kept_target(const mapping::Map& m, std::shared_ptr<pathfinding::Search>& s, int head, int now,
                                 const policy::Policy& pol);
// _sort's distance key of c: its distance, plus pol.explore_ally_penalty when some ally head (not our queen) is
// strictly nearer its tile than our head by Chebyshev distance. The head-tile crossing is never penalised.
int _rank_dist(const mapping::Map& m, const Cand& c, int head, const policy::Policy& pol);

// explorer.py:29. The whole path of directions, or nullopt (Python None). Spec 2026-10-05-explore-target: blacklisted
// keys are never collected; last round's target (_kept_target) is tried before the sorted list unless the best
// candidate is EXPLORE_STICKY_MARGIN steps closer; a dead-end refusal blacklists for EXPLORE_BLACKLIST_ROUNDS and a
// probe refusal for EXPLORE_PROBE_BLACKLIST_ROUNDS (spec 2026-10-05-explore-probe-blacklist); the path returned is
// recorded as the target of round now. head < 0 or an empty body: nullopt, state untouched.
// Spec 2026-10-06-sprint-checks-41 §6.3 (S3, S8): a candidate whose first step is STEP_OK is returned only if this
// turn's sprint along its path, movement::plan_turn with fog_ok(pol) (the queen E4 F0 R2, a normal dragon E1 F1 R1),
// is not empty; that plan goes to *turn (if turn is not null). An empty plan skips the candidate this turn (DEBUG
// "RERANK explore" in ally_log): no blacklist, its first direction not refused for the list, and a skipped kept
// target falls through to the list; it still uses one of EXPLORE_TRIES. *turn and the target are left alone unless a
// path is returned.
// Spec 2026-10-08-friendly-shared-exit (a soft rerank, normal dragons only: movement::plan_shared_exit is false for
// the queen and with FRIENDLY_CHECK off): in today's order (the kept target, then the list), the first candidate whose
// plan passes and does not end in a shared last exit; else the first flagged pass (today's answer). So explore never
// returns nothing where it returned a path before. Only the candidate returned is recorded as the target (and gives
// *turn and "EXPLORE keep"). While a flagged candidate is held, a refusal sets no blacklist (blacklists exactly as
// today) but still marks its first direction refused for the rest of the list. DEBUG "SHARED explore <round> <x,y>
// skip|take" in ally_log, x,y = today's answer's tile: passed over for an unflagged candidate (skip) or taken (take).
std::optional<std::vector<int>> explore_dir(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                            int now, int heading, const policy::Policy& pol,
                                            movement::TurnPlan* turn = nullptr);
// explorer.py:136. Sorts cands in place.
void _sort(const mapping::Map& m, std::vector<Cand>& cands, int head, int now, int heading, const policy::Policy& pol);

}  // namespace explorer
