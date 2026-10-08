// Port of mapping.py (state only so far): one dragon's map memory.
// Fields in Map.__slots__ order (mapping.py:124-140), set by Map.__init__ (mapping.py:142-217).
// A default-constructed Map equals Python's Map(0, 0): every array empty.
// v22's lazy nbr rows (Map(w, h, lazy=True), build_rows / build_all, complete / _built / _todo) are gone since
// issue #9: the bot only ever builds the whole map (docs/specs/2026-10-04-first-turn-normal.md §2).
#pragma once
#include "pyutil.hpp"
#include <cstdint>
#include <set>
#include <string>
#include <tuple>
#include <vector>

namespace unswbc { class Controller; }

namespace mapping {

// Direction ints (mapping.py:32): N=0 E=1 S=2 W=3, opposite = (d + 2) & 3.
inline constexpr int N = 0, E = 1, S = 2, W = 3;

// mapping.py:87-94. bit 0 occupied, bit 1 team, bit 2 is_head, bits 3-4 direction, bits 5+ dragon id (int64: id << 5).
int64_t pack_occ(int64_t team, int64_t is_head, int64_t d, int64_t dragon_id);
std::tuple<int64_t, int64_t, int64_t, int64_t> unpack_occ(int64_t val);

class Map {
public:
    Map() = default;                    // the world codec's empty Map (then filled field by field)
    Map(int w, int h);                  // mapping.py:142 (lazy=False)

    // index helpers (mapping.py:223-244)
    int idx(int x, int y) const;
    std::tuple<int, int> xy(int idx) const;
    // C++ only. "x,y" of tile idx, the one formatter of the DEBUG lines (explorer, pearls, probable, routes, the
    // friendly log): idx % w and idx / w in decimal, so tile idx(3, 2) is "3,2". idx must be a tile (0 <= idx < n):
    // no wrapping and no bounds check (a negative idx gives C++'s truncating % and /, not xy()'s floor).
    std::string xy_str(int idx) const;
    int geo(int slot) const;
    // C++ only (spec 2026-10-09-queen-seen-portals): true iff slot (tile*4 + d) is a portal edge (edge 3), linked
    // (nbr >= 0; an unknown exit -2 is false) and its exit tile is in our own 7x7 view this round (last_seen == now;
    // only update's vision writes last_seen, so sonar and symmetry links never make it true). A slot outside
    // 0 <= slot < 4n: false. The queen (cross_portals false) may cross such a portal.
    bool portal_exit_seen(int slot, int now) const;
    // static edge writing (mapping.py:319-472)
    void set_edge(int idx, int d, int edge_type, int pid);
    void _register_portal(int pid, int slot1, int slot2, int d);
    void _link_portal_pair(int canon_a, int canon_b, int d_hint);
    // read helpers (mapping.py:478-513)
    bool probable_pearl(int idx, int now) const;
    bool is_self(int idx) const;
    int self_index(int idx) const;
    bool is_friend(int idx, int now, int max_age) const;
    bool is_enemy(int idx, int now, int max_age) const;
    bool blocked_by_dragon(int idx, int now, int max_age) const;
    // per-turn update: Python's raw-lines path (mapping.py:550-628) on the C++ helper's objects;
    // also serves _update_objects (one path, spec §5)
    void update(unswbc::Controller& ct, int round_num);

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
    // C++ only (not in v22, not in the world codec). The edge slot (head*4 + d) our head may not step through
    // this turn: an unlinked portal that our unseen neck lies behind (selfbody::update rewrites it every turn).
    // -1 none. movement::why_not / plan_turn / portal_step treat it as our own body.
    int self_wall = -1;
    // C++ only (body tracking, docs/specs/2026-10-05-body-tracking.md; bodytrack::update writes them, nothing reads
    // them yet). Another dragon's segment k from its tail (tail k = 0) is free from our turn in round now + k + 1
    // if it neither eats nor splits. Our own cells are never labelled (Map::update leaves their occ 0).
    std::vector<int> vacate;            // n: the round from which our turn may enter the cell; 0 = no label
    std::vector<int> vacate_id;         // n: the dragon the label belongs to (meaningful only where vacate != 0)
    // C++ only. This turn's 7x7 view: the 49 tile idxs in Map::update's loop order (row-major from the top left,
    // wrapped round the head; a map under 7 wide or high repeats idxs). Refilled by every Map::update; empty before.
    std::vector<int> window;
    // internal
    PyDict<int, std::vector<int>> _portals;   // portal id -> canonical slots (which is [0] sets d_opp)
};

}  // namespace mapping
