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
// Spec 2026-10-09-pseudo-queen §3: a pseudo queen's call (call_distress while pseudoqueen::active) also has pseudo
// true, its turn-start length and its id; the real queen's keeps the defaults. send reads none of the three (it sends
// the predicted length and ct.get_id(), §3 Sending).
struct DistressCall {
    int id, side, qx, qy;
    bool pseudo = false;
    int length = 0;
    int sender = 0;
    bool operator==(const DistressCall&) const = default;
};
// A3: a distress word naming us: the caller's head (qx, qy) and the side whose square we must clear. Spec
// 2026-10-09-pseudo-queen §3: pseudo, length (capped at 255) and sender as the word carried them (a real queen's
// order: false, 0, 0). distress::obey treats both kinds alike.
struct DistressOrder {
    int qx, qy, side;
    bool pseudo = false;
    int length = 0;
    int sender = 0;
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
    // Spec 2026-10-09-enoptl §8: parallel to reported (same index), each tile's RAW (length, sure) from the ENEMIES
    // slots, with no QUEEN_UNSURE_EXTRA folded in. A tile heard more than once this turn (several words, or both
    // slots) keeps its first-heard place, the largest length heard, and is sure only if every report of it was sure.
    // Lengths arrive capped at MAX_REPORTED_LENGTH (31); a slot the sender filled without a length decodes as
    // (0, unsure). Rebuilt each turn and cleared (reset) together with reported. Only the queen's update fills them
    // (only she decodes the ENEMIES slots); a normal dragon's stay empty. A tile inside her view is dropped from
    // both. Nothing in the bot reads it yet (safety::reported_danger still assumes full reach); ENOPTL will.
    std::vector<std::pair<int, bool>> reported_len;
    std::optional<DistressCall> distress;                         // the queen's call this turn; none: not sent
    std::optional<DistressOrder> distress_order;                  // a heard call naming us (never the queen)
    std::vector<int> claims;                                      // issue #43: tiles claimed this turn, route order
    std::vector<int> last_claims;                                 // last turn's claims

    void reset();                                                                          // :112
    // :123. TASK words (spec 2026-10-06-child-task §1) are skipped: only childtask reads them, on a first turn.
    // DISTRESS (spec 2026-10-09-pseudo-queen §3): a word naming us (dm.id == our id, its head on the map) becomes
    // distress_order, except: the queen (is_queen) keeps none; a pseudo queen (pseudoqueen::active) keeps a pseudo
    // caller's order only if it is lower priority, mine < dm.length or (mine == dm.length and our id > dm.sender),
    // mine = min(ct.get_length(), 255) (DEBUG for a dropped one: "DISTRESS ignore <round> <sender> <sender length>
    // <mine>"). A normal dragon keeps both kinds. Several kept words in one turn: a real queen's order beats any pseudo
    // order; within one kind the first kept wins.
    void update(unswbc::Controller& ct, mapping::Map& m, int now, const policy::Policy& pol);   // :123
    void _hear_claim(int x, int y, int w, int h, int now);                                 // :240
    std::set<int> ring(const mapping::Map& m, int now) const;                              // :256
    void _offer(int x, int y, int rnd);                                                    // :280
    void _look(const mapping::Map& m, int now);                                            // :285
    // Spec 2026-10-07-queen-room-tiers-distress A2. The candidates are head's neighbours in N, E, S, W order that
    // hold an ally seen this round (occ != 0, last_seen == now, our team, not our own id); the same dragon on two
    // sides is two candidates. With n candidates distress names candidate now % n (reproducible in re-plays); none,
    // or head < 0: distress is cleared (nothing is sent). While pseudoqueen::active the call is tagged pseudo with
    // ct.get_length() and ct.get_id() (spec 2026-10-09-pseudo-queen §3).
    // side (spec 2026-10-09-queen-stay §S1, the stay's call): -1 (the default) is the now % n pick above; side >= 0
    // names the candidate on that side instead, and no candidate there clears distress (nothing is sent), as none.
    void call_distress(unswbc::Controller& ct, const mapping::Map& m, int head, int now, int side = -1);  // :306
    std::optional<std::tuple<int, int>> queen_xy(int now);                                 // :334
    std::vector<std::pair<int, int>> enemies_near_queen(const mapping::Map& m, const std::tuple<int, int>& q,
                                                        int now) const;                    // :344
    // Spec 2026-10-09-enoptl §8: an ENEMIES slot's (length, sure) for the enemy head at (x, y), from
    // enemy_length::enemies.table by id (occ >> 5): (est_length_min, sure). No record (never live: main records every
    // head in view before send): (4 * SPRINT_ATTACK_MAX_STEPS, sure), the full reach reach_length gives an unrecorded
    // head. encode_enemies caps the length at 31.
    static std::pair<int, bool> _report_length(const mapping::Map& m, int x, int y);
    // :366. The queen: her distress call, else QUEEN_POS. Any other dragon (spec 2026-10-09-pseudo-queen §3): first,
    // a distress call set this turn (only a pseudo queen's queen chain sets one outside the queen's process) goes out
    // as the pseudo word encode_distress(id, qx, qy, side, true, len, ct.get_id()), len = the predicted body's size
    // when known, else ct.get_length(); then nothing else. Otherwise as before: STATUS while merging, enemy reports,
    // claims, QUEEN_POS relays.
    void send(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now,
              const policy::Policy& pol);
};

inline Intel board;   // intel.py:427

}  // namespace intel
