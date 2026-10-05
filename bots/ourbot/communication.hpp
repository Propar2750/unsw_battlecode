// Port of communication.py: sonar messages between our dragons, typed packets with a checksum.
// One message is one u64 word: type in bits 63..61, payload from bit 60 down, check = popcount(word >> 6)
// in bits 5..0. Spec docs/specs/cpp-port/communication.md.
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
constexpr int MAX_LENGTH = (1 << 10) - 1;   // communication.py:76
constexpr int MAX_REPORTED = 3;
constexpr int MAX_DISTRESS = 3;
constexpr int MAX_CLAIMS = 4;         // issue #43: PEARL_CLAIM tile slots
constexpr int MAX_QUEEN_CLAIMS = 3;   // issue #43: QUEEN_CLAIM tile slots

// communication.py:87. The number of 1-bits in bits 63..6 of word.
int checksum(std::uint64_t word);
// communication.py:92. fields = (value, bits), packed from bit 60 down; value is masked to `bits` bits as a
// two's complement number (negative values wrap). Throws std::invalid_argument when the fields run past
// bit 0 (Python: ValueError, negative shift count).
std::uint64_t _seal(int typ, const std::vector<std::pair<std::int64_t, int>>& fields);

std::uint64_t encode_queen(int x, int y, int rnd);                                              // :102
std::uint64_t encode_enemies(const std::vector<std::pair<int, int>>& xys, int rnd, int qx, int qy, int qrnd);  // :107
std::uint64_t encode_status(int x, int y, int length);                                          // :130
std::uint64_t encode_distress(const std::vector<int>& ids);                                     // :135
// Issue #43: claim words carry a tile list. PEARL_CLAIM = count (n-1, 2 bits) then MAX_CLAIMS (x6, y6) slots;
// QUEEN_CLAIM = qx6, qy6, qrnd2, count (n-1, 2 bits) then MAX_QUEEN_CLAIMS (x6, y6) slots. Unused slots are zero;
// tiles past the slot limit are dropped (the first ones are kept). An empty list (callers never pass one) sends
// count -1 masked to 3, as encode_enemies: a PEARL_CLAIM with 4 zero tiles, a QUEEN_CLAIM decode rejects.
std::uint64_t encode_claim(const std::vector<std::pair<int, int>>& xys);                          // :144
std::uint64_t encode_queen_claim(int qx, int qy, int qrnd, const std::vector<std::pair<int, int>>& xys);   // :150
std::uint64_t encode_probe(int x, int y, int length, int stuck, int intent);                    // :160

// decode's result: Python's tuple per type, one struct each (the type is the variant's index + 1).
struct QueenPosMsg { int x, y, r4; };                                                // (1, x, y, r4)
struct EnemiesMsg { std::vector<std::pair<int, int>> xys; int r4, qx, qy, qr4; };   // (2, [(x,y)..], r4, qx, qy, qr4)
struct StatusMsg { int x, y, length; };                                              // (3, x, y, length)
struct DistressMsg { std::vector<int> ids; };                                        // (4, [id..])
struct PearlClaimMsg { std::vector<std::pair<int, int>> xys; };                       // (5, [(x,y)..])
struct QueenClaimMsg { int qx, qy, qr4; std::vector<std::pair<int, int>> xys; };     // (6, qx, qy, qr4, [(x,y)..])
struct PortalProbeMsg { int x, y, length, stuck, intent; };                          // (7, x, y, length, stuck, intent)
using Decoded = std::variant<QueenPosMsg, EnemiesMsg, StatusMsg, DistressMsg, PearlClaimMsg, QueenClaimMsg,
                             PortalProbeMsg>;

// communication.py:169. Empty if the word isn't ours: check mismatch, n-1 == 3 for ENEMIES / DISTRESS /
// QUEEN_CLAIM, or type 0.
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
