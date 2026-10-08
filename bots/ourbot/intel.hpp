// Port of intel.py: this process's sonar memory and what it sends. Spec docs/specs/cpp-port/intel.md.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include "selfbody.hpp"
#include <optional>
#include <set>
#include <tuple>
#include <utility>
#include <vector>

namespace intel {

// intel.py:60. tile idx -> last round the pearl searches skip it. pearls::claimed is this same dict.
inline PyDict<int, int> claimed;

// intel.py:63. Wrapped Chebyshev distance between tiles a and b.
int _cheb(const mapping::Map& m, int a, int b);
// intel.py:73. Wrapped Manhattan distance between tiles a and b.
int _manh(const mapping::Map& m, int a, int b);

// Spec 2026-10-07-queen-room-tiers-distress A2: the queen's call. id = the ally she names, on side `side` of her head
// (0 N, 1 E, 2 S, 3 W, m.nbr order); (qx, qy) = her head.
struct DistressCall {
    int id, side, qx, qy;
    bool operator==(const DistressCall&) const = default;
};
// A3: a distress word naming us: the queen's head (qx, qy) and the side whose square we must clear.
struct DistressOrder {
    int qx, qy, side;
    bool operator==(const DistressOrder&) const = default;
};

// intel.py:83-121. Fields in reset() order (a plain __dict__ class: Python's attribute order).
// The default member values are reset()'s, so Intel() is Intel.__init__ (intel.py:109).
class Intel {
public:
    std::vector<std::tuple<int, int, int>> merge_msgs;            // (x, y, length)
    std::vector<std::tuple<int, int, int, int, int>> probes;      // PORTAL_PROBE (x, y, length, stuck, intent)
    std::optional<std::tuple<int, int, int>> queen;               // (x, y, round) or None
    std::vector<int> reported;                                    // tiles, first-heard order
    std::optional<DistressCall> distress;                         // the queen's call this turn; none: not sent
    std::optional<DistressOrder> distress_order;                  // a heard call naming us (never the queen)
    std::vector<int> claims;                                      // issue #43: tiles claimed this turn, route order
    std::vector<int> last_claims;                                 // last turn's claims

    void reset();                                                                          // :112
    // :123. TASK words (spec 2026-10-06-child-task §1) are skipped: only childtask reads them, on a first turn.
    void update(unswbc::Controller& ct, mapping::Map& m, int now, const policy::Policy& pol);   // :123
    void _hear_claim(int x, int y, int w, int h, int now);                                 // :240
    std::set<int> ring(const mapping::Map& m, int now) const;                              // :256
    void _offer(int x, int y, int rnd);                                                    // :280
    void _look(const mapping::Map& m, int now);                                            // :285
    // Spec 2026-10-07-queen-room-tiers-distress A2. The candidates are head's neighbours in N, E, S, W order that
    // hold an ally seen this round (occ != 0, last_seen == now, our team, not our own id); the same dragon on two
    // sides is two candidates. With n candidates distress names candidate now % n (reproducible in re-plays); none,
    // or head < 0: distress is cleared (nothing is sent).
    void call_distress(unswbc::Controller& ct, const mapping::Map& m, int head, int now);  // :306
    std::optional<std::tuple<int, int>> queen_xy(int now);                                 // :334
    std::vector<std::pair<int, int>> enemies_near_queen(const mapping::Map& m, const std::tuple<int, int>& q,
                                                        int now) const;                    // :344
    void send(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now,
              const policy::Policy& pol);                                                  // :366
};

inline Intel board;   // intel.py:427

}  // namespace intel
