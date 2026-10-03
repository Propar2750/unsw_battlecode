// Port of pathfinding.py (state only so far): VirtualBody, Search, and the per-turn BFS cache.
// Field names and order follow the Python __slots__. The member defaults carry Python's defaults where
// __init__ has them (Search: max_age 0, body None, known_only False, portals True, found -1,
// unseen_skipped False), else zero / empty; Search's and VirtualBody's constructors are port functions
// of the pathfinding task.
#pragma once
#include "mapping.hpp"
#include "pyutil.hpp"
#include <deque>
#include <memory>
#include <optional>
#include <tuple>
#include <vector>

namespace pathfinding {

// pathfinding.py:77-104, __slots__ = (tiles, length, seg, known_prefix).
class VirtualBody {
public:
    std::vector<int> tiles;      // tail first, head last; -1 unknown (a Python list at every bot call site)
    int length = 0;
    PyDict<int, int> seg;        // tile -> segment index (0 = head): first-occurrence order, head-side index
    int known_prefix = 0;        // segments from the head before the first -1 (length if none)
};

// pathfinding.py:107-152, __slots__ order. A Search stores no callable: goal and cross are arguments of
// run() only (pathfinding.py:227), so nothing here needs a function type.
class Search {
public:
    const mapping::Map* m = nullptr;          // a reference, compared by identity (the world writes &arg<i> / N)
    int start = 0;
    int now = 0;
    int max_age = 0;
    const VirtualBody* body = nullptr;       // a reference; nullptr = None (our real body)
    bool known_only = false;
    bool portals = true;
    PyDict<int, int> dist;                   // idx -> steps from start
    PyDict<int, std::tuple<int, int>> parent;  // idx -> (previous idx, direction taken from it)
    PyDict<int, int> first;                  // idx -> first direction of the path to it
    std::vector<int> order;                  // tiles in the order BFS reached them
    std::deque<int> queue;                   // collections.deque, the frontier (pyval: a list)
    int found = -1;
    bool unseen_skipped = false;
};

// pathfinding.py:323-327: one turn's searches, keyed by (start, max_age, portals), reset whenever the Map
// (by identity) or the round changes. A cached Search is shared, as in Python: bfs() hands the caller the
// very object the cache holds (a later bfs on the same key resumes it), and an insert must never move it.
using CacheKey = std::tuple<int, int, bool>;
inline PyDict<CacheKey, std::shared_ptr<Search>, PyHash> _cache;
inline const mapping::Map* _cache_m = nullptr;   // None, or the Map the cache was filled for
inline std::optional<int> _cache_now;             // None, or the round

}  // namespace pathfinding
