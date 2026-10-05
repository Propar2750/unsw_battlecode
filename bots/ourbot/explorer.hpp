// Port of explorer.py (module spec docs/specs/cpp-port/explorer.md): the step towards the nearest unexplored thing.
#pragma once
#include "mapping.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include <map>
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

// explorer.py:29. The whole path of directions, or nullopt (Python None).
std::optional<std::vector<int>> explore_dir(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                            int now, int heading, const policy::Policy& pol);
// explorer.py:136. Sorts cands in place.
void _sort(const mapping::Map& m, std::vector<Cand>& cands, int head, int now, int heading, const policy::Policy& pol);

}  // namespace explorer
