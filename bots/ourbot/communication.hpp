// Port of communication.py: sonar messages between our dragons, typed packets with a checksum.
// One message is one u64 word: type in bits 63..60 (4 bits since spec docs/specs/2026-10-06-child-task.md §1; was
// 63..61), payload from bit 59 down, check = popcount(word >> 6) in bits 5..0. Spec docs/specs/cpp-port/communication.md
// (its bit offsets are the 3-bit layout: every offset there is one higher than today's).
//
//  63    60 59                                    6 5       0
// +--------+---------------------------------------+---------+
// | type 4 |              payload 54               | check 6 |
// +--------+---------------------------------------+---------+
// Payload bits per type: ENEMIES 54 (all of it; 2 slots of x, y, length, sure since spec
// 2026-10-09-enoptl §8), QUEEN_CLAIM 52, PEARL_CLAIM 50, DISTRESS 54 (34 + the pseudo queen's 20), PORTAL_PROBE 24,
// STATUS 22, TASK 53, QUEEN_POS 14. Types 0 and 9..15 are never sent and decode to nothing.
#pragma once
#include "helper.hpp"
#include <cstdint>
#include <optional>
#include <tuple>
#include <utility>
#include <variant>
#include <vector>

namespace communication {

constexpr int TYPE_QUEEN_POS = 1;
constexpr int TYPE_ENEMIES = 2;
constexpr int TYPE_STATUS = 3;
constexpr int TYPE_DISTRESS = 4;
constexpr int TYPE_PEARL_CLAIM = 5;
constexpr int TYPE_QUEEN_CLAIM = 6;
constexpr int TYPE_PORTAL_PROBE = 7;
constexpr int TYPE_TASK = 8;          // spec 2026-10-06-child-task §1: parent -> its split child, the split turn only
constexpr int MAX_LENGTH = (1 << 10) - 1;   // communication.py:76
constexpr int MAX_REPORTED = 2;            // spec 2026-10-09-enoptl §8 (was 3)
constexpr int MAX_REPORTED_LENGTH = 31;    // spec 2026-10-09-enoptl §8: an ENEMIES slot's 5-bit length
constexpr int MAX_CLAIMS = 4;         // issue #43: PEARL_CLAIM tile slots
constexpr int MAX_QUEEN_CLAIMS = 3;   // issue #43: QUEEN_CLAIM tile slots
constexpr int MAX_DISTRESS_LENGTH = (1 << 8) - 1;   // spec 2026-10-09-pseudo-queen §3: the DISTRESS length field's cap

// communication.py:87. The number of 1-bits in bits 63..6 of word.
int checksum(std::uint64_t word);
// communication.py:92. fields = (value, bits), packed from bit 59 down (type << 60); value is masked to `bits` bits as a
// two's complement number (negative values wrap). Throws std::invalid_argument when the fields run past
// bit 0 (Python: ValueError, negative shift count).
std::uint64_t _seal(int typ, const std::vector<std::pair<std::int64_t, int>>& fields);

std::uint64_t encode_queen(int x, int y, int rnd);                                              // :102
// :107, reworked by spec 2026-10-09-enoptl §8. From bit 59 down: count (n-1, 2 bits), then
// MAX_REPORTED slots of x (6), y (6), length (5), sure (1), then rnd (2), qx (6), qy (6), qrnd (2): all 54 payload bits.
// lens[i] = (length, sure) of xys[i]; the length is capped at MAX_REPORTED_LENGTH. A slot with no lens entry sends
// length 0, unsure. Unused slots are all zero; tiles past MAX_REPORTED are dropped (the first ones are kept). An
// empty list sends count -1 masked to 3, which decode rejects.
std::uint64_t encode_enemies(const std::vector<std::pair<int, int>>& xys, int rnd, int qx, int qy, int qrnd,
                             const std::vector<std::pair<int, bool>>& lens = {});
std::uint64_t encode_status(int x, int y, int length);                                          // :130
// Spec 2026-10-07-queen-room-tiers-distress A1: the queen names one ally and the square it must clear. From the
// top: id (16), her head x (6), y (6), side (2: 0 N, 1 E, 2 S, 3 W, m.nbr order); the square is her head's `side`
// neighbour, which the receiver reads from its own m.nbr (portals, wrap). Each field is masked to its width (an id
// >= 65536 wraps, as before).
// Spec 2026-10-09-pseudo-queen §3: then pseudo (1, bit 29), the sender's length (8, bits 28..21) and the sender's id
// (15, bits 20..6). The length is capped at MAX_DISTRESS_LENGTH (255), not masked: 256 must not wrap to 0. The sender
// id is masked to 15 bits (an id >= 32768 wraps). The real queen passes the defaults (0, 0, 0): bits 29..6 stay 0 and
// her word is bit-for-bit the A1 word.
std::uint64_t encode_distress(int id, int qx, int qy, int side, bool pseudo = false, int length = 0, int sender = 0);
// Issue #43: claim words carry a tile list. PEARL_CLAIM = count (n-1, 2 bits) then MAX_CLAIMS (x6, y6) slots;
// QUEEN_CLAIM = qx6, qy6, qrnd2, count (n-1, 2 bits) then MAX_QUEEN_CLAIMS (x6, y6) slots. Unused slots are zero;
// tiles past the slot limit are dropped (the first ones are kept). An empty list (callers never pass one) sends
// count -1 masked to 3, as encode_enemies: a PEARL_CLAIM with 4 zero tiles, a QUEEN_CLAIM decode rejects.
std::uint64_t encode_claim(const std::vector<std::pair<int, int>>& xys);                          // :144
std::uint64_t encode_queen_claim(int qx, int qy, int qrnd, const std::vector<std::pair<int, int>>& xys);   // :150
std::uint64_t encode_probe(int x, int y, int length, int stuck, int intent);                    // :160
// Spec 2026-10-06-child-task §1: mask (3 bits: symmetry candidates, bit c = symmetry id c), has (1), x (6), y (6).
// mask is masked to 3 bits, x and y to 6. has = false sends x = y = 0 whatever x and y are (no target).
// Spec 2026-10-07-tail-attack §4: then atk (1), ax (6), ay (6), aid (16): the tail-attack order (E's head at plan
// time and E's id). atk = false sends ax = ay = aid = 0.
// Spec 2026-10-07-child-task-memory (TASK word): then born (1), after aid (bit 14; bits 13..6 stay 0). born = true
// with atk = false sends ax, ay = the sender's birth tile; atk = true sends born = 0 (ax, ay are the order's).
std::uint64_t encode_task(int mask, bool has, int x, int y, bool atk = false, int ax = 0, int ay = 0, int aid = 0,
                          bool born = false);

// decode's result: Python's tuple per type, one struct each (the type is the variant's index + 1).
struct QueenPosMsg { int x, y, r4; };                                                // (1, x, y, r4)
struct EnemiesMsg {   // (2, [(x,y)..], r4, qx, qy, qr4)
    std::vector<std::pair<int, int>> xys; int r4, qx, qy, qr4;
    std::vector<std::pair<int, bool>> lens = {};   // spec 2026-10-09-enoptl §8: (length, sure) per xys
};
struct StatusMsg { int x, y, length; };                                              // (3, x, y, length)
struct DistressMsg {   // C++ only: (4, id, qx, qy, side, pseudo, length, sender)
    int id, qx, qy, side;
    bool pseudo = false;   // spec 2026-10-09-pseudo-queen §3: a pseudo queen's call (the real queen's: false)
    int length = 0;        // the caller's length, capped at 255 (the real queen's: 0)
    int sender = 0;        // the caller's id, 15 bits (the real queen's: 0)
};
struct PearlClaimMsg { std::vector<std::pair<int, int>> xys; };                       // (5, [(x,y)..])
struct QueenClaimMsg { int qx, qy, qr4; std::vector<std::pair<int, int>> xys; };     // (6, qx, qy, qr4, [(x,y)..])
struct PortalProbeMsg { int x, y, length, stuck, intent; };                          // (7, x, y, length, stuck, intent)
struct TaskMsg {   // (8, ...), C++ only
    int mask; bool has; int x, y; bool atk = false; int ax = 0, ay = 0, aid = 0;
    bool born = false;   // spec 2026-10-07-child-task-memory
};
using Decoded = std::variant<QueenPosMsg, EnemiesMsg, StatusMsg, DistressMsg, PearlClaimMsg, QueenClaimMsg,
                             PortalProbeMsg, TaskMsg>;

// communication.py:169. Empty if the word isn't ours: check mismatch, n > MAX_REPORTED (n-1 >= 2) for ENEMIES, n-1 == 3
// for QUEEN_CLAIM, or type 0 or 9..15. A TASK word decodes whatever its has bit says (x, y as sent); its born bit is
// read only when atk = 0 (atk = 1: born = false).
// Python's `word < 0` and `word >> 64` rejections cannot happen for a uint64 (the case adapter returns None for
// a negative recorded word).
std::optional<Decoded> decode(std::uint64_t word);

// communication.py:211. Sends word N, E, S, W (one sonar per direction).
void send_all(unswbc::Controller& ct, std::uint64_t word);

// communication.py:217. msgs = (x, y, length) of allies heard. Strictly longer, wrapped Chebyshev <= VISION_RADIUS.
bool should_suicide(const std::vector<std::tuple<int, int, int>>& msgs, int x, int y, int length, int w, int h);

// communication.py:226-263. best is (x, y, length, round heard), or None.
class MergeTarget {
public:
    std::optional<std::tuple<int, int, int, int>> best;

    MergeTarget() = default;                                                                     // :245
    void hear(const std::vector<std::tuple<int, int, int>>& msgs, int now, int length);          // :248
    std::optional<std::pair<int, int>> get(int now, int length) const;                           // :259
};

inline MergeTarget merge_target;   // communication.py:267

}  // namespace communication
