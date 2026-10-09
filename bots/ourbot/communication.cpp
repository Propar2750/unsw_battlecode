// Port of communication.py. Spec docs/specs/cpp-port/communication.md.
#include "communication.hpp"
#include "hyperparameters.hpp"
#include <algorithm>
#include <bit>
#include <cstdlib>
#include <stdexcept>

namespace communication {

int checksum(std::uint64_t word)
{
    return std::popcount(word >> 6);
}

std::uint64_t _seal(int typ, const std::vector<std::pair<std::int64_t, int>>& fields)
{
    std::uint64_t word = static_cast<std::uint64_t>(typ) << 60;   // spec 2026-10-06-child-task §1: a 4-bit type
    int pos = 60;
    for (const auto& f : fields) {
        pos -= f.second;
        if (pos < 0) throw std::invalid_argument("negative shift count");
        const std::uint64_t mask = (std::uint64_t{1} << f.second) - 1;
        // value & mask: a negative value wraps as two's complement
        word |= (static_cast<std::uint64_t>(f.first) & mask) << pos;
    }
    return word | static_cast<std::uint64_t>(checksum(word));
}

std::uint64_t encode_queen(int x, int y, int rnd)
{
    return _seal(TYPE_QUEEN_POS, {{x, 6}, {y, 6}, {rnd, 2}});
}

std::uint64_t encode_enemies(const std::vector<std::pair<int, int>>& xys_in, int rnd, int qx, int qy, int qrnd,
                             const std::vector<std::pair<int, bool>>& lens)
{
    std::vector<std::pair<int, int>> xys(xys_in.begin(), xys_in.begin() + std::min<std::size_t>(xys_in.size(), MAX_REPORTED));
    std::vector<std::pair<std::int64_t, int>> fields;
    fields.push_back({static_cast<std::int64_t>(xys.size()) - 1, 2});       // empty list: -1 -> masked to 3
    for (int i = 0; i < MAX_REPORTED; ++i) {
        const std::size_t s = static_cast<std::size_t>(i);
        std::pair<int, int> xy = s < xys.size() ? xys[s] : std::pair<int, int>{0, 0};
        // spec 2026-10-09-enoptl §8: (length capped at 31, sure); unused slot or no entry: (0, 0)
        std::pair<int, bool> ln = s < xys.size() && s < lens.size() ? lens[s] : std::pair<int, bool>{0, false};
        fields.push_back({xy.first, 6});
        fields.push_back({xy.second, 6});
        fields.push_back({std::min(ln.first, MAX_REPORTED_LENGTH), 5});
        fields.push_back({ln.second ? 1 : 0, 1});
    }
    fields.push_back({rnd, 2});
    fields.push_back({qx, 6});
    fields.push_back({qy, 6});
    fields.push_back({qrnd, 2});
    return _seal(TYPE_ENEMIES, fields);
}

std::uint64_t encode_status(int x, int y, int length)
{
    return _seal(TYPE_STATUS, {{x, 6}, {y, 6}, {std::min(length, MAX_LENGTH), 10}});
}

std::uint64_t encode_distress(int id, int qx, int qy, int side, bool pseudo, int length, int sender)
{
    // spec 2026-10-09-pseudo-queen §3: the length is capped (256+ sends 255), the sender masked by _seal
    return _seal(TYPE_DISTRESS, {{id, 16}, {qx, 6}, {qy, 6}, {side, 2}, {pseudo ? 1 : 0, 1},
                                 {std::min(length, MAX_DISTRESS_LENGTH), 8}, {sender, 15}});
}

namespace {
// Issue #43: count (n-1, 2 bits) then `slots` (x6, y6) slots, zero when unused; tiles past `slots` are dropped.
void _claim_fields(std::vector<std::pair<std::int64_t, int>>& fields, const std::vector<std::pair<int, int>>& xys,
                   int slots)
{
    const int n = static_cast<int>(std::min<std::size_t>(xys.size(), static_cast<std::size_t>(slots)));
    fields.push_back({n - 1, 2});                    // empty list: -1 -> masked to 3
    for (int i = 0; i < slots; ++i) {
        std::pair<int, int> xy = i < n ? xys[static_cast<std::size_t>(i)] : std::pair<int, int>{0, 0};
        fields.push_back({xy.first, 6});
        fields.push_back({xy.second, 6});
    }
}
}  // namespace

std::uint64_t encode_claim(const std::vector<std::pair<int, int>>& xys)
{
    std::vector<std::pair<std::int64_t, int>> fields;
    _claim_fields(fields, xys, MAX_CLAIMS);
    return _seal(TYPE_PEARL_CLAIM, fields);
}

std::uint64_t encode_queen_claim(int qx, int qy, int qrnd, const std::vector<std::pair<int, int>>& xys)
{
    std::vector<std::pair<std::int64_t, int>> fields = {{qx, 6}, {qy, 6}, {qrnd, 2}};
    _claim_fields(fields, xys, MAX_QUEEN_CLAIMS);
    return _seal(TYPE_QUEEN_CLAIM, fields);
}

std::uint64_t encode_probe(int x, int y, int length, int stuck, int intent)
{
    return _seal(TYPE_PORTAL_PROBE, {{x, 6}, {y, 6}, {std::min(length, MAX_LENGTH), 10}, {stuck & 1, 1}, {intent & 1, 1}});
}

std::uint64_t encode_task(int mask, bool has, int x, int y, bool atk, int ax, int ay, int aid, bool born)
{
    const bool b = born && !atk;   // spec 2026-10-07-child-task-memory: a tail-attack word carries no birth tile
    return _seal(TYPE_TASK, {{mask, 3}, {has ? 1 : 0, 1}, {has ? x : 0, 6}, {has ? y : 0, 6},
                             {atk ? 1 : 0, 1}, {atk || b ? ax : 0, 6}, {atk || b ? ay : 0, 6}, {atk ? aid : 0, 16},
                             {b ? 1 : 0, 1}});
}

std::optional<Decoded> decode(std::uint64_t word)
{
    // word < 0 and word >> 64 cannot happen for a uint64
    if (static_cast<int>(word & 0x3F) != checksum(word)) return std::nullopt;
    const int typ = static_cast<int>(word >> 60);   // 4 bits: 9..15 fall through to nothing
    auto f6 = [&](int shift) { return static_cast<int>((word >> shift) & 0x3F); };
    auto f2 = [&](int shift) { return static_cast<int>((word >> shift) & 3); };
    switch (typ) {
        case TYPE_QUEEN_POS:
            return Decoded{QueenPosMsg{f6(54), f6(48), f2(46)}};
        case TYPE_ENEMIES: {
            const int n = f2(58) + 1;
            if (n > MAX_REPORTED) return std::nullopt;   // n-1 = 2 or 3: only 2 slots exist
            EnemiesMsg m;
            for (int i = 0; i < n; ++i) {   // spec 2026-10-09-enoptl §8: 18-bit slots
                m.xys.push_back({f6(52 - 18 * i), f6(46 - 18 * i)});
                m.lens.push_back({static_cast<int>((word >> (41 - 18 * i)) & 0x1F), ((word >> (40 - 18 * i)) & 1) != 0});
            }
            m.r4 = f2(20); m.qx = f6(14); m.qy = f6(8); m.qr4 = f2(6);
            return Decoded{m};
        }
        case TYPE_STATUS:
            return Decoded{StatusMsg{f6(54), f6(48), static_cast<int>((word >> 38) & 0x3FF)}};
        case TYPE_DISTRESS:   // every field value is valid: no count to reject
            return Decoded{DistressMsg{static_cast<int>((word >> 44) & 0xFFFF), f6(38), f6(32), f2(30),
                                       ((word >> 29) & 1) != 0, static_cast<int>((word >> 21) & 0xFF),
                                       static_cast<int>((word >> 6) & 0x7FFF)}};
        case TYPE_PEARL_CLAIM: {
            const int n = f2(58) + 1;                  // 1..4: every count fits MAX_CLAIMS
            PearlClaimMsg m;
            for (int i = 0; i < n; ++i) m.xys.push_back({f6(52 - 12 * i), f6(46 - 12 * i)});
            return Decoded{m};
        }
        case TYPE_QUEEN_CLAIM: {
            const int n = f2(44) + 1;
            if (n > MAX_QUEEN_CLAIMS) return std::nullopt;
            QueenClaimMsg m{f6(54), f6(48), f2(46), {}};
            for (int i = 0; i < n; ++i) m.xys.push_back({f6(38 - 12 * i), f6(32 - 12 * i)});
            return Decoded{m};
        }
        case TYPE_PORTAL_PROBE:
            return Decoded{PortalProbeMsg{f6(54), f6(48), static_cast<int>((word >> 38) & 0x3FF),
                                          static_cast<int>((word >> 37) & 1), static_cast<int>((word >> 36) & 1)}};
        case TYPE_TASK: {
            const bool atk = ((word >> 43) & 1) != 0;
            return Decoded{TaskMsg{static_cast<int>((word >> 57) & 7), ((word >> 56) & 1) != 0, f6(50), f6(44), atk,
                                   f6(37), f6(31), static_cast<int>((word >> 15) & 0xFFFF),
                                   !atk && ((word >> 14) & 1) != 0}};
        }
    }
    return std::nullopt;
}

void send_all(unswbc::Controller& ct, std::uint64_t word)
{
    for (unswbc::Direction d : {unswbc::Direction(unswbc::Direction::NORTH), unswbc::Direction(unswbc::Direction::EAST),
                                unswbc::Direction(unswbc::Direction::SOUTH), unswbc::Direction(unswbc::Direction::WEST)})
        ct.send_sonar(d, word);
}

bool should_suicide(const std::vector<std::tuple<int, int, int>>& msgs, int x, int y, int length, int w, int h)
{
    const int r = unswbc::Constants::VISION_RADIUS;
    for (const auto& m : msgs) {
        const int ox = std::get<0>(m), oy = std::get<1>(m), olen = std::get<2>(m);
        if (olen <= length) continue;
        if (w == 0 || h == 0) throw std::domain_error("integer modulo by zero");
        const int dx = std::abs(ox - x) % w;
        const int dy = std::abs(oy - y) % h;
        if (std::min(dx, w - dx) <= r && std::min(dy, h - dy) <= r) return true;
    }
    return false;
}

void MergeTarget::hear(const std::vector<std::tuple<int, int, int>>& msgs, int now, int length)
{
    std::optional<std::tuple<int, int, int, int>> nw;
    for (const auto& m : msgs) {
        const int x = std::get<0>(m), y = std::get<1>(m), n = std::get<2>(m);
        if (n > length && (!nw || n >= std::get<2>(*nw))) nw = std::make_tuple(x, y, n, now);   // >=: the last heard wins
    }
    if (nw) {
        best = nw;
    } else if (best && now - std::get<3>(*best) > hp::MERGE_TARGET_MAX_AGE) {
        best.reset();
    }
}

std::optional<std::pair<int, int>> MergeTarget::get(int now, int length) const
{
    if (!best || now - std::get<3>(*best) > hp::MERGE_TARGET_MAX_AGE || std::get<2>(*best) <= length) return std::nullopt;
    return std::make_pair(std::get<0>(*best), std::get<1>(*best));
}

}  // namespace communication
