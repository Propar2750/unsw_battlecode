// Port of fallback.py. Spec docs/specs/cpp-port/fallback.md.
#include "fallback.hpp"
#include "movement.hpp"
#include "safety.hpp"

namespace fallback {

std::tuple<int, int> _pick(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now,
                           const std::vector<int>& dirs, const policy::Policy& pol)
{
    if (body_tiles.empty()) return {dirs.at(0), -1};
    int unknown = -1;
    int best = dirs.at(0), best_room = -1;
    for (int d : dirs) {
        const int nxt = m.nbr[static_cast<std::size_t>(head * 4 + d)];
        if (nxt < 0) continue;
        const auto [code, room] = safety::_safety(m, body_tiles, {nxt}, now, false, pol);
        if (code == safety::ROOM) return {d, code};
        if (code == safety::UNKNOWN_NO_PATH) {
            if (unknown < 0) unknown = d;
        } else if (room > best_room) {          // strict: the first of equals wins
            best = d;
            best_room = room;
        }
    }
    if (unknown >= 0) return {unknown, safety::UNKNOWN_NO_PATH};
    return {best, best_room >= 0 ? safety::NO_WAY_BACK : -1};
}

int fallback_dir(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now, int heading,
                 bool avoid_heads, const policy::Policy& pol)
{
    if (head < 0) return -1;
    std::vector<int> dirs;
    for (int d : {heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3})
        if (movement::can_move(m, head, d, now, pol)) dirs.push_back(d);
    if (dirs.empty()) return -1;
    if (pol.avoid_boxing_allies) {
        const int base = head * 4;
        std::vector<int> unboxed;
        for (int d : dirs)
            if (!safety::portal_check(d) &&
                !safety::friendly_check(m, m.nbr[static_cast<std::size_t>(base + d)], now, body_tiles, pol))
                unboxed.push_back(d);
        if (!unboxed.empty() && unboxed.size() < dirs.size()) {
            const auto [d, code] = _decide(m, body_tiles, head, now, unboxed, avoid_heads, pol);
            if (code == safety::ROOM || code == safety::UNKNOWN_NO_PATH) return d;
        }
    }
    return std::get<0>(_decide(m, body_tiles, head, now, dirs, avoid_heads, pol));
}

std::tuple<int, int> _decide(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now,
                             const std::vector<int>& dirs, bool avoid_heads, const policy::Policy& pol)
{
    if (avoid_heads) {
        const int base = head * 4;
        std::vector<int> clear;
        for (int d : dirs)
            if (!safety::enemy_check(m, m.nbr[static_cast<std::size_t>(base + d)], now, body_tiles, pol))
                clear.push_back(d);
        if (clear.size() < dirs.size()) {
            if (clear.empty()) return {SPLIT, -1};
            const auto [d, code] = _pick(m, body_tiles, head, now, clear, pol);
            if (code != safety::NO_WAY_BACK) return {d, code};
            // a portal step with an unknown exit isn't a certain trap: take it over a split
            for (int c : clear)
                if (m.nbr[static_cast<std::size_t>(base + c)] < 0) return {c, -1};
            return {SPLIT, -1};
        }
    }
    return _pick(m, body_tiles, head, now, dirs, pol);
}

int first_turn_dir(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now, int heading,
                   const policy::Policy& pol)
{
    if (head < 0) return -1;
    const int base = head * 4;
    bool legal = false;
    for (int d : {heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3}) {
        if (movement::can_move(m, head, d, now, pol)) {
            legal = true;
            if (!safety::enemy_check(m, m.nbr[static_cast<std::size_t>(base + d)], now, body_tiles, pol)) return d;
        }
    }
    return legal ? SPLIT : -1;
}

}  // namespace fallback
