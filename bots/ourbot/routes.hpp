// Port of routes.py (module spec docs/specs/cpp-port/routes.md): Route, the last plan()'s counters, and the
// route planner (candidates, ranked, _leg, _advance, walk, plan).
#pragma once
#include "mapping.hpp"
#include "movement.hpp"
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
// Route.kind: the end state is fogged (UNCERTAIN_DEAD_END, not taken as a pocket); its turn plan has the room check
// (R1), which a normal dragon's ROOM route has not (S5, reverted 2026-10-07). Never for the queen: her route end needs
// ROOM (R3, spec 2026-10-06-sprint-checks-41 §6.1).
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
    // #41: this turn's verified sprint along path (spec 2026-10-06-sprint-checks-41 §6.1). plan() sets it and never
    // returns a route whose plan is empty; the constructor leaves it empty.
    movement::TurnPlan turn;
    // Pearls eaten this turn (spec 2026-10-08-ally-closer-pearl §3): _now_pearls of the route's walked tiles. plan()
    // sets it; the constructor leaves it 0.
    int now_pearls = 0;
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

// routes.py:56. (head search, pearl candidates). pol is keyword-only in Python. #41 P1 (spec
// 2026-10-06-sprint-checks-41 §6.1): a first step is avoided when checks::checks(no_room(pol)) fails it, so enemy and
// friendly always (also in a pocket); portal adds the portalprobe avoid_dirs check (on outside a pocket).
std::tuple<std::shared_ptr<pathfinding::Search>, std::vector<int>> candidates(
    const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles, const policy::Policy& pol,
    bool portal = true, bool claims = true);
// routes.py:98
std::vector<Ranked> ranked(const mapping::Map& m, const pathfinding::Search& s, const std::vector<int>& cands);
// routes.py:120. body_tiles nullptr = None (an empty list is not None).
std::optional<std::vector<int>> _leg(const mapping::Map& m, int a, int b, int now, Legs& legs,
                                     const std::vector<int>* body_tiles = nullptr, bool portals = true);
// routes.py:156. body and eaten are edited in place.
int _advance(const mapping::Map& m, std::vector<int>& body, std::set<int>& eaten, const std::vector<int>& path, int t,
             int now);
// routes.py:177
std::optional<Walk> walk(const mapping::Map& m, const pathfinding::Search& s, const std::vector<int>& seq,
                         const std::vector<int>& body_tiles, int now, Legs& legs, bool portals = true);
// Spec 2026-10-08-ally-closer-pearl §3: the pearls a route eats this turn, the distinct tiles among the first
// free_steps(length) of walked (tiles head first, the head left out, as walk() gives them) on which
// m.probable_pearl(tile, now + i) holds, i = 0 for the first step (_advance's timing). Passed-over pearls count; a
// pearl the turn plan would not reach (it may stop short) still counts. 0 if none.
int _now_pearls(const mapping::Map& m, const std::vector<int>& walked, int length, int now);
// routes.py:224. Sets checks, escape_fails and no_pearl. pol is keyword-only in Python. Best route by
// (now_pearls, kind != FOG, score, pearls) (spec 2026-10-08-ally-closer-pearl §3; it was (kind != FOG, score,
// pearls)): more pearls this turn beat any kind and score. There is no early stop on the ranked estimate (the
// est < best->score break is gone, §3): the search ends only on ROUTE_WALKS walks or ROUTE_CHECKS end states.
// The ally rule (§3): a walked route whose first pearl seq[0] is pearls::ally_closer (plain distances) and that
// eats 2 or fewer pearls this turn is skipped before its room check (it counts as a walk, not as a check); with 3+
// this turn it is kept. Ally-closer pearls later in a route, or passed over, are allowed and count. In a pocket
// (in_pocket) the rule never applies, as claims don't (amendment rule 2).
// #41 (spec 2026-10-06-sprint-checks-41 §6.1). The end state's raw room code at full(pol).room: ROOM is a ROOM route;
// the queen (R3) drops anything else (no POCKET or FOG route); a normal dragon takes POCKET / FOG as before. A route
// that would become the best gets this turn's plan_turn: full(pol), with the room check, for FOG routes and the
// queen's ROOM routes (S1); no_room(pol), enemy + friendly + pacing, for POCKET routes, ROOM routes inside a pocket
// and, as before #41, a normal dragon's ROOM route (S5's room check was reverted on 2026-10-07 at the user's request).
// An empty plan skips the route (DEBUG: "RERANK route <now> <x,y> <kind> <fails>" in checks::log) and a poorer route
// can win. checks and escape_fails count as before (turn plans add nothing). The returned route's turn is never empty.
// allow_pocket (spec 2026-10-09-pseudo-queen §5; a pseudo queen passes true with the queen's policy): an end state
// that is not ROOM at R3 gets a normal dragon's pocket test (k >= need, can_split_later, escape_check at R3): a pocket
// is a POCKET route (today's score, no_room(pol) sprint check: E4 F0 for the queen policy), anything else is skipped
// (no FOG route under R3; DEBUG the same "RERANK route ... r3 <code>" line). False (the default): unchanged. It changes
// nothing below R3 (a normal dragon's policy) or for ROOM ends.
std::optional<Route> plan(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles, bool in_pocket,
                          bool can_split_later, const policy::Policy& pol, bool allow_pocket = false);

}  // namespace routes
