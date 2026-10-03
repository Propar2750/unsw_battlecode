// Port of mapping.py (state only so far): one dragon's map memory.
// Fields in Map.__slots__ order (mapping.py:124-140), set by Map.__init__ (mapping.py:142-217).
// A default-constructed Map equals Python's Map(0, 0): every array empty, eager (complete, nothing to build).
#pragma once
#include "pyutil.hpp"
#include <set>
#include <vector>

namespace mapping {

class Map {
public:
    int w = 0;
    int h = 0;
    int n = 0;                          // w * h
    // static layer
    std::vector<int> edge;              // 4n: 0 unknown, 1 open, 2 kelp, 3 portal
    std::vector<int> portal_id;         // 4n: -1 none
    std::vector<int> nbr;               // 4n: neighbour tile, -1 blocked/unbuilt, -2 unknown portal exit
    std::vector<int> spawns;            // n: 0 unknown, 1 spawns, 2 never
    // dynamic layer
    std::vector<int> last_seen;         // n: -1 never
    std::vector<int> pearl;             // n
    std::vector<int> next_spawn;        // n: absolute round, -1 never, 0 unknown
    std::vector<int> occ;               // n: pack_occ or 0
    std::set<int> pearl_tiles;          // Python set
    std::vector<int> enemy_view;
    std::vector<int> ally_heads;
    std::set<int> reserved;             // Python set (intel.board.update / portalprobe.read replace it)
    // identity
    int my_id = -1;
    int my_team = -1;
    // self layer
    std::vector<int> self_seq;          // n: -1 never
    int head_seq = 0;
    int my_length = 0;
    PyDict<int, int> self_view;         // idx -> facing, in window order
    // lazy nbr
    bool complete = true;
    // internal
    PyDict<int, std::vector<int>> _portals;   // portal id -> canonical slots (which is [0] sets d_opp)
    std::vector<int> _built;            // Python bytearray(h): 1 = row built
    int _todo = 0;
};

}  // namespace mapping
