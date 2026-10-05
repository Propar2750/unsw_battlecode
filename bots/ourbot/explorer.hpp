// Port of explorer.py (module spec docs/specs/cpp-port/explorer.md): the step towards the nearest unexplored thing.
#pragma once
#include "mapping.hpp"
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
                                          // (also EXPLORE black, spec 2026-10-05-explore-target)

// explorer.py:96: (distance, first step, tile reached, crossing dir or -1)
using Cand = std::tuple<int, int, int, int>;

// Spec 2026-10-05-explore-target. A candidate's key: (tile idx, crossing dir or -1), so a portal crossing and the
// plain candidate on the same tile are different keys.
using Key = std::pair<int, int>;
// Per dragon (each dragon is its own process); reset() clears it, pt::reset() calls that.
inline std::map<Key, int> blacklist;   // key -> round it was blacklisted (dead-end refusals only)
inline Key target{-1, -1};            // the candidate explore returned last (tile -1: none)
inline int target_round = -1;         // the round it was returned

// The first step d from the head: taken, or why it is refused.
inline constexpr int STEP_OK = 0;
inline constexpr int STEP_REFUSED = 1;    // can_move, the portal probe, an enemy or an ally head
inline constexpr int STEP_DEAD_END = 2;   // all those pass but safe_check says NO_WAY_BACK

// Clears the per-dragon state above.
void reset();
// Prints ally_log as "LOG ..." lines (normal_turn's _print_log format) and empties it. The queen's turn calls it
// under DEBUG (normal_turn prints the log itself).
void flush_log();
// True while key is blacklisted: now - since < EXPLORE_BLACKLIST_ROUNDS, so a key added at round r is skipped through
// r + 19 and is a candidate again from r + 20. Never true with EXPLORE_BLACKLIST_ROUNDS <= 0 (off). A round before
// the one it was added in (only a test goes back in time) is inside the window.
bool _blacklisted(const Key& key, int now);
// explore_dir's first-step check on d, in today's order (can_move, portal_check, then for a step onto a tile:
// enemy_check, friendly_check, safe_check). A step into an unlinked portal (nbr -2) gets no safety checks, so it is
// never STEP_DEAD_END.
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
// candidate is EXPLORE_STICKY_MARGIN steps closer; a dead-end refusal blacklists; the path returned is recorded as
// the target of round now. head < 0 or an empty body: nullopt, state untouched.
std::optional<std::vector<int>> explore_dir(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                            int now, int heading, const policy::Policy& pol);
// explorer.py:136. Sorts cands in place.
void _sort(const mapping::Map& m, std::vector<Cand>& cands, int head, int now, int heading, const policy::Policy& pol);

}  // namespace explorer
