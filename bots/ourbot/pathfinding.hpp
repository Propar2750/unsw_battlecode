// Port of pathfinding.py (module spec docs/specs/cpp-port/pathfinding.md): which tiles the head can enter,
// BFS (Search, bfs and its per-turn cache) and A*.
// Field names and order follow the Python __slots__ (Task 7a; the world codec depends on them). The member
// defaults carry Python's defaults where __init__ has them (Search: max_age 0, body None, known_only False,
// portals True, found -1, unseen_skipped False), else zero / empty; the default constructors are the world
// codec's empty shells.
//
// Python's None: an empty Goal / Cross; nullptr for body and avoid_first (avoid_first is only tested for
// truthiness, so nullptr and an empty set both mean "none"); std::nullopt for a path.
#pragma once
#include "mapping.hpp"
#include "pyutil.hpp"
#include <deque>
#include <functional>
#include <memory>
#include <optional>
#include <set>
#include <tuple>
#include <vector>

namespace pathfinding {

inline constexpr int N = 0, E = 1, S = 2, W = 3;

// astar result codes (pathfinding.py:52-54)
inline constexpr int FOUND = 0;
inline constexpr int UNREACHABLE = 1;
inline constexpr int TOO_COSTLY = 2;

// pathfinding.py:77-104, __slots__ = (tiles, length, seg, known_prefix).
class VirtualBody {
public:
    VirtualBody() = default;                       // the world codec's empty shell
    explicit VirtualBody(std::vector<int> tiles);  // pathfinding.py:94

    std::vector<int> tiles;      // tail first, head last; -1 unknown (a Python list at every bot call site)
    int length = 0;
    PyDict<int, int> seg;        // tile -> segment index (0 = head): first-occurrence order, head-side index
    int known_prefix = 0;        // segments from the head before the first -1 (length if none)
};

// pathfinding.py:57: True if the head can step onto idx as step t of a path started in round now.
// allies_open (C++ only, spec 2026-10-07-queen-room-allies): a dragon tile seen within max_age blocks only if it
// is not on our team ((occ >> 1) & 1 != m.my_team); false is the old rule (every dragon blocks).
bool can_enter(const mapping::Map& m, int idx, int t, int now, int max_age = 0, const VirtualBody* body = nullptr,
               bool allies_open = false);

// spec 2026-10-08-spawn-tiebreak (C++ only): 1 if a path whose step s (s >= 1) first enters tile, on a sprint
// started in round now with our turn-start length m.my_length, leaves the body on the tile when its next pearl
// spawn (m.next_spawn) is due, else 0. The weighted Search's tiebreak among equal-length paths.
int spawn_penalty(const mapping::Map& m, int tile, int s, int now);

// goal(idx, t) and cross(cur, nxt) (pathfinding.py:227); an empty function is None.
using Goal = std::function<bool(int, int)>;
using Cross = std::function<bool(int, int)>;

// pathfinding.py:107-317, __slots__ order. A Search stores no callable: goal and cross are arguments of
// run() only. m and body are references the caller keeps alive while it uses the Search.
// allies_open (C++ only, spec 2026-10-07-queen-room-allies; after the Python slots): run() and
// _expand_start let it through an ally tile seen within max_age, as can_enter's allies_open. bfs() never sets it.
// pen (C++ only, spec 2026-10-08-spawn-tiebreak; after allies_open): a *weighted* Search (body nullptr, not
// known_only) keeps, among the equal-length paths to a tile, the one with the fewest spawn_penalty tiles; pen is that
// count per reached tile (the start 0). A weighted run that finds mid-layer finishes that layer before it returns. dist
// and the reached set per tile, the order tiles are reached in and the goal's found are as without it; only parent /
// first (so path / path_tiles) can differ, plus the cross gap noted at run(). pen stays empty for every other Search.
// portals false (the queen, spec 2026-10-09-queen-seen-portals): a portal edge (code 3) is followed only when
// Map::portal_exit_seen(slot, now) (linked, exit in our view this round); every other portal is a wall.
//
// timed_bodies (C++ only, spec docs/specs/2026-10-05-room-timed-bodies.md, brought back by
// docs/specs/2026-10-09-enoptl.md §2.2; constructor parameter last, default false): BFS depth t = our turn in round
// now + t. A cell that blocks as another dragon's (occ != 0 and now - last_seen <= max_age) is enterable at depth t
// when m.vacate[cell] != 0 and now + t >= vacate + hp::BODY_VACATE_SLACK (bodytrack's labels: a tail seen this round,
// vacate now + 1, opens at depth 2 with slack 1; segment k from the tail at depth k + 2). Edge cases: an unlabelled
// dragon cell (vacate 0) stays a wall at every depth; a cell is tried only when BFS first reaches a neighbour of it,
// so one that opens later than that is not waited for (reach is only ever under-counted); labels only open cells,
// never close one (out-of-view cells are unchanged); an opened cell is an ordinary tile for goal / cross / dist; our
// own body (self_seq or body->seg), allies_open and m.reserved are tested as before. Only run() reads the flag:
// _expand_start (avoid_first) uses can_enter, which ignores it (no caller combines the two). bfs()'s cached Search
// never sets it. The only bot caller is certaintrap::timed (the room check stays untimed since the #46 revert).
class Search {
public:
    Search() = default;                            // the world codec's empty shell
    // pathfinding.py:135
    Search(const mapping::Map& m, int start, int now, int max_age = 0, const VirtualBody* body = nullptr,
           bool known_only = false, const std::set<int>* avoid_first = nullptr, bool portals = true,
           bool allies_open = false, bool timed_bodies = false);

