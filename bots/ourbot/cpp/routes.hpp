// Port of routes.py (state only so far): Route and the last plan()'s counters.
#pragma once
#include <vector>

namespace routes {

// routes.py:41-52, __slots__ order. Built by plan() (routes.py:303); Route.__init__ is a port function.
class Route {
public:
    int first_dir = 0;           // path[0], N=0 E=1 S=2 W=3
    std::vector<int> path;       // directions for the whole route, head first (a list)
    std::vector<int> targets;    // the route's pearl tiles in order (a Python tuple: tuple(seq))
    int kind = 0;                // ROOM or POCKET
    int pearls = 0;              // pearls eaten, passed-over ones included
    int steps = 0;
    std::vector<int> final;      // our body (tail first) after the last step (a list)
    double score = 0.0;          // k / steps or (k - 2) / (steps + 1): always a Python float
};

// routes.py:34-36, set by every plan()
inline int checks = 0;           // distinct end states room-checked by the last plan()
inline int escape_fails = 0;     // pocket end states rejected only by escape_check (int += bool stays int)
inline bool no_pearl = false;    // the last plan() returned early with no pearl candidate

}  // namespace routes
