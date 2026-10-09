// Port of defense.py (module spec docs/specs/cpp-port/defense.md): the queen's defense, hiding where an
// enemy she fears has the hardest time reaching her.
#pragma once
#include "helper.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
#include <set>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

namespace defense {

// defense.py:50. A reference, never a namespace-scope copy (static-init order; see policy.hpp).
inline const policy::Policy& POL = policy::QUEEN;

// end_tiles' dict: tile -> (path, body before the last step, body after), bodies tail first. Insertion order
// is the BFS order and steers choose (order[e]) and flag_ends (dist's order).
using End = std::tuple<std::vector<int>, std::vector<int>, std::vector<int>>;
using Ends = PyDict<int, End>;
// flag_ends' dist: end tile -> the fewest steps any enemy head that could see it needs to reach it, NO_REACH()
// when none can, in ends order.
using Dist = PyDict<int, int>;

// Spec 2026-10-06-defense-r05 §3: the dist of an end no head reaches (one past the longest sprint).
inline int NO_REACH() { return hp::SPRINT_ATTACK_MAX_STEPS + 1; }

// defense.py:53. True if an action was sent. head < 0, an empty body, no ends, or no end reached by an enemy head
// (flag_ends' reached_by_head; sonar reports and portal sides alone never trigger): false. Then (spec defense-r05
// §4) ends on a certaintrap::tiles tile are dropped, flagged or not; none left: false (the queen chain goes on to
// split, route, pearl, explore, idle, fallback). The stay (spec 2026-10-09-queen-stay §S4): then, if stay::can, her
// head tile is not certain death and trap_class(stay::body(tiles), R3) is ROOM (allies walls), the stay end joins
// last: key head, End{{}, tiles, stay::body(tiles)}, flag and dist from flag_ends on it alone. It never makes defense
// fire or act on its own (no moving end reached, or all dead: false as before). choose picks among the rest and she
// walks its path; an empty path (the stay) is stay::act "defense" with no distress call. DEBUG:
// DEFENSE <now> <e> safe=<0|1> trap=<ROOM|MAYBE|TRAPPED> reached=<n> dist=<1..NO_REACH> steps=<n>
// checked=<ends left after the dead drop, the stay included> dead=<ends dropped>, then the stay's QUEEN stay line.
bool defend(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now);
// defense.py:99. Every tile the queen can end a sprint of free_steps(length) steps on (spec defense-r05 §1: no
// other cap), by BFS from head: tiles seen this round only, never across a portal unless its exit is seen this round
// (Map::portal_exit_seen, spec 2026-10-09-queen-seen-portals), an unknown edge only on the first step, never her own
// body (as it is before that step) or an occupied tile, never the head. First (shortest) path per tile wins. The
// after-body appends each step's tile and drops the tail unless the tile has a pearl.
Ends end_tiles(const mapping::Map& m, const std::vector<int>& tiles, int head, int now, int length);

// flag_ends' result. reached_by_head: ends some enemy head reaches; flagged: those plus the E4 extras
// (reported_danger, portal_side); dist: as Dist above, for every end.
struct Flags {
    std::set<int> reached_by_head;
    std::set<int> flagged;
    Dist dist;
};
// Spec 2026-10-06-defense-r05 §3. Heads: every head seen this round in m.enemy_view, once each, with
// reach_length(E4) (always set: unknown heads 4 * SPRINT_ATTACK_MAX_STEPS, unsure + QUEEN_UNSURE_EXTRA). A head h
// tests end e only when e is in h's 7x7 box (in_view_box): reach_steps(h, e) past the end's after-body (tiles
// >= 0); any s > 0 flags e and dist[e] is the smallest s. A head whose box holds no end flags nothing, however near.
// e is also flagged (dist NO_REACH() unless a head reaches it) if reported_danger(e, after) or portal_side(e, now)
// (a portal whose exit is seen this round doesn't count).
// Unflagged ends have dist NO_REACH(). No heads in view: flags from reports / portal sides only.
Flags flag_ends(const mapping::Map& m, const Ends& ends, int now);
// defense.py:199, reworked by spec defense-r05 §4.3: (hiding tile, its trap class, tiles its room search reached,
// room searches run). Every end gets trap_class(after-body, R3) (raw code; no cap). Smallest key wins:
// (flagged, code, code == ROOM ? 0 : -reached, -dist, is_stay, len(path), BFS order): unflagged first, whatever its
// code; then ROOM < fog (UNCERTAIN_DEAD_END) < DEAD_END; more tiles reached when not ROOM (a ROOM search stops early,
// so its count says nothing); farther from the threat (only flagged ends have a dist below NO_REACH); a move before
// the stay (is_stay = empty path, spec 2026-10-09-queen-stay §S4: the stay wins only when strictly better on the
// keys before it); fewer steps; BFS order. No ends: (-1, DEAD_END, 0, 0).
std::tuple<int, int, int, int> choose(const mapping::Map& m, const Ends& ends, const std::set<int>& flagged,
                                      const Dist& dist, int now);

// defense.py:233, a constant dict: TRAP_NAMES[code] for safety's codes; any other code throws (KeyError).
struct TrapNames {
    std::string operator[](int code) const
    {
        if (code == safety::ROOM) return "ROOM";
        if (code == safety::UNCERTAIN_DEAD_END) return "MAYBE";
        if (code == safety::DEAD_END) return "TRAPPED";
        throw std::out_of_range("TRAP_NAMES");
    }
};
inline constexpr TrapNames TRAP_NAMES{};

}  // namespace defense