    void _expand_start(const std::set<int>& avoid);                     // pathfinding.py:154
    bool reached(int idx) const;                                        // pathfinding.py:185
    bool complete() const;                                              // pathfinding.py:188
    int dist_to(int idx);                                               // pathfinding.py:192
    std::optional<std::vector<int>> path_tiles(int idx) const;          // pathfinding.py:205
    std::optional<std::vector<int>> path(int idx) const;                // pathfinding.py:216
    Search& run(const Goal& goal = {}, int max_dist = -1, const Cross& cross = {});   // pathfinding.py:227

    const mapping::Map* m = nullptr;          // a reference, compared by identity (the world writes &arg<i> / N)
    int start = 0;
    int now = 0;
    int max_age = 0;
    const VirtualBody* body = nullptr;       // a reference; nullptr = None (our real body)
    bool known_only = false;
    bool portals = true;                     // false (the queen): a portal edge only if its exit is seen this round
    PyDict<int, int> dist;                   // idx -> steps from start
    PyDict<int, std::tuple<int, int>> parent;  // idx -> (previous idx, direction taken from it)
    PyDict<int, int> first;                  // idx -> first direction of the path to it
    std::vector<int> order;                  // tiles in the order BFS reached them
    std::deque<int> queue;                   // collections.deque, the frontier (pyval: a list)
    int found = -1;
    bool unseen_skipped = false;
    bool allies_open = false;                // C++ only: allies seen within max_age don't block
    PyDict<int, int> pen;                    // C++ only: idx -> spawn-blocking tiles on its path (weighted only)
    bool timed_bodies = false;               // C++ only, spec 2026-10-05-room-timed-bodies (see above)
};

// pathfinding.py:323-327: one turn's searches, keyed by (start, max_age, portals), reset whenever the Map
// (by identity) or the round changes. A cached Search is shared, as in Python: bfs() hands the caller the
// very object the cache holds (a later bfs on the same key resumes it), and an insert must never move it.
using CacheKey = std::tuple<int, int, bool>;
inline PyDict<CacheKey, std::shared_ptr<Search>, PyHash> _cache;
inline const mapping::Map* _cache_m = nullptr;   // None, or the Map the cache was filled for
inline std::optional<int> _cache_now;             // None, or the round

void clear_cache();                                                     // pathfinding.py:330
// pathfinding.py:338. The cached Search itself, or a fresh uncached one (body, known_only, avoid_first).
std::shared_ptr<Search> bfs(const mapping::Map& m, int start, int now, const Goal& goal = {}, int max_dist = -1,
                            int max_age = 0, const VirtualBody* body = nullptr, bool known_only = false,
                            const Cross& cross = {}, const std::set<int>* avoid_first = nullptr,
                            bool portals = true);
int free_steps(int length);                                             // pathfinding.py:378
std::optional<std::vector<int>> tiles_to_dirs(const mapping::Map& m, int start,
                                              const std::vector<int>& tiles);   // pathfinding.py:388
int torus_dist(const mapping::Map& m, int a, int b);                    // pathfinding.py:409
// pathfinding.py:417: (code, path), path None unless code is FOUND. ignore_dragons (C++ only, spec
// 2026-10-04-probable-pearl): no other dragon blocks any step, the first one included; our own body (time-aware)
// and m.reserved still do.
std::tuple<int, std::optional<std::vector<int>>> astar(const mapping::Map& m, int start, int target, int now,
                                                       int max_age = 0, int max_nodes = -1,
                                                       bool ignore_dragons = false);
// pathfinding.py:486: goal(idx).
int astar_toward(const mapping::Map& m, int start, int target, int now, const std::function<bool(int)>& goal,
                 int max_nodes, const std::set<int>* avoid_first = nullptr);

}  // namespace pathfinding
