// Port of fallback.py. Spec docs/specs/cpp-port/fallback.md.
#include "fallback.hpp"
#include "checks.hpp"
#include "enoptl.hpp"
#include "helper.hpp"
#include "movement.hpp"
#include "safety.hpp"
#include "stay.hpp"
#include <cmath>

namespace fallback {

namespace {
// fallback.py:15's pick with every room check at the queen's room tier `tier` (0: the default; any other pol
// ignores it): the first ROOM dir, else the first fog dir, else the DEAD_END dir with the most tiles counted
std::tuple<int, int> _pick_at(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now,
                              const std::vector<int>& dirs, const policy::Policy& pol, int tier)
{
    int unknown = -1;
    int best = dirs.at(0), best_room = -1;
    const checks::Room rl = checks::fog_ok(pol).room;   // the queen's R2 reads fog as ROOM / DEAD_END
    for (int d : dirs) {
        const int nxt = m.nbr[static_cast<std::size_t>(head * 4 + d)];
        if (nxt < 0) continue;
        auto [code, room] =
            safety::_safety(m, body_tiles, {nxt}, now, py_at(m.pearl, nxt) != 0, rl, pol, tier);   // #45
        code = checks::level_code(rl, code, room);
        if (code == safety::ROOM) return {d, code};
        if (code == safety::UNCERTAIN_DEAD_END) {
            if (unknown < 0) unknown = d;
        } else if (room > best_room) {          // strict: the first of equals wins
            best = d;
            best_room = room;
        }
    }
    if (unknown >= 0) return {unknown, safety::UNCERTAIN_DEAD_END};
    return {best, best_room >= 0 ? safety::DEAD_END : -1};
}

// The queen's stay check (spec 2026-10-09-queen-stay §S2, _pick's step 3): the first adjacent ally whose removal
// makes staying ROOM; its side goes to *stay_side. No list, an empty one or no ally that frees her: false.
bool _stay_room(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now,
                const policy::Policy& pol, const std::vector<std::pair<int, int>>* stay_allies, int* stay_side)
{
    if (stay_allies == nullptr) return false;
    for (const auto& [side, id] : *stay_allies) {
        if (stay::room_without(m, body_tiles, head, id, now, pol) != safety::ROOM) continue;
        if (stay_side != nullptr) *stay_side = side;
        return true;
    }
    return false;
}

// Two ENOPTL values within this are equal (spec 2026-10-09-enoptl-fallback §2.4 / §2.5).
constexpr double TIE = 1e-9;

// A normal dragon's fallback (spec 2026-10-09-enoptl-fallback §2.2-2.5) on its legal dirs (non-empty, heading /
// right / left / back order). The header has the rules.
int _normal(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now,
            const std::vector<int>& legal, bool allow_split, const policy::Policy& pol)
{
    std::vector<int> dirs;                              // §2.2: portalprobe's avoid-dirs, a soft veto
    for (int d : legal)
        if (!safety::portal_check(d)) dirs.push_back(d);
    if (dirs.empty()) dirs = legal;
    std::vector<double> score;                          // §2.3: clamped ENOPTL of each step
    double best = 0;
    for (std::size_t i = 0; i < dirs.size(); ++i) {
        score.push_back(enoptl::step_value(m, body_tiles, head, dirs[i], now, pol));
        if (i == 0 || score[i] < best) best = score[i];
    }
    std::vector<int> tied;                              // §2.4: lowest wins, ties by today's room order
    for (std::size_t i = 0; i < dirs.size(); ++i)
        if (std::fabs(score[i] - best) <= TIE) tied.push_back(dirs[i]);
    const int d = tied.size() == 1 ? tied[0] : std::get<0>(_pick(m, body_tiles, head, now, tied, pol));
    const int child = static_cast<int>(body_tiles.size()) - 2;   // §2.5: today's split size, L - 2
    // a split scores >= 0: with best at 0 it can't be strictly lower, so the Map copy is skipped
    if (allow_split && child >= unswbc::Constants::MIN_SIZE && best > TIE &&
        enoptl::split_value(m, body_tiles, child, now, pol) < best - TIE)
        return SPLIT;
    return d;
}
}  // namespace

std::tuple<int, int> _pick(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now,
                           const std::vector<int>& dirs, const policy::Policy& pol,
                           const std::vector<std::pair<int, int>>* stay_allies, int* stay_side)
{
    if (body_tiles.empty()) return {dirs.at(0), -1};
    if (&pol != &policy::QUEEN) return _pick_at(m, body_tiles, head, now, dirs, pol, 0);
    // the queen's room tiers (spec 2026-10-07-queen-room-tiers-distress B3.7, revision 4: no tier 3): a ROOM dir
    // at tier 1; else tier 2's whole pick (ROOM, fog, the most tiles counted at tier 2)
    const std::tuple<int, int> r = _pick_at(m, body_tiles, head, now, dirs, pol, 1);
    if (std::get<1>(r) == safety::ROOM) return r;
    const std::tuple<int, int> r2 = _pick_at(m, body_tiles, head, now, dirs, pol, 2);
    if (std::get<1>(r2) == safety::ROOM) return r2;
    // spec 2026-10-09-queen-stay §S2: no ROOM dir at either tier; staying is ROOM once a named ally is gone
    if (_stay_room(m, body_tiles, head, now, pol, stay_allies, stay_side)) return {STAY, safety::ROOM};
    return r2;
}

int fallback_dir(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now, int heading,
                 bool avoid_heads, const policy::Policy& pol,
                 const std::vector<std::pair<int, int>>* stay_allies, int* stay_side)
{
    if (head < 0) return -1;
    std::vector<int> dirs;
    for (int d : {heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3})
        if (movement::can_move(m, head, d, now, pol)) dirs.push_back(d);
    if (dirs.empty()) return -1;
    if (&pol != &policy::QUEEN) return _normal(m, body_tiles, head, now, dirs, avoid_heads, pol);
    if (checks::fog_ok(pol).friendly == checks::Friendly::F1) {
        const int base = head * 4;
        std::vector<int> unboxed;
        for (int d : dirs)
            if (!safety::portal_check(d) &&
                !safety::friendly_check(m, m.nbr[static_cast<std::size_t>(base + d)], now, body_tiles,
                                        checks::fog_ok(pol).friendly))
                unboxed.push_back(d);
        if (!unboxed.empty() && unboxed.size() < dirs.size()) {
            const auto [d, code] = _decide(m, body_tiles, head, now, unboxed, avoid_heads, pol);
            if (code == safety::ROOM || code == safety::UNCERTAIN_DEAD_END) return d;
        }
    }
    return std::get<0>(_decide(m, body_tiles, head, now, dirs, avoid_heads, pol, stay_allies, stay_side));
}

std::tuple<int, int> _decide(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now,
                             const std::vector<int>& dirs, bool avoid_heads, const policy::Policy& pol,
                             const std::vector<std::pair<int, int>>* stay_allies, int* stay_side)
{
    if (avoid_heads) {
        const int base = head * 4;
        std::vector<int> clear;
        for (int d : dirs)
            if (!safety::enemy_check(m, m.nbr[static_cast<std::size_t>(base + d)], now, body_tiles,
                                     checks::fog_ok(pol).enemy))
                clear.push_back(d);
        if (clear.size() < dirs.size()) {
            if (clear.empty()) {
                // spec 2026-10-09-queen-stay §S2: every step flagged; staying (ROOM once the named ally is gone)
                // beats the split
                if (_stay_room(m, body_tiles, head, now, pol, stay_allies, stay_side))
                    return {STAY, safety::ROOM};
                return {SPLIT, -1};
            }
            const auto [d, code] = _pick(m, body_tiles, head, now, clear, pol, stay_allies, stay_side);
            if (code != safety::DEAD_END) return {d, code};   // a STAY is ROOM
            // a portal step with an unknown exit isn't a certain trap: take it over a split
            for (int c : clear)
                if (m.nbr[static_cast<std::size_t>(base + c)] < 0) return {c, -1};
            return {SPLIT, -1};
        }
    }
    return _pick(m, body_tiles, head, now, dirs, pol, stay_allies, stay_side);
}

}  // namespace fallback
