// Spec docs/specs/2026-10-09-queen-stay.md §S1: the queen's stay (SPLIT 2 to wait a turn).
#include "stay.hpp"
#include "actions.hpp"
#include "checks.hpp"
#include "config.hpp"
#include "intel.hpp"
#include "pathfinding.hpp"
#include "safety.hpp"
#include <algorithm>
#include <string>

namespace stay {

bool can(const unswbc::Controller& ct, const std::vector<int>& tiles)
{
    if (ct.get_length() < 4 || tiles.empty()) return false;
    if (std::any_of(tiles.begin(), tiles.end(), [](int t) { return t < 0; })) return false;   // an unsure body
    return actions::may_split(ct, K, false);   // the last slot is the trapped / escape split's
}

std::vector<int> body(const std::vector<int>& tiles)
{
    if (tiles.size() <= static_cast<std::size_t>(K)) return {};
    return std::vector<int>(tiles.begin() + K, tiles.end());
}

std::vector<std::pair<int, int>> allies_next_to(const unswbc::Controller& ct, const mapping::Map& m, int head,
                                                int now)
{
    std::vector<std::pair<int, int>> out;   // (side, dragon id), N E S W
    if (head < 0) return out;
    const int team = m.my_team, me = ct.get_id();
    for (int d = 0; d < 4; ++d) {
        const int t = m.nbr[static_cast<std::size_t>(head * 4 + d)];
        if (t < 0) continue;
        const int v = m.occ[static_cast<std::size_t>(t)];
        // as Intel::call_distress: (v >> 1) & 1 is the team bit
        if (v != 0 && m.last_seen[static_cast<std::size_t>(t)] == now && ((v >> 1) & 1) == team && (v >> 5) != me)
            out.emplace_back(d, v >> 5);
    }
    return out;
}

int room_without(const mapping::Map& m, const std::vector<int>& tiles, int head, int id, int now,
                 const policy::Policy& pol)
{
    const std::vector<int> after = body(tiles);
    if (after.empty() || head < 0) return safety::DEAD_END;
    mapping::Map board = m;   // the ally assumed dead: its whole body seen this round gone
    for (std::size_t t = 0; t < board.occ.size(); ++t)
        if (board.occ[t] != 0 && (board.occ[t] >> 5) == id && board.last_seen[t] == now) board.occ[t] = 0;
    const pathfinding::VirtualBody vb(after);
    // direct, not safety::_raw: its cache is keyed on m's address and this is another board
    const auto [code, count] = safety::_room_search(board, vb, head, now, 0, checks::room_tiles(checks::Room::R2),
                                                    pol.cross_portals, false);
    return checks::level_code(checks::Room::R2, code, count);
}

void act(unswbc::Controller& ct, const mapping::Map& m, int head, int now, const char* where, int side)
{
    const int length = ct.get_length();   // L at turn start, for the log
    actions::split(ct, K);
    if (side >= 0) intel::board.call_distress(ct, m, head, now, side);   // the ally on that side; none: no call
    if (config::DEBUG) ct.output_log("QUEEN stay", now, where, length, side >= 0 ? std::to_string(side) : "-");
}

}  // namespace stay
