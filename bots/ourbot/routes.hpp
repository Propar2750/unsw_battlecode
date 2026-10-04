// Port of routes.py (module spec docs/specs/cpp-port/routes.md): Route, the last plan()'s counters, and the
// route planner (candidates, ranked, _leg, _advance, walk, plan).
#pragma once
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include <memory>
#include <optional>
#include <set>
#include <tuple>
#include <vector>

namespace routes {

inline constexpr int ROOM = 0;     // routes.py:31, Route.kind: the end state has room to keep moving
inline constexpr int POCKET = 1;   // routes.py:32, Route.kind: the end state is (or may be) a trap
// Route.kind: the end state is fogged (UNKNOWN_NO_PATH, not taken as a pocket) and the room-checked sprint
// takes at least one step. Never for the queen (her policy turns fog into ROOM or NO_WAY_BACK).
inline constexpr int FOG = 2;

// routes.py:41-52, __slots__ order. Built by plan() (routes.py:303); Route.__init__ is a port function.
class Route {
public:
    Route() = default;           // the world codec's empty shell
    // routes.py:45. first_dir = path[0] first: an empty path throws (IndexError) before any field is set.
    Route(std::vector<int> path, std::vector<int> targets, int kind, int pearls, int steps, std::vector<int> final,
          double score);

    int first_dir = 0;           // path[0], N=0 E=1 S=2 W=3
    std::vector<int> path;       // directions for the whole route, head first (a list)
    std::vector<int> targets;    // the route's pearl tiles in order (a Python tuple: tuple(seq))
    int kind = 0;                // ROOM, POCKET or FOG
    int pearls = 0;              // pearls eaten, passed-over ones included
    int steps = 0;
    std::vector<int> final;      // our body (tail first) after the last step (a list)
    double score = 0.0;          // k / steps (ROOM, FOG) or (k - 2) / (steps + 1) (POCKET): always a Python float
};

// routes.py:34-36, set by every plan()
inline int checks = 0;           // distinct end states room-checked by the last plan()
inline int escape_fails = 0;     // pocket end states rejected only by escape_check (int += bool stays int)
inline bool no_pearl = false;    // the last plan() returned early with no pearl candidate

// plan()'s per-call leg cache: (a, b) -> the leg's tiles, or None (cached too). Insertion order.
using Legs = PyDict<std::tuple<int, int>, std::optional<std::vector<int>>, PyHash>;
// ranked()'s entries: (est, pearls, -rank, seq)
using Ranked = std::tuple<double, int, int, std::vector<int>>;
// walk()'s result: (pearls eaten, steps, final body, tiles walked)
using Walk = std::tuple<int, int, std::vector<int>, std::vector<int>>;

// routes.py:56. (head search, pearl candidates). pol is keyword-only in Python.
std::tuple<std::shared_ptr<pathfinding::Search>, std::vector<int>> candidates(
    const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles, const policy::Policy& pol,
    bool friendly = true, bool claims = true);
// routes.py:98
std::vector<Ranked> ranked(const mapping::Map& m, const pathfinding::Search& s, const std::vector<int>& cands);
// routes.py:120. body_tiles nullptr = None (an empty list is not None).
std::optional<std::vector<int>> _leg(const mapping::Map& m, int a, int b, int now, Legs& legs,
                                     const std::vector<int>* body_tiles = nullptr, bool portals = true);
// routes.py:156. body and eaten are edited in place.
int _advance(const mapping::Map& m, std::vector<int>& body, std::set<int>& eaten, const std::vector<int>& path, int t,
             int now);
// walk()'s first leg: body advanced along s's path to p (path is set to it). body and eaten are edited in
// place. The step count, or -1 if the leg runs into our own body.
int _first_leg(const mapping::Map& m, const pathfinding::Search& s, int p, std::vector<int>& body,
               std::set<int>& eaten, std::vector<int>& path, int now);
// Spec 2026-10-04-routes-absorb-nearest §3: pearls::veto c for PEARL_VETO_ROUNDS when our body right after the
// first leg to c (as walk() builds it) has NO_WAY_BACK. No check and no veto if that leg hits our own body.
void _veto_first(const mapping::Map& m, const pathfinding::Search& s, int c, const std::vector<int>& body_tiles,
                 int now, const policy::Policy& pol);
// routes.py:177
std::optional<Walk> walk(const mapping::Map& m, const pathfinding::Search& s, const std::vector<int>& seq,
                         const std::vector<int>& body_tiles, int now, Legs& legs, bool portals = true);
// routes.py:224. Sets checks, escape_fails and no_pearl. pol is keyword-only in Python. Also vetoes the first
// pearl of each walked sequence via _veto_first (outside the check and walk budget). Best route by
// (kind != FOG, score, pearls); a FOG best never stops the search early.
std::optional<Route> plan(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles, bool in_pocket,
                          bool can_split_later, const policy::Policy& pol);

}  // namespace routes
